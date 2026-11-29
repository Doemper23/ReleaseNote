"""Physical media rovat: Európába rendelhető 4K UHD, 4K steelbook és Blu-ray/4K gyűjteményes kiadások.

Forrás: a config.yaml `physical.feeds` RSS-csatornái (kiadói hírek, megjelenési naptárak).
Besorolás kulcsszavak alapján:
  * 4K Steelbook – 4K/UHD + steelbook
  * 4K UHD       – 4K/UHD kiadás
  * Gyűjtemény   – collection / box set / trilógia / collector's edition (Blu-ray vagy 4K)
Kimarad: sima (nem 4K) Blu-ray vagy steelbook gyűjtemény nélkül, DVD, sorozat-boxok, valamint
a csak amerikai kiskereskedőnél (Walmart, Best Buy, Target) kapható exkluzívok.
"""
from __future__ import annotations

import html
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any

import feedparser

from .models import PhysicalItem

log = logging.getLogger(__name__)
UA = "Mozilla/5.0 (compatible; ReleaseNote/0.3; +https://github.com/Doemper23/ReleaseNote)"

_4K = re.compile(r"\b(4K|UHD|Ultra[\s-]?HD|2160p)\b", re.I)
_STEEL = re.compile(r"steel\s?book", re.I)
_COLL = re.compile(
    r"\b(collection|box(ed)?[\s-]?set|trilogy|quadrilogy|anthology|saga|collector'?s|limited edition|"
    r"ultimate edition|complete films|mediabook|gyűjtemény|sammlung)\b", re.I)
_BLURAY = re.compile(r"\b(blu[\s-]?ray|bd)\b", re.I)
_DVD_ONLY = re.compile(r"\bDVD\b", re.I)
_TV = re.compile(r"\b(season|series|complete series|évad|staffel|saison)\b", re.I)
_US_EXCL = re.compile(r"\b(walmart|best\s?buy|target)\b[^.]{0,30}\bexclusive\b|\bexclusive\b[^.]{0,30}\b(walmart|best\s?buy|target)\b", re.I)
_EU = re.compile(
    r"\b(UK|U\.K\.|United Kingdom|Europe|European|EU|Germany|German|France|French|Italy|Spain|Nordic|"
    r"zavvi|hmv|amazon\.co\.uk|amazon\.de|amazon\.fr|arrow video|second sight|eureka|indicator|"
    r"studiocanal|plaion|capelight|koch films|mediabook)\b", re.I)
_IMG = re.compile(r"<img[^>]+src=[\"']([^\"']+)[\"']", re.I)
_TAGS = re.compile(r"<[^>]+>")


def classify(text: str) -> str | None:
    if _TV.search(text):
        return None
    is4k = bool(_4K.search(text))
    if is4k and _STEEL.search(text):
        return "4K Steelbook"
    if _COLL.search(text) and (is4k or _BLURAY.search(text)):
        return "Gyűjtemény / box set"
    if is4k:
        return "4K UHD"
    return None  # sima Blu-ray, nem-4K steelbook, DVD – nem kell


def eu_status(text: str, feed_region: str) -> str | None:
    if _US_EXCL.search(text):
        return None  # Európába gyakorlatilag nem rendelhető
    if feed_region in ("EU", "UK") or _EU.search(text):
        return "eu"
    # A 4K UHD lemezek a gyakorlatban régiómentesek, így importból rendelhetők.
    return "import"


def _image(entry: Any) -> str | None:
    for key in ("media_content", "media_thumbnail"):
        for m in entry.get(key, []) or []:
            if m.get("url"):
                return m["url"]
    for enc in entry.get("enclosures", []) or []:
        if str(enc.get("type", "")).startswith("image") and enc.get("href"):
            return enc["href"]
    for blob in [entry.get("summary", "")] + [c.get("value", "") for c in entry.get("content", []) or []]:
        m = _IMG.search(blob or "")
        if m:
            return m.group(1)
    return None


def _clean(text: str, limit: int = 260) -> str:
    t = html.unescape(_TAGS.sub(" ", text or ""))
    t = re.sub(r"\s+", " ", t).strip()
    return t if len(t) <= limit else t[: limit - 1].rsplit(" ", 1)[0] + "…"


def parse_entries(entries: list[Any], source: str, feed_region: str, cutoff: datetime) -> list[PhysicalItem]:
    out: list[PhysicalItem] = []
    for e in entries:
        title = (e.get("title") or "").strip()
        if not title:
            continue
        ts = e.get("published_parsed") or e.get("updated_parsed")
        if ts and datetime(*ts[:6], tzinfo=timezone.utc) < cutoff:
            continue
        body = _clean(e.get("summary", ""), 2000)
        text = f"{title} {body} " + " ".join(t.get("term", "") for t in e.get("tags", []) or [])
        cat = classify(title) or classify(text)
        if not cat:
            continue
        if _DVD_ONLY.search(title) and not (_BLURAY.search(title) or _4K.search(title)):
            continue
        eu = eu_status(text, feed_region)
        if eu is None:
            continue
        out.append(PhysicalItem(source=source, title=title, link=e.get("link", ""), category=cat, eu_status=eu,
                                published=e.get("published", ""), image_url=_image(e), summary=_clean(body)))
    return out


ORDER = {"4K Steelbook": 0, "4K UHD": 1, "Gyűjtemény / box set": 2}


def fetch_physical(cfg: dict[str, Any]) -> list[PhysicalItem]:
    pcfg = cfg.get("physical") or {}
    if not pcfg.get("enabled", True):
        return []
    cutoff = datetime.now(timezone.utc) - timedelta(days=int(pcfg.get("lookback_days", cfg["lookback_days"])))
    items: list[PhysicalItem] = []
    for feed in pcfg.get("feeds") or []:
        try:
            parsed = feedparser.parse(feed["url"], agent=UA)
        except Exception as e:
            log.warning("Physical RSS hiba (%s): %s", feed.get("name"), e)
            continue
        if parsed.get("bozo") and not parsed.entries:
            log.warning("Physical forrás %-24s HTTP %s · nem olvasható: %s", feed.get("name"), parsed.get("status", "?"),
                        parsed.get("bozo_exception"))
            continue
        got = parse_entries(parsed.entries, feed.get("name", ""), feed.get("region", ""), cutoff)
        log.info("Physical forrás %-24s HTTP %s · %3d tétel · %d releváns", feed.get("name"), parsed.get("status", "?"),
                 len(parsed.entries), len(got))
        items += got
    if pcfg.get("eu_only"):
        items = [i for i in items if i.eu_status == "eu"]
    uniq: dict[str, PhysicalItem] = {}
    for i in items:
        uniq.setdefault(re.sub(r"\W+", "", i.title.lower()), i)
    out = sorted(uniq.values(), key=lambda i: (ORDER.get(i.category, 9), i.eu_status != "eu"))
    return out[: int(pcfg.get("max_items", 20))]
