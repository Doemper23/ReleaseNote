from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Release:
    """Egy értékelt digitális (VOD) filmpremier."""

    kind: str                      # mindig "movie" (sorozatokat nem figyelünk)
    tmdb_id: int
    original_title: str
    year: Optional[int]
    release_date: str              # ISO dátum (digitális / streaming premier)
    release_label: str             # "Digitális (VOD) premier"
    release_regions: list[str] = field(default_factory=list)  # ahol az ablakban digitálisan megjelent
    original_language: str = ""
    countries: list[str] = field(default_factory=list)
    origin: str = "english"        # english | europe | asia | other
    hu_title: str = ""             # magyar cím (TMDB fordítás), ha van
    en_title: str = ""             # angol cím (TMDB fordítás), ha van
    platforms: dict[str, list[str]] = field(default_factory=dict)  # nagy platform -> [flatrate/rent/buy…]
    letterboxd: Optional[float] = None      # 0–5
    rt_audience: Optional[int] = None       # 0–100
    rating_bars: list[dict] = field(default_factory=list)
    score_sources: int = 0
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
    def title(self) -> str:
        """Elsődleges cím: az eredeti cím."""
        return self.original_title

    @property
    def subtitle(self) -> tuple[str, str]:
        """Második sor: magyar cím; ha nincs, az angol (ha az eredeti nem angol). -> (szöveg, "hu"|"en"|"")"""
        orig = self.original_title.strip().casefold()
        if self.hu_title.strip() and self.hu_title.strip().casefold() != orig:
            return self.hu_title.strip(), "hu"
        if self.original_language != "en" and self.en_title.strip() and self.en_title.strip().casefold() != orig:
            return self.en_title.strip(), "en"
        return "", ""

    @property
    def display_title(self) -> str:
        """Szöveges összefoglalókhoz (tárgy, vezércikk): magyar cím, különben eredeti."""
        return self.hu_title.strip() or self.original_title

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
