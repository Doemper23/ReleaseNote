"""Belépési pont: python -m goodnews [--dry-run] [--test] [--date YYYY-MM-DD]

Folyamat: RSS-gyűjtés → előszűrés → válogatás (Claude) → tényellenőrzés webes kereséssel (Claude)
→ HTML-levél → küldés ugyanazzal a Gmail SMTP-beállítással és címzettlistával (MAIL_TO), mint a ReleaseNote.
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import date, datetime, time, timezone
from pathlib import Path

from releasenote.notify import send_email
from releasenote import usage
from releasenote.state import SeenStore

from . import curate, render, sources, verify
from .config import load_config

log = logging.getLogger("goodnews")


def _client():
    import anthropic

    return anthropic.Anthropic()


def run(argv: list[str] | None = None, client=None, parse=None) -> int:
    ap = argparse.ArgumentParser(prog="goodnews")
    ap.add_argument("--config", default="goodnews.yaml")
    ap.add_argument("--state", default="state/goodnews_seen.json")
    ap.add_argument("--out", default="output")
    ap.add_argument("--date", help="Futtatási nap (alap: ma), YYYY-MM-DD")
    ap.add_argument("--dry-run", action="store_true", help="Nem küld levelet és nem írja az állapotot")
    ap.add_argument("--test", action="store_true", help="Teszt levél: a korábban elküldött híreket is mutatja, állapotot nem ír")
    ap.add_argument("--no-ai", action="store_true", help="Claude nélkül, szabályalapú tartalékkal")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    cfg = load_config(args.config)
    today = date.fromisoformat(args.date) if args.date else date.today()
    seen = SeenStore(args.state)

    now = datetime.combine(today, time(23, 59), timezone.utc) if args.date else None
    raw = sources.fetch(cfg, now=now, **({"parse": parse} if parse else {}))
    cands = sources.prefilter(raw, int(cfg["max_candidates"]), None if args.test else seen)
    log.info("%d tétel a forrásokból, %d jelölt az előszűrés után.", len(raw), len(cands))
    if not raw:
        log.error("Egyik hírforrás sem adott friss tételt – nem küldünk levelet.")
        return 1

    use_ai = (cfg["ai"].get("enabled", True) and not args.no_ai
              and (client is not None or bool(os.environ.get("ANTHROPIC_API_KEY"))))
    items = []
    if use_ai and cands:
        client = client or _client()
        try:
            shortlist = curate.curate_ai(cands, cfg, client)
            log.info("Válogatás: %d jó hír jelölt. Tényellenőrzés:", len(shortlist))
            items = verify.verify_all(shortlist, cfg, client)
        except Exception as e:
            # A Claude-lépés teljes kiesésekor ellenőrizetlen hírt nem küldünk "ellenőrzött" címkével.
            log.error("AI-válogatás sikertelen (%s) – a futás leáll, levél nem megy ki.", e)
            usage.finish("goodnews", today, "hiba")
            return 1
    elif cands:
        log.warning("Nincs ANTHROPIC_API_KEY (vagy --no-ai): szabályalapú tartalék, AI-ellenőrzés nélkül.")
        items = curate.curate_fallback(cands, cfg)
    log.info("%d hír került a levélbe.", len(items))
    usage.finish("goodnews", today, "dry-run" if args.dry_run else ("test" if args.test else "send"))

    if not items and not cfg["send_when_empty"] and not args.test:
        log.info("Nincs ellenőrzött jó hír – nem küldünk levelet.")
        return 0

    html = render.render_html(items, today, cfg, ai_checked=use_ai, candidate_count=len(cands), test=args.test)
    text = render.render_text(items, today)
    subject = render.subject(today, args.test)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"goodnews-{today.isoformat()}.html").write_text(html, encoding="utf-8")
    (out / "goodnews-latest.html").write_text(html, encoding="utf-8")

    if args.dry_run:
        log.info("Dry run – levél kihagyva. Előnézet: %s", out / "goodnews-latest.html")
        return 0
    try:
        sent = send_email(subject, html, text)
    except Exception as e:
        log.error("E-mail küldés sikertelen: %s", e)
        return 1
    if not sent:
        log.error("Az e-mail nincs beállítva (SMTP_USER / SMTP_PASSWORD / MAIL_TO).")
        return 1
    if not args.test:
        for g in items:
            for k in g.keys:
                seen.add(k, today)
        seen.save(today)
    return 0


def main() -> None:
    sys.exit(run())
