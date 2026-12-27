#!/usr/bin/env python3
"""RepoRadar – napi GitHub-repó szkenner.

Források:
  * GitHub keresés  – friss repók, amik gyorsan gyűjtik a csillagokat
  * GitHub Trending – mi pörög ma
  * Hacker News     – amiről a legtöbben beszélnek
A Gemini magyar összefoglalót ír, és a korábbi döntéseid alapján
pontozza, mennyire illik hozzád egy repó.
"""
import datetime as dt
import json
import math
import os
import re
import sys
import time
from pathlib import Path

import requests

import izles

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
CFG = json.loads((ROOT / "config.json").read_text("utf-8"))

TODAY_D = dt.datetime.now(dt.timezone.utc).date()
TODAY = TODAY_D.isoformat()

GH_API = "https://api.github.com"
GH_TOKEN = os.getenv("GITHUB_TOKEN", "")
GEMINI_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL") or CFG.get("gemini_model", "gemini-flash-latest")
GEMINI_FALLBACKS = CFG.get("gemini_fallback_models", [])

S = requests.Session()
S.headers["User-Agent"] = "RepoRadar/1.0"

# Időkeret: a workflow 25 perc után leállítja a lépést, ezért előbb befejezzük
# (inkább hiányos, de mentett eredmény, mint semmi).
START = time.monotonic()
BUDGET_S = float(os.getenv("REPORADAR_BUDGET_MIN") or CFG.get("time_budget_min", 20)) * 60
IN_ACTIONS = os.getenv("GITHUB_ACTIONS") == "true"

RETRY_STATUS = {429, 500, 502, 503, 504}
GH_LEFT = [None]   # GitHub REST-limitből hátralévő kérések (a keresésnek külön limitje van)
WARNINGS = []


def time_left():
    return BUDGET_S - (time.monotonic() - START)


def warn(msg):
    """Figyelmeztetés: a naplóba, az Actions-összesítőbe és a repos.json egészség-blokkjába."""
    if msg in WARNINGS:
        return
    WARNINGS.append(msg)
    print(("::warning::" if IN_ACTIONS else "FIGYELEM: ") + msg)


# ---------------------------------------------------------------- hálózat
def is_rate_limited(r):
    if r.status_code == 429:
        return True
    if r.status_code != 403:
        return False
    return (
        r.headers.get("X-RateLimit-Remaining") == "0"
        or "Retry-After" in r.headers
        or "rate limit" in r.text.lower()
    )


def retry_wait(r, attempt, base, cap):
    """Mennyit várjunk újrapróbálás előtt. None = felesleges várni (túl messze a limit vége)."""
    if r is not None:
        ra = (r.headers.get("Retry-After") or "").strip()
        if ra.isdigit():
            return int(ra) + 1 if int(ra) + 1 <= cap else None
        if r.headers.get("X-RateLimit-Remaining") == "0":
            reset = r.headers.get("X-RateLimit-Reset") or ""
            if reset.isdigit():
                w = int(reset) - int(time.time()) + 2
                return max(1, w) if w <= cap else None
        m = re.search(r'"retryDelay"\s*:\s*"(\d+)', r.text or "")   # Gemini 429
        if m:
            return int(m.group(1)) + 1 if int(m.group(1)) + 1 <= cap else None
    return min(cap, base * 2 ** attempt)


def fetch(method, url, tries=3, base=5, cap=120, timeout=30, **kw):
    """HTTP-kérés újrapróbálással (hálózati hiba, 429, 5xx, rate limit).
    Az utolsó választ adja vissza (lehet hibás is), vagy None-t, ha egy sem jött."""
    r = None
    for attempt in range(tries):
        try:
            r = S.request(method, url, timeout=timeout, **kw)
        except requests.RequestException as e:
            print(f"  hálózati hiba ({attempt + 1}/{tries}): {e}")
            r = None
        else:
            if r.status_code not in RETRY_STATUS and not is_rate_limited(r):
                return r
            print(f"  HTTP {r.status_code} ({attempt + 1}/{tries}): {url.split('?')[0]}")
        if attempt == tries - 1:
            break
        wait = retry_wait(r, attempt, base, cap)
        if wait is None or wait > time_left() - 30:
            print("  nem érdemes tovább várni, feladom")
            break
        time.sleep(wait)
    return r


# ---------------------------------------------------------------- segédek
def days_ago(n):
    return (TODAY_D - dt.timedelta(days=n)).isoformat()


def load(name, default):
    try:
        return json.loads((DATA / name).read_text("utf-8"))
    except Exception:
        return default


def save(name, obj):
    DATA.mkdir(exist_ok=True)
    (DATA / name).write_text(json.dumps(obj, ensure_ascii=False, indent=1), "utf-8")


def gh(path, params=None, raw=False):
    headers = {
        "Accept": "application/vnd.github.raw" if raw else "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if GH_TOKEN:
        headers["Authorization"] = f"Bearer {GH_TOKEN}"
    r = fetch("GET", GH_API + path, headers=headers, params=params)
    if r is not None and not path.startswith("/search/"):
        rem = r.headers.get("X-RateLimit-Remaining") or ""
        if rem.isdigit():
            GH_LEFT[0] = int(rem)
    return r


def gh_budget_ok(reserve=20):
    """Van-e még GitHub-kérés és idő a további részletekhez."""
    if GH_LEFT[0] is not None and GH_LEFT[0] <= reserve:
        warn(f"GitHub API-limit majdnem elfogyott ({GH_LEFT[0]} kérés maradt) – a többi részletet kihagyom.")
        return False
    if time_left() < 240:
        warn("Fogy az időkeret – a többi GitHub-részletet kihagyom.")
        return False
    return True


# ---------------------------------------------------------------- források
def from_search():
    """Friss és témához tartozó repók a GitHub keresőből."""
    since = days_ago(CFG.get("new_repo_days", 7))
    queries = [f"created:>{since} stars:>{CFG.get('min_stars_new', 40)}"]
    for topic in CFG.get("topics", []):
        queries.append(f"topic:{topic} pushed:>{since} stars:>{CFG.get('min_stars_topic', 150)}")
    out = {}
    failed = 0
    for q in queries:
        r = gh("/search/repositories", {"q": q, "sort": "stars", "order": "desc", "per_page": 40})
        try:
            if r is None or not r.ok:
                raise ValueError(f"HTTP {r.status_code if r is not None else '-'}")
            for it in r.json().get("items", []):
                out[it["full_name"]] = it
        except ValueError as e:   # a JSON-hiba is ValueError
            failed += 1
            print("  keresési hiba:", q, e)
        time.sleep(2)  # keresés: 30 kérés/perc
    if failed:
        warn(f"GitHub-keresés: {failed}/{len(queries)} lekérdezés sikertelen.")
    print(f"Keresés: {len(out)} repó")
    return out


def from_trending():
    """GitHub Trending oldal (nincs rá hivatalos API, ezért HTML-ből olvassuk)."""
    out = {}
    empty = []
    for lang in CFG.get("trending_languages", [""]):
        url = "https://github.com/trending" + (f"/{lang}" if lang else "") + "?since=daily"
        r = fetch("GET", url, tries=3, base=5, cap=60)
        if r is None or not r.ok:
            print("  trending hiba:", lang or "(mind)", r.status_code if r is not None else "-")
            empty.append(lang or "(mind)")
            continue
        blocks = r.text.split('<article class="Box-row">')[1:]
        if not blocks:
            empty.append(lang or "(mind)")
        for block in blocks:
            m = re.search(r'<h2[^>]*>\s*<a[^>]*href="/([^/"\s]+/[^/"\s]+)"', block)
            if not m:
                continue
            n = re.search(r"([\d,]+)\s+stars?\s+today", block)
            today = int(n.group(1).replace(",", "")) if n else 0
            out[m.group(1)] = max(out.get(m.group(1), 0), today)
        time.sleep(1)
    if empty:
        warn("Trending: nincs találat ezeknél: " + ", ".join(empty)
             + " (hiba, vagy megváltozott a GitHub Trending oldal szerkezete).")
    print(f"Trending: {len(out)} repó")
    return out


def from_hn():
    """Hacker News sztorik az elmúlt 2 napból, amik GitHub-repóra mutatnak."""
    since = int(time.time()) - 2 * 86400
    out = {}
    r = fetch(
        "GET",
        "https://hn.algolia.com/api/v1/search",
        params={
            "query": "github.com",
            "tags": "story",
            "numericFilters": f"created_at_i>{since},points>{CFG.get('hn_min_points', 25)}",
            "hitsPerPage": 100,
        },
    )
    try:
        if r is None or not r.ok:
            raise ValueError(f"HTTP {r.status_code if r is not None else '-'}")
        hits = r.json().get("hits", [])
    except ValueError as e:
        warn(f"Hacker News nem elérhető: {e}")
        return out
    for h in hits:
        m = re.match(r"https?://(?:www\.)?github\.com/([\w.-]+/[\w.-]+)", h.get("url") or "")
        if not m:
            continue
        full = m.group(1).removesuffix(".git")
        cur = out.setdefault(full, {"points": 0, "comments": 0, "url": ""})
        if (h.get("points") or 0) > cur["points"]:
            cur.update(
                points=h.get("points") or 0,
                comments=h.get("num_comments") or 0,
                url=f"https://news.ycombinator.com/item?id={h['objectID']}",
            )
    print(f"Hacker News: {len(out)} repó")
    return out


# ---------------------------------------------------------------- részletek
def repo_details(full):
    r = gh(f"/repos/{full}")
    return r.json() if r is not None and r.ok else None


def downloads(full):
    r = gh(f"/repos/{full}/releases", {"per_page": 10})
    if r is None or not r.ok:
        return 0
    return sum(a.get("download_count", 0) for rel in r.json() for a in rel.get("assets", []))


def readme(full, limit=2500):
    r = gh(f"/repos/{full}/readme", raw=True)
    if r is None or not r.ok:
        return ""
    t = r.text
    t = re.sub(r"<[^>]+>", " ", t)                 # HTML-címkék
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", t)       # képek
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)   # linkek -> szöveg
    t = re.sub(r"\n\s*\n+", "\n", t)
    return t.strip()[:limit]


def growth_per_day(entry, stars, created):
    """Napi csillagnövekedés: korábbi mérésből, vagy új repónál az életkorából."""
    prev = [(d, n) for d, n in entry.get("stars", {}).items() if d < TODAY]
    if prev:
        d, n = max(prev)
        days = max(1, (TODAY_D - dt.date.fromisoformat(d)).days)
        return max(0.0, (stars - n) / days)
    if created:
        age = max(1, (TODAY_D - dt.date.fromisoformat(created[:10])).days)
        if age <= 30:
            return stars / age
    return 0.0


# ---------------------------------------------------------------- Gemini
def build_prompt(batch, liked, disliked):
    lines = [
        "Te egy GitHub-repó felderítő vagy. A felhasználóról:",
        CFG.get("about", ""),
        "",
        "Ezeket korábban érdekesnek jelölte:",
        "\n".join(liked) or "(még nincs)",
        "",
        "Ezek nem érdekelték:",
        "\n".join(disliked) or "(még nincs)",
        "",
        "Minden alábbi repóhoz adj vissza egy objektumot egy JSON-tömbben, ezekkel a mezőkkel:",
        '"repo": a pontos név (tulajdonos/repó),',
        '"cim": rövid magyar cím, ami elmondja, mi ez (legfeljebb 6 szó),',
        '"mit_csinal": 2-3 egyszerű magyar mondat, szakzsargon nélkül,',
        '"mire_jo": 1 mondat arról, mire tudná ő konkrétan használni vagy beépíteni,',
        '"kategoria": egy szó (AI, Android, eszköz, web, játék, adat, biztonság, oktatás, egyéb),',
        '"telefonrol": "igen", "részben" vagy "nem" – kipróbálható-e telefonról is (PC nélkül, pl. böngészőben vagy GitHub Actionsből),',
        '"egyezes": 0-100 egész szám, mennyire illik az érdeklődéséhez,',
        '"miert": legfeljebb 1 mondat, miért ennyi az egyezés.',
        "Csak a JSON-tömböt add vissza, semmi mást.",
        "",
        "Repók:",
    ]
    for it in batch:
        lines += [
            f"### {it['full']}",
            f"Leírás: {it['desc']}",
            f"Nyelv: {it['lang']} | Csillag: {it['stars']} | Témák: {', '.join(it['topics'])}",
            "README eleje:",
            it.get("_readme", "") or "(nincs)",
            "",
        ]
    return "\n".join(lines)


def match_repo(raw, names):
    """A Gemini által visszaadott repónév párosítása a csomag repóival (kis-nagybetű, URL, csak repónév)."""
    k = re.sub(r"^https?://(www\.)?github\.com/", "", str(raw).strip().lower()).strip("/ ")
    if k in names:
        return k
    tail = k.rsplit("/", 1)[-1]
    hits = [n for n in names if n.rsplit("/", 1)[-1] == tail]
    return hits[0] if len(hits) == 1 else None


class GeminiHTTPError(Exception):
    def __init__(self, status, text):
        super().__init__(f"HTTP {status}: {text[:200]}")
        self.status = status


def gemini_call(model, body, names):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    r = fetch("POST", url, tries=3, base=15, cap=90, timeout=120,
              headers={"x-goog-api-key": GEMINI_KEY}, json=body)
    if r is None:
        raise GeminiHTTPError("-", "nincs válasz")
    if not r.ok:
        raise GeminiHTTPError(r.status_code, r.text)
    parts = r.json()["candidates"][0]["content"]["parts"]
    text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    text = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", text)   # ha mégis kódblokkba tenné
    arr = json.loads(text)
    if isinstance(arr, dict):  # néha egy kulcs alá csomagolja
        arr = next((v for v in arr.values() if isinstance(v, list)), [arr])
    got = {}
    for o in arr:
        if isinstance(o, dict) and o.get("repo"):
            k = match_repo(o["repo"], names)
            if k:
                got[k] = o
    return got


def gemini_summaries(items, liked, disliked):
    """Összefoglalók ötös csomagokban. Ha a fő modell nem elérhető (404) vagy nem ad
    értelmes választ, a config `gemini_fallback_models` listájával próbálkozik."""
    if not GEMINI_KEY:
        print("Nincs GEMINI_API_KEY – összefoglaló nélkül megyünk tovább.")
        return {}, []
    models = list(dict.fromkeys([GEMINI_MODEL] + list(GEMINI_FALLBACKS)))
    out, used = {}, []
    for i in range(0, len(items), 5):
        if not models:
            break
        if time_left() < 150:
            warn("Fogy az időkeret – a maradék repók AI-összefoglaló nélkül maradnak.")
            break
        batch = items[i : i + 5]
        names = {it["full"].lower() for it in batch}
        body = {
            "contents": [{"parts": [{"text": build_prompt(batch, liked, disliked)}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.3},
        }
        for model in list(models):
            try:
                got = gemini_call(model, body, names)
            except GeminiHTTPError as e:
                print(f"  Gemini hiba ({model}): {e}")
                if e.status == 404:          # nincs ilyen modell → többet nem próbáljuk
                    models.remove(model)
                    warn(f"A(z) {model} Gemini-modell nem elérhető (404).")
                elif e.status in (400, 401, 403):  # kulcs-/jogosultsághiba: más modell sem segít
                    warn(f"Gemini-kulcs vagy -jogosultság hiba: {e}")
                    models = []
                    break
                continue
            except (ValueError, KeyError, IndexError, TypeError) as e:   # hibás/üres válasz
                print(f"  Gemini válasz nem értelmezhető ({model}): {e}")
                continue
            if got:
                out.update(got)
                if model not in used:
                    used.append(model)
                break
        time.sleep(7)  # ingyenes keret: kíméljük a percenkénti limitet
    print(f"Gemini: {len(out)}/{len(items)} összefoglaló ({', '.join(used) or '-'})")
    if items and len(out) < len(items):
        warn(f"Gemini: csak {len(out)}/{len(items)} repóhoz készült összefoglaló.")
    return out, used


# ---------------------------------------------------------------- fő folyamat
def main():
    history = load("history.json", {})
    feedback = load("feedback.json", {})
    previous = load("repos.json", {})
    rated = {k.lower() for k in feedback}

    cands = {}

    def add(full, **kw):
        c = cands.setdefault(full.lower(), {"full": full, "repo": None, "trend": 0, "hn": None})
        c.update(kw)

    sources = {"search": from_search(), "trending": from_trending(), "hn": from_hn()}
    for full, it in sources["search"].items():
        add(full, repo=it)
    for full, n in sources["trending"].items():
        add(full, trend=n)
    for full, h in sources["hn"].items():
        add(full, hn=h)
    counts = {k: len(v) for k, v in sources.items()}

    if not cands:
        # Minden forrás üres: inkább nem írjuk felül a tegnapi listát, és pirosra fut a workflow.
        print("::error::" if IN_ACTIONS else "HIBA: ", end="")
        print("Egyik forrás sem adott repót – a mentést kihagyom.", counts)
        sys.exit(1)

    shown_cutoff = days_ago(CFG.get("reshow_after_days", 30))
    pool = [
        c for k, c in cands.items()
        if k not in rated and history.get(k, {}).get("shown", "") <= shown_cutoff
    ][:180]

    for c in pool:
        if c["repo"] is None:
            if not gh_budget_ok():
                break
            c["repo"] = repo_details(c["full"])

    items = []
    for c in pool:
        repo = c["repo"]
        if not repo or repo.get("fork") or repo.get("archived"):
            continue
        k = repo["full_name"].lower()
        entry = history.setdefault(k, {"stars": {}})
        stars = repo["stargazers_count"]
        g = max(float(c["trend"]), growth_per_day(entry, stars, repo.get("created_at")))
        entry["stars"][TODAY] = stars
        entry["seen"] = TODAY
        hn = c["hn"] or {}
        buzz = (
            math.log1p(g) * 1.0
            + math.log1p(hn.get("points", 0)) * 1.2
            + math.log1p(hn.get("comments", 0)) * 0.4
            + math.log1p(stars) * 0.2
        )
        src = []
        if (repo.get("created_at") or "")[:10] >= days_ago(30):
            src.append("új")
        if c["trend"] > 0:
            src.append("trending")
        if hn:
            src.append("hn")
        items.append({
            "full": repo["full_name"],
            "url": repo["html_url"],
            "desc": repo.get("description") or "",
            "lang": repo.get("language") or "",
            "stars": stars,
            "forks": repo.get("forks_count", 0),
            "growth": round(g, 1),
            "hn_points": hn.get("points", 0),
            "hn_comments": hn.get("comments", 0),
            "hn_url": hn.get("url", ""),
            "topics": (repo.get("topics") or [])[:6],
            "created": (repo.get("created_at") or "")[:10],
            "pushed": (repo.get("pushed_at") or "")[:10],
            "license": ((repo.get("license") or {}).get("spdx_id") or "").replace("NOASSERTION", ""),
            "homepage": repo.get("homepage") or "",
            "src": src,
            "buzz": round(buzz, 3),
            "first_seen": TODAY,
        })

    items.sort(key=lambda x: x["buzz"], reverse=True)
    items = items[: CFG.get("max_items", 25)]

    details_ok = True
    for it in items:
        details_ok = details_ok and gh_budget_ok()
        it["_readme"] = readme(it["full"]) if details_ok else ""
        it["downloads"] = downloads(it["full"]) if details_ok else 0

    def fb_lines(kinds):
        rows = sorted(
            ((k, v) for k, v in feedback.items() if v.get("d") in kinds),
            key=lambda kv: kv[1].get("t", ""), reverse=True,
        )[:25]
        return [f"- {k}: {v.get('c') or ''} {v.get('s') or ''}".strip() for k, v in rows]

    ai, models_used = gemini_summaries(items, fb_lines({"use", "dev"}), fb_lines({"no"}))

    top_buzz = max((it["buzz"] for it in items), default=1) or 1
    for it in items:
        it.pop("_readme", None)
        a = ai.get(it["full"].lower())
        if a:
            it["ai"] = {key: a.get(key) for key in
                        ("cim", "mit_csinal", "mire_jo", "kategoria", "telefonrol", "egyezes", "miert")}
            match = float(a.get("egyezes") or 0)
            it["score"] = round(0.6 * match + 40 * it["buzz"] / top_buzz, 1)
        else:
            it["score"] = round(100 * it["buzz"] / top_buzz, 1)
        history[it["full"].lower()]["shown"] = TODAY
    # a saját döntéseid is módosítják a sorrendet, nem csak az AI becslése
    profile = izles.taste_profile(feedback)
    for it in items:
        delta, why = izles.taste(it, profile)
        it["score"] = round(max(0.0, min(100.0, it["score"] + delta)), 1)
        if why:
            it["taste"] = why
    items.sort(key=lambda x: x["score"], reverse=True)

    # értékeletlen tételek pár napig maradnak, nem vesznek el
    new_keys = {it["full"].lower() for it in items}
    keep_from = days_ago(CFG.get("keep_unrated_days", 3))
    carried = [
        dict(it, old=True) for it in previous.get("items", [])
        if it["full"].lower() not in rated
        and it["full"].lower() not in new_keys
        and it.get("first_seen", TODAY) >= keep_from
    ]

    # előzmények karbantartása
    prune = days_ago(60)
    for k in list(history):
        e = history[k]
        if e.get("seen", "") < prune and e.get("shown", "") < prune:
            del history[k]
            continue
        e["stars"] = dict(sorted(e.get("stars", {}).items())[-8:])

    ai_count = sum(1 for it in items if "ai" in it)
    health = build_health(counts, len(cands), len(items), ai_count)

    all_items = izles.mark_top(items + carried, CFG.get("top_n", 5), CFG.get("min_match", 60))
    archive = izles.archive_add(load("archive.json", {}), all_items, TODAY)
    save("archive.json", archive)
    save("weekly.json", izles.weekly(archive, feedback, TODAY, CFG.get("weekly_n", 7)))
    idea_cards(feedback)

    save("repos.json", {
        "date": TODAY,
        "generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"),
        "model": ", ".join(models_used) if ai_count else "",
        "health": health,
        "items": all_items,
    })
    save("history.json", history)
    print(f"Kész: {len(items)} új + {len(carried)} korábbi, értékeletlen tétel. Állapot: {health['status']}")
    write_step_summary(health)


# ---------------------------------------------------------------- ötletkártyák
def idea_cards(feedback):
    """A „Fejleszteném” repókból kártya az AURA Kanban Ötletek oszlopába. Kulcs nélkül nem csinál semmit."""
    key = os.getenv("KANBAN_KEY", "")
    if not key:
        return
    base = (os.getenv("KANBAN_URL") or "https://aura-kanban.netlify.app").rstrip("/")

    def post(card):
        # Nincs újrapróbálás: egy elveszett válasz után ne jöjjön létre kétszer ugyanaz a kártya.
        r = fetch("POST", base + "/api/cards", tries=1, headers={"Authorization": f"Bearer {key}"}, json=card)
        if r is None or not r.ok:
            warn(f"Ötletkártya nem készült el (HTTP {r.status_code if r is not None else '-'}).")
            return False
        return True

    sent = load("cards.json", {})
    n = izles.send_cards(feedback, sent, TODAY, post)
    if n:
        save("cards.json", sent)
    print(f"Ötletkártyák: {n} új")


# ---------------------------------------------------------------- egészség
def build_health(counts, n_cands, n_items, ai_count):
    """Gépi és emberi olvasásra is alkalmas állapotjelentés a futásról."""
    errors = []
    empty = [k for k, v in counts.items() if v == 0]
    if len(empty) >= 2:
        errors.append("Több forrás is üres: " + ", ".join(empty))
    require_ai = bool(CFG.get("require_ai", False))
    if n_items and (GEMINI_KEY or require_ai):
        if not GEMINI_KEY:
            errors.append("Hiányzik a GEMINI_API_KEY secret (a config require_ai=true).")
        elif ai_count < n_items * float(CFG.get("min_ai_ratio", 0.5)):
            errors.append(f"Kevés AI-összefoglaló: {ai_count}/{n_items}.")
    return {
        "status": "hiba" if errors else ("figyelmeztetes" if WARNINGS else "ok"),
        "sources": counts,
        "candidates": n_cands,
        "items": n_items,
        "ai": ai_count,
        "gemini_key": bool(GEMINI_KEY),
        "gh_rate_left": GH_LEFT[0],
        "duration_s": round(time.monotonic() - START),
        "errors": errors,
        "warnings": WARNINGS[:20],
    }


def write_step_summary(h):
    path = os.getenv("GITHUB_STEP_SUMMARY")
    if not path:
        return
    icon = {"ok": "✅", "figyelmeztetes": "⚠️", "hiba": "❌"}.get(h["status"], "")
    lines = [
        f"## RepoRadar {TODAY} {icon} {h['status']}",
        "",
        "| Forrás | Repók |", "|---|---|",
        *[f"| {k} | {v} |" for k, v in h["sources"].items()],
        "",
        f"Jelöltek: {h['candidates']}, megjelenített: {h['items']}, AI-összefoglaló: {h['ai']}, "
        f"GitHub-limit maradék: {h['gh_rate_left']}, időtartam: {h['duration_s']} mp",
        "",
        *[f"- ❌ {e}" for e in h["errors"]],
        *[f"- ⚠️ {w}" for w in h["warnings"]],
    ]
    with open(path, "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def check():
    """`python scanner.py --check`: a mentés UTÁN fut a workflow-ban; hibás egészségnél
    1-es kóddal kilép, így a futás (és a build-jelvény) piros lesz, de az adat már mentve van."""
    data = load("repos.json", {})
    h = data.get("health") or {}
    if data.get("date") != TODAY:
        print(f"::error::A repos.json dátuma {data.get('date')}, nem a mai ({TODAY}).")
        return 1
    if h.get("status") == "hiba":
        for e in h.get("errors", []):
            print(f"::error::{e}")
        return 1
    print("Állapot:", h.get("status", "ismeretlen"))
    return 0


if __name__ == "__main__":
    if "--check" in sys.argv:
        sys.exit(check())
    main()
