"""Külső pontszámok lekérése.

* MDBList (MDBLIST_API_KEY, ingyenes kulcs): TMDB-azonosító alapján egy hívással adja az IMDb,
  Letterboxd, Rotten Tomatoes (kritikusok és közönség) és Metacritic pontszámot. A Letterboxdnak
  nincs nyilvános API-ja, ezért ezt aggregátoron keresztül érjük el.
* OMDb (OMDB_API_KEY, opcionális): tartalék az IMDb / Rotten Tomatoes / Metacritic értékekhez.

Mindkettő hibatűrő: ha egy kulcs hiányzik vagy hibás, a film pontszáma a többi forrásból áll össze.
"""
from __future__ import annotations

import logging
import os
from typing import Any

import requests

from .models import Release

log = logging.getLogger(__name__)

MDBLIST_URL = "https://api.mdblist.com/tmdb/movie/{id}"


def _num(x: Any) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if v > 0 else None


class RatingsClient:
    def __init__(self, mdblist_key: str | None = None, omdb_key: str | None = None,
                 session: requests.Session | None = None):
        self.mdblist_key = mdblist_key if mdblist_key is not None else os.environ.get("MDBLIST_API_KEY", "")
        self.omdb_key = omdb_key if omdb_key is not None else os.environ.get("OMDB_API_KEY", "")
        self.s = session or requests.Session()
        self._mdblist_dead = False
        self._omdb_dead = False
        self.stats = {"imdb": 0, "letterboxd": 0, "rt": 0, "rt_audience": 0, "metacritic": 0, "films": 0}

    @property
    def active(self) -> bool:
        return bool(self.mdblist_key or self.omdb_key)

    def enrich(self, r: Release) -> None:
        self.stats["films"] += 1
        if self.mdblist_key and not self._mdblist_dead:
            self._mdblist(r)
        if self.omdb_key and not self._omdb_dead and r.imdb_id and (
                r.imdb_rating is None or r.rotten_tomatoes is None or r.metacritic is None):
            self._omdb(r)
        for key, val in (("imdb", r.imdb_rating), ("letterboxd", r.letterboxd), ("rt", r.rotten_tomatoes),
                         ("rt_audience", r.rt_audience), ("metacritic", r.metacritic)):
            if val is not None:
                self.stats[key] += 1

    # ---------- MDBList ----------
    def _mdblist(self, r: Release) -> None:
        try:
            resp = self.s.get(MDBLIST_URL.format(id=r.tmdb_id), params={"apikey": self.mdblist_key}, timeout=20)
        except requests.RequestException as e:
            log.warning("MDBList hiba (%s): %s", r.tmdb_id, e)
            return
        if resp.status_code in (401, 403, 429):
            self._mdblist_dead = True
            log.error("MDBList elutasította a kérést (HTTP %s) – a Letterboxd/RT adatok kimaradnak ebben a futásban.",
                      resp.status_code)
            return
        if resp.status_code != 200:
            log.warning("MDBList HTTP %s (%s)", resp.status_code, r.tmdb_id)
            return
        try:
            data = resp.json()
        except ValueError:
            return
        by = {str(x.get("source", "")).lower(): x for x in (data.get("ratings") or []) if isinstance(x, dict)}

        def pct(src: str) -> float | None:
            """Normalizált 0–100 pontszám: az MDBList `score` mezője, tartaléknak a `value`."""
            x = by.get(src)
            if not x:
                return None
            sc = _num(x.get("score"))
            return sc if sc is not None else _num(x.get("value"))

        imdb, lb = by.get("imdb"), pct("letterboxd")
        if imdb and r.imdb_rating is None:
            v = _num(imdb.get("value"))
            r.imdb_rating = v if v is not None and v <= 10 else (pct("imdb") or 0) / 10 or None
        if lb is not None:
            r.letterboxd = round(lb / 20, 1)                      # 0–100 -> 0–5 csillag
        rt = pct("tomatoes")
        if rt is not None:
            r.rotten_tomatoes = int(round(rt))
        rta = pct("tomatoesaudience")
        if rta is not None:
            r.rt_audience = int(round(rta))
        mc = pct("metacritic")
        if mc is not None and r.metacritic is None:
            r.metacritic = int(round(mc))

    # ---------- OMDb ----------
    def _omdb(self, r: Release) -> None:
        try:
            data = self.s.get("https://www.omdbapi.com/", params={"i": r.imdb_id, "apikey": self.omdb_key},
                              timeout=20).json()
        except (requests.RequestException, ValueError) as e:
            log.warning("OMDb hiba (%s): %s", r.imdb_id, e)
            return
        if data.get("Error") and "limit" in str(data.get("Error")).lower():
            self._omdb_dead = True
        if data.get("Response") != "True":
            return
        if r.imdb_rating is None:
            r.imdb_rating = _num(data.get("imdbRating"))
        for rt in data.get("Ratings", []):
            src, val = rt.get("Source"), str(rt.get("Value", ""))
            try:
                if src == "Rotten Tomatoes" and r.rotten_tomatoes is None:
                    r.rotten_tomatoes = int(val.rstrip("%"))
                elif src == "Metacritic" and r.metacritic is None:
                    r.metacritic = int(val.split("/")[0])
            except ValueError:
                pass
