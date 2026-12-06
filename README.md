# ReleaseNote

Napi egyszer lefutó figyelő, amely összegyűjti az aznapi **VOD / digitális filmpremiereket**
(csak filmek, sorozatok nem) az USA-ból, Európából és Ázsiából. Értékeli őket, majd újságcikk-stílusú
hírlevelet küld róluk plakáttal, alapadatokkal, pontszámmal és azzal, hogy hol nézhetők.
A levél végén egy **Physical media** rovat gyűjti az Európába rendelhető 4K UHD, 4K steelbook és
Blu-ray/4K gyűjteményes kiadásokat.

## Hogyan működik

1. **Gyűjtés (TMDB API)**
   - `discover/movie` a 4-es (Digital) megjelenéstípussal az utolsó `lookback_days` napra, a
     `release_regions` minden országára külön (USA, UK, DE, FR, IT, ES, NL, skandináv országok, PL,
     HU, KR, JP, HK, TW, IN, TH).
   - **„Először online" szabály.** Egy film csak akkor kerül be, ha a legkorábbi digitális megjelenése
     a világon *bárhol* friss (`lookback_days`), vagyis most vált először online elérhetővé, és az első
     megjelenési országban nagy nemzetközi platformon van (`platforms`: Netflix, Apple TV, Prime Video,
     Max, SkyShowtime, Paramount+, Disney+ …). Ami máshol már korábban elérhető volt, az kiesik.
   - Nem angol nyelvű filmekre alacsonyabb népszerűségi küszöb vonatkozik
     (`min_popularity_international`), és a levélben külön rovatba kerülnek
     (Angol nyelvű / Európai / Ázsiai / A nagyvilágból). A `max_per_origin` korlátozza, hány cím
     kerülhet egy-egy rovatba, így a hollywoodi címek nem szorítják ki a többit.
   - Szolgáltatók (`watch_region`, alapból HU): előfizetés / bérlés / vásárlás, JustWatch-adatokból.
2. **Minőségi kapu** (`releasenote/quality.py`)
   - Csak hivatalos digitális (WEB) vagy streaming megjelenés kerül be. A csak moziban futó
     címek kiesnek, mert ezekből csak CAM/TS változat létezhet.
   - Az RSS-hírek címeinél kulcsszavas szűrés dobja a CAM / HDCAM / TS / TELESYNC / TC / SCREENER
     jelöléseket és az 1080p alatti felbontást.
3. **Értékelés** (`releasenote/ratings.py`, `releasenote/scoring.py`)
   - Források: IMDb, Letterboxd, Rotten Tomatoes (kritikusok és közönség), Metacritic, TMDB.
     A Letterboxd-nak nincs nyilvános API-ja, ezért az ingyenes **MDBList** aggregátoron keresztül
     jön (`MDBLIST_API_KEY`); az OMDb (`OMDB_API_KEY`) opcionális tartalék.
   - A levélben minden forrás külön grafikus sávként látszik, a végén az **összesített pontszám**:
     az elérhető források egyenlő súlyú átlaga 10-es skálán, egy tizedesre (a Letterboxd 5 csillagát
     ×2-vel, a Rotten Tomatoes kritikusi és közönségpontszámát együtt egy forrásnak számolva; a TMDB
     bayesi súlyozású). Nincs népszerűségi bónusz.
   - Ajánlás az átlagból (`verdicts` a `config.yaml`-ban): **Kötelező** ≥ 7,5 · **Ajánlott** ≥ 6,8 ·
     **Megnézhető** ≥ 6,0 · **Kihagyható**. Ha csak egyetlen, kevés szavazatú forrás van, a verdikt
     **Értékelésre vár**.
4. **Physical media** (`releasenote/physical.py`): kiadói és megjelenési RSS-feedekből
   (`physical.feeds`). Bekerül a 4K steelbook, a 4K UHD és a Blu-ray/4K gyűjtemény (collection,
   box set, trilógia, collector's edition, mediabook). Kimarad a sima Blu-ray, a nem 4K-s steelbook,
   a DVD, a sorozat-box és a csak amerikai boltban kapható exkluzív (Walmart, Best Buy, Target).
   A jelölés **EU/UK kiadás**, ha európai bolt vagy kiadó szerepel benne, különben
   **Import (régiómentes 4K)**. Ha az `eu_only: true` be van kapcsolva, csak az EU/UK tételek maradnak.
5. **Hírlevél**: vezércikk, címlapos kiemelések nagy plakáttal, rovatok származás szerint, hírek,
   végül a Physical media.
   A vezércikket Claude írja, ha van `ANTHROPIC_API_KEY`; enélkül sablonból készül.
6. **Értesítés**: e-mail (SMTP), opcionálisan Telegram (plakátképekkel). A `state/seen.json` miatt
   egy cím csak egyszer szerepel.

## Beállítás (GitHub Actions, ingyenes)

1. TMDB-fiók → *Settings → API* → **API Read Access Token** (ingyenes).
2. A repó *Settings → Secrets and variables → Actions* részén vedd fel:

| Secret | Kötelező | Leírás |
|---|---|---|
| `TMDB_READ_TOKEN` | igen | TMDB v4 read token (vagy `TMDB_API_KEY`) |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` | e-mailhez | Gmail esetén `smtp.gmail.com`, `465`, a címed és egy **alkalmazásjelszó** |
| `MAIL_TO`, `MAIL_FROM` | e-mailhez | címzett / feladó |
| `MDBLIST_API_KEY` | ajánlott | Letterboxd + Rotten Tomatoes + IMDb pontszámok (mdblist.com, ingyenes kulcs). Nélküle a legtöbb új film csak TMDB-pontszámot kap |
| `OMDB_API_KEY` | nem | IMDb/RT/Metacritic pontszámok (omdbapi.com, ingyenes kulcs: 1000 kérés/nap) |
| `ANTHROPIC_API_KEY` | nem | Claude által írt vezércikk |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | nem | push értesítés telefonra |

3. *Actions → ReleaseNote napi futás → Run workflow* (először `dry_run`-nal); az előnézet
   a futás *Artifacts* részében letölthető (`digest`).
4. Ezután minden nap 06:17 UTC-kor magától fut. Az időpontot a `.github/workflows/daily.yml` `cron` sorában módosíthatod.

## Helyi futtatás

```bash
pip install -r requirements.txt
export TMDB_READ_TOKEN=...      # és opcionálisan a többi változó
python -m releasenote --dry-run --ignore-seen   # előnézet: output/latest.html
python -m pytest -q
```

## Források

| Rovat | Forrás | Megjegyzés |
|---|---|---|
| Filmek | TMDB API (+ JustWatch-szolgáltatói adatok) | nemzetközi lefedettség, régiónkénti digitális dátum |
| Értékelés | TMDB, OMDb (IMDb / RT / Metacritic) | az OMDb opcionális |
| Hírek | Asian Movie Pulse RSS | bővíthető a `rss_feeds` alatt |
| Physical media | HighDefDiscNews, Film Stories (UK) RSS | bővíthető a `physical.feeds` alatt |

Az RSS-címeket fejlesztés közben nem tudtam élőben elérni. Az első futás naplója megmutatja,
melyik feed működik; ami nem működik, az csak figyelmeztetést ír, a futás nem áll le.

## Konfiguráció

Lásd `config.yaml`: régiók, nyelv, időablak, népszerűségi küszöb, kiemelések száma,
RSS-hírforrások és a minőségi tiltólista.

## Admin felület és ütemezés (Cloudflare)

```
Cloudflare Worker (releasenote-admin)             GitHub Actions (ReleaseNote workflow)
├─ Admin UI: címzettek, időpont, kulcsok   ──►    python -m releasenote  →  e-mail
├─ /api/*: beállítások (Workers KV)              (secretek: TMDB, Gmail, MAIL_TO …)
└─ ütemező (cron, 5 percenként)            ──►    workflow_dispatch (send / preview / test)
```

- **Időzítés:** a Worker 5 percenként fut, és Budapest helyi idő szerint dönt (`src/schedule.ts`),
  ezért a nyári/téli időszámítást magától követi, az időpontot pedig az admin felületen lehet
  átállítani. Naponta egyszer indít; ha késik, 2 órán belül pótolja a küldést.
- **Szinkronizálás most / Csak gyűjtés / Teszt e-mail:** a gombok a GitHub Actions workflow-t indítják.
- **Címzettek:** az admin felületen kezelhetők, mentéskor a `MAIL_TO` GitHub secretbe kerülnek
  (titkosítva, a nyilvános naplóban nem látszanak). A levelet titkos másolatban kapják.
- **Kulcsok:** az admin felületről írhatók (TMDB, Gmail, MDBList, OMDb, Anthropic), titkosítva
  kerülnek a GitHub Actions secretek közé, és onnan nem olvashatók vissza.
- **Belépés:** admin jelszó (`ADMIN_PASSWORD`, Worker secret). 10 hibás próbálkozás után az IP-t
  15 percre kizárja.

### Telepítés (egyszer)

1. Cloudflare: *My Profile → API Tokens → Create Token → „Edit Cloudflare Workers" sablon*
   (a sablon tartalmazza a Workers KV Storage: Edit jogot is). Az *Account ID* a dashboard
   Workers & Pages oldalának jobb oldalán látszik. A workers.dev aldomén egyszeri regisztrációját
   (Workers & Pages → Overview) a dashboardon kell elvégezni, ha még nincs.
2. A GitHub repó *Settings → Secrets and variables → Actions* részén:

| Secret | Kötelező | Leírás |
|---|---|---|
| `CLOUDFLARE_API_TOKEN` | igen | a fenti token |
| `CLOUDFLARE_ACCOUNT_ID` | igen | Cloudflare fiókazonosító |
| `ADMIN_PASSWORD` | igen | az admin felület jelszava (új, erős jelszó) |
| `DEFAULT_RECIPIENTS` | nem | kezdő címzettek vesszővel; az admin felületen később módosíthatók |

3. *Actions → Admin deploy (Cloudflare) → Run workflow.* A futás összefoglalójában ott a Worker
   címe és a füstteszt eredménye. A GitHub-token (Actions + Secrets írás, csak erre a repóra) az
   admin felületen adható meg.

Ezután a `cloudflare/` mappa módosítása automatikusan újratelepít. A Netlify-s változat (`admin/`)
elavult, a Cloudflare-re költözés után törölhető.

---

# GoodNews – „A hét jó hírei”

Hetente egyszer (vasárnap reggel) futó válogatás a hét **valós, ellenőrzött, a világ számára pozitív**
híreiből, elsősorban a tudomány és az orvostudomány területéről. Ugyanarról a Gmail-fiókról és
ugyanarra a címzettlistára (`MAIL_TO`) küld, mint a ReleaseNote. A levél tárgya:
**„A hét jó hírei – 2026. december 6.”**

## Hogyan működik

1. **Gyűjtés** (`goodnews/sources.py`): a `goodnews.yaml` RSS-forrásai az utolsó 8 napra. A források
   szintjei: *primary* (FDA, EMA, NIH, WHO, ENSZ, NASA, ESA), *journal* (Nature, Nature Medicine,
   NEJM, Lancet), *science_news* (Science, ScienceDaily, EurekAlert!, Medical Xpress, Phys.org,
   New Scientist), *good_news* (Fix the News, Positive News, Reasons to be Cheerful, Good News Network).
   A jóhír-oldalak csak ötletforrások, önmagukban nem igazolnak semmit.
2. **Előszűrés**: duplikátum-szűrés, a már elküldött hírek kiszűrése (`state/goodnews_seen.json`),
   kulcsszavas rangsor (pozitív és negatív jelzések, forrásszint).
3. **Válogatás** (`goodnews/curate.py`, Claude, strukturált JSON): csak a már megtörtént eredmények
   kerülnek tovább (lektorált tanulmány, klinikai eredmény, hatósági engedély, hivatalos adat,
   megvalósult projekt). Kimarad az ígéret, a terv, a befektetési hír, a reklám, az anekdota és a
   preprint. Az állatkísérletes eredmény külön jelölést kap.
4. **Tényellenőrzés** (`goodnews/verify.py`, Claude webes kereséssel): minden hírhez meg kell találni
   az **elsődleges forrást** (tanulmány vagy DOI, hatósági döntés, hivatalos adat) és egy **másik
   domainről származó független beszámolót**. A hír csak `verified` státusszal kerül be. A „részben igaz”
   híreket az `accept_partly: true` beállítás engedi be, megszorítással együtt.
5. **Levél**: rovatok (Orvostudomány, Globális egészség, Tudomány és technológia, Környezet és klíma,
   Társadalom és fejlődés). Minden hírnél látszik az ellenőrzési státusz, a bizonyíték típusa, a
   „Miért jó hír?” mondat, az esetleges megszorítás és a források linkje.

`ANTHROPIC_API_KEY` nélkül tartalék mód fut: csak hatósági és folyóirat-forrásból, kulcsszavas
pontszám alapján válogat, és a levélben jelzi, hogy nem volt automatikus tényellenőrzés. Ha a Claude-
lépés futás közben hibára fut, a futás piros lesz, és nem megy ki ellenőrizetlen levél.

## Beállítás

A ReleaseNote meglévő secretjeit használja: `SMTP_USER`, `SMTP_PASSWORD` (Gmail alkalmazásjelszó),
`SMTP_HOST`, `SMTP_PORT`, `MAIL_FROM`, `MAIL_TO`, valamint az **`ANTHROPIC_API_KEY`**-t. Ez utóbbi itt
gyakorlatilag kötelező, mert nélküle nincs tényellenőrzés.

- Ütemezés: `.github/workflows/goodnews.yml`, `cron: "23 6 * * 0"` (vasárnap 07:23 téli / 08:23 nyári idő).
- Kézi indítás: *Actions → GoodNews → Run workflow* · `preview` (csak előnézet, a futás *Artifacts*
  részében), `test` (teszt levél állapotírás nélkül), `send`.
- Költség: hetente 1 válogató hívás és legfeljebb 14 ellenőrző hívás, hírenként legfeljebb 5 webes
  kereséssel. A modell és a keretek a `goodnews.yaml` `ai` részében állíthatók.

```bash
python -m goodnews --dry-run          # előnézet: output/goodnews-latest.html
python -m goodnews --test             # teszt levél
python -m pytest -q tests/test_goodnews.py
```

Az RSS-címeket fejlesztés közben nem tudtam élőben elérni. Az első futás naplójának „Hírforrás …”
sorai megmutatják, melyik forrás működik.

## Claude-költség naplózása

Mindkét alkalmazás minden Claude-hívás után rögzíti a tokenhasználatot (`releasenote/usage.py`), és a
futás végén összesít:

- a futás naplójában (`Költség · …` sorok, fázisonként: válogatás / ellenőrzés / vezércikk),
- a GitHub Actions futás összefoglalójában (*Summary* oldal),
- a `state/usage.jsonl` fájlban (futásonként egy sor, a workflow visszacommitolja).

Havi összesítő alkalmazásonként: `python -m releasenote.usage`.

Az összeg **becslés** a hívások `usage` adataiból és a `usage.py` árlistájából (`PRICES`). A webes keresés
kérésenkénti díja (`WEB_SEARCH_USD`, 0,01 $) becsült érték. Ismeretlen modellnév esetén a hívás nem kap árat,
és a napló ezt jelzi. A hivatalos összeg a Console Usage oldalán látszik. Ha új modellre váltasz, vedd fel az árát a `PRICES` táblába.
