"""Vékony TMDB v3 kliens + a megjelenések összegyűjtése.

Hitelesítés: TMDB_READ_TOKEN (v4 "API Read Access Token", ajánlott) vagy TMDB_API_KEY.
"""
from __future__ import annotations

import logging
import os
from datetime import date, timedelta
from typing import Any, Iterable

import requests

from . import quality
from .models import Release

log = logging.getLogger(__name__)

API = "https://api.themoviedb.org/3"
IMG = "https://image.tmdb.org/t/p"


class TMDB:
    def __init__(self, token: str | None = None, api_key: str | None = None, session: requests.Session | None = None):
        self.token = token or os.environ.get("TMDB_READ_TOKEN")
        self.api_key = api_key or os.environ.get("TMDB_API_KEY")
        if not (self.token or self.api_key):
            raise RuntimeError("Hiányzik a TMDB_READ_TOKEN vagy TMDB_API_KEY környezeti változó.")
        self.s = session or requests.Session()
        if self.token:
            self.s.headers["Authorization"] = f"Bearer {self.token}"
        self.s.headers["Accept"] = "application/json"

    def get(self, path: str, **params: Any) -> dict[str, Any]:
        if self.api_key and not self.token:
            params["api_key"] = self.api_key
        r = self.s.get(f"{API}{path}", params=params, timeout=30)
        r.raise_for_status()
        return r.json()


def img(path: str | None, size: str = "w342") -> str | None:
    return f"{IMG}/{size}{path}" if path else None


def _providers(block: dict[str, Any], region: str) -> tuple[dict[str, list[str]], str | None]:
    reg = (block or {}).get("results", {}).get(region, {})
    out: dict[str, list[str]] = {}
    for kind in ("flatrate", "free", "ads", "rent", "buy"):
        names = [p["provider_name"] for p in sorted(reg.get(kind, []), key=lambda p: p.get("display_priority", 99))]
        if names:
            out[kind] = names
    return out, reg.get("link")


def _trailer(videos: dict[str, Any] | None) -> str | None:
    for v in (videos or {}).get("results", []):
        if v.get("site") == "YouTube" and v.get("type") == "Trailer":
            return f"https://www.youtube.com/watch?v={v['key']}"
    return None


def _year(d: str | None) -> int | None:
    try:
        return int(d[:4]) if d else None
    except ValueError:
        return None


class Collector:
    def __init__(self, client: TMDB, cfg: dict[str, Any], today: date | None = None):
        self.c = client
        self.cfg = cfg
        self.today = today or date.today()
        self.start = self.today - timedelta(days=int(cfg["lookback_days"]))

    # ---------- közös ----------
    def _discover(self, path: str, params: dict[str, Any]) -> Iterable[dict[str, Any]]:
        for page in range(1, int(self.cfg["max_pages"]) + 1):
            data = self.c.get(path, page=page, **params)
            yield from data.get("results", [])
            if page >= data.get("total_pages", 1):
                break

    def _overview(self, kind: str, tmdb_id: int, details: dict[str, Any]) -> str:
        ov = (details.get("overview") or "").strip()
        if ov or self.cfg["language"].startswith("en"):
            return ov
        try:
            return (self.c.get(f"/{kind}/{tmdb_id}", language="en-US").get("overview") or "").strip()
        except requests.RequestException:
            return ""

    # ---------- filmek ----------
    def movies(self) -> list[Release]:
        region = self.cfg["release_region"]
        params = {
            "region": region,
            "with_release_type": "4",  # 4 = Digital
            "release_date.gte": self.start.isoformat(),
            "release_date.lte": self.today.isoformat(),
            "sort_by": "popularity.desc",
            "include_adult": "false",
            "language": self.cfg["language"],
        }
        out: list[Release] = []
        for m in self._discover("/discover/movie", params):
            if m.get("popularity", 0) < float(self.cfg["min_popularity"]):
                continue
            try:
                r = self._movie(m["id"])
            except requests.RequestException as e:
                log.warning("Film részletek hiba (%s): %s", m.get("id"), e)
                continue
            if r:
                out.append(r)
        return out

    def _movie(self, tmdb_id: int) -> Release | None:
        d = self.c.get(
            f"/movie/{tmdb_id}",
            language=self.cfg["language"],
            append_to_response="release_dates,watch/providers,credits,external_ids,videos",
        )
        region = self.cfg["release_region"]
        types: set[int] = set()
        digital_date: str | None = None
        for rr in d.get("release_dates", {}).get("results", []):
            if rr.get("iso_3166_1") != region:
                continue
            for x in rr.get("release_dates", []):
                types.add(int(x.get("type", 0)))
                if int(x.get("type", 0)) == quality.TMDB_DIGITAL:
                    digital_date = (x.get("release_date") or "")[:10]
        provs, link = _providers(d.get("watch/providers", {}), self.cfg["watch_region"])
        if not quality.release_types_ok(types, bool(provs.get("flatrate"))):
            log.info("Kizárva (nincs hivatalos digitális forrás): %s", d.get("title"))
            return None
        if not digital_date or not (self.start.isoformat() <= digital_date <= self.today.isoformat()):
            return None
        credits = d.get("credits", {})
        return Release(
            kind="movie",
            tmdb_id=tmdb_id,
            title=d.get("title") or d.get("original_title", ""),
            original_title=d.get("original_title", ""),
            year=_year(d.get("release_date")),
            release_date=digital_date,
            release_label="Digitális (VOD) premier",
            overview=self._overview("movie", tmdb_id, d),
            poster_url=img(d.get("poster_path")),
            backdrop_url=img(d.get("backdrop_path"), "w780"),
            genres=[g["name"] for g in d.get("genres", [])],
            runtime=d.get("runtime") or None,
            directors=[c["name"] for c in credits.get("crew", []) if c.get("job") == "Director"][:2],
            cast=[c["name"] for c in credits.get("cast", [])[:4]],
            providers=provs,
            providers_link=link,
            tmdb_vote=float(d.get("vote_average") or 0),
            tmdb_votes=int(d.get("vote_count") or 0),
            popularity=float(d.get("popularity") or 0),
            imdb_id=(d.get("external_ids") or {}).get("imdb_id") or d.get("imdb_id"),
            trailer_url=_trailer(d.get("videos")),
            quality=quality.quality_label("movie", provs),
        )

    # ---------- sorozatok ----------
    def tv(self) -> list[Release]:
        params = {
            "air_date.gte": self.start.isoformat(),
            "air_date.lte": self.today.isoformat(),
            "watch_region": self.cfg["watch_region"],
            "with_watch_monetization_types": "flatrate",
            "sort_by": "popularity.desc",
            "include_adult": "false",
            "language": self.cfg["language"],
        }
        out: list[Release] = []
        for t in self._discover("/discover/tv", params):
            if t.get("popularity", 0) < float(self.cfg["min_popularity"]):
                continue
            try:
                r = self._tv(t["id"])
            except requests.RequestException as e:
                log.warning("Sorozat részletek hiba (%s): %s", t.get("id"), e)
                continue
            if r:
                out.append(r)
        return out

    def _tv(self, tmdb_id: int) -> Release | None:
        d = self.c.get(
            f"/tv/{tmdb_id}",
            language=self.cfg["language"],
            append_to_response="watch/providers,credits,external_ids,videos",
        )
        # Csak sorozat- vagy évadpremier számít megjelenésnek (nem minden heti epizód).
        premiere = None
        for s in d.get("seasons", []):
            ad = s.get("air_date")
            if s.get("season_number", 0) > 0 and ad and self.start.isoformat() <= ad <= self.today.isoformat():
                premiere = s
        if not premiere:
            return None
        provs, link = _providers(d.get("watch/providers", {}), self.cfg["watch_region"])
        if not quality.release_types_ok(set(), bool(provs.get("flatrate"))):
            return None
        n = premiere["season_number"]
        label = "Sorozatpremier" if n == 1 else f"{n}. évad premier"
        credits = d.get("credits", {})
        return Release(
            kind="tv",
            tmdb_id=tmdb_id,
            title=d.get("name") or d.get("original_name", ""),
            original_title=d.get("original_name", ""),
            year=_year(premiere.get("air_date")),
            release_date=premiere["air_date"],
            release_label=label,
            overview=(premiere.get("overview") or "").strip() or self._overview("tv", tmdb_id, d),
            poster_url=img(premiere.get("poster_path") or d.get("poster_path")),
            backdrop_url=img(d.get("backdrop_path"), "w780"),
            genres=[g["name"] for g in d.get("genres", [])],
            runtime=(d.get("episode_run_time") or [None])[0],
            directors=[c["name"] for c in d.get("created_by", [])][:2],
            cast=[c["name"] for c in credits.get("cast", [])[:4]],
            providers=provs,
            providers_link=link,
            tmdb_vote=float(d.get("vote_average") or 0),
            tmdb_votes=int(d.get("vote_count") or 0),
            popularity=float(d.get("popularity") or 0),
            imdb_id=(d.get("external_ids") or {}).get("imdb_id"),
            trailer_url=_trailer(d.get("videos")),
            quality=quality.quality_label("tv", provs),
        )
