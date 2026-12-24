# RepoRadar – felmérés (2026-12-24)

Cél: a RepoRadar legyen kész, és mások is tudják használni. Ez a felmérés a `fejlesztes` ág alapján készült
(`scanner.py`, `index.html`, `config.json`, `.github/workflows/scan.yml`, `data/*`).

## 1. Ami már kész és működik

| Terület | Állapot |
|---|---|
| **Források** | GitHub-keresés (friss repók + `topics`), GitHub Trending (HTML-ből, nyelvenként), Hacker News (Algolia API). |
| **Pontozás** | „Buzz”: napi csillagnövekedés (a `history.json` korábbi méréséből vagy a repó korából), HN-pontok, hozzászólások, csillagszám. |
| **AI-összefoglaló** | Gemini, ötös csomagokban: magyar cím, „mit csinál”, „mire jó neked”, kategória, „telefonról kipróbálható?”, egyezés % + indoklás. Kulcs nélkül is lefut, csak összefoglaló nélkül. |
| **Tanulás** | A korábbi döntések (`feedback.json`) bekerülnek a promptba (érdekelt / nem érdekelt). |
| **Előzmények** | `history.json`: csillagmérések (utolsó 8), 30 napig nem mutat újra egy repót, 60 nap után törli a régieket. Az értékeletlen tételek 3 napig maradnak („korábbi” kártyaként). |
| **Napi futás** | GitHub Actions minden nap 04:00 UTC-kor + kézi indítás, `concurrency`, 30 perces időkorlát, commit + `pull --rebase` + push. A napi commitok rendben jönnek (12-19 → 12-23). |
| **Weboldal** | Egyetlen `index.html`, keretrendszer nélkül: kártyák egyezésgyűrűvel, címkék, 4 döntésgomb (Használnám / Fejleszteném / Később / Nem érdekel), fülek, haladásjelző, visszavonás, sötét mód, safe-area, alap mobilnézet (720 px-es oszlop, kis kijelzőn 2×2 gomb). |
| **Mentés** | A döntések helyben várakoznak (`localStorage`), aztán GitHub-tokennel a `data/feedback.json`-ba kerülnek (3 próbálkozás ütközésnél, mentés lapváltáskor is). |
| **Biztonság** | A szövegeket escape-eli (`esc`), a token csak a böngészőben van, a workflow `secrets`-ből olvas. |

## 2. Megfigyelések, hibák (a 2–3. lépéshez)

**Napi futás / szkenner**
1. A legutóbbi `repos.json`-ban `"model": ""` és nincsenek `ai` mezők → **a 12-23-i futás AI-összefoglaló nélkül ment le**
   (vagy hiányzik a `GEMINI_API_KEY`, vagy a Gemini mind a 3 próbálkozásnál hibázott). A futás ettől „zöld” marad, tehát a
   hiba rejtve marad. Ráadásul `generated: 11:39 UTC`, nem 04:00 körül – kézi futás vagy erősen késő ütemezés volt.
2. Nincs jelzés, ha egy forrás kiesik (Trending-HTML megváltozik, HN nem válaszol, Gemini hibázik): mindig sikeres a futás.
   Kellene egy „egészség” blokk a `repos.json`-ba (forrásonkénti darabszám, AI igen/nem), és hiba, ha minden forrás üres.
3. A `gh()` hálózati hibánál fix 5 mp-et vár, a rate-limitnél fix 30-at; nem nézi az `X-RateLimit-Reset` / `Retry-After` fejlécet.
   A Trending és a HN kérésnek egyáltalán nincs újrapróbálása.
4. A `gemini-flash-latest` alias bármikor megváltozhat; nincs tartalék modell, és a válaszban a repónév pontos egyezésén múlik a párosítás.
5. A workflow-ban a `git push` hibájára nincs újrapróbálás; nincs `requirements.txt`, nincs pip-gyorsítótár, nincs build-jelvény.
6. A Trending-oldalt HTML-ből olvassuk (`<article class="Box-row">`) – ez a legtörékenyebb pont.

**Weboldal**
7. A „Nem érdekel” döntéseknek nincs füle → később nem lehet megnézni vagy visszavonni őket.
8. A döntött fülek kártyái regex-szel faragott `card()`-HTML-ből készülnek – törékeny, érdemes külön kis sablonra cserélni.
9. Token nélkül minden betöltés a nem hitelesített GitHub API-n megy (60 kérés/óra/IP), sikertelenség esetén a helyi fájlra esik vissza – ez jó, de csendes.
10. A szövegek „ezen a telefonon”-t írnak akkor is, ha gépről használja valaki.
11. A Google Fonts külső betöltés (adatvédelem, offline) – helyi fontra vagy rendszerfontra cserélhető.
12. A `feedback.json` jelenleg üres (`{}`) → a tanulás még nem kapott adatot; valószínű, hogy a tokenes mentés még nincs beállítva.

## 3. Ami hiányzik a „kész, mások is használják” állapothoz

- **README** (mi ez, képernyőkép, hogyan forkold, `GEMINI_API_KEY` secret, Pages bekapcsolása, `config.json` magyarázata). Most nincs README.
- **LICENSE** – most nincs, így mások jogilag nem használhatják.
- **Személyes adatok leválasztása**: a `config.json` `about` szövege és a prompt Gábor érdeklődésére van szabva → minta-konfig + saját beállítás.
- **Kereső és szűrők** a weboldalon (kategória, nyelv, forrás: új/trending/HN, „telefonról”, min. egyezés), rendezés (egyezés / buzz / csillag).
- **Archívum**: most csak a mai `repos.json` létezik; a régebbi napok listái elvesznek.
- **Feliratkozás**: RSS/Atom feed, opcionálisan e-mail vagy Telegram-összefoglaló.
- **Nyelvek**: a felület és az AI-szöveg csak magyar; angol változat a nyilvános induláshoz.
- **PWA / offline**: manifest + service worker, hogy telefonon „appként” fusson.
- **Tesztek**: nincs egy sem (a pontozás, `growth_per_day`, README-tisztítás, Trending-feldolgozás egyszerűen tesztelhető).

## 4. Javasolt külön kártyák

| # | Kártya | Rövid tartalom | Prioritás |
|---|---|---|---|
| 1 | **Napi futás megbízhatósága** | Egészség-blokk, forrásonkénti újrapróbálás, rate-limit fejlécek, tartalék Gemini-modell, push-újrapróbálás, build-jelvény, hiba esetén piros futás. (= terv 2. lépés) | magas |
| 2 | **Gemini-kulcs és -modell ellenőrzése** | Kideríteni, miért nincs AI-összefoglaló a 12-23-i futásban; secret megléte, modellnév. *Gábornak kell megnéznie a repó Secrets beállítását.* | magas |
| 3 | **README + LICENSE + minta-konfig** | Fork-útmutató, secret és Pages beállítás, `config.example.json`. (= terv 4. lépés része) | magas |
| 4 | **Kereső és szűrők** | Szöveges kereső, szűrő-chipek, rendezés, állapot a címsorban (`?q=…`). | közepes |
| 5 | **„Nem érdekel” fül + döntések kezelése** | Elutasítottak listája, visszavonás, export/import (JSON). | közepes |
| 6 | **Archívum / korábbi napok** | `data/archive/ÉÉÉÉ-HH-NN.json` mentése, napválasztó az oldalon. | közepes |
| 7 | **Feliratkozás (RSS/Atom)** | `feed.xml` generálása a szkennerben; később e-mail/Telegram. | közepes |
| 8 | **Többnyelvűség (HU/EN)** | Felület szövegei szótárból, `config.json`-ban AI-nyelv. | alacsony–közepes |
| 9 | **PWA + mobilos csiszolás** | Manifest, ikon, offline gyorsítótár, eszközfüggetlen szövegek, helyi font. (= terv 3. lépés része) | közepes |
| 10 | **Tesztek** | `pytest` a szkenner tiszta függvényeire + egyszerű CI-lépés. | alacsony |
| 11 | **Bemutató oldal + social** | Már külön kártya („RepoRadar bemutató oldal”, „RepoRadar social”). | később |

## 5. Nyitott döntés Gábornak

- **Mit jelent a „mások is használják”?** (a) mindenki forkolja, és saját RepoRadart futtat (template-repó), vagy
  (b) Gábor oldala nyilvános, csak olvasható „napi lista”, döntésgombok nélkül. A felmérés az (a)-t tekinti alapnak,
  mert a döntésmentés repó-írási tokent igényel; a (b)-hez „csak olvasó mód” kell (a 4–5. kártyába illeszthető).

## 6. Elkészült: napi futás megbízhatósága (2026-12-24)

- Minden HTTP-kérés közös `fetch()`-en megy: újrapróbálás hálózati hibára, 429-re, 5xx-re, rate limitre,
  exponenciális várakozással; figyeli a `Retry-After`, `X-RateLimit-Reset` és a Gemini `retryDelay` értékét.
- GitHub-limit figyelése (`X-RateLimit-Remaining`): ha fogy, a részletek lekérését kihagyja.
- 20 perces belső időkeret (`time_budget_min`): inkább hiányosan ment, mint hogy a 25 perces lépéskorlát megölje.
- Gemini: tartalék modell (`gemini_fallback_models`), 404-nél modellcsere, kulcshibánál leáll, rugalmasabb repónév-párosítás.
- `repos.json` → új `health` blokk (forrásonkénti darabszám, AI-darab, figyelmeztetések, hibák).
- Ha egyik forrás sem ad repót: nem írja felül a tegnapi listát, a futás piros.
- Workflow: pip-gyorsítótár + `requirements.txt`, lépésenkénti időkorlát, push-újrapróbálás rebase-szel,
  Actions-összesítő, és a mentés után `python scanner.py --check`: hiányos futásnál (pl. nincs AI) **piros** lesz
  a futás, de az adat már fent van. A `require_ai: true` miatt hiányzó `GEMINI_API_KEY` esetén is piros.
- Ütemezés 04:00 → 04:17 UTC (egész órakor a GitHub gyakran késleltet).
- Build-jelvény (README-be, 4. lépés):
  `![Szkennelés](https://github.com/gabeszface/reporadar/actions/workflows/scan.yml/badge.svg)`

## 7. Elkészült: hibajavítás és reszponzív oldal (2026-12-24)

Csak az `index.html` változott. **Nincs kipróbálva** (parancsot, böngészőt nem futtathattam) – kézi próba kell telefonon és gépen.

**Javított hibák**
- Új **„Nem érdekel” fül** (7. pont): az elutasítottak is láthatók és visszavonhatók.
- A döntött fülek kártyái saját sablonból (`decidedCard`) készülnek, nem regex-szel faragva (8. pont).
- Az egyezés-gyűrű szöveges (`"80"`) vagy 0–100-on kívüli értéknél is helyesen jelenik meg (eddig „?” lett).
- Hiányzó számoknál (csillag, letöltés) nem ír ki `NaN`-t; a linkek csak `https://` címre mutathatnak.
- Egy még el nem mentett döntés visszavonása nem küld felesleges törlést a GitHubra.
- Repó nélkül nem próbál menteni (eddig hibás API-címre ment); olvasási 401/403-nál érthető hibaüzenet.
- A Pages-cím felismerése `…/index.html` útvonalnál is jó; a repó mezőből a `.git` végződést is levágja.
- A döntés dátuma helyi idő szerint kerül mentésre (eddig UTC, éjfél körül előző nap).
- Eszközfüggetlen szövegek („ebben a böngészőben” a „ezen a telefonon” helyett) (10. pont); a token-oldal kattintható link.
- **Figyelmeztető sáv**: ha a mai listában nincs AI-összefoglaló, ha a futás `health` blokkja hibát jelez, vagy ha a lista 2+ napos.
- Hálózat visszatérésekor (`online`) újrapróbálja a mentést.

**Reszponzív elrendezés**
- 520 px alatt a 4 döntésgomb 2×2-ben, ikon a felirat mellett (eddig 380–520 px között kilógott a „Fejleszteném”).
- 1080 px felett kétoszlopos kártyarács, 1120 px széles tartalommal.
- Minden gomb legalább 44 px magas (érintés), 380 px alatt kisebb margók és gyűrű.
- Oldalsó safe-area (bevágásos telefon fekve), fekvő, alacsony kijelzőn nem ragadós a fejléc.
- Hosszú szavak/nevek tördelése, görgetősáv nélküli fülsor, egérrel hover-állapotok.
- Billentyűzet: fülek között nyilakkal, Home/End; a beállítások ablaka a háttérre kattintva is bezárul, kis kijelzőn görgethető.

**Szándékosan maradt későbbre:** Google Fonts → helyi font, PWA (9. kártya), kereső/szűrők (4. kártya), export/import (5. kártya).

## 8. Elkészült: nyilvános indulás előkészítése (2026-12-24)

- Új `README.md`: build-jelvény, mi ez és mit tud, működési ábra, fájlok szerepe, „saját RepoRadar 5 lépésben”
  (fork, adatok ürítése, `config.json`, `GEMINI_API_KEY` secret, Pages + Actions), tokenes mentés, `config.json`-táblázat,
  helyi futtatás, hibakeresés, tervek.
- Új `docs/BEMUTATO.md`: bemutató szövegek (1 mondat, rövid, hosszabb, angol), link- és leírásblokk a projektoldalra
  (Markdown + HTML), a repó „About” mezőjének javasolt tartalma, indulás előtti ellenőrzőlista.
- **Nem készült el (Gábor döntése kell):** `LICENSE` (licencválasztás), `config.example.json` (a fork-alapú vagy csak
  olvasható indulás eldöntése után), képernyőképek.
