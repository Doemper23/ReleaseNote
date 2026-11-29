from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Release:
    """Egy értékelt megjelenés (film digitális premier vagy sorozat-/évadpremier)."""

    kind: str                      # "movie" | "tv"
    tmdb_id: int
    title: str
    original_title: str
    year: Optional[int]
    release_date: str              # ISO dátum (digitális / streaming premier)
    release_label: str             # pl. "Digitális (VOD) premier", "2. évad premier"
    overview: str = ""
    poster_url: Optional[str] = None
    backdrop_url: Optional[str] = None
    genres: list[str] = field(default_factory=list)
    runtime: Optional[int] = None
    directors: list[str] = field(default_factory=list)
    cast: list[str] = field(default_factory=list)
    providers: dict[str, list[str]] = field(default_factory=dict)  # flatrate/rent/buy -> nevek
    providers_link: Optional[str] = None
    tmdb_vote: float = 0.0
    tmdb_votes: int = 0
    popularity: float = 0.0
    imdb_id: Optional[str] = None
    imdb_rating: Optional[float] = None
    rotten_tomatoes: Optional[int] = None
    metacritic: Optional[int] = None
    trailer_url: Optional[str] = None
    quality: str = ""
    score: float = 0.0
    verdict: str = ""
    verdict_level: int = 0         # 3 = kötelező … 0 = kihagyható / nincs adat
    confident: bool = True

    @property
    def key(self) -> str:
        return f"{self.kind}:{self.tmdb_id}"

    @property
    def tmdb_url(self) -> str:
        return f"https://www.themoviedb.org/{self.kind}/{self.tmdb_id}"

    @property
    def imdb_url(self) -> Optional[str]:
        return f"https://www.imdb.com/title/{self.imdb_id}/" if self.imdb_id else None


@dataclass
class NewsItem:
    source: str
    title: str
    link: str
    published: str = ""
