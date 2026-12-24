# RepoRadar – nyilvános indulás anyagai (2026-12-24)

Kész szövegek a bemutatáshoz. A címek a `gabeszface/reporadar` repóra és a GitHub Pages alapcímére
(`https://gabeszface.github.io/reporadar/`) épülnek – ha a projektoldal vagy a Pages-cím más, ezt kell átírni.

## 1. Rövid bemutató szöveg

**Egy mondatban**
> RepoRadar: minden reggel a legérdekesebb friss GitHub-repók, magyar AI-összefoglalóval, a te érdeklődésedre szabva.

**Rövid (kb. 60 szó)**
> A RepoRadar minden reggel átnézi a GitHubot, a GitHub Trendinget és a Hacker Newst, és kiválogatja a nap
> legérdekesebb repóit. Egy AI mindegyikről magyarul elmondja, mit csinál, mire lehet jó neked, és mennyire illik
> hozzád. Egy gombnyomással döntesz – Használnám, Fejleszteném, Később, Nem érdekel –, a RepoRadar pedig ebből tanul.
> Telefonon és gépen is megy, szerver nélkül, ingyen.

**Hosszabb (projektoldalra, bekezdésnyi)**
> Rengeteg új nyílt forrású projekt születik naponta, de kevés időnk van átnézni őket. A RepoRadar ezt a munkát
> végzi el: egy napi GitHub Actions-futás összegyűjti a gyorsan növő új repókat, a Trending listát és a Hacker News
> felkapott linkjeit, egy „buzz”-pontszám alapján rangsorol, a Gemini pedig magyar összefoglalót és egyezés-százalékot
> ír mindegyikhez. Az eredmény egy egyszerű, mobilbarát weboldal a GitHub Pagesen, ahol kártyánként döntesz. A
> döntéseid visszakerülnek a repóba, így a következő napi válogatás már ezekből tanul. Az egész a saját GitHub-fiókodban
> fut, nincs szerver és nincs adatbázis – forkold, írd át a `config.json`-t, és megvan a saját RepoRadarod.

**English (short)**
> RepoRadar scans GitHub, GitHub Trending and Hacker News every morning and picks the most interesting new
> repositories. An AI summary explains what each one does and how well it matches your interests; your quick
> decisions teach it what to show next. Runs entirely on GitHub Actions + Pages – no server, free. (UI currently in Hungarian.)

## 2. Link- és leírásblokk a projektoldalra

**Markdown** (pl. Adattár-jegyzet, GitHub-profil README):

```markdown
### 📡 RepoRadar
Napi válogatás friss és felkapott GitHub-repókból, magyar AI-összefoglalóval – telefonra és gépre.
Tanul a döntéseidből, szerver nélkül fut (GitHub Actions + Pages).

[![Szkennelés](https://github.com/gabeszface/reporadar/actions/workflows/scan.yml/badge.svg)](https://github.com/gabeszface/reporadar/actions/workflows/scan.yml)

- 👉 Élő oldal: https://gabeszface.github.io/reporadar/
- 💻 Forráskód és telepítés: https://github.com/gabeszface/reporadar
- Technológia: Python · GitHub Actions · GitHub Pages · Gemini API · HTML/JS
```

**HTML** (pl. portfólió- vagy bemutató oldal):

```html
<article class="project">
  <h3>📡 RepoRadar</h3>
  <p>Napi válogatás friss és felkapott GitHub-repókból, magyar AI-összefoglalóval – telefonra és gépre.
     Tanul a döntéseidből, szerver nélkül fut (GitHub Actions + Pages).</p>
  <p><img src="https://github.com/gabeszface/reporadar/actions/workflows/scan.yml/badge.svg" alt="Napi szkennelés állapota"></p>
  <p>
    <a href="https://gabeszface.github.io/reporadar/">Élő oldal</a> ·
    <a href="https://github.com/gabeszface/reporadar">Forráskód és telepítés</a>
  </p>
  <p><small>Python · GitHub Actions · GitHub Pages · Gemini API · HTML/JS</small></p>
</article>
```

**GitHub-repó „About” mezője** (a repó főoldalán, az „About” melletti ⚙︎ ikonnal):
- Description: `Napi válogatás friss GitHub-repókból, magyar AI-összefoglalóval • Daily GitHub repo radar with AI summaries`
- Website: `https://gabeszface.github.io/reporadar/`
- Topics: `github-actions`, `github-pages`, `gemini`, `ai`, `trending`, `hacker-news`, `hungarian`

## 3. Indulás előtti ellenőrzőlista (Gábornak)

- [ ] Legalább egy **zöld** napi futás az új workflow-val (a jelvény zöld), benne AI-összefoglalóval.
- [ ] `GEMINI_API_KEY` secret megvan és működik (a 12-23-i futásban nem volt AI-szöveg).
- [ ] Kézi próba telefonon és gépen (lásd `FELMERES.md` 7. rész).
- [ ] A `fejlesztes` ág beolvasztása a `main`-be, a Pages a `main`-ről megy.
- [ ] **Döntés:** fork-alapú („mindenki a sajátját futtatja”) vagy csak olvasható nyilvános oldal (`FELMERES.md` 5. rész).
      A README a fork-alapú utat írja le.
- [ ] **Licenc kiválasztása** (pl. MIT), és `LICENSE` fájl a repóba – enélkül mások jogilag nem használhatják a kódot.
- [ ] A `config.json` `about` szövege személyes – nyilvános repóban ez mindenki számára olvasható; maradhat, de tudatosan.
- [ ] Képernyőkép (telefon + gép) a README elejére és a bemutató oldalra – ez nem készülhetett el, mert böngészőt nem futtathattam.
- [ ] A repó „About” mezőjének kitöltése (fent), majd a link kitétele a projektoldalra és a social posztokba.
