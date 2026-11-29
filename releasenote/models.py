from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Release:
    """Egy értékelt megjelenés (film digitális premier vagy sorozat-/évadpremier)."""

    kind: str                      # mindig "movie" (sorozatokat nem figyelünk)
    tmdb_id: int
    title: str
    original_title: str
    year: Optional[int]
    release_date: str              # ISO dátum (digitális / streaming premier)
    release_label: str             # "Digitális (VOD) premier"
    release_regions: list[str] = field(default_factory=list)  # ahol az ablakban digitálisan megjelent
    original_language: str = ""
    countries: list[str] = field(default_factory=list)
    origin: str = "english"        # english | europe | asia | other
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


@dataclass
class PhysicalItem:
    """Fizikai kiadás (4K UHD, 4K steelbook, Blu-ray/4K gyűjtői kiadás)."""

    source: str
    title: str
    link: str
    category: str                  # "4K Steelbook" | "4K UHD" | "Gyűjtemény / box set"
    eu_status: str                 # "eu" | "import" | "unknown"
    published: str = ""
    image_url: Optional[str] = None
    summary: str = ""

    @property
    def key(self) -> str:
        return f"physical:{self.link or self.title}"
