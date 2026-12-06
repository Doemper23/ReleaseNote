"""1. lépés: válogatás. Claude kiválasztja a jelöltek közül a valódi, jelentős, a világ számára pozitív
híreket (strukturált JSON-kimenettel). API-kulcs nélkül szabályalapú tartalék működik, amely csak
elsődleges forrásokból (hatóság, folyóirat) választ."""
from __future__ import annotations

import json
import logging
import re
from typing import Any

from releasenote import usage

from .models import CATEGORIES, EVIDENCE_HU, Candidate, GoodNews

log = logging.getLogger(__name__)
_MED = re.compile(r"patient|disease|cancer|drug|therap|vaccin|clinical|treatment|health|medic", re.I)

SYSTEM = """Egy magyar tudományos hetilap "A hét jó hírei" rovatának szigorú szerkesztője vagy.
A kapott hírjelöltek közül válaszd ki azokat, amelyek MIND az alábbi feltételeknek megfelelnek:

1. Valós, már megtörtént eredmény vagy esemény: publikált (lektorált) tanulmány, klinikai vizsgálat
   eredménye, hatósági engedély (pl. FDA, EMA), hivatalos statisztika, ténylegesen megvalósult projekt.
   NEM jó hír: ígéret, terv, bejelentett szándék, befektetés, termékbemutató, reklám, vélemény,
   előrejelzés, "akár … is lehet" típusú spekuláció.
2. Egyértelműen pozitív az emberiség, a társadalom vagy a környezet számára, és érdemi a hatása
   (sok embert érint, vagy valódi tudományos előrelépés). Egyéni anekdota, állatmentés, celebhír,
   sport, pártpolitika nem fér bele.
3. Nem túlzó: sejtkultúrás vagy állatkísérletes eredmény csak akkor, ha kiemelkedő, és ilyenkor a
   human_evidence mező false. Lektorálatlan preprintet ne válassz.
4. Elsősorban tudományos és orvosi hírek; a környezeti és globális egészségügyi hírek is jók.

Ha ugyanaz a hír több jelöltben is szerepel, egy tételbe vond össze, és az ids listába mind kerüljön
be (a legelsődlegesebb forrás legyen az első). Inkább kevesebb, de biztosan helytálló hír legyen.
A magyar szöveg pontos, tárgyszerű, kattintásvadász túlzás nélküli legyen, és csak a jelöltben szereplő
tényekre támaszkodjon: ne találj ki számot, nevet, dátumot. A verification_query angol nyelvű
keresőkifejezés, amellyel a hír elsődleges forrása (tanulmány, hatósági döntés) megtalálható."""

SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "ids": {"type": "array", "items": {"type": "integer"}},
                    "category": {"type": "string", "enum": list(CATEGORIES)},
                    "headline_hu": {"type": "string"},
                    "summary_hu": {"type": "string", "description": "2–3 mondat"},
                    "why_good_hu": {"type": "string", "description": "1 mondat: miért jó hír a világnak"},
                    "evidence_type": {"type": "string", "enum": list(EVIDENCE_HU)},
                    "human_evidence": {"type": "boolean"},
                    "importance": {"type": "integer", "description": "1–5, 5 = világszinten jelentős"},
                    "verification_query": {"type": "string"},
                },
                "required": ["ids", "category", "headline_hu", "summary_hu", "why_good_hu",
                             "evidence_type", "human_evidence", "importance", "verification_query"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["items"],
    "additionalProperties": False,
}


def _payload(cands: list[Candidate]) -> str:
    rows = [{"id": c.id, "forrás": c.source, "forrás_típus": c.tier, "dátum": c.published,
             "cím": c.title, "kivonat": c.summary[:500]} for c in cands]
    return json.dumps(rows, ensure_ascii=False)


def from_ai_items(raw: list[dict[str, Any]], cands: list[Candidate], limit: int) -> list[GoodNews]:
    by_id = {c.id: c for c in cands}
    out: list[GoodNews] = []
    used: set[int] = set()
    for it in sorted(raw, key=lambda x: -int(x.get("importance") or 0)):
        ids = [i for i in it.get("ids") or [] if i in by_id and i not in used]
        if not ids:
            continue
        used.update(ids)
        out.append(GoodNews(
            candidates=[by_id[i] for i in ids],
            category=it.get("category") if it.get("category") in CATEGORIES else "science",
            headline=(it.get("headline_hu") or by_id[ids[0]].title).strip(),
            summary=(it.get("summary_hu") or "").strip(),
            why_good=(it.get("why_good_hu") or "").strip(),
            evidence_type=it.get("evidence_type") if it.get("evidence_type") in EVIDENCE_HU else "other",
            human_evidence=bool(it.get("human_evidence", True)),
            importance=max(1, min(5, int(it.get("importance") or 3))),
            search_hint=(it.get("verification_query") or "").strip(),
        ))
        if len(out) >= limit:
            break
    return out


def curate_ai(cands: list[Candidate], cfg: dict[str, Any], client: Any) -> list[GoodNews]:
    ai = cfg["ai"]
    limit = int(cfg["max_shortlist"])
    resp = client.beta.messages.create(
        model=ai["model"],
        max_tokens=16000,
        system=SYSTEM,
        output_config={"effort": ai.get("effort", "medium"),
                       "format": {"type": "json_schema", "schema": SCHEMA}},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        messages=[{"role": "user", "content":
                   f"A heti hírjelöltek (JSON). Legfeljebb {limit} tételt válassz, fontosság szerint.\n\n"
                   + _payload(cands)}],
    )
    usage.record(resp, "válogatás")
    if resp.stop_reason == "refusal":
        raise RuntimeError("Claude elutasította a válogatást")
    if resp.stop_reason == "max_tokens":
        raise RuntimeError("A válogatás válasza csonka (max_tokens)")
    text = next(b.text for b in resp.content if b.type == "text")
    return from_ai_items(json.loads(text).get("items") or [], cands, limit)


def curate_fallback(cands: list[Candidate], cfg: dict[str, Any]) -> list[GoodNews]:
    """API-kulcs nélkül: csak elsődleges forrás (hatóság / folyóirat), erősen pozitív jelzésekkel."""
    fb = cfg["fallback"]
    tiers = set(fb.get("tiers") or ["primary", "journal"])
    picked = [c for c in cands if c.tier in tiers and c.score >= float(fb.get("min_score", 2.0))]
    out = []
    for c in sorted(picked, key=lambda c: -c.score)[: int(fb.get("max_items", 8))]:
        cat = "medicine" if _MED.search(f"{c.title} {c.summary}") else "science"
        out.append(GoodNews(candidates=[c], category=cat, headline=c.title, summary=c.summary,
                            why_good="", status="unchecked", primary_url=c.link, primary_name=c.source))
    return out
