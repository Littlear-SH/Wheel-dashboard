"""Snapshot provider — serves a saved IBKR positions dump from disk.

This is how the platform shows your REAL portfolio without a live gateway
connection: a JSON snapshot (captured via the IBKR MCP tools, or the live
gateway) is parsed by the shared ibkr_parse classifier. Regenerate the file
with `python -m app.refresh_snapshot` from inside a session that has IBKR
access, or point WHEELDECK_SNAPSHOT at any dump you like.
"""
from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path

from ..domain import Portfolio
from .base import PortfolioProvider
from .ibkr_parse import parse_portfolio
from .trades_parse import held_for, parse_trades

_DATA = Path(__file__).resolve().parent.parent.parent / "data"
_DEFAULT = _DATA / "ibkr_snapshot.json"
_TRADES = _DATA / "ibkr_trades.json"


class SnapshotProvider(PortfolioProvider):
    def __init__(self, path: str | os.PathLike | None = None,
                 trades_path: str | os.PathLike | None = None) -> None:
        self.path = Path(path or os.getenv("WHEELDECK_SNAPSHOT", _DEFAULT))
        self.trades_path = Path(trades_path or os.getenv("WHEELDECK_TRADES", _TRADES))

    def get_portfolio(self) -> Portfolio:
        if not self.path.exists():
            raise FileNotFoundError(
                f"IBKR snapshot not found at {self.path}. Generate one with "
                f"`python -m app.refresh_snapshot` or set WHEELDECK_SNAPSHOT."
            )
        raw = json.loads(self.path.read_text())
        captured_at = raw.get("captured_at")
        pf = parse_portfolio(raw, account_id=raw.get("account_id", "IBKR"),
                             captured_at=captured_at)
        if self.trades_path.exists():
            self._attach_trades(pf, captured_at)
        return pf

    def _attach_trades(self, pf: Portfolio, captured_at: str | None) -> None:
        """Overlay the trade blotter: realized ledger/totals + approximate
        days-held on each short position (used only for reference metrics)."""
        today = dt.date.fromisoformat(captured_at) if captured_at else dt.date.today()
        raw = json.loads(self.trades_path.read_text())
        t = parse_trades(raw, today=today)

        pf.has_trades = True
        pf.ledger = t["ledger"]
        pf.realized_month = t["realized_month"]
        pf.realized_window = t["realized_window"]
        pf.realized_period = t["realized_period"]
        pf.realized_bars = t["realized_bars"]

        open_dates = t["open_dates"]
        for p in pf.positions:
            held = held_for(open_dates, p.ticker, is_short=True, today=today)
            if held is not None and p.dte_left is not None:
                p.held = held
                p.total_dte = held + p.dte_left
                p.held_approx = True
