"""Belépési pont: python -m releasenote [--dry-run] [--date YYYY-MM-DD]"""
from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import date
from pathlib import Path

from . import editorial, news, notify, physical, ratings, render, scoring, usage
from .config import load_config
from .models import Release
from .state import SeenStore
from .tmdb import TMDB, Collector

log = logging.getLogger("releasenote")


def collect(collector: Collector, cfg: dict) -> list[Release]:
    return collector.movies()


def build(items: list[Release], cfg: dict, seen: SeenStore | None) -> list[Release]:
    uniq: dict[str, Release] = {}
    for r in items:
        if seen is not None and r.key in seen:
            continue
        uniq.setdefault(r.key, r)
    out = list(uniq.values())
    client = ratings.RatingsClient()
    for r in out:
        client.enrich(r)
        scoring.score(r, cfg.get("verdicts"))
    if client.active and out:
        st = client.stats
        log.info("Külső pontszámok (%d filmből): IMDb %d · Letterboxd %d · RT kritikus %d · RT közönség %d · Metacritic %d",
                 st["films"], st["imdb"], st["letterboxd"], st["rt"], st["rt_audience"], st["metacritic"])
    elif not client.active:
        log.warning("Nincs MDBLIST_API_KEY / OMDB_API_KEY – a Letterboxd és Rotten Tomatoes pontszámok kimaradnak.")
    out = [r for r in out if r.score >= float(cfg["min_score_to_include"])]
    per_origin: dict[str, int] = {}
    limited: list[Release] = []
    for r in scoring.rank(out):
        if per_origin.get(r.origin, 0) < int(cfg["max_per_origin"]):
            per_origin[r.origin] = per_origin.get(r.origin, 0) + 1
            limited.append(r)
    return limited[: int(cfg["max_items"])]


def run(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="releasenote")
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--state", default="state/seen.json")
    ap.add_argument("--out", default="output")
    ap.add_argument("--date", help="Futtatási nap (alap: ma), YYYY-MM-DD")
    ap.add_argument("--dry-run", action="store_true", help="Nem küld értesítést és nem írja az állapotot")
    ap.add_argument("--ignore-seen", action="store_true", help="A korábban elküldött címeket is mutatja")
    ap.add_argument("--test", action="store_true",
                    help="Teszt e-mail: 7 napra visszanéz, a már elküldötteket is mutatja, nem írja az állapotot")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    cfg = load_config(args.config)
    if args.test:
        args.ignore_seen = True
        cfg["lookback_days"] = max(int(cfg["lookback_days"]), 7)
        cfg["send_when_empty"] = True
        if isinstance(cfg.get("physical"), dict):
            cfg["physical"]["lookback_days"] = max(int(cfg["physical"].get("lookback_days", 3)), 7)
    today = date.fromisoformat(args.date) if args.date else date.today()
    seen = SeenStore(args.state)

    # A hír- és fizikai forrásokat előbb gyűjtjük, így a napló akkor is mutatja az állapotukat,
    # ha a TMDB hibázik.
    news_items = news.fetch_news(cfg)
    phys = [p for p in physical.fetch_physical(cfg) if args.ignore_seen or p.key not in seen]
    try:
        items = build(collect(Collector(TMDB(), cfg, today), cfg), cfg, None if args.ignore_seen else seen)
    except RuntimeError as e:
        # Hitelesítési / teljes TMDB-kiesés: ne menjen ki üres levél, a futás legyen piros.
        log.error("%s", e)
        return 1

    for r in items:
        log.info("  ✔ %-38.38s %s · első digitális: %s (%s) · %s · %.1f/10 %s", r.original_title, r.original_language,
                 r.release_date, "/".join(r.release_regions), ", ".join(r.platforms) or "–", r.score, r.verdict)
    by_origin: dict[str, int] = {}
    for r in items:
        by_origin[r.origin] = by_origin.get(r.origin, 0) + 1
    log.info("%d film (%s), %d hír, %d fizikai kiadás.", len(items),
             ", ".join(f"{k}: {v}" for k, v in sorted(by_origin.items())) or "–", len(news_items), len(phys))

    if not items and not phys and not cfg["send_when_empty"]:
        log.info("Nincs új megjelenés – nem küldünk értesítést.")
        return 0

    lead = editorial.write_lead(items, cfg, [p.title for p in phys])
    usage.finish("releasenote", today, "dry-run" if args.dry_run else ("test" if args.test else "send"))
    html = render.render_html(items, lead, news_items, cfg, today, physical=phys,
                              omdb=bool(os.environ.get("MDBLIST_API_KEY") or os.environ.get("OMDB_API_KEY")))
    text = render.render_text(items, lead, today, physical=phys)
    subject = ("[TESZT] " if args.test else "") + f"ReleaseNote {today.isoformat()} – {len(items)} új VOD-film" + (
        f", élen: {items[0].display_title}" if items else "") + (f" · {len(phys)} fizikai kiadás" if phys else "")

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

    if sent and args.test:
        log.info("Teszt e-mail elküldve – az állapot nem változik.")
        return 0
    if sent:
        for r in [*items, *phys]:
            seen.add(r.key, today)
        seen.save(today)
        return 0
    log.error("Egyik értesítési csatorna sem sikerült / nincs beállítva.")
    return 1


def main() -> None:
    sys.exit(run())
