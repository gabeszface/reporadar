"""Saját eszköz mód: ízlés szerinti pontozás, a nap ajánlatai, heti összefoglaló, ötletkártyák.

Itt nincs hálózat (kivéve a send_cards átadott `post` függvényét), ezért minden egyszerűen tesztelhető.
"""
import datetime as dt

WEIGHTS = {"dev": 3, "use": 2, "later": 1, "no": -2}
MAX_TASTE = 15


def features(lang="", category="", topics=()):
    """Egy repó jellemzői kisbetűvel: programnyelv, AI-kategória, témák."""
    out = set()
    if lang:
        out.add(("nyelv", lang.lower()))
    if category:
        out.add(("kategória", category.lower()))
    out.update(("téma", t.lower()) for t in topics or () if t)
    return out


def taste_profile(feedback):
    """A döntésekből jellemzőnként átlagos kedveltség (-1…+1). Két döntés alatt nem számít egy jellemző."""
    total, count = {}, {}
    for v in feedback.values():
        w = WEIGHTS.get((v or {}).get("d"))
        if w is None:
            continue
        for f in features(v.get("l"), v.get("k"), v.get("tp")):
            total[f] = total.get(f, 0) + w
            count[f] = count.get(f, 0) + 1
    return {f: total[f] / (3 * count[f]) for f in total if count[f] >= 2}


def taste(item, profile):
    """(pontmódosítás, indoklás) egy repóhoz."""
    ai = item.get("ai") or {}
    hits = [(profile[f], f[1]) for f in features(item.get("lang"), ai.get("kategoria"), item.get("topics")) if f in profile]
    if not hits:
        return 0.0, ""
    value = round(MAX_TASTE * sum(h[0] for h in hits) / len(hits), 1)
    best = sorted((h for h in hits if (h[0] > 0) == (value > 0) and h[0]), key=lambda h: -abs(h[0]))[:2]
    if not best or abs(value) < 1:
        return value, ""
    names = ", ".join(n for _, n in best)
    return value, (f"Hasonlókat választottál: {names}" if value > 0 else f"Hasonlókat elutasítottál: {names}")


def mark_top(items, n, min_match):
    """A legjobb n tétel kap `top` jelet. Ha van AI-értékelés, a gyenge egyezés nem lehet köztük."""
    picked = 0
    for it in items:
        it.pop("top", None)
    # Leírás és egyezés nélkül csak akkor kerül előre, ha nincs elég értékelt tétel.
    for it in sorted(items, key=lambda x: (bool(x.get("ai")), x.get("score", 0)), reverse=True):
        match = (it.get("ai") or {}).get("egyezes")
        try:
            weak = match is not None and float(match) < min_match
        except (TypeError, ValueError):
            weak = False
        if weak:
            continue
        if picked >= n:
            break
        it["top"] = True
        picked += 1
    return items


def archive_add(archive, items, day, keep_days=35):
    """A napi ajánlatok rövid mentése a heti összefoglalóhoz."""
    limit = (dt.date.fromisoformat(day) - dt.timedelta(days=keep_days)).isoformat()
    days = {d: v for d, v in archive.items() if d >= limit}
    days[day] = [
        {
            "full": it["full"], "url": it["url"], "score": it.get("score", 0), "lang": it.get("lang", ""),
            "stars": it.get("stars", 0), "topics": it.get("topics", []), "desc": it.get("desc", ""), "ai": it.get("ai"),
        }
        for it in items if it.get("top")
    ]
    return dict(sorted(days.items()))


def week_of(day):
    """Az előző teljes hét (hétfő–vasárnap) a megadott naphoz képest."""
    d = dt.date.fromisoformat(day)
    monday = d - dt.timedelta(days=d.weekday() + 7)
    return monday.isoformat(), (monday + dt.timedelta(days=6)).isoformat()


def weekly(archive, feedback, day, n=7):
    """Az előző hét legjobbjai. Az elutasítottak kimaradnak, a kiválasztottak előre kerülnek."""
    start, end = week_of(day)
    best = {}
    for d, items in archive.items():
        if not start <= d <= end:
            continue
        for it in items:
            k = it["full"].lower()
            choice = (feedback.get(k) or {}).get("d", "")
            if choice == "no":
                continue
            rank = it.get("score", 0) + {"dev": 30, "use": 20, "later": 10}.get(choice, 0)
            if k not in best or rank > best[k]["rank"]:
                best[k] = {**it, "day": d, "choice": choice, "rank": round(rank, 1)}
    counts = {}
    for v in feedback.values():
        if start <= (v or {}).get("t", "") <= end:
            counts[v.get("d")] = counts.get(v.get("d"), 0) + 1
    items = sorted(best.values(), key=lambda x: -x["rank"])[:n]
    return {"from": start, "to": end, "decisions": counts, "items": items}


def card_text(key, v):
    name = v.get("n") or key
    lines = [v.get("s") or "", "", f"Repó: {v.get('u') or 'https://github.com/' + name}"]
    extra = ", ".join(x for x in (v.get("l"), v.get("k")) if x)
    if extra:
        lines.append(f"Jellemzők: {extra}")
    lines += ["", "A RepoRadarban „Fejleszteném” jelölést kapott."]
    return {
        "title": f"RepoRadar: {v.get('c') or name}"[:120],
        "description": "\n".join(lines).strip(),
        "column": "otletek",
        "project": "Egyéb",
    }


def send_cards(feedback, sent, day, post, limit=5):
    """„Fejleszteném” döntésekből ötletkártya. `sent`: már elküldött repók. `post(card)` igazat ad, ha sikerült."""
    new = 0
    for k, v in sorted(feedback.items(), key=lambda kv: (kv[1] or {}).get("t", "")):
        if new >= limit:
            break
        if (v or {}).get("d") != "dev" or k in sent:
            continue
        if not post(card_text(k, v)):
            break
        sent[k] = day
        new += 1
    return new
