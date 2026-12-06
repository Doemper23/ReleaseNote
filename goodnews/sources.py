"""Hírforrások (RSS) begyűjtése és előszűrése.

Az előszűrés csak rangsorol és duplikátumot szűr; a valódi döntést (jó hír-e, igaz-e) a
curate/verify lépés hozza meg. A forrás "tier" szintje azt mondja meg, mennyire elsődleges:
  primary      – hatóság, kormányzati/nemzetközi szervezet, kutatóintézet (FDA, EMA, NIH, WHO …)
  journal      – tudományos folyóirat (Nature, Science, NEJM, Lancet …)
  science_news – tudományos hírportál intézményi sajtóközlemények alapján (EurekAlert, ScienceDaily …)
  good_news    – jóhír-gyűjtő oldal: csak ötletforrás, önmagában sosem elég az igazoláshoz
"""
from __future__ import annotations

import html
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any

import feedparser

from .models import Candidate, norm_title

log = logging.getLogger(__name__)
UA = "Mozilla/5.0 (compatible; GoodNews/1.0; +https://github.com/Doemper23/ReleaseNote)"

TIER_WEIGHT = {"primary": 1.5, "journal": 1.5, "science_news": 1.0, "good_news": 0.5}

POSITIVE = [
    r"\bapprov", r"breakthrough", r"\bcure[sd]?\b", r"eradicat", r"eliminat", r"\bremission",
    r"effective", r"efficacy", r"improv", r"reduc", r"lower(s|ed)? (the )?risk", r"prevent",
    r"\bsav(e|es|ed|ing) (lives|\d)", r"restor", r"recover", r"rebound", r"record (low|high)",
    r"first[- ]ever", r"\bfirst\b", r"milestone", r"vaccine", r"gene therapy", r"new (drug|treatment|therapy)",
    r"success", r"survival", r"declin(e|ed|ing) in (deaths|cases|mortality)", r"fewer (deaths|cases)",
    r"protect", r"renewable", r"clean (energy|water)", r"discover", r"promising", r"heal",
    r"regenerat", r"reverses?", r"halts?", r"free of", r"wins? approval", r"cleared by",
]
NEGATIVE = [
    r"\bkill(s|ed|ing)?\b", r"death toll", r"\bwar\b", r"attack", r"shooting", r"lawsuit", r"layoff",
    r"\bfraud", r"retract", r"recall", r"warn(s|ing)", r"crisis", r"surge in (cases|deaths)", r"outbreak",
    r"\bdies\b", r"\bdied\b", r"scandal", r"bankrupt", r"\bcuts?\b", r"shortage", r"fails?\b", r"failed",
    r"worse", r"threat", r"collapse",
]
_POS = [re.compile(p, re.I) for p in POSITIVE]
_NEG = [re.compile(p, re.I) for p in NEGATIVE]
_TAG = re.compile(r"<[^>]+>")


def clean(text: str, limit: int = 600) -> str:
    t = html.unescape(_TAG.sub(" ", text or ""))
    t = re.sub(r"\s+", " ", t).strip()
    return t if len(t) <= limit else t[: limit - 1].rsplit(" ", 1)[0] + "…"


def score(title: str, summary: str, tier: str) -> float:
    text = f"{title} {summary}"
    pos = sum(1 for p in _POS if p.search(text))
    neg = sum(1 for p in _NEG if p.search(text))
    return round((pos - 1.5 * neg) * TIER_WEIGHT.get(tier, 1.0), 2)


def _published(e: Any) -> datetime | None:
    ts = e.get("published_parsed") or e.get("updated_parsed")
    return datetime(*ts[:6], tzinfo=timezone.utc) if ts else None


def fetch(cfg: dict[str, Any], now: datetime | None = None, parse=feedparser.parse) -> list[Candidate]:
    """Az összes feed friss tételei, előszűrve és rangsorolva."""
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(days=int(cfg["lookback_days"]))
    out: list[Candidate] = []
    for feed in cfg.get("feeds") or []:
        name, tier = feed.get("name", feed.get("url", "")), feed.get("tier", "science_news")
        try:
            parsed = parse(feed["url"], agent=UA)
        except Exception as e:  # hálózati hiba: a többi forrás menjen tovább
            log.warning("Hírforrás %-32s HIBA: %s", name, e)
            continue
        n = 0
        for e in parsed.entries:
            title = clean(e.get("title") or "", 300)
            link = e.get("link") or ""
            if not title or not link:
                continue
            pub = _published(e)
            if pub and pub < cutoff:
                continue
            summary = clean(e.get("summary") or e.get("description") or "")
            out.append(Candidate(0, name, tier, title, summary, link,
                                 (pub or now).date().isoformat(), score(title, summary, tier)))
            n += 1
        err = f" · HIBA: {parsed.get('bozo_exception')}" if parsed.get("bozo") and not parsed.entries else ""
        log.info("Hírforrás %-32s [%s] HTTP %s · %3d tétel · %3d friss%s", name, tier,
                 parsed.get("status", "?"), len(parsed.entries), n, err)
    return out


def prefilter(items: list[Candidate], max_candidates: int, seen: Any = None) -> list[Candidate]:
    """Duplikátumok (azonos link / cím) és a már elküldött hírek kiszűrése, rangsor, sorszámozás."""
    best: dict[str, Candidate] = {}
    links: set[str] = set()
    for c in sorted(items, key=lambda c: -c.score):
        k = norm_title(c.title)
        if not k or c.link in links or k in best:
            continue
        if seen is not None and c.key in seen:
            continue
        best[k] = c
        links.add(c.link)
    ranked = sorted(best.values(), key=lambda c: (-c.score, c.source))[:max_candidates]
    for i, c in enumerate(ranked, 1):
        c.id = i
    return ranked
