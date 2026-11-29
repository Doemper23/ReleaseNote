"""Már elküldött címek nyilvántartása, hogy egy megjelenés csak egyszer szerepeljen."""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

KEEP_DAYS = 90


class SeenStore:
    def __init__(self, path: str | Path = "state/seen.json"):
        self.path = Path(path)
        self.data: dict[str, str] = {}
        if self.path.exists():
            self.data = json.loads(self.path.read_text(encoding="utf-8") or "{}")

    def __contains__(self, key: str) -> bool:
        return key in self.data

    def add(self, key: str, day: date) -> None:
        self.data[key] = day.isoformat()

    def save(self, today: date) -> None:
        cutoff = (today - timedelta(days=KEEP_DAYS)).isoformat()
        self.data = {k: v for k, v in sorted(self.data.items()) if v >= cutoff}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
