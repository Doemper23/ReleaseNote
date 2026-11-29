from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .models import NewsItem, Release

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
        return "Csendes nap a streamingen"
    top = items[0]
    return f"{top.title} vezeti a mai megjelenéseket"


def render_html(items: list[Release], lead: str, news: list[NewsItem], cfg: dict[str, Any],
                today: date, omdb: bool = False) -> str:
    n = int(cfg["featured_count"])
    return _env.get_template("digest.html.j2").render(
        items=items,
        featured=items[:n],
        rest=items[n:],
        news=news,
        lead_paragraphs=[p.strip() for p in lead.split("\n\n") if p.strip()],
        headline=headline(items),
        date_hu=date_hu(today),
        watch_region=cfg["watch_region"],
        omdb=omdb,
    )


def render_text(items: list[Release], lead: str, today: date) -> str:
    lines = [f"ReleaseNote – {date_hu(today)}", "", lead, ""]
    for r in items:
        prov = ", ".join(sorted({p for v in r.providers.values() for p in v})[:4]) or "–"
        lines.append(f"• {r.title} ({r.year or '?'}) – {r.release_label}, {r.release_date}")
        lines.append(f"  {r.score}/10 · {r.verdict} · {prov}")
        lines.append(f"  {r.tmdb_url}")
    return "\n".join(lines)
