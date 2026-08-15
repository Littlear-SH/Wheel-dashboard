"""Parse an IBKR trade blotter into realized-premium flows + approximate open
dates for current positions.

Important limitation: the blotter carries only `symbol` (no strike/expiry), so a
trade can't be matched to a specific option contract. We therefore:
  - build the realized-premium ledger aggregated by (date, symbol) — solid, this
    is real closed-trade P&L;
  - sum realized P&L for the current month and the whole window (real);
  - approximate each current position's OPEN DATE as the most recent
    opening trade (realized_pnl == 0) for that symbol on the matching side
    (SELL opens a short, BUY opens a long). This is flagged approximate and only
    used to fill days-held / annualized / efficiency for reference.

Opens vs closes: an opening fill realizes no P&L (realized_pnl == 0); a closing
fill does (realized_pnl != 0).
"""
from __future__ import annotations

import datetime as dt
from collections import defaultdict
from typing import Any, Optional

from ..domain import LedgerEntry

_LEDGER_MAX = 40  # most recent aggregated rows to show


def _date(trade_time: str) -> str:
    return (trade_time or "")[:10]


def parse_trades(raw: dict[str, Any], today: Optional[dt.date] = None,
                 exclude_symbols: Optional[frozenset] = None,
                 since: Optional[str] = None) -> dict[str, Any]:
    today = today or dt.date.today()
    exclude_symbols = exclude_symbols or frozenset()
    since = since or ""  # "YYYY-MM-DD" — count realized only on/after this date
    trades = [t for t in raw.get("trades", [])
              if (t.get("symbol") or "").upper() not in exclude_symbols]
    period = {"DAYS_30": "近 30 天", "DAYS_90": "近 90 天", "DAYS_60": "近 60 天",
              "DAYS_7": "近 7 天", "YEAR_TO_DATE": "年初至今",
              "MONTH_TO_DATE": "本月至今"}.get(raw.get("period", ""), raw.get("period", ""))

    # ---- realized premium, aggregated by symbol (每个标的 · 权利金收取) ----
    agg: dict[str, dict[str, float]] = defaultdict(
        lambda: {"pnl": 0.0, "legs": 0, "last": ""})
    by_day: dict[str, float] = defaultdict(float)
    by_symbol: dict[str, float] = defaultdict(float)   # realized OPT premium per name
    calls_by_symbol: dict[str, float] = defaultdict(float)  # CALL-only (covered-call 收租)
    realized_window = 0.0
    realized_month = 0.0

    for t in trades:
        # "权利金" = option premium only (exclude stock/ETF realized P&L)
        if (t.get("sec_type") or "").upper() != "OPT":
            continue
        rp = float(t.get("realized_pnl") or 0)
        if rp == 0:
            continue
        d = _date(t.get("trade_time", ""))
        sym = t.get("symbol", "?")
        # 收租 (cost-basis) is lifetime — always counted, regardless of `since`.
        by_symbol[sym] += rp
        # 收租 = SHORT-call premium only. Realized P&L rides on the CLOSING
        # trade: a short call closes with a BUY (buy-back / expiry / assignment
        # all book as BUY), a long call closes with a SELL — so long-call gains
        # (spread legs, closed LEAPs) never masquerade as covered-call rent.
        if ((t.get("right") or "").upper() == "CALL"
                and (t.get("side") or "").upper() == "BUY"):
            calls_by_symbol[sym] += rp
        # The 权利金累计 / 流水 / 曲线 only count on/after the start date.
        if since and d < since:
            continue
        a = agg[sym]
        a["pnl"] += rp
        a["legs"] += 1
        if d > a["last"]:
            a["last"] = d
        by_day[d] += rp
        realized_window += rp
        try:
            td = dt.date.fromisoformat(d)
            if td.year == today.year and td.month == today.month:
                realized_month += rp
        except ValueError:
            pass

    if since and by_day:  # label the window by its actual filtered date range
        lo, hi = min(by_day), max(by_day)
        period = f"{lo[5:]}~{hi[5:]}" if lo != hi else lo[5:]

    # one row per name, biggest premium first
    rows = sorted(agg.items(), key=lambda kv: kv[1]["pnl"], reverse=True)[:_LEDGER_MAX]
    ledger: list[LedgerEntry] = []
    for sym, v in rows:
        pnl = v["pnl"] + 0.0 or 0.0  # normalize -0.0
        ledger.append(LedgerEntry(
            date=(v["last"] or "")[5:],  # MM-DD of the latest close
            ticker=sym,
            contract=f"{int(v['legs'])} 笔",
            action="",
            action_type="止盈" if pnl >= 0 else "止损",
            held="—",
            premium=round(pnl, 0),
            annualized="—",
        ))

    # daily realized for a sparkline (chronological, last 10 active days)
    realized_bars = [(d, round(by_day[d], 0)) for d in sorted(by_day)][-10:]

    # ---- approximate open dates: most recent opening fill per (symbol, side) ----
    open_dates: dict[tuple[str, str], str] = {}
    for t in trades:
        if (t.get("sec_type") or "").upper() != "OPT":
            continue
        if float(t.get("realized_pnl") or 0) != 0:
            continue  # closes only realize P&L; opens don't
        key = (t.get("symbol", "?"), (t.get("side") or "").upper())
        d = _date(t.get("trade_time", ""))
        if key not in open_dates or d > open_dates[key]:
            open_dates[key] = d

    return {
        "ledger": ledger,
        "realized_month": round(realized_month, 0),
        "realized_window": round(realized_window, 0),
        "realized_period": period,
        "realized_bars": realized_bars,
        "open_dates": open_dates,
        "realized_by_symbol": dict(by_symbol),
        "realized_calls_by_symbol": dict(calls_by_symbol),
    }


def held_for(open_dates: dict[tuple[str, str], str], symbol: str, is_short: bool,
             today: dt.date) -> Optional[int]:
    """Approximate days-held for a symbol's short/long option from its most
    recent opening fill. Returns None if no matching open in the window."""
    side = "SELL" if is_short else "BUY"
    d = open_dates.get((symbol, side))
    if not d:
        return None
    try:
        held = (today - dt.date.fromisoformat(d)).days
    except ValueError:
        return None
    return max(held, 1)
