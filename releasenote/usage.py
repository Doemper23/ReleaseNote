"""Claude API költségnaplózás: tokenhasználat és becsült költség futásonként.

Minden Claude-hívás után `record(resp, fázis)`; a futás végén `finish(app, nap, mód)` kiírja az
összesítést a naplóba, a GitHub Actions futás összefoglalójába, és hozzáfűzi a state/usage.jsonl fájlhoz.
Havi összesítő: `python -m releasenote.usage`.

A költség BECSLÉS a hívás `usage` mezőiből, nem a számla. A hivatalos összeg a Console Usage oldalán van.
"""
from __future__ import annotations

import json
import logging
import os
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

# USD / 1M token: (bemenet, kimenet, gyorsítótárból olvasott bemenet). Gyorsítótár-írás: 1,25 × bemenet.
PRICES: dict[str, tuple[float, float, float]] = {
    "claude-opus-5-5": (4.0, 20.0, 0.20),
    "claude-sonnet-5-5": (2.0, 10.0, 0.10),
    "claude-haiku-5-5": (0.10, 0.50, 0.01),
    "claude-fable-5-2": (8.0, 40.0, 0.20),
}
# Webes keresés díja kérésenként (USD). Becsült érték, ellenőrizd a hivatalos árlistán.
WEB_SEARCH_USD = 0.01
USAGE_FILE = "state/usage.jsonl"


@dataclass
class Call:
    phase: str
    model: str
    input: int
    output: int
    cache_read: int
    cache_write: int
    searches: int

    @property
    def cost(self) -> float | None:
        p = next((v for k, v in PRICES.items() if self.model.startswith(k)), None)
        if p is None:
            return None
        m = 1_000_000
        return (self.input * p[0] + self.output * p[1] + self.cache_read * p[2]
                + self.cache_write * p[0] * 1.25) / m + self.searches * WEB_SEARCH_USD


class Tracker:
    def __init__(self) -> None:
        self.calls: list[Call] = []

    def reset(self) -> None:
        self.calls.clear()

    def record(self, resp: Any, phase: str) -> None:
        """Soha nem dobhat kivételt: a naplózás hibája nem állíthatja meg a futást."""
        try:
            u = resp.usage
            st = getattr(u, "server_tool_use", None)
            self.calls.append(Call(
                phase, str(getattr(resp, "model", "") or ""),
                int(getattr(u, "input_tokens", 0) or 0), int(getattr(u, "output_tokens", 0) or 0),
                int(getattr(u, "cache_read_input_tokens", 0) or 0),
                int(getattr(u, "cache_creation_input_tokens", 0) or 0),
                int(getattr(st, "web_search_requests", 0) or 0) if st else 0))
        except Exception as e:
            log.warning("Költségnaplózás kihagyva: %s", e)

    def by_phase(self) -> dict[str, dict[str, Any]]:
        out: dict[str, dict[str, Any]] = {}
        for c in self.calls:
            d = out.setdefault(c.phase, {"calls": 0, "input": 0, "output": 0, "cache_read": 0, "searches": 0, "cost": 0.0, "unpriced": 0})
            d["calls"] += 1
            d["input"] += c.input + c.cache_write
            d["output"] += c.output
            d["cache_read"] += c.cache_read
            d["searches"] += c.searches
            if c.cost is None:
                d["unpriced"] += 1
            else:
                d["cost"] += c.cost
        return out

    def total(self) -> float:
        return sum(c.cost or 0.0 for c in self.calls)

    def summary_lines(self) -> list[str]:
        lines = []
        for phase, d in self.by_phase().items():
            lines.append(f"{phase}: {d['calls']} hívás · {d['input']:,} bemeneti + {d['cache_read']:,} gyorsítótáras "
                         f"+ {d['output']:,} kimeneti token · {d['searches']} keresés · ~{d['cost']:.3f} $"
                         + (f" ({d['unpriced']} hívás ismeretlen modellár miatt nélkül)" if d["unpriced"] else ""))
        return lines


tracker = Tracker()


def record(resp: Any, phase: str) -> None:
    tracker.record(resp, phase)


def finish(app: str, today: date, mode: str, path: str = USAGE_FILE) -> None:
    """Összesítés: napló + Actions-összefoglaló + jsonl. Üres futásnál (nincs Claude-hívás) nem ír."""
    try:
        if not tracker.calls:
            return
        for line in tracker.summary_lines():
            log.info("Költség · %s", line)
        total = tracker.total()
        log.info("Költség · ÖSSZESEN ~%.3f $ (becslés a tokenhasználatból, nem a számla)", total)
        rec = {"date": today.isoformat(), "app": app, "mode": mode, "cost_usd": round(total, 4),
               "phases": {k: {**v, "cost": round(v["cost"], 4)} for k, v in tracker.by_phase().items()}}
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        summ = os.environ.get("GITHUB_STEP_SUMMARY")
        if summ:
            with open(summ, "a", encoding="utf-8") as f:
                f.write(f"### Claude-költség ({app}, {mode})\n\n" + "\n".join(f"- {l}" for l in tracker.summary_lines())
                        + f"\n\n**Összesen ~{total:.3f} $** (becslés, a hivatalos összeg a Console Usage oldalán van)\n")
    except Exception as e:
        log.warning("Költségösszesítés kihagyva: %s", e)


def monthly_report(path: str = USAGE_FILE) -> str:
    p = Path(path)
    if not p.exists():
        return "Még nincs költségnapló (state/usage.jsonl)."
    agg: dict[tuple[str, str], list[float]] = defaultdict(lambda: [0, 0.0])
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        k = (r["date"][:7], r["app"])
        agg[k][0] += 1
        agg[k][1] += float(r.get("cost_usd") or 0)
    rows = [f"{m}  {app:<12} {n:>3} futás  ~{c:7.2f} $" for (m, app), (n, c) in sorted(agg.items())]
    return "Havi becsült Claude-költség (alkalmazásonként):\n" + "\n".join(rows)


if __name__ == "__main__":
    print(monthly_report(*(sys.argv[1:2])))
