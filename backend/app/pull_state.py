"""Pull state — what actually happened on the last data refresh, per account.

The snapshot files alone can't answer "is what I'm looking at current?": a pull
that fails, or that returns a statement missing an account, leaves the previous
snapshot in place — which then looks perfectly fresh. (A pull that wrote an
EMPTY snapshot looked fresh too, until that was guarded.) So every refresh
records its own outcome here, and the dashboard surfaces it.

Stored at data/pull_state.json:

    {"U16178932": {"at": "2026-07-31T12:00:03", "ok": true,
                   "statementDate": "2026-07-30", "positions": 45, "error": ""}}
"""
from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path
from typing import Any, Optional

_DEFAULT = Path(__file__).resolve().parent.parent / "data" / "pull_state.json"


def _path() -> Path:
    return Path(os.getenv("WHEELDECK_PULL_STATE", _DEFAULT))


def load(path: Optional[Path] = None) -> dict[str, dict[str, Any]]:
    p = path or _path()
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text())
    except (json.JSONDecodeError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def record(account: str, ok: bool, statement_date: str = "", positions: int = 0,
           error: str = "", path: Optional[Path] = None) -> None:
    """Record one account's refresh outcome. A failure keeps the previous
    success timestamp under `lastOk` so the UI can say how stale the data is."""
    p = path or _path()
    state = load(p)
    prev = state.get(account, {})
    now = dt.datetime.now().replace(microsecond=0).isoformat()
    entry: dict[str, Any] = {
        "at": now,
        "ok": ok,
        "statementDate": statement_date or prev.get("statementDate", ""),
        "positions": positions if ok else prev.get("positions", 0),
        "error": "" if ok else error,
        "lastOk": now if ok else prev.get("lastOk", ""),
    }
    state[account] = entry
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(state, ensure_ascii=False, indent=1))
