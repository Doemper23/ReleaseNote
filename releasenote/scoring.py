"""Összesített értékelés: az elérhető források egyenlő súlyú átlaga 10-es skálán, egy tizedesre.

Források (mindegyik 0–10-re normálva): TMDB (bayesi súlyozással), IMDb, Letterboxd (0–5 csillag × 2),
Rotten Tomatoes (a kritikusi és a közönségpontszám átlaga – a RT egy forrásnak számít), Metacritic.
A sávokhoz (grafikus megjelenítés) minden forrást külön is eltárolunk.
"""
from __future__ import annotations

from .models import Release

PRIOR_MEAN = 6.5   # "átlagos" film a TMDB-n
PRIOR_VOTES = 50   # ennyi szavazat alatt erősen az átlag felé húzunk
MIN_TMDB_VOTES = 20

DEFAULT_THRESHOLDS = {"must": 7.5, "recommended": 6.8, "watchable": 6.0}

GREEN, BLUE, AMBER, GRAY = "#1f7a3a", "#2b5fa8", "#b07d12", "#8a8478"


def bayes(vote: float, votes: int) -> float:
    return (votes / (votes + PRIOR_VOTES)) * vote + (PRIOR_VOTES / (votes + PRIOR_VOTES)) * PRIOR_MEAN


def bar_color(score10: float, th: dict[str, float]) -> str:
    if score10 >= th["must"]:
        return GREEN
    if score10 >= th["recommended"]:
        return BLUE
    if score10 >= th["watchable"]:
        return AMBER
    return GRAY


def score(r: Release, thresholds: dict[str, float] | None = None) -> None:
    th = {**DEFAULT_THRESHOLDS, **(thresholds or {})}
    bars: list[dict] = []   # megjelenítés: label, pct (0–100), text, color
    counted: list[float] = []  # az átlagba számító források, 0–10

    def bar(label: str, s10: float, text: str) -> None:
        bars.append({"label": label, "pct": max(3, min(100, round(s10 * 10))), "text": text,
                     "color": bar_color(s10, th)})

    if r.imdb_rating is not None:
        bar("IMDb", r.imdb_rating, f"{r.imdb_rating:.1f}/10")
        counted.append(r.imdb_rating)
    if r.letterboxd is not None:
        bar("Letterboxd", r.letterboxd * 2, f"{r.letterboxd:.1f}/5")
        counted.append(r.letterboxd * 2)
    rt_parts = []
    if r.rotten_tomatoes is not None:
        bar("RT kritikusok", r.rotten_tomatoes / 10, f"{r.rotten_tomatoes}%")
        rt_parts.append(r.rotten_tomatoes / 10)
    if r.rt_audience is not None:
        bar("RT közönség", r.rt_audience / 10, f"{r.rt_audience}%")
        rt_parts.append(r.rt_audience / 10)
    if rt_parts:
        counted.append(sum(rt_parts) / len(rt_parts))
    if r.metacritic is not None:
        bar("Metacritic", r.metacritic / 10, f"{r.metacritic}/100")
        counted.append(r.metacritic / 10)
    tmdb_ok = r.tmdb_votes >= MIN_TMDB_VOTES
    if r.tmdb_votes > 0:
        b = bayes(r.tmdb_vote, r.tmdb_votes)
        bar("TMDB", b, f"{r.tmdb_vote:.1f}/10")
        if tmdb_ok or not counted:
            counted.append(b)   # kevés szavazatú TMDB-t csak akkor vesszük be, ha nincs más forrás

    r.rating_bars = bars
    r.score_sources = len(counted)
    r.score = round(sum(counted) / len(counted), 1) if counted else 0.0
    # Megbízható az ítélet, ha legalább két független forrás van, vagy a TMDB egyedül is sok szavazaton áll.
    r.confident = len(counted) >= 2 or r.tmdb_votes >= 200

    if not r.confident:
        r.verdict_level, r.verdict = -1, "Értékelésre vár"
    elif r.score >= th["must"]:
        r.verdict_level, r.verdict = 3, "Kötelező"
    elif r.score >= th["recommended"]:
        r.verdict_level, r.verdict = 2, "Ajánlott"
    elif r.score >= th["watchable"]:
        r.verdict_level, r.verdict = 1, "Megnézhető"
    else:
        r.verdict_level, r.verdict = 0, "Kihagyható"


def rank(items: list[Release]) -> list[Release]:
    return sorted(items, key=lambda r: (r.confident, r.score, r.popularity), reverse=True)
