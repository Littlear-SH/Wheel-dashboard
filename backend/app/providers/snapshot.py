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

from ..domain import CorporateEvent, Portfolio
from .base import PortfolioProvider
from .ibkr_parse import parse_portfolio
from .trades_parse import held_for, parse_trades

_DATA = Path(__file__).resolve().parent.parent.parent / "data"
_DEFAULT = _DATA / "ibkr_snapshot.json"
_TRADES = _DATA / "ibkr_trades.json"
_MARKET = _DATA / "ibkr_market.json"


class SnapshotProvider(PortfolioProvider):
    def __init__(self, path: str | os.PathLike | None = None,
                 trades_path: str | os.PathLike | None = None,
                 market_path: str | os.PathLike | None = None,
                 all_intraday: bool = False) -> None:
        self.path = Path(path or os.getenv("WHEELDECK_SNAPSHOT", _DEFAULT))
        self.trades_path = Path(trades_path or os.getenv("WHEELDECK_TRADES", _TRADES))
        self.market_path = Path(market_path or os.getenv("WHEELDECK_MARKET", _MARKET))
        # True when this points at the DEDICATED intraday sub-account snapshot:
        # every position/trade in it counts as intraday, no symbol whitelist.
        self.all_intraday = all_intraday

    def get_portfolio(self) -> Portfolio:
        if not self.path.exists():
            raise FileNotFoundError(
                f"IBKR snapshot not found at {self.path}. Generate one with "
                f"`python -m app.refresh_snapshot` or set WHEELDECK_SNAPSHOT."
            )
        raw = json.loads(self.path.read_text())
        captured_at = raw.get("captured_at")
        pf = parse_portfolio(raw, account_id=raw.get("account_id", "IBKR"),
                             captured_at=captured_at, all_intraday=self.all_intraday)
        if self.trades_path.exists():
            self._attach_trades(pf, captured_at)
        if self.market_path.exists():
            self._attach_market(pf)
        return pf

    def _attach_market(self, pf: Portfolio) -> None:
        """Load per-underlying spot/IV and compute each option leg's delta
        (Black-Scholes) so the Δ column and the Greeks strip show real values."""
        from ..greeks import bs_greeks  # local import; greeks needs no extra deps

        raw = json.loads(self.market_path.read_text())
        pf.market = raw.get("underlyings", {})
        pf.greeks_available = bool(pf.market)

        # earnings / ex-div dates ride along in the market file → event badges
        # (⚡Nd on the position row, red when it lands before the leg's expiry)
        today = dt.date.today()
        for sym, md in pf.market.items():
            ev = CorporateEvent()
            if md.get("earnings"):
                try:
                    ev.earnings_in = (dt.date.fromisoformat(md["earnings"]) - today).days
                except ValueError:
                    pass
            if md.get("exdiv"):
                try:
                    ev.exdiv_in = (dt.date.fromisoformat(md["exdiv"]) - today).days
                    ev.dividend = md.get("dividend")
                except ValueError:
                    pass
            if ev.earnings_in is not None or ev.exdiv_in is not None:
                pf.events[sym] = ev
        for p in pf.positions:
            md = pf.market.get(p.ticker)
            if md and p.dte_left is not None:
                g = bs_greeks(md["spot"], p.strike, p.dte_left, md["iv"], p.kind == "CALL")
                if g:
                    p.delta = abs(g["delta"])  # show magnitude for short legs
                    # position theta $/day: short leg (−contracts) collects theta
                    p.theta = g["theta"] * 100 * (-p.contracts)
        for l in pf.leaps:
            md = pf.market.get(l.ticker)
            if md:
                g = bs_greeks(md["spot"], l.strike, l.dte, md["iv"], True)
                if g:
                    l.delta = g["delta"]

    def _attach_trades(self, pf: Portfolio, captured_at: str | None) -> None:
        """Overlay the trade blotter: realized ledger/totals + approximate
        days-held on each short position (used only for reference metrics)."""
        from ..config import settings

        today = dt.date.fromisoformat(captured_at) if captured_at else dt.date.today()
        raw = json.loads(self.trades_path.read_text())
        pf.trades = raw.get("trades", [])  # full blotter for the Intraday deck
        # wheel realized/ledger excludes intraday/hedge instruments (SPX/SPY/QQQ);
        # not applicable when this whole account IS the intraday account — there,
        # every trade belongs on the Intraday deck regardless of symbol.
        exclude = frozenset() if self.all_intraday else settings.intraday_symbols
        t = parse_trades(raw, today=today, exclude_symbols=exclude,
                         since=settings.realized_since)

        pf.has_trades = True
        pf.ledger = t["ledger"]
        pf.realized_month = t["realized_month"]
        pf.realized_window = t["realized_window"]
        pf.realized_period = t["realized_period"]
        pf.realized_bars = t["realized_bars"]

        # attribute covered-call premium per name to the stock lot's cost basis
        # (收租 → lowers 有效成本). Only realized CALL premium counts here —
        # short-put P&L is separate income, not a covered-call on these shares.
        # Fall back to total realized when trades carry no put/call tag.
        calls_by_sym = t.get("realized_calls_by_symbol", {})
        by_sym = t.get("realized_by_symbol", {})
        src = calls_by_sym if calls_by_sym else by_sym
        # a symbol held as several lots splits the premium pro-rata by shares —
        # assigning the FULL amount to each lot would double-count the rent
        shares_by_sym: dict[str, float] = {}
        for lot in pf.lots:
            shares_by_sym[lot.ticker] = shares_by_sym.get(lot.ticker, 0.0) + lot.shares
        for lot in pf.lots:
            prem = src.get(lot.ticker, 0.0)
            total_sh = shares_by_sym.get(lot.ticker, 0.0)
            if prem > 0 and total_sh > 0:
                lot.collected = prem * (lot.shares / total_sh)

        open_dates = t["open_dates"]
        for p in pf.positions:
            if p.held is not None:  # exact held already set (e.g. from Flex)
                continue
            held = held_for(open_dates, p.ticker, is_short=True, today=today)
            if held is not None and p.dte_left is not None:
                p.held = held
                p.total_dte = held + p.dte_left
                p.held_approx = True
