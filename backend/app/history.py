"""Snapshot history — a tiny append/upsert time-series so the equity curve and
premium trend grow going forward.

Every dashboard build records one point per calendar day (upsert: the latest
read that day overwrites the day's point, so intraday refreshes keep the value
current). Stored as JSON lines at data/history.jsonl (git-ignored — it derives
from your real account). This is the "track current positions and future flows"
mechanism: with one point it shows a placeholder, and it fills in as days pass.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

_DEFAULT = Path(__file__).resolve().parent.parent / "data" / "history.jsonl"
_MAX_POINTS = 400  # ~annual daily history; plenty for the curve


def _path() -> Path:
    return Path(os.getenv("WHEELDECK_HISTORY", _DEFAULT))


def load(path: Optional[Path] = None) -> list[dict]:
    p = path or _path()
    if not p.exists():
        return []
    points: list[dict] = []
    for line in p.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            points.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    points.sort(key=lambda d: d.get("date", ""))
    return points


def record(date: str, nlv: float, premium: float, realized: Optional[float] = None,
           path: Optional[Path] = None) -> list[dict]:
    """Upsert today's point (by date) and persist. Returns the full series.

    `premium` is the in-place (unrealized) premium on open legs; `realized` is
    the cumulative realized premium to date (from the blotter) when available —
    the equity curve plots the latter so it reads as premium actually banked.

    Skips the write when the day's point is already present and unchanged, so
    repeated page loads don't churn the file.
    """
    p = path or _path()
    points = load(p)
    new = {"date": date, "nlv": round(nlv, 2), "prem": round(premium, 2)}
    if realized is not None:
        new["realized"] = round(realized, 2)

    idx = next((i for i, d in enumerate(points) if d.get("date") == date), None)
    if idx is not None:
        if points[idx] == new:
            return points
        points[idx] = new
    else:
        points.append(new)

    points.sort(key=lambda d: d.get("date", ""))
    points = points[-_MAX_POINTS:]
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(json.dumps(d, ensure_ascii=False) for d in points) + "\n")
    return points
