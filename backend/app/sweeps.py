"""Confirmed profit sweeps — a tiny append log of cash actually moved from the
intraday account into the wheel account.

Sweeps can't be detected reliably from the Flex activity report (an internal
cash transfer between accounts), so they're confirmed manually:

    python -m app.confirm_sweep --amount 10000        # record a $10k transfer
    python -m app.confirm_sweep                        # record the suggested amount

Each entry is a JSON line at data/sweeps.jsonl (git-ignored — it derives from
your real account). The high-water baseline is stored on each entry so the
ratchet survives restarts: after a withdrawal the baseline rises to the
post-withdrawal balance, and only profit above it is eligible next time.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

_DEFAULT = Path(__file__).resolve().parent.parent / "data" / "sweeps.jsonl"


def _path() -> Path:
    return Path(os.getenv("WHEELDECK_SWEEPS", _DEFAULT))


def load(path: Optional[Path] = None) -> list[dict]:
    p = path or _path()
    if not p.exists():
        return []
    rows: list[dict] = []
    for line in p.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    rows.sort(key=lambda d: d.get("date", ""))
    return rows


def pop_last(path: Optional[Path] = None) -> Optional[dict]:
    """Remove the most recent sweep (undo). Returns the removed entry, or None
    when the log is empty. The baseline naturally falls back to the previous
    entry's baseline_after (or the principal when none remain)."""
    p = path or _path()
    rows = load(p)
    if not rows:
        return None
    removed = rows.pop()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("".join(json.dumps(d, ensure_ascii=False) + "\n" for d in rows))
    return removed


def append(date: str, amount: float, account_before: float,
           baseline_after: float, note: str = "", path: Optional[Path] = None) -> list[dict]:
    """Append one confirmed sweep and persist. Returns the full log."""
    p = path or _path()
    rows = load(p)
    rows.append({
        "date": date, "amount": round(amount, 2),
        "account_before": round(account_before, 2),
        "baseline_after": round(baseline_after, 2),
        "note": note,
    })
    rows.sort(key=lambda d: d.get("date", ""))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(json.dumps(d, ensure_ascii=False) for d in rows) + "\n")
    return rows
