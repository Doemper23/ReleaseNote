"""Nagy nemzetközi platformok – a levél filmjei csak ezek valamelyikén jelenhetnek meg először.

A TMDB/JustWatch szolgáltatónevek eltérő írásmódúak ("Paramount+", "Paramount Plus", "Disney+",
"Netflix basic with Ads", "Max Amazon Channel"), ezért a névből szó-sorozat alapján illesztünk.
"""
from __future__ import annotations

import re
from typing import Any

DEFAULT_PLATFORMS = [
    "Netflix", "Amazon Prime Video", "Prime Video", "Amazon Video", "Apple TV", "Max", "HBO Max",
    "SkyShowtime", "Paramount Plus", "Disney Plus", "Hulu", "Peacock", "MUBI",
    "Google Play Movies", "YouTube", "Rakuten TV", "Sky Store", "Canal Plus",
]

KINDS = ("flatrate", "free", "ads", "rent", "buy")
KIND_HU = {"flatrate": "előfizetéssel", "free": "ingyen", "ads": "reklámmal", "rent": "bérlés", "buy": "vásárlás"}


def tokens(name: str) -> list[str]:
    return re.findall(r"[^\W_]+", name.lower().replace("+", " plus "))


def _compile(allowed: list[str]) -> list[list[str]]:
    return [t for t in (tokens(a) for a in allowed) if t]


def is_major(name: str, allowed: list[str]) -> bool:
    toks = tokens(name)
    for pat in _compile(allowed):
        n = len(pat)
        if any(toks[i:i + n] == pat for i in range(len(toks) - n + 1)):
            return True
    return False


def collect(results: dict[str, Any], countries: list[str], allowed: list[str],
            fallback_any: bool = True) -> dict[str, list[str]]:
    """A megadott országok szolgáltatói közül a nagy platformok: név -> [flatrate, rent, …].

    Ha az országokhoz egyáltalán nincs szolgáltatóadat (a TMDB még nem töltötte fel), és
    `fallback_any` igaz, az összes ország adatát használjuk.
    """
    use = [c for c in countries if c in results]
    if not use and fallback_any:
        use = list(results)
    out: dict[str, list[str]] = {}
    for kind in KINDS:
        for cc in use:
            for p in sorted(results[cc].get(kind, []), key=lambda p: p.get("display_priority", 99)):
                name = p.get("provider_name", "")
                if name and is_major(name, allowed):
                    kinds = out.setdefault(name, [])
                    if kind not in kinds:
                        kinds.append(kind)
    return out
