from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

DEFAULTS: dict[str, Any] = {
    "release_region": "US",
    "watch_region": "HU",
    "language": "hu-HU",
    "lookback_days": 3,
    "include_movies": True,
    "include_tv": True,
    "min_popularity": 5.0,
    "max_pages": 3,
    "min_score_to_include": 0.0,
    "featured_count": 3,
    "max_items": 25,
    "quality": {"min_resolution": 1080, "forbidden_sources": []},
    "rss_feeds": [],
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
    return cfg
