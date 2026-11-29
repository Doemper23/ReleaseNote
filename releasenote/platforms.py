"""Nagy nemzetközi platformok – a levél filmjei csak ezek valamelyikén jelenhetnek meg először.

A TMDB/JustWatch szolgáltatónevek eltérő írásmódúak ("Paramount+", "Paramount Plus", "Disney+",
"Netflix basic with Ads", "Max Amazon Channel"), ezért a névből szó-sorozat alapján illesztünk.
"""
from __future__ import annotations

import re
from typing import Any

DEFAULT_PLATFORMS = [
    "Netflix", "Amazon Prime Video", "Prime Video", "Amazon Video", "Apple TV", "Max", "HBO Max",
    "SkyShowtime", "Paramount+", "Disney+", "Hulu", "Peacock", "MUBI",
    "Google Play Movies", "YouTube", "Rakuten TV", "Sky Store", "Canal+",
]

KINDS = ("flatrate", "free", "ads", "rent", "buy")
KIND_HU = {"flatrate": "előfizetéssel", "free": "ingyen", "ads": "reklámmal", "rent": "bérlés", "buy": "vásárlás"}


def tokens(name: str) -> list[str]:
    return re.findall(r"[^\W_]+", name.lower().replace("+", " plus "))


def _compile(allowed: list[str]) -> list[list[str]]:
    return [t for t in (tokens(a) for a in allowed) if t]


def match(name: str, allowed: list[str]) -> str | None:
    """A platform megjelenítendő neve (a listából), ha a szolgáltatónév ezzel KEZDŐDIK.

    Kezdő illesztés, hogy a "Premiere Max" (francia csatorna) ne számítson "Max"-nak, miközben a
    "Netflix Standard with Ads", "Apple TV Store", "Max Amazon Channel" igen. A leghosszabb találat nyer.
    """
    toks = tokens(name)
    best = None
    for label in allowed:
        pat = tokens(label)
        if pat and toks[:len(pat)] == pat and (best is None or len(pat) > len(tokens(best))):
            best = label
    return best


def is_major(name: str, allowed: list[str]) -> bool:
    return match(name, allowed) is not None


def collect(results: dict[str, Any], countries: list[str], allowed: list[str],
            fallback_any: bool = True) -> dict[str, list[str]]:
    """A megadott országok szolgáltatói közül a nagy platformok: tiszta név -> [flatrate, rent, …].

    A változatok egy névre olvadnak ("Netflix Standard with Ads" -> "Netflix"). Ha az országokhoz
    egyáltalán nincs szolgáltatóadat, és `fallback_any` igaz, az összes ország adatát használjuk.
    """
    use = [c for c in countries if c in results]
    if not use and fallback_any:
        use = list(results)
    out: dict[str, list[str]] = {}
    for kind in KINDS:
        for cc in use:
            for p in sorted(results[cc].get(kind, []), key=lambda p: p.get("display_priority", 99)):
                label = match(p.get("provider_name", ""), allowed)
                if label:
                    kinds = out.setdefault(label, [])
                    if kind not in kinds:
                        kinds.append(kind)
    return out
