from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .models import NewsItem, PhysicalItem, Release
from .regions import GROUP_TITLES, lang_hu

HU_MONTHS = ["január", "február", "március", "április", "május", "június", "július",
             "augusztus", "szeptember", "október", "november", "december"]
HU_DAYS = ["hétfő", "kedd", "szerda", "csütörtök", "péntek", "szombat", "vasárnap"]

_env = Environment(
    loader=FileSystemLoader(Path(__file__).parent / "templates"),
    autoescape=select_autoescape(["html", "j2"]),
    trim_blocks=False,
)


def date_hu(d: date) -> str:
    return f"{d.year}. {HU_MONTHS[d.month - 1]} {d.day}., {HU_DAYS[d.weekday()]}"


def headline(items: list[Release]) -> str:
    if not items:
        return "Csendes nap a VOD-piacon"
    top = items[0]
    return f"{top.title} vezeti a mai digitális premiereket"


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
        lines.append(f"• {r.title} ({r.year or '?'}, {lang_hu(r.original_language)}) – "
                     f"{r.release_label}, {r.release_date} [{', '.join(r.release_regions)}]")
        lines.append(f"  {r.score}/10 · {r.verdict} · {prov}")
        lines.append(f"  {r.tmdb_url}")
    if physical:
        lines += ["", "PHYSICAL MEDIA"]
        for p in physical:
            lines.append(f"• [{p.category}] {p.title} ({'EU/UK' if p.eu_status == 'eu' else 'import'}) – {p.link}")
    return "\n".join(lines)
