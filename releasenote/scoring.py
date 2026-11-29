"""Értékelés: TMDB (bayesi súlyozással) + opcionálisan IMDb / Rotten Tomatoes / Metacritic (OMDb)."""
from __future__ import annotations

import logging
import math
import os

import requests

from .models import Release

log = logging.getLogger(__name__)

PRIOR_MEAN = 6.5   # "átlagos" film a TMDB-n
PRIOR_VOTES = 50   # ennyi szavazat alatt erősen az átlag felé húzunk
LOW_CONFIDENCE_VOTES = 20

VERDICTS = [
    (7.5, 3, "Kötelező"),
    (6.8, 2, "Ajánlott"),
    (6.0, 1, "Megnézhető"),
    (0.0, 0, "Kihagyható"),
]


def enrich_omdb(r: Release, api_key: str | None = None, session: requests.Session | None = None) -> None:
    key = api_key or os.environ.get("OMDB_API_KEY")
    if not key or not r.imdb_id:
        return
    try:
        data = (session or requests).get(
            "https://www.omdbapi.com/", params={"i": r.imdb_id, "apikey": key}, timeout=20
        ).json()
    except (requests.RequestException, ValueError) as e:
        log.warning("OMDb hiba (%s): %s", r.imdb_id, e)
        return
    if data.get("Response") != "True":
        return
    try:
        r.imdb_rating = float(data["imdbRating"])
    except (KeyError, ValueError):
        pass
    for rt in data.get("Ratings", []):
        src, val = rt.get("Source"), rt.get("Value", "")
        try:
            if src == "Rotten Tomatoes":
                r.rotten_tomatoes = int(val.rstrip("%"))
            elif src == "Metacritic":
                r.metacritic = int(val.split("/")[0])
        except ValueError:
            pass


def bayes(vote: float, votes: int) -> float:
    return (votes / (votes + PRIOR_VOTES)) * vote + (PRIOR_VOTES / (votes + PRIOR_VOTES)) * PRIOR_MEAN


def score(r: Release) -> None:
    parts: list[tuple[float, float]] = []  # (érték 0–10, súly)
    if r.tmdb_votes > 0:
        parts.append((bayes(r.tmdb_vote, r.tmdb_votes), 1.0))
    if r.imdb_rating is not None:
        parts.append((r.imdb_rating, 1.5))
    if r.metacritic is not None:
        parts.append((r.metacritic / 10, 1.2))
    if r.rotten_tomatoes is not None:
        parts.append((r.rotten_tomatoes / 10, 0.8))

    base = sum(v * w for v, w in parts) / sum(w for _, w in parts) if parts else PRIOR_MEAN
    r.confident = r.tmdb_votes >= LOW_CONFIDENCE_VOTES or r.imdb_rating is not None or r.metacritic is not None
    if not r.confident:
        # Friss cím, alig van értékelés: nem ítélünk, és nem is toljuk fel népszerűséggel.
        r.score = round(base, 1)
        r.verdict_level, r.verdict = -1, "Értékelésre vár"
        return

    buzz = min(0.4, math.log10(max(r.popularity, 1)) * 0.15)  # kis népszerűségi bónusz
    r.score = round(min(10.0, base + buzz), 1)
    for threshold, level, label in VERDICTS:
        if r.score >= threshold:
            r.verdict_level, r.verdict = level, label
            break


def rank(items: list[Release]) -> list[Release]:
    return sorted(items, key=lambda r: (r.confident, r.score, r.popularity), reverse=True)
