"""Snapshot provider — serves a saved IBKR positions dump from disk.

This is how the platform shows your REAL portfolio without a live gateway
connection: a JSON snapshot (captured via the IBKR MCP tools, or the live
gateway) is parsed by the shared ibkr_parse classifier. Regenerate the file
with `python -m app.refresh_snapshot` from inside a session that has IBKR
access, or point WHEELDECK_SNAPSHOT at any dump you like.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from ..domain import Portfolio
from .base import PortfolioProvider
from .ibkr_parse import parse_portfolio

_DEFAULT = Path(__file__).resolve().parent.parent.parent / "data" / "ibkr_snapshot.json"


class SnapshotProvider(PortfolioProvider):
    def __init__(self, path: str | os.PathLike | None = None) -> None:
        self.path = Path(path or os.getenv("WHEELDECK_SNAPSHOT", _DEFAULT))

    def get_portfolio(self) -> Portfolio:
        if not self.path.exists():
            raise FileNotFoundError(
                f"IBKR snapshot not found at {self.path}. Generate one with "
                f"`python -m app.refresh_snapshot` or set WHEELDECK_SNAPSHOT."
            )
        raw = json.loads(self.path.read_text())
        return parse_portfolio(
            raw,
            account_id=raw.get("account_id", "IBKR"),
            captured_at=raw.get("captured_at"),
        )
