"""Vezércikk: Claude írja meg (ha van ANTHROPIC_API_KEY), különben sablon alapján készül."""
from __future__ import annotations

import json
import logging
import os
from typing import Any

from .models import Release

log = logging.getLogger(__name__)

SYSTEM = (
    "Egy magyar filmes napilap VOD-rovatának szerkesztője vagy. A megadott adatokból írj "
    "rövid, olvasmányos vezércikket (2–3 bekezdés, összesen kb. 120–180 szó) a mai digitális "
    "és streaming megjelenésekről. Emeld ki a legerősebb címeket és mondd meg, mire érdemes "
    "időt szánni. Csak a kapott adatokra támaszkodj, ne találj ki értékelést, díjat, szereplőt "
    "vagy dátumot. Ne használj címsort, felsorolást vagy Markdown-formázást; a bekezdéseket "
    "üres sor válassza el."
)


def _payload(items: list[Release]) -> str:
    rows = []
    for r in items[:12]:
        rows.append({
            "cím": r.title, "típus": "film" if r.kind == "movie" else "sorozat",
            "megjelenés": r.release_label, "dátum": r.release_date, "műfaj": r.genres,
            "pontszám": r.score, "verdikt": r.verdict, "imdb": r.imdb_rating,
            "rt": r.rotten_tomatoes, "metacritic": r.metacritic,
            "hol": sorted({p for v in r.providers.values() for p in v})[:5],
            "rendező_alkotó": r.directors, "szereplők": r.cast[:3],
            "leírás": r.overview[:400],
        })
    return json.dumps(rows, ensure_ascii=False)


def template_lead(items: list[Release]) -> str:
    if not items:
        return "Ma nincs új, minőségi feltételeknek megfelelő digitális vagy streaming megjelenés."
    movies = sum(1 for r in items if r.kind == "movie")
    shows = len(items) - movies
    top = items[0]
    parts = []
    if movies:
        parts.append(f"{movies} film érkezett digitálisan")
    if shows:
        parts.append(f"{shows} sorozat- vagy évadpremier indult streamingen")
    lead = " és ".join(parts).capitalize() + "."
    lead += f" A nap legerősebb címe a(z) {top.title} ({top.score}/10, {top.verdict.lower()})."
    others = [r.title for r in items[1:3] if r.verdict_level >= 2]
    if others:
        lead += " Érdemes figyelni még: " + ", ".join(others) + "."
    return lead


def write_lead(items: list[Release], cfg: dict[str, Any]) -> str:
    ed = cfg.get("editorial") or {}
    if not items or not ed.get("enabled") or not os.environ.get("ANTHROPIC_API_KEY"):
        return template_lead(items)
    try:
        import anthropic

        client = anthropic.Anthropic()
        resp = client.beta.messages.create(
            model=ed.get("model", "claude-opus-5-5"),
            max_tokens=4000,
            system=SYSTEM,
            output_config={"effort": "low"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=[{"role": "user", "content": "A mai megjelenések adatai (JSON):\n" + _payload(items)}],
        )
        if resp.stop_reason == "refusal":
            log.warning("Claude elutasította a kérést; sablon vezércikk készül.")
            return template_lead(items)
        text = "".join(b.text for b in resp.content if b.type == "text").strip()
        return text or template_lead(items)
    except Exception as e:  # az értesítés ne álljon meg a vezércikk miatt
        log.warning("Vezércikk-generálás sikertelen (%s); sablon készül.", e)
        return template_lead(items)
