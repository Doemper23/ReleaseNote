"""Belépési pont: python -m releasenote [--dry-run] [--date YYYY-MM-DD]"""
from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import date
from pathlib import Path

from . import editorial, news, notify, render, scoring
from .config import load_config
from .models import Release
from .state import SeenStore
from .tmdb import TMDB, Collector

log = logging.getLogger("releasenote")


def collect(collector: Collector, cfg: dict) -> list[Release]:
    items: list[Release] = []
    if cfg["include_movies"]:
        items += collector.movies()
    if cfg["include_tv"]:
        items += collector.tv()
    return items


def build(items: list[Release], cfg: dict, seen: SeenStore | None) -> list[Release]:
    uniq: dict[str, Release] = {}
    for r in items:
        if seen is not None and r.key in seen:
            continue
        uniq.setdefault(r.key, r)
    out = list(uniq.values())
    use_omdb = bool(os.environ.get("OMDB_API_KEY"))
    for r in out:
        if use_omdb:
            scoring.enrich_omdb(r)
        scoring.score(r)
    out = [r for r in out if r.score >= float(cfg["min_score_to_include"])]
    return scoring.rank(out)[: int(cfg["max_items"])]


def run(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="releasenote")
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--state", default="state/seen.json")
    ap.add_argument("--out", default="output")
    ap.add_argument("--date", help="Futtatási nap (alap: ma), YYYY-MM-DD")
    ap.add_argument("--dry-run", action="store_true", help="Nem küld értesítést és nem írja az állapotot")
    ap.add_argument("--ignore-seen", action="store_true", help="A korábban elküldött címeket is mutatja")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    cfg = load_config(args.config)
    today = date.fromisoformat(args.date) if args.date else date.today()
    seen = SeenStore(args.state)

    items = build(collect(Collector(TMDB(), cfg, today), cfg), cfg, None if args.ignore_seen else seen)
    news_items = news.fetch_news(cfg)
    log.info("%d megjelenés, %d hír.", len(items), len(news_items))

    if not items and not cfg["send_when_empty"]:
        log.info("Nincs új megjelenés – nem küldünk értesítést.")
        return 0

    lead = editorial.write_lead(items, cfg)
    html = render.render_html(items, lead, news_items, cfg, today, omdb=bool(os.environ.get("OMDB_API_KEY")))
    text = render.render_text(items, lead, today)
    subject = f"ReleaseNote {today.isoformat()} – " + (
        f"{len(items)} új VOD/streaming megjelenés" + (f", élen: {items[0].title}" if items else "")
    )

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"digest-{today.isoformat()}.html").write_text(html, encoding="utf-8")
    (out / "latest.html").write_text(html, encoding="utf-8")

    if args.dry_run:
        log.info("Dry run – értesítés kihagyva. Előnézet: %s", out / "latest.html")
        return 0

    sent = False
    try:
        sent |= notify.send_email(subject, html, text)
    except Exception as e:
        log.error("E-mail küldés sikertelen: %s", e)
    try:
        sent |= notify.send_telegram(items, lead, subject)
    except Exception as e:
        log.error("Telegram küldés sikertelen: %s", e)

    if sent:
        for r in items:
            seen.add(r.key, today)
        seen.save(today)
        return 0
    log.error("Egyik értesítési csatorna sem sikerült / nincs beállítva.")
    return 1


def main() -> None:
    sys.exit(run())
