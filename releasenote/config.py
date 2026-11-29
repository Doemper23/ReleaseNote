from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from .platforms import DEFAULT_PLATFORMS

DEFAULTS: dict[str, Any] = {
    "release_regions": ["US"],
    "watch_region": "HU",
    "language": "hu-HU",
    "lookback_days": 5,
    "platforms": DEFAULT_PLATFORMS,
    "verdicts": {"must": 7.5, "recommended": 6.8, "watchable": 6.0},
    "min_popularity": 5.0,
    "min_popularity_international": 1.5,
    "max_pages": 3,
    "min_score_to_include": 0.0,
    "featured_count": 3,
    "max_items": 30,
    "max_per_origin": 12,
    "quality": {"min_resolution": 1080, "forbidden_sources": []},
    "rss_feeds": [],
    "physical": {"enabled": True, "lookback_days": 3, "eu_only": False, "max_items": 20, "feeds": []},
    "send_when_empty": False,
    "editorial": {"enabled": True, "model": "claude-opus-5-5"},
}


def load_config(path: str | Path = "config.yaml") -> dict[str, Any]:
    cfg = {k: (v.copy() if isinstance(v, dict) else v) for k, v in DEFAULTS.items()}
    p = Path(path)
    if p.exists():
        data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        for k, v in data.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            elif v is not None:
                cfg[k] = v
    # Biztonsági háló: a YAML a csupasz NO-t False-nak olvassa (Norvégia), ezt visszaalakítjuk.
    cfg["release_regions"] = ["NO" if r is False else str(r).upper() for r in cfg["release_regions"]]
    return cfg
