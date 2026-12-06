from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

DEFAULTS: dict[str, Any] = {
    "lookback_days": 8,
    "max_candidates": 120,
    "max_shortlist": 14,
    "max_items": 10,
    "require_independent": True,
    "accept_partly": False,
    "send_when_empty": True,
    "feeds": [],
    "ai": {"enabled": True, "model": "claude-opus-5-5", "effort": "medium",
           "verify_effort": "medium", "max_searches": 5},
    "fallback": {"min_score": 2.0, "tiers": ["primary", "journal"], "max_items": 8},
}


def load_config(path: str | Path = "goodnews.yaml") -> dict[str, Any]:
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
