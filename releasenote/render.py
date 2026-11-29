from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .models import NewsItem, PhysicalItem, Release
from .platforms import KIND_HU
from .regions import COUNTRY_HU, GROUP_TITLES, country_hu, lang_hu

HU_MONTHS = ["január", "február", "március", "április", "május", "június", "július",
             "augusztus", "szeptember", "október", "november", "december"]
HU_DAYS = ["hétfő", "kedd", "szerda", "csütörtök", "péntek", "szombat", "vasárnap"]

_env = Environment(
    loader=FileSystemLoader(Path(__file__).parent / "templates"),
    autoescape=select_autoescape(["html", "j2"]),
    trim_blocks=False,
)


_env.filters["country_hu"] = country_hu


def date_hu(d: date) -> str:
    return f"{d.year}. {HU_MONTHS[d.month - 1]} {d.day}., {HU_DAYS[d.weekday()]}"


def headline(items: list[Release]) -> str:
    if not items:
        return "Csendes nap a VOD-piacon"
    top = items[0]
    return f"{top.display_title} vezeti a mai digitális premiereket"


HU_MONTHS_SHORT = ["jan.", "febr.", "márc.", "ápr.", "máj.", "jún.", "júl.", "aug.", "szept.", "okt.", "nov.", "dec."]


def date_short_hu(iso: str) -> str:
    try:
        d = date.fromisoformat(iso)
    except ValueError:
        return iso
    return f"{d.year}. {HU_MONTHS_SHORT[d.month - 1]} {d.day}."


def regions_line(r: Release, limit: int = 3) -> str:
    """A megjelenés országai: a fő piacok előre, a többi "+N további"."""
    order = {c: i for i, c in enumerate(["US", "GB", "DE", "FR", "IT", "ES", "HU", "KR", "JP", "IN"])}
    codes = sorted(r.release_regions, key=lambda c: (order.get(c, 50 if c in COUNTRY_HU else 99), c))
    shown = ", ".join(country_hu(c) for c in codes[:limit])
    return shown + (f" +{len(codes) - limit} további" if len(codes) > limit else "")


def platform_line(r: Release, limit: int = 5) -> str:
    """pl. "Netflix (előfizetéssel), Apple TV (bérlés/vásárlás)" """
    parts = []
    for name, kinds in list(r.platforms.items())[:limit]:
        parts.append(f"{name} ({'/'.join(KIND_HU.get(k, k) for k in kinds)})")
    return ", ".join(parts)


def facts_line(r: Release) -> str:
    """hossz · műfaj · nyelv · ország"""
    bits = []
    if r.runtime:
        bits.append(f"{r.runtime} perc")
    if r.genres:
        bits.append(", ".join(r.genres[:3]))
    if r.original_language:
        bits.append(lang_hu(r.original_language))
    if r.countries:
        bits.append(", ".join(country_hu(c) for c in r.countries[:3]))
    return " · ".join(bits)


def group_rest(rest: list[Release]) -> list[tuple[str, list[Release]]]:
    groups = []
    for key in ("english", "europe", "asia", "other"):
        rows = [r for r in rest if r.origin == key]
        if rows:
            groups.append((GROUP_TITLES[key], rows))
    return groups


def render_html(items: list[Release], lead: str, news: list[NewsItem], cfg: dict[str, Any],
                today: date, physical: list[PhysicalItem] | None = None, omdb: bool = False) -> str:
    n = int(cfg["featured_count"])
    return _env.get_template("digest.html.j2").render(
        items=items,
        featured=items[:n],
        groups=group_rest(items[n:]),
        physical=physical or [],
        lang_hu=lang_hu,
        date_short_hu=date_short_hu,
        platform_line=platform_line,
        regions_line=regions_line,
        facts_line=facts_line,
        country_hu=country_hu,
        news=news,
        lead_paragraphs=[p.strip() for p in lead.split("\n\n") if p.strip()],
        headline=headline(items),
        date_hu=date_hu(today),
        watch_region=cfg["watch_region"],
        omdb=omdb,
    )


def render_text(items: list[Release], lead: str, today: date,
                physical: list[PhysicalItem] | None = None) -> str:
    lines = [f"ReleaseNote – {date_hu(today)}", "", lead, ""]
    for r in items:
        prov = ", ".join(sorted({p for v in r.providers.values() for p in v})[:4]) or "–"
        sub = r.subtitle[0]
        lines.append(f"• {r.original_title} ({r.year or '?'})" + (f" – {sub}" if sub else ""))
        lines.append(f"  {facts_line(r)}")
        lines.append(f"  Digitális megjelenés: {date_short_hu(r.release_date)} · {platform_line(r)}")
        lines.append(f"  {r.score:.1f}/10 · {r.verdict} · Magyarországon: {prov}")
        lines.append(f"  {r.tmdb_url}")
    if physical:
        lines += ["", "PHYSICAL MEDIA"]
        for p in physical:
            lines.append(f"• [{p.category}] {p.title} ({'EU/UK' if p.eu_status == 'eu' else 'import'}) – {p.link}")
    return "\n".join(lines)
