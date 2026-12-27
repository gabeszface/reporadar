# RepoRadar

[![Szkennelés](https://github.com/gabeszface/reporadar/actions/workflows/scan.yml/badge.svg)](https://github.com/gabeszface/reporadar/actions/workflows/scan.yml)

**Napi válogatás friss és felkapott GitHub-repókból, magyar összefoglalóval – telefonra és gépre.**

A RepoRadar minden reggel átnézi a GitHubot, a GitHub Trendinget és a Hacker Newst, kiválogatja a
legérdekesebb repókat, egy AI (Gemini) pedig mindegyikről magyarul elmondja, mit csinál, mire lehet jó
neked, és mennyire illik az érdeklődésedhez. A weboldalon egy mozdulattal döntesz – a RepoRadar ebből
tanul, így a lista napról napra jobban rád szabott lesz.

👉 **Élő oldal:** <https://gabeszface.github.io/reporadar/>

> Nincs szerver és nincs adatbázis: minden a saját GitHub-repódban fut (GitHub Actions + GitHub Pages), ingyen.

---

## Mit tud?

- **Három forrás:** friss repók, amik gyorsan gyűjtik a csillagokat (és a beállított témák, pl. `android`, `llm`),
  a GitHub Trending (nyelvenként) és a Hacker News.
- **„Buzz”-pontszám:** napi csillagnövekedés, HN-pontok és hozzászólások alapján.
- **AI-összefoglaló magyarul:** cím, „mit csinál”, „mire jó neked”, kategória, „telefonról kipróbálható?”,
  egyezés % indoklással. Kulcs nélkül is működik, csak összefoglaló nélkül.
- **Tanul a döntéseidből:** *Használnám / Fejleszteném / Később / Nem érdekel* – ezek bekerülnek a következő napi értékelésbe.
- **A nap öt ajánlata:** alapból csak a legjobb ötöt mutatja, a többi egy gombbal nyitható.
- **Saját ízlés:** két hasonló döntés után a programnyelv, a téma és a kategória is módosítja a sorrendet, és kiírja, miért.
- **Heti fül:** az előző hét hét legjobb találata.
- **Ötletkártya (elhagyható):** a „Fejleszteném” repókból kártya készül az AURA Kanban Ötletek oszlopába. Ehhez `KANBAN_KEY` nevű titok kell a repóban.
- **Nem ismétel:** egy már látott repót 30 napig nem mutat újra; az értékeletlenek 2 napig „korábbi” kártyaként maradnak.
- **Telefonon és gépen is:** reszponzív oldal (mobilon 2×2 gomb, széles kijelzőn két oszlop), sötét mód, billentyűzettel is kezelhető.
- **Megbízható napi futás:** újrapróbálás, API-limitek kezelése, időkeret, tartalék AI-modell; hiányos futásnál piros a jelvény,
  az oldal pedig figyelmeztető sávot mutat.

## Hogyan működik?

```
GitHub Actions (minden nap 04:17 UTC)
   └─ scanner.py ──► GitHub keresés + Trending + Hacker News
                 ──► Gemini: összefoglaló + egyezés (a feedback.json alapján)
                 ──► data/repos.json, data/history.json  (commit a repóba)

GitHub Pages: index.html ──► beolvassa a data/repos.json-t
   └─ döntésgombok ──► data/feedback.json (a te GitHub-tokeneddel, közvetlenül a böngészőből)
```

| Fájl | Szerepe |
|---|---|
| `scanner.py` | A napi szkenner (Python 3.12, egyetlen függőség: `requests`). |
| `izles.py`, `test_izles.py` | Ízlés szerinti pontozás, napi öt, heti lista, ötletkártyák, és a tesztjeik. |
| `config.json` | Beállítások: érdeklődésed, témák, nyelvek, küszöbök, AI-modell. |
| `index.html` | A teljes weboldal egy fájlban, keretrendszer nélkül. |
| `.github/workflows/scan.yml` | A napi futás. |
| `data/repos.json` | A mai lista (+ `health` állapotblokk). |
| `data/history.json` | Csillagmérések és a már mutatott repók. |
| `data/feedback.json` | A döntéseid – ebből tanul az értékelés. |

## Saját RepoRadar 5 lépésben

1. **Forkold** ezt a repót (vagy töltsd le, és hozz létre belőle egy saját repót).
2. **Ürítsd ki az adatokat**, hogy ne az én listámmal és döntéseimmel indulj: a `data/feedback.json`, a `data/history.json`
   és a `data/repos.json` tartalma legyen `{}`.
3. **Írd át a `config.json`-t** – legalább az `about` mezőt (lásd lent). Ez alapján dönti el az AI, mi illik hozzád.
4. **Gemini-kulcs (ajánlott, ingyenes):** kérj kulcsot a <https://aistudio.google.com/apikey> oldalon, majd a repóban
   *Settings → Secrets and variables → Actions → New repository secret*: név `GEMINI_API_KEY`, érték a kulcs.
   A kulcsot soha ne írd fájlba.
5. **Kapcsold be:**
   - *Settings → Pages → Build and deployment:* Source = *Deploy from a branch*, Branch = `main`, mappa = `/ (root)`.
   - *Actions* fül: forknál engedélyezd a workflow-kat, majd *RepoRadar szkennelés → Run workflow* az első futáshoz.

Pár perc múlva az oldal elérhető a `https://<felhasznalonev>.github.io/<repo>/` címen. Ezután minden nap magától frissül.

### Döntések mentése (egyszer, eszközönként)

A döntésgombok a token nélkül is működnek, de akkor csak az adott böngészőben maradnak meg. Hogy a szkenner tanulhasson
belőlük, adj meg egy GitHub-tokent az oldalon a **⚙︎ Beállítások** alatt:

1. <https://github.com/settings/personal-access-tokens/new> (fine-grained token)
2. *Repository access:* Only select repositories → a saját RepoRadar-repód
3. *Permissions → Contents:* Read and write
4. *Generate token*, majd másold be a ⚙︎ ablakba.

A token **csak az adott böngészőben** tárolódik (`localStorage`), sehová máshová nem kerül; telefonon és gépen külön kell megadni.
Csak a saját eszközödön add meg, és ha már nem kell, a ⚙︎ alatt törölheted, a GitHubon pedig visszavonhatod.

## Beállítások (`config.json`)

| Kulcs | Jelentése | Alapérték |
|---|---|---|
| `about` | Pár mondat rólad: mivel foglalkozol, mi érdekel. Az AI ehhez méri az egyezést. | – |
| `max_items` | Legfeljebb ennyi kártya naponta. | `25` |
| `new_repo_days` | „Friss” repó: legfeljebb ennyi napos. | `7` |
| `min_stars_new` | Friss repónál a minimális csillagszám. | `40` |
| `topics` | GitHub-témák, amiket külön figyel. | `android`, `ai-agents`, `llm`, … |
| `min_stars_topic` | Témás repónál a minimális csillagszám. | `150` |
| `trending_languages` | Trending nyelvek (`""` = összes nyelv). | `""`, `kotlin`, `python`, `typescript` |
| `hn_min_points` | Hacker News: minimális pontszám. | `25` |
| `reshow_after_days` | Ennyi nap után mutathat újra egy repót. | `30` |
| `keep_unrated_days` | Az értékeletlen kártyák ennyi napig maradnak. | `3` |
| `gemini_model` | Elsődleges Gemini-modell. | `gemini-flash-latest` |
| `gemini_fallback_models` | Tartalék modellek, ha az elsődleges nem elérhető. | `gemini-flash-lite-latest` |
| `require_ai` | `true`: AI-összefoglaló nélkül piros a futás. Kulcs nélküli használathoz állítsd `false`-ra. | `true` |
| `min_ai_ratio` | A kártyák legalább ekkora hányadához kell AI-szöveg. | `0.5` |
| `time_budget_min` | Belső időkeret percben; utána a szkenner ment és leáll. | `20` |

## Helyi futtatás (nem kötelező)

```bash
pip install -r requirements.txt
# opcionális: GITHUB_TOKEN (magasabb API-limit) és GEMINI_API_KEY környezeti változó
python scanner.py          # elkészíti a data/repos.json-t
python scanner.py --check  # ellenőrzi a mai futás állapotát (hibánál 1-es kóddal lép ki)
python -m http.server      # majd: http://localhost:8000
```

## Hibakeresés

- **Piros a jelvény:** nyisd meg a legutóbbi futást az *Actions* fülön; az összesítő megmutatja, melyik forrás vagy az AI hibázott.
- **Nincs AI-összefoglaló:** nézd meg, hogy létezik-e a `GEMINI_API_KEY` secret, és érvényes-e a kulcs.
- **Nem mentődnek a döntések:** a ⚙︎ alatt ellenőrizd a tokent és a „Tulajdonos / repó” mezőt (pl. `felhasznalonev/reporadar`).
- **Régi a lista:** a GitHub 60 nap tétlenség után leállíthatja az ütemezett futást forkban – az *Actions* fülön kapcsold vissza.

## Tervben

Kereső és szűrők, korábbi napok archívuma, RSS-feliratkozás, angol felület, telepíthető (PWA) változat.
Részletek: [`docs/FELMERES.md`](docs/FELMERES.md).

## Licenc

A licenc még nincs kiválasztva – amíg nincs `LICENSE` fájl, a kód szerzői joga a szerzőé.
