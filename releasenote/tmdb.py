"""Vékony TMDB v3 kliens + a megjelenések összegyűjtése.

Hitelesítés: TMDB_READ_TOKEN (v4 "API Read Access Token", ajánlott) vagy TMDB_API_KEY.
"""
from __future__ import annotations

import logging
import os
import re
from datetime import date, timedelta
from typing import Any, Iterable

import requests

from . import quality
from . import regions as regions_mod
from .models import Release

log = logging.getLogger(__name__)

API = "https://api.themoviedb.org/3"
IMG = "https://image.tmdb.org/t/p"


class TMDBAuthError(RuntimeError):
    pass


class TMDB:
    """A TMDB kétféle kulcsot ad: v4 "API Read Access Token" (hosszú, eyJ…-vel kezdődő JWT)
    és v3 "API Key" (32 hexa karakter). Bármelyiket elfogadjuk bármelyik változóban."""

    def __init__(self, token: str | None = None, api_key: str | None = None, session: requests.Session | None = None):
        cands = [x.strip() for x in (token, api_key, os.environ.get("TMDB_READ_TOKEN"), os.environ.get("TMDB_API_KEY")) if x and x.strip()]
        if not cands:
            raise RuntimeError("Hiányzik a TMDB_READ_TOKEN vagy TMDB_API_KEY környezeti változó.")
        key = cands[0]
        self.token = key if not re.fullmatch(r"[0-9a-fA-F]{32}", key) else None
        self.api_key = key if self.token is None else None
        self.s = session or requests.Session()
        if self.token:
            self.s.headers["Authorization"] = f"Bearer {self.token}"
        self.s.headers["Accept"] = "application/json"

    def get(self, path: str, **params: Any) -> dict[str, Any]:
        if self.api_key:
            params["api_key"] = self.api_key
        r = self.s.get(f"{API}{path}", params=params, timeout=30)
        if r.status_code == 401:
            kind = "v4 read token" if self.token else "v3 API key"
            raise TMDBAuthError(
                f"A TMDB elutasította a kulcsot (401, {kind} formátumként használva). Ellenőrizd a TMDB "
                "read tokent az admin felületen: themoviedb.org → Settings → API → 'API Read Access Token'.")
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
        """Digitális (VOD) filmpremierek az összes figyelt régióból (USA, Európa, Ázsia)."""
        intl_min = float(self.cfg["min_popularity_international"])
        main_min = float(self.cfg["min_popularity"])
        candidates: dict[int, float] = {}
        failures = 0
        for region in self.cfg["release_regions"]:
            params = {
                "region": region,
                "with_release_type": "4",  # 4 = Digital
                "release_date.gte": self.start.isoformat(),
                "release_date.lte": self.today.isoformat(),
                "sort_by": "popularity.desc",
                "include_adult": "false",
                "language": self.cfg["language"],
            }
            try:
                for m in self._discover("/discover/movie", params):
                    # Nem angol nyelvű filmeknél alacsonyabb népszerűségi küszöb,
                    # különben a hollywoodi címek mindent kiszorítanának.
                    limit = main_min if m.get("original_language") == "en" else intl_min
                    if m.get("popularity", 0) >= limit:
                        candidates[m["id"]] = max(candidates.get(m["id"], 0), m.get("popularity", 0))
            except requests.RequestException as e:
                failures += 1
                log.warning("Discover hiba (%s): %s", region, e)
        if failures and failures == len(self.cfg["release_regions"]):
            raise RuntimeError("A TMDB egyik régióra sem válaszolt – a gyűjtés sikertelen.")
        log.info("TMDB: %d jelölt film %d régióból.", len(candidates), len(self.cfg["release_regions"]))
        out: list[Release] = []
        for tmdb_id in candidates:
            try:
                r = self._movie(tmdb_id)
            except requests.RequestException as e:
                log.warning("Film részletek hiba (%s): %s", tmdb_id, e)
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
        regions = set(self.cfg["release_regions"])
        lo, hi = self.start.isoformat(), self.today.isoformat()
        types: set[int] = set()
        digital: list[tuple[str, str]] = []  # (dátum, ország) az időablakban
        for rr in d.get("release_dates", {}).get("results", []):
            cc = rr.get("iso_3166_1")
            if cc not in regions:
                continue
            for x in rr.get("release_dates", []):
                t = int(x.get("type", 0))
                types.add(t)
                day = (x.get("release_date") or "")[:10]
                if t == quality.TMDB_DIGITAL and lo <= day <= hi:
                    digital.append((day, cc))
        provs, link = _providers(d.get("watch/providers", {}), self.cfg["watch_region"])
        if not quality.release_types_ok(types, bool(provs.get("flatrate"))):
            log.info("Kizárva (nincs hivatalos digitális forrás): %s", d.get("title"))
            return None
        if not digital:
            return None
        digital.sort()
        digital_date = digital[0][0]
        digital_regions = sorted({cc for day, cc in digital})
        countries = [c.get("iso_3166_1") for c in d.get("production_countries", []) if c.get("iso_3166_1")]
        lang = d.get("original_language", "")
        credits = d.get("credits", {})
        return Release(
            kind="movie",
            tmdb_id=tmdb_id,
            title=d.get("title") or d.get("original_title", ""),
            original_title=d.get("original_title", ""),
            year=_year(d.get("release_date")),
            release_date=digital_date,
            release_label="Digitális (VOD) premier",
            release_regions=digital_regions,
            original_language=lang,
            countries=countries,
            origin=regions_mod.origin_group(lang, countries),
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
