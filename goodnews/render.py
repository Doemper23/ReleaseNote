from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .models import CATEGORIES, GoodNews

HU_MONTHS = ["január", "február", "március", "április", "május", "június", "július",
             "augusztus", "szeptember", "október", "november", "december"]

_env = Environment(loader=FileSystemLoader(Path(__file__).parent / "templates"),
                   autoescape=select_autoescape(["html", "j2"]))


def date_hu(d: date) -> str:
    return f"{d.year}. {HU_MONTHS[d.month - 1]} {d.day}."


def subject(today: date, test: bool = False) -> str:
    return ("[TESZT] " if test else "") + f"A hét jó hírei – {date_hu(today)}"


def groups(items: list[GoodNews]) -> list[tuple[str, list[GoodNews]]]:
    out = []
    for key, label in CATEGORIES.items():
        g = [x for x in items if x.category == key]
        if g:
            out.append((label, sorted(g, key=lambda x: -x.importance)))
    rest = [x for x in items if x.category not in CATEGORIES]
    if rest:
        out.append(("Egyéb", rest))
    return out


def render_html(items: list[GoodNews], today: date, cfg: dict[str, Any], *, ai_checked: bool,
                candidate_count: int, test: bool = False) -> str:
    iso = today.isocalendar()
    return _env.get_template("weekly.html.j2").render(
        subject=subject(today, test), items=items, groups=groups(items), ai_checked=ai_checked,
        week_label=f"{iso.year}. {iso.week}. hét", date_label=date_hu(today),
        candidate_count=candidate_count, feed_count=len(cfg.get("feeds") or []),
        require_independent=cfg.get("require_independent", True))


def render_text(items: list[GoodNews], today: date) -> str:
    lines = [f"A hét jó hírei – {date_hu(today)}", ""]
    if not items:
        lines.append("Ezen a héten nem találtunk olyan jó hírt, amely minden ellenőrzésen átment.")
    for label, group in groups(items):
        lines += [label.upper(), ""]
        for g in group:
            lines.append(f"* {g.headline}  [{g.status_hu} · {g.evidence_hu}]")
            if g.summary:
                lines.append(f"  {g.summary}")
            if g.why_good:
                lines.append(f"  Miért jó hír? {g.why_good}")
            if g.caveat:
                lines.append(f"  Fontos: {g.caveat}")
            for name, url in g.source_links:
                lines.append(f"  - {name}: {url}")
            lines.append("")
    return "\n".join(lines)
