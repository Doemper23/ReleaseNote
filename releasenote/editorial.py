"""Vezércikk: Claude írja meg (ha van ANTHROPIC_API_KEY), különben sablon alapján készül."""
from __future__ import annotations

import json
import logging
import os
from typing import Any

from . import usage
from .models import Release

log = logging.getLogger(__name__)

SYSTEM = (
    "Egy magyar filmes napilap VOD-rovatának szerkesztője vagy. A megadott adatokból írj "
    "rövid, olvasmányos vezércikket (2–3 bekezdés, összesen kb. 120–180 szó) a mai digitális "
    "(VOD) filmpremierekről. Emeld ki a legerősebb címeket, külön figyelve az európai és ázsiai "
    "filmekre, és mondd meg, mire érdemes időt szánni. Ha van fizikai kiadás (4K, steelbook, "
    "gyűjtemény), egy mondatban utalj rá. Csak a kapott adatokra támaszkodj, ne találj ki értékelést, díjat, szereplőt "
    "vagy dátumot. Ne használj címsort, felsorolást vagy Markdown-formázást; a bekezdéseket "
    "üres sor válassza el."
)


def _payload(items: list[Release]) -> str:
    rows = []
    for r in items[:12]:
        rows.append({
            "cím": r.display_title, "eredeti_cím": r.original_title, "eredeti_nyelv": r.original_language, "származás": r.origin,
            "megjelenés": r.release_label, "dátum": r.release_date, "műfaj": r.genres,
            "pontszám": r.score, "verdikt": r.verdict, "imdb": r.imdb_rating,
            "rt": r.rotten_tomatoes, "metacritic": r.metacritic,
            "hol": sorted({p for v in r.providers.values() for p in v})[:5],
            "rendező_alkotó": r.directors, "szereplők": r.cast[:3],
            "leírás": r.overview[:400],
        })
    return json.dumps(rows, ensure_ascii=False)


def template_lead(items: list[Release], physical_count: int = 0) -> str:
    if not items:
        lead = "Ma nincs új, a minőségi feltételeknek megfelelő digitális filmpremier."
        return lead + (f" A Physical media rovatban {physical_count} új kiadás vár." if physical_count else "")
    top = items[0]
    intl = sum(1 for r in items if r.origin in ("europe", "asia", "other"))
    lead = f"{len(items)} film érkezett digitálisan (VOD)"
    lead += f", ebből {intl} európai, ázsiai vagy más nem angol nyelvű." if intl else "."
    lead += f" A nap legerősebb címe a(z) {top.display_title} ({top.score}/10, {top.verdict.lower()})."
    others = [r.display_title for r in items[1:3] if r.verdict_level >= 2]
    if others:
        lead += " Érdemes figyelni még: " + ", ".join(others) + "."
    if physical_count:
        lead += f" A lap végén {physical_count} új 4K / steelbook / gyűjteményes kiadás."
    return lead


def write_lead(items: list[Release], cfg: dict[str, Any], physical_titles: list[str] | None = None) -> str:
    ed = cfg.get("editorial") or {}
    phys = physical_titles or []
    if not items or not ed.get("enabled") or not os.environ.get("ANTHROPIC_API_KEY"):
        return template_lead(items, len(phys))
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
            messages=[{"role": "user", "content": "A mai filmpremierek adatai (JSON):\n" + _payload(items)
                       + "\n\nFizikai kiadások:\n" + json.dumps(phys[:10], ensure_ascii=False)}],
        )
        usage.record(resp, "vezércikk")
        if resp.stop_reason == "refusal":
            log.warning("Claude elutasította a kérést; sablon vezércikk készül.")
            return template_lead(items, len(phys))
        text = "".join(b.text for b in resp.content if b.type == "text").strip()
        return text or template_lead(items, len(phys))
    except Exception as e:  # az értesítés ne álljon meg a vezércikk miatt
        log.warning("Vezércikk-generálás sikertelen (%s); sablon készül.", e)
        return template_lead(items, len(phys))
