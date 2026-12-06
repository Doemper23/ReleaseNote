"""2. lépés: tényellenőrzés. Claude webes kereséssel minden kiválasztott hírhez megkeresi az elsődleges
forrást (tanulmány / DOI, hatósági döntés, hivatalos adat) és egy független, megbízható beszámolót,
majd eldönti, hogy a hír helytálló-e. Csak az ellenőrzött hírek kerülnek a levélbe."""
from __future__ import annotations

import json
import logging
from typing import Any

from releasenote import usage

from .models import GoodNews, domain

log = logging.getLogger(__name__)

SYSTEM = """Tényellenőrző vagy egy tudományos hírlapnál. Feladatod egy jó hír ellenőrzése webes kereséssel.

Keresd meg:
- az ELSŐDLEGES forrást: a tudományos cikket (folyóirat-oldal vagy DOI), a hatósági döntést
  (pl. FDA, EMA közlemény), a hivatalos statisztikát vagy a megvalósító szervezet közleményét;
- egy FÜGGETLEN, megbízható beszámolót más szervezettől (nem ugyanaz a domain és nem ugyanaz
  a sajtóközlemény átvétele, ha lehet).

Döntsd el:
- megtörtént-e az esemény, és friss-e (az elmúlt kb. három hétből);
- pontosan írja-e le a hír (nincs-e felnagyítva, pl. egérkísérlet emberi gyógymódként);
- nem vonták-e vissza, nem cáfolták-e;
- valóban pozitív-e a világ számára.

Státusz:
- "verified": az elsődleges forrás megvan, a lényegi állítás helytálló;
- "partly": a lényeg igaz, de a hír túloz vagy fontos megszorítás kell hozzá;
- "unverified": nem találtál elsődleges forrást;
- "false": a hír nem igaz, elavult, visszavonták, vagy valójában nem jó hír.

Csak olyan URL-t adj meg, amelyet a keresés során ténylegesen láttál; ne találj ki linket.
A válaszod VÉGÉN egyetlen JSON-objektum álljon, más szöveg nélkül utána:
{"status": "...", "primary_source_url": "...", "primary_source_name": "...",
 "independent_source_url": "...", "independent_source_name": "...",
 "corrected_summary_hu": "ha a magyar összefoglaló pontatlan, a javított 2–3 mondat, különben üres",
 "caveat_hu": "fontos megszorítás magyarul, vagy üres", "reason": "1–2 mondat indoklás"}"""


def parse_last_json(text: str) -> dict[str, Any] | None:
    """A szöveg utolsó, "status" kulcsot tartalmazó JSON-objektuma."""
    dec = json.JSONDecoder()
    found = None
    i = text.find("{")
    while i != -1:
        try:
            obj, end = dec.raw_decode(text, i)
        except ValueError:
            i = text.find("{", i + 1)
            continue
        if isinstance(obj, dict) and "status" in obj:
            found = obj
        i = text.find("{", end)
    return found


def _prompt(g: GoodNews) -> str:
    srcs = "\n".join(f"- {c.source} ({c.published}): {c.title}\n  {c.link}\n  {c.summary[:400]}" for c in g.candidates)
    return (f"Ellenőrizendő hír\nMagyar cím: {g.headline}\nMagyar összefoglaló: {g.summary}\n"
            f"Bizonyíték típusa (a válogató szerint): {g.evidence_type}\n"
            f"Javasolt keresés: {g.search_hint}\n\nEredeti hírforrás(ok):\n{srcs}")


def check(g: GoodNews, cfg: dict[str, Any], client: Any) -> dict[str, Any] | None:
    ai = cfg["ai"]
    tools = [
        {"type": "web_search_20260318", "name": "web_search", "max_uses": int(ai.get("max_searches", 5))},
        {"type": "web_fetch_20260318", "name": "web_fetch", "max_uses": 3},
    ]
    messages: list[dict[str, Any]] = [{"role": "user", "content": _prompt(g)}]
    kwargs = dict(model=ai["model"], max_tokens=16000, system=SYSTEM, tools=tools,
                  output_config={"effort": ai.get("verify_effort", "medium")},
                  betas=["server-side-fallback-2026-07-01"], fallbacks="default")
    resp = client.beta.messages.create(messages=messages, **kwargs)
    usage.record(resp, "ellenőrzés")
    container = getattr(resp, "container", None)
    for _ in range(5):  # a szerveroldali eszközhurok szüneteltetése után folytatjuk
        if resp.stop_reason != "pause_turn":
            break
        messages.append({"role": "assistant", "content": resp.content})
        extra = {"container": container.id} if container else {}
        resp = client.beta.messages.create(messages=messages, **kwargs, **extra)
        usage.record(resp, "ellenőrzés")
        container = getattr(resp, "container", None) or container
    if resp.stop_reason in ("refusal", "pause_turn", "max_tokens"):
        log.warning("Ellenőrzés megszakadt (%s): %s", resp.stop_reason, g.headline)
        return None
    text = "".join(b.text for b in resp.content if b.type == "text")
    return parse_last_json(text)


def apply(g: GoodNews, res: dict[str, Any] | None, cfg: dict[str, Any]) -> bool:
    """Az ellenőrzés eredményét a hírre írja; True, ha a hír bekerülhet a levélbe."""
    if not res:
        return False
    status = str(res.get("status") or "").lower()
    g.primary_url = str(res.get("primary_source_url") or "").strip()
    g.primary_name = str(res.get("primary_source_name") or "").strip()
    g.independent_url = str(res.get("independent_source_url") or "").strip()
    g.independent_name = str(res.get("independent_source_name") or "").strip()
    g.caveat = str(res.get("caveat_hu") or "").strip()
    if (res.get("corrected_summary_hu") or "").strip():
        g.summary = res["corrected_summary_hu"].strip()
    if not g.primary_url.startswith("http"):
        return False
    if cfg.get("require_independent", True):
        ind = domain(g.independent_url)
        if not g.independent_url.startswith("http") or not ind or ind == domain(g.primary_url):
            return False
    if status == "verified":
        g.status = "verified"
        return True
    if status == "partly" and cfg.get("accept_partly"):
        g.status = "partly"
        return bool(g.caveat)
    return False


def verify_all(items: list[GoodNews], cfg: dict[str, Any], client: Any) -> list[GoodNews]:
    out = []
    for g in items:
        try:
            res = check(g, cfg, client)
        except Exception as e:  # egy hír hibája ne állítsa meg a többit
            log.warning("Ellenőrzési hiba (%s): %s", g.headline, e)
            res = None
        ok = apply(g, res, cfg)
        log.info("  %s %-60.60s %s · %s", "✔" if ok else "✘", g.headline, (res or {}).get("status", "hiba"),
                 (res or {}).get("reason", "")[:160])
        if ok:
            out.append(g)
        if len(out) >= int(cfg["max_items"]):
            break
    return out
