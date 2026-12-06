from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urlparse

CATEGORIES = {
    "medicine": "Orvostudomány",
    "global_health": "Globális egészség",
    "science": "Tudomány és technológia",
    "environment": "Környezet és klíma",
    "society": "Társadalom és fejlődés",
}

EVIDENCE_HU = {
    "peer_reviewed_study": "Lektorált tanulmány",
    "clinical_trial_result": "Klinikai vizsgálat eredménye",
    "regulatory_approval": "Hatósági engedély",
    "official_statistics": "Hivatalos adat",
    "completed_project": "Megvalósult projekt",
    "other": "Egyéb hivatalos forrás",
}

STATUS_HU = {
    "verified": "Ellenőrizve",
    "partly": "Részben ellenőrizve",
    "unchecked": "Elsődleges forrás, AI-ellenőrzés nélkül",
}


def norm_title(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


def domain(url: str) -> str:
    host = (urlparse(url or "").hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


@dataclass
class Candidate:
    id: int
    source: str
    tier: str          # primary | journal | science_news | good_news
    title: str
    summary: str
    link: str
    published: str     # ISO dátum
    score: float = 0.0

    @property
    def key(self) -> str:
        return "gn:" + norm_title(self.title)[:120]


@dataclass
class GoodNews:
    candidates: list[Candidate]
    category: str
    headline: str
    summary: str
    why_good: str
    evidence_type: str = "other"
    human_evidence: bool = True
    importance: int = 3
    search_hint: str = ""
    status: str = "unchecked"
    primary_url: str = ""
    primary_name: str = ""
    independent_url: str = ""
    independent_name: str = ""
    caveat: str = ""
    sources_extra: list[tuple[str, str]] = field(default_factory=list)

    @property
    def lead(self) -> Candidate:
        return self.candidates[0]

    @property
    def keys(self) -> list[str]:
        return [c.key for c in self.candidates]

    @property
    def category_hu(self) -> str:
        return CATEGORIES.get(self.category, "Egyéb")

    @property
    def evidence_hu(self) -> str:
        return EVIDENCE_HU.get(self.evidence_type, EVIDENCE_HU["other"])

    @property
    def status_hu(self) -> str:
        return STATUS_HU.get(self.status, self.status)

    @property
    def source_links(self) -> list[tuple[str, str]]:
        """(név, url) párok, ismétlés nélkül: elsődleges, független, majd a hírforrások."""
        out: list[tuple[str, str]] = []
        seen: set[str] = set()
        pairs = [(self.primary_name or "Elsődleges forrás", self.primary_url),
                 (self.independent_name or "Független forrás", self.independent_url),
                 *[(c.source, c.link) for c in self.candidates], *self.sources_extra]
        for name, url in pairs:
            if url and url not in seen:
                seen.add(url)
                out.append((name, url))
        return out
