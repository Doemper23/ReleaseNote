from datetime import date

from releasenote import quality, render, scoring
from releasenote.config import load_config
from releasenote.editorial import template_lead
from releasenote.main import build, collect
from releasenote.state import SeenStore
from releasenote.tmdb import Collector

from fake_tmdb import FakeTMDB

TODAY = date(2026, 11, 29)


def _cfg():
    cfg = load_config("config.yaml")
    cfg["editorial"]["enabled"] = False
    return cfg


def _items(cfg, seen=None):
    return build(collect(Collector(FakeTMDB(), cfg, TODAY), cfg), cfg, seen)


def test_quality_text_filter():
    ok = ["Dune.Part.Three.2026.1080p.WEB-DL.DDP5.1", "Movie 2026 2160p AMZN WEB-DL", "New on Netflix this week"]
    bad = ["Movie.2026.HDCAM.x264", "Movie 2026 TELESYNC", "Movie.2026.720p.WEBRip", "Movie.2026.HDTS",
           "Movie 2026 DVDSCR", "Movie.2026.480p", "Movie.2026.TS.XviD"]
    for t in ok:
        assert quality.text_passes(t), t
    for t in bad:
        assert not quality.text_passes(t), t
    assert quality.text_passes("Lights, Cats and Tsunami – new streaming doc")


def test_only_first_availability_on_major_platform():
    cfg = _cfg()
    items = collect(Collector(FakeTMDB(), cfg, TODAY), cfg)
    by = {r.tmdb_id: r for r in items}
    # kiesik: 102 csak mozi · 106 ismeretlen · 107 az USA-ban már augusztus óta online ·
    #         108 csak helyi platform
    assert set(by) == {101, 103, 104, 105}
    assert by[101].release_date == "2026-11-28" and by[101].release_regions == ["US"]
    assert by[101].platforms == {"Apple TV": ["rent", "buy"], "Amazon Video": ["rent"]}
    assert by[104].platforms == {"Netflix": ["flatrate"]} and by[104].origin == "asia"
    assert by[105].origin == "europe" and by[105].platforms == {"MUBI": ["flatrate"]}
    assert by[101].poster_url == "https://image.tmdb.org/t/p/w500/a.jpg"
    assert by[103].overview.startswith("English overview")


def test_title_lines():
    cfg = _cfg()
    by = {r.tmdb_id: r for r in collect(Collector(FakeTMDB(), cfg, TODAY), cfg)}
    assert by[101].title == "The Last Signal" and by[101].subtitle == ("Az utolsó jelzés", "hu")
    assert by[104].title == "새벽비" and by[104].subtitle == ("Dawn Rain", "en")       # nincs magyar -> angol
    assert by[105].subtitle == ("A hosszú nyár", "hu")
    # angol eredetinél, magyar cím nélkül nincs második sor
    r = by[101]
    r.hu_title = ""
    assert r.subtitle == ("", "")


def test_platform_matching():
    from releasenote.platforms import DEFAULT_PLATFORMS as P, is_major
    from releasenote.platforms import match
    for ok in ["Netflix", "Netflix basic with Ads", "Amazon Prime Video", "Amazon Video", "Apple TV Plus",
               "Apple TV+", "Max", "HBO Max", "Paramount Plus", "Paramount+", "Disney+", "SkyShowtime",
               "Max Amazon Channel", "Google Play Movies"]:
        assert is_major(ok, P), ok
    for bad in ["Cinemax", "Polsat Box Go", "Watcha", "Maxdome", "Tving", "Premiere Max"]:
        assert not is_major(bad, P), bad
    # tiszta, összevont megjelenítendő nevek
    assert match("Netflix Standard with Ads", P) == "Netflix"
    assert match("Apple TV Store", P) == "Apple TV" and match("Apple TV Amazon Channel", P) == "Apple TV"
    assert match("HBO Max Amazon Channel", P) == "HBO Max" and match("Paramount Plus Apple TV Channel", P) == "Paramount+"


def test_platform_collect_merges_variants():
    from releasenote.platforms import DEFAULT_PLATFORMS as P, collect
    res = {"US": {"flatrate": [{"provider_name": "Netflix"}, {"provider_name": "Netflix Standard with Ads"}],
                  "rent": [{"provider_name": "Apple TV Store"}, {"provider_name": "Premiere Max"}],
                  "buy": [{"provider_name": "Apple TV Store"}]}}
    assert collect(res, ["US"], P) == {"Netflix": ["flatrate"], "Apple TV": ["rent", "buy"]}


def test_regions_line_prefers_major_markets():
    r = _mk(release_regions=["AG", "AI", "AR", "US", "BR", "GB"])
    from releasenote.render import regions_line
    assert regions_line(r) == "USA, Egyesült Királyság, Argentína +3 további"
    assert regions_line(_mk(release_regions=["PL"])) == "Lengyelország"


def test_max_per_origin():
    cfg = _cfg()
    cfg["max_per_origin"] = 1
    origins = [r.origin for r in _items(cfg)]
    assert len(origins) == len(set(origins))


def test_seen_dedup(tmp_path):
    cfg = _cfg()
    seen = SeenStore(tmp_path / "s.json")
    seen.add("movie:101", TODAY)
    seen.save(TODAY)
    assert 101 not in {r.tmdb_id for r in _items(cfg, SeenStore(tmp_path / "s.json"))}


def test_render_html_sections():
    cfg = _cfg()
    items = _items(cfg)
    html = render.render_html(items, template_lead(items), [], cfg, TODAY)
    assert "2026. november 29., vasárnap" in html
    assert 'src="https://image.tmdb.org/t/p/w500/a.jpg"' in html
    assert "The Last Signal" in html and "Az utolsó jelzés" in html           # eredeti + magyar cím
    assert "Digitális megjelenés:" in html and "2026. nov. 28." in html
    assert "Apple TV (bérlés/vásárlás)" in html
    assert "128 perc" in html and "Sci-Fi, Dráma" in html and "USA, Egyesült Királyság" in html
    assert "forrás átlaga" in html
    assert "not endorsed or certified by TMDB" in html
    assert "Physical media" not in html  # nincs fizikai tétel -> nincs rovat


def test_bayes_pulls_low_vote_counts_to_mean():
    assert abs(scoring.bayes(10, 1) - 6.57) < 0.01
    assert scoring.bayes(8, 5000) > 7.9


def test_norway_not_false_and_tmdb_key_detection(monkeypatch):
    cfg = load_config("config.yaml")
    assert "NO" in cfg["release_regions"] and False not in cfg["release_regions"]
    from releasenote.tmdb import TMDB
    monkeypatch.delenv("TMDB_READ_TOKEN", raising=False)
    monkeypatch.delenv("TMDB_API_KEY", raising=False)
    v3 = TMDB(token="0123456789abcdef0123456789abcdef")
    assert v3.api_key and not v3.token and "Authorization" not in v3.s.headers
    v4 = TMDB(token="eyJhbGciOiJIUzI1NiJ9.payload.sig")
    assert v4.token and v4.s.headers["Authorization"].startswith("Bearer ")


def _mk(**kw):
    from releasenote.models import Release
    base = dict(kind="movie", tmdb_id=1, original_title="X", year=2026, release_date="2026-11-28",
                release_label="", tmdb_vote=0.0, tmdb_votes=0)
    base.update(kw)
    return Release(**base)


def test_average_of_all_sources_one_decimal():
    r = _mk(imdb_rating=8.0, letterboxd=4.0, rotten_tomatoes=90, rt_audience=80, metacritic=70,
            tmdb_vote=7.9, tmdb_votes=840)
    scoring.score(r)
    tmdb = scoring.bayes(7.9, 840)
    expected = round((8.0 + 8.0 + 8.5 + 7.0 + tmdb) / 5, 1)      # RT kritikus+közönség = egy forrás (8.5)
    assert r.score == expected and r.score_sources == 5
    assert [b["label"] for b in r.rating_bars] == ["IMDb", "Letterboxd", "RT kritikusok", "RT közönség",
                                                  "Metacritic", "TMDB"]
    assert r.verdict == "Kötelező" and r.confident
    lb = r.rating_bars[1]
    assert lb["text"] == "4.0/5" and lb["pct"] == 80


def test_verdict_thresholds_and_low_evidence():
    weak = _mk(imdb_rating=5.0, letterboxd=2.5, tmdb_vote=5.5, tmdb_votes=300)
    scoring.score(weak)
    assert weak.verdict == "Kihagyható"
    mid = _mk(imdb_rating=7.0, letterboxd=3.5)
    scoring.score(mid)
    assert mid.score == 7.0 and mid.verdict == "Ajánlott"
    thin = _mk(tmdb_vote=9.0, tmdb_votes=6)
    scoring.score(thin)
    assert thin.verdict == "Értékelésre vár" and thin.score_sources == 1   # nincs más forrás -> a TMDB számít


def test_mdblist_parsing():
    from releasenote.ratings import RatingsClient

    class Resp:
        status_code = 200

        def json(self):
            return {"ratings": [
                {"source": "imdb", "value": 7.4, "score": 74, "votes": 1000},
                {"source": "letterboxd", "value": 3.9, "score": 78, "votes": 500},
                {"source": "tomatoes", "value": 91, "score": 91},
                {"source": "tomatoesaudience", "value": 85, "score": 85},
                {"source": "metacritic", "value": 68, "score": 68},
            ]}

    class Sess:
        def get(self, url, params=None, timeout=0):
            assert "apikey" in params and url.endswith("/101")
            return Resp()

    r = _mk(tmdb_id=101)
    c = RatingsClient(mdblist_key="k", omdb_key="", session=Sess())
    c.enrich(r)
    assert (r.imdb_rating, r.letterboxd, r.rotten_tomatoes, r.rt_audience, r.metacritic) == (7.4, 3.9, 91, 85, 68)
    assert c.stats["letterboxd"] == 1


def test_mdblist_auth_failure_disables_client():
    from releasenote.ratings import RatingsClient

    class Resp:
        status_code = 401

    calls = []

    class Sess:
        def get(self, *a, **k):
            calls.append(1)
            return Resp()

    c = RatingsClient(mdblist_key="rossz", omdb_key="", session=Sess())
    c.enrich(_mk(tmdb_id=1))
    c.enrich(_mk(tmdb_id=2))
    assert len(calls) == 1          # az első 401 után nem próbálkozik tovább
