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


def test_quality_text_filter():
    ok = ["Dune.Part.Three.2026.1080p.WEB-DL.DDP5.1", "Movie 2026 2160p AMZN WEB-DL", "New on Netflix this week"]
    bad = ["Movie.2026.HDCAM.x264", "Movie 2026 TELESYNC", "Movie.2026.720p.WEBRip", "Movie.2026.HDTS",
           "Movie 2026 DVDSCR", "Movie.2026.480p", "Movie.2026.TS.XviD"]
    for t in ok:
        assert quality.text_passes(t), t
    for t in bad:
        assert not quality.text_passes(t), t
    # "TS" ne üssön szavak belsejében
    assert quality.text_passes("Lights, Cats and Tsunami – new streaming doc")


def test_collect_filters_and_labels():
    cfg = _cfg()
    items = collect(Collector(FakeTMDB(), cfg, TODAY), cfg)
    keys = {r.key for r in items}
    assert keys == {"movie:101", "movie:103", "tv:201"}  # csak-mozi és heti epizód kiesik
    by = {r.key: r for r in items}
    assert by["movie:101"].release_date == "2026-11-28"
    assert by["movie:101"].poster_url == "https://image.tmdb.org/t/p/w342/a.jpg"
    assert by["movie:101"].providers["rent"][0] == "Apple TV"
    assert by["movie:103"].overview.startswith("English overview")  # angol fallback
    assert by["tv:201"].release_label == "2. évad premier"
    assert by["tv:201"].poster_url.endswith("/t2.jpg")


def test_scoring_and_ranking(tmp_path):
    cfg = _cfg()
    items = build(collect(Collector(FakeTMDB(), cfg, TODAY), cfg), cfg, SeenStore(tmp_path / "s.json"))
    assert [r.key for r in items][:2] == ["tv:201", "movie:101"]
    low = [r for r in items if r.key == "movie:103"][0]
    assert not low.confident and low.verdict == "Értékelésre vár"
    assert items[0].verdict == "Kötelező"


def test_seen_dedup(tmp_path):
    cfg = _cfg()
    seen = SeenStore(tmp_path / "s.json")
    seen.add("movie:101", TODAY)
    seen.save(TODAY)
    items = build(collect(Collector(FakeTMDB(), cfg, TODAY), cfg), cfg, SeenStore(tmp_path / "s.json"))
    assert "movie:101" not in {r.key for r in items}


def test_render_html(tmp_path):
    cfg = _cfg()
    items = build(collect(Collector(FakeTMDB(), cfg, TODAY), cfg), cfg, None)
    html = render.render_html(items, template_lead(items), [], cfg, TODAY)
    assert "ReleaseNote" in html and "2026. november 29., vasárnap" in html
    assert 'src="https://image.tmdb.org/t/p/w342/a.jpg"' in html
    assert "Északi fény" in html and "Kötelező" in html
    assert "not endorsed or certified by TMDB" in html


def test_bayes_pulls_low_vote_counts_to_mean():
    assert abs(scoring.bayes(10, 1) - 6.57) < 0.01
    assert scoring.bayes(8, 5000) > 7.9
