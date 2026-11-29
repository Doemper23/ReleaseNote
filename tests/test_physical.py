from datetime import date, datetime, timezone

from releasenote import physical, render
from releasenote.config import load_config
from releasenote.models import PhysicalItem

CUTOFF = datetime(2026, 11, 26, tzinfo=timezone.utc)
TS = (2026, 11, 28, 10, 0, 0, 0, 0, 0)


def e(title, summary="", **kw):
    return {"title": title, "summary": summary, "link": "https://example.org/" + title.replace(" ", "-"),
            "published_parsed": TS, "published": "Sat, 28 Nov 2026 10:00:00 GMT", **kw}


def test_classify():
    assert physical.classify("Alien 4K UHD Steelbook (Zavvi Exclusive)") == "4K Steelbook"
    assert physical.classify("The Godfather Trilogy 4K Ultra HD") == "Gyűjtemény / box set"
    assert physical.classify("Heat Blu-ray Collector's Edition") == "Gyűjtemény / box set"
    assert physical.classify("Oppenheimer 4K UHD Blu-ray") == "4K UHD"
    assert physical.classify("Paddington Blu-ray") is None              # sima Blu-ray
    assert physical.classify("Barbie Blu-ray Steelbook") is None        # nem 4K steelbook
    assert physical.classify("Severance Season 2 4K UHD") is None       # sorozat


def test_parse_entries_filters_and_eu():
    entries = [
        e("Alien 4K UHD Steelbook", "Available from Zavvi UK on 1 December.",
          media_thumbnail=[{"url": "https://img.example/alien.jpg"}]),
        e("World War Z 4K Steelbook", "A Walmart exclusive SteelBook."),           # US exkluzív -> ki
        e("Oppenheimer 4K UHD", '<p><img src="https://img.example/opp.jpg"> New 4K disc.</p>'),
        e("Old News 4K UHD", published_parsed=(2026, 11, 1, 0, 0, 0, 0, 0, 0)),  # régi -> ki
        e("Some DVD release"),
    ]
    items = physical.parse_entries(entries, "Teszt", "US", CUTOFF)
    by = {i.title: i for i in items}
    assert set(by) == {"Alien 4K UHD Steelbook", "Oppenheimer 4K UHD"}
    assert by["Alien 4K UHD Steelbook"].eu_status == "eu"
    assert by["Alien 4K UHD Steelbook"].image_url == "https://img.example/alien.jpg"
    assert by["Oppenheimer 4K UHD"].eu_status == "import"
    assert by["Oppenheimer 4K UHD"].image_url == "https://img.example/opp.jpg"
    # UK feed -> minden EU-nak számít
    assert physical.parse_entries([e("Heat 4K UHD")], "UK", "UK", CUTOFF)[0].eu_status == "eu"


def test_physical_section_rendered_last():
    cfg = load_config("config.yaml")
    p = [PhysicalItem("Teszt", "Alien 4K UHD Steelbook", "https://x", "4K Steelbook", "eu")]
    html = render.render_html([], "Lead", [], cfg, date(2026, 11, 29), physical=p)
    assert "Physical media" in html and "EU/UK kiadás" in html
    assert html.index("Physical media") > html.index("Lead")
