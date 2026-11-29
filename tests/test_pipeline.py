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


def test_collect_movies_only_international():
    cfg = _cfg()
    items = collect(Collector(FakeTMDB(), cfg, TODAY), cfg)
    by = {r.tmdb_id: r for r in items}
    # 102 csak mozi, 106 túl ismeretlen angol film -> kiesik; koreai és francia bekerül alacsony popularityvel is
    assert set(by) == {101, 103, 104, 105}
    assert all(r.kind == "movie" for r in items)
    assert by[104].origin == "asia" and by[104].release_regions == ["KR"]
    assert by[105].origin == "europe" and by[105].providers["flatrate"] == ["MUBI"]
    assert by[101].origin == "english" and by[101].release_date == "2026-11-28"
    assert by[101].poster_url == "https://image.tmdb.org/t/p/w342/a.jpg"
    assert by[103].overview.startswith("English overview")


def test_scoring_and_ranking(tmp_path):
    items = _items(_cfg(), SeenStore(tmp_path / "s.json"))
    assert items[0].tmdb_id == 101 and items[0].verdict == "Kötelező"
    low = [r for r in items if r.tmdb_id == 103][0]
    assert not low.confident and low.verdict == "Értékelésre vár"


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
    assert 'src="https://image.tmdb.org/t/p/w342/a.jpg"' in html
    assert "koreai nyelvű" in html or "francia nyelvű" in html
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
