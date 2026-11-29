"""Kiegészítő hírforrások (RSS) – címek a 'Hírek' rovatba, minőségi szűréssel."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

import feedparser

from . import quality
from .models import NewsItem

log = logging.getLogger(__name__)
UA = "Mozilla/5.0 (compatible; ReleaseNote/0.3; +https://github.com/Doemper23/ReleaseNote)"


def fetch_news(cfg: dict[str, Any], max_per_feed: int = 3, max_total: int = 15) -> list[NewsItem]:
    q = cfg["quality"]
    cutoff = datetime.now(timezone.utc) - timedelta(days=int(cfg["lookback_days"]))
    out: list[NewsItem] = []
    for feed in cfg.get("rss_feeds") or []:
        try:
            parsed = feedparser.parse(feed["url"], agent=UA)
        except Exception as e:  # feedparser ritkán dob, de hálózati hiba előfordulhat
            log.warning("RSS hiba (%s): %s", feed.get("name"), e)
            continue
        n = 0
        for e in parsed.entries:
            title = (e.get("title") or "").strip()
            if not title or not quality.text_passes(title, q["min_resolution"], q["forbidden_sources"] or None):
                continue
            ts = e.get("published_parsed") or e.get("updated_parsed")
            if ts and datetime(*ts[:6], tzinfo=timezone.utc) < cutoff:
                continue
            out.append(NewsItem(feed.get("name", ""), title, e.get("link", ""), e.get("published", "")))
            n += 1
            if n >= max_per_feed:
                break
        log.info("Hírforrás %-28s HTTP %s · %3d tétel · %d bekerült%s", feed.get("name"), parsed.get("status", "?"),
                 len(parsed.entries), n, f" · HIBA: {parsed.get('bozo_exception')}" if parsed.get("bozo") and not parsed.entries else "")
    return out[:max_total]
