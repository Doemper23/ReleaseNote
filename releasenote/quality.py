"""Minőségi kapu.

Két szinten működik:
1. TMDB-megjelenéseknél: csak hivatalos digitális (TMDB release type 4) vagy
   streaming (flatrate szolgáltató) megjelenés mehet át. A csak moziban futó
   címek (type 1–3) kiesnek – ezek azok, amelyekből CAM/TS "verzió" kering.
   Hivatalos VOD/streaming forrás a gyakorlatban WEB-DL, 1080p vagy 4K.
2. Szöveges tételeknél (RSS hírek, kiadási megjegyzések): kulcsszó-alapú szűrés,
   ami a CAM/TS/TELESYNC/SCREENER és 1080p alatti felbontás jelöléseit dobja.
"""
from __future__ import annotations

import re

DEFAULT_FORBIDDEN = [
    "CAM", "HDCAM", "CAMRIP", "TS", "HDTS", "TELESYNC", "TC", "TELECINE",
    "SCR", "DVDSCR", "SCREENER", "WORKPRINT", "R5",
]

_RES_RE = re.compile(r"(?<![0-9])(2160|1440|1080|720|576|480|360)[pi]\b", re.I)
_K_RE = re.compile(r"\b(4K|UHD)\b", re.I)
_SD_RE = re.compile(r"\b(SD|SDTV|DVDRIP|XVID)\b", re.I)

TMDB_DIGITAL = 4


def _forbidden_regex(words: list[str]) -> re.Pattern[str]:
    alts = "|".join(re.escape(w) for w in sorted(set(words), key=len, reverse=True))
    # szóhatár a release-név szeparátorokra (. _ - szóköz) is
    return re.compile(rf"(?<![A-Za-z0-9])({alts})(?![A-Za-z0-9])", re.I)


def detect_resolution(text: str) -> int | None:
    if _K_RE.search(text):
        return 2160
    m = _RES_RE.search(text)
    if m:
        return int(m.group(1))
    if _SD_RE.search(text):
        return 480
    return None


def text_passes(text: str, min_resolution: int = 1080, forbidden: list[str] | None = None) -> bool:
    """True, ha a szöveg nem utal tiltott forrásra és nem jelez 1080p alatti felbontást.

    Felbontás-jelölés nélküli szöveg (pl. sima hírcím) átmegy.
    """
    if _forbidden_regex(forbidden or DEFAULT_FORBIDDEN).search(text):
        return False
    res = detect_resolution(text)
    return res is None or res >= min_resolution


def release_types_ok(release_types: set[int], has_streaming_provider: bool) -> bool:
    """Hivatalos digitális/streaming megjelenés-e."""
    return TMDB_DIGITAL in release_types or has_streaming_provider


def quality_label(kind: str, platforms: dict[str, list[str]]) -> str:
    streaming = any(k in ("flatrate", "free", "ads") for kinds in platforms.values() for k in kinds)
    if streaming:
        return "Hivatalos streaming · HD/4K (1080p+)"
    return "Hivatalos digitális (WEB) · HD/4K (1080p+)"
