# ReleaseNote

Napi egyszer lefutó figyelő, amely összegyűjti az aznapi **VOD / Digital** filmpremiereket és a
**streaming** sorozat- és évadpremiereket, értékeli őket, majd újságcikk-stílusú hírlevelet küld róluk
plakáttal, alapadatokkal, pontszámmal és azzal, hogy hol nézhetők.

## Hogyan működik

1. **Gyűjtés (TMDB API)**
   - Filmek: `discover/movie` a 4-es (Digital) megjelenéstípussal az utolsó `lookback_days` napra,
     a `release_region` ország szerint (alapból US, mert ott van először a digitális premier).
   - Sorozatok: `discover/tv`, majd csak azok maradnak, amelyeknek **sorozat- vagy évadpremierje**
     esik az időablakba (a heti epizódok nem).
   - Szolgáltatók (`watch_region`, alapból HU): előfizetés / bérlés / vásárlás, JustWatch-adatokból.
2. **Minőségi kapu** (`releasenote/quality.py`)
   - Csak hivatalos digitális (WEB) vagy streaming megjelenés kerül be. A csak moziban futó
     címek kiesnek, mert ezekből csak CAM/TS változat létezhet.
   - Az RSS-hírek címeinél kulcsszavas szűrés dobja a CAM / HDCAM / TS / TELESYNC / TC / SCREENER
     jelöléseket és az 1080p alatti felbontást.
3. **Értékelés** (`releasenote/scoring.py`)
   - TMDB-átlag bayesi súlyozással, hogy a kevés szavazat ne torzítson. Ha van `OMDB_API_KEY`,
     az IMDb, a Rotten Tomatoes és a Metacritic pontszáma is beszámít, plusz egy kis népszerűségi bónusz.
   - Verdikt: **Kötelező** ≥ 7,5 · **Ajánlott** ≥ 6,8 · **Megnézhető** ≥ 6,0 · **Kihagyható**.
     20 szavazat alatt (és külső pontszám nélkül) a verdikt **Értékelésre vár**.
4. **Hírlevél**: vezércikk, címlapos kiemelések nagy plakáttal, további megjelenések, hírek.
   A vezércikket Claude írja, ha van `ANTHROPIC_API_KEY`; enélkül sablonból készül.
5. **Értesítés**: e-mail (SMTP), opcionálisan Telegram (plakátképekkel). A `state/seen.json` miatt
   egy cím csak egyszer szerepel.

## Beállítás (GitHub Actions, ingyenes)

1. TMDB-fiók → *Settings → API* → **API Read Access Token** (ingyenes).
2. A repó *Settings → Secrets and variables → Actions* részén vedd fel:

| Secret | Kötelező | Leírás |
|---|---|---|
| `TMDB_READ_TOKEN` | igen | TMDB v4 read token (vagy `TMDB_API_KEY`) |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` | e-mailhez | Gmail esetén `smtp.gmail.com`, `465`, a címed és egy **alkalmazásjelszó** |
| `MAIL_TO`, `MAIL_FROM` | e-mailhez | címzett / feladó |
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

## Konfiguráció

Lásd `config.yaml`: régiók, nyelv, időablak, népszerűségi küszöb, kiemelések száma,
RSS-hírforrások és a minőségi tiltólista.
