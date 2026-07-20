"""Intraday deck — a separate view for day-trade / hedge activity.

The Wheel deck deliberately excludes index & broad-ETF instruments
(SPX/SPY/QQQ…, see config.intraday_symbols) because they're hedges / intraday
trades, not wheel positions. This module builds a compact day-trading view for
exactly those instruments from the same Flex data:
  - open intraday/hedge legs currently carried (usually flat EOD, but may hold);
  - realized P&L from the trade blotter (today / this week / this month);
  - per-instrument P&L, a daily-P&L sparkline and a recent trade log.

It reuses the same view-model shapes the frontend already renders (KPI tiles,
bar lists), so the Intraday deck is just another consumer of the API.
"""
from __future__ import annotations

import datetime as dt
from collections import defaultdict
from typing import Any

from .config import settings
from .domain import Portfolio

GREEN = "#3fb950"
RED = "#f85149"
GOLD = "#d9a441"
TEAL = "#2bb3a3"
BLUE = "#4a9eff"
GRAY = "#8b96a2"
MUTE = "#6b7783"
TEXT = "#e6edf3"
_DIST_COLORS = [BLUE, GREEN, TEAL, GOLD, "#7dbcff", "#a371f7", GRAY]


def _fmt_usd(n: float) -> str:
    return "$" + f"{round(n):,}"


def _signed(n: float) -> str:
    return ("+$" if n >= 0 else "-$") + f"{abs(round(n)):,}"


def _pnl_color(n: float) -> str:
    return GREEN if n >= 0 else RED


def _date(trade_time: str) -> str:
    return (trade_time or "")[:10]


def build_intraday(pf: Portfolio, today: dt.date | None = None) -> dict[str, Any]:
    today = today or dt.date.today()
    syms = settings.intraday_symbols
    trades = [t for t in pf.trades if (t.get("symbol") or "").upper() in syms]

    # realized closes only (an opening fill realizes no P&L)
    closes = [t for t in trades if float(t.get("realized_pnl") or 0) != 0]

    week_start = today - dt.timedelta(days=today.weekday())
    r_today = r_week = r_month = 0.0
    wins = 0
    by_sym: dict[str, dict[str, float]] = defaultdict(lambda: {"pnl": 0.0, "n": 0})
    by_day: dict[str, float] = defaultdict(float)

    for t in closes:
        rp = float(t.get("realized_pnl") or 0)
        d = _date(t.get("trade_time", ""))
        sym = t.get("symbol", "?")
        by_sym[sym]["pnl"] += rp
        by_sym[sym]["n"] += 1
        by_day[d] += rp
        if rp > 0:
            wins += 1
        try:
            td = dt.date.fromisoformat(d)
        except ValueError:
            continue
        if td == today:
            r_today += rp
        if td >= week_start:
            r_week += rp
        if td.year == today.year and td.month == today.month:
            r_month += rp

    n_close = len(closes)
    win_rate = (wins / n_close * 100) if n_close else 0.0

    kpis = [
        {"label": "今日已实现", "value": _signed(r_today), "sub": "日内平仓盈亏",
         "subColor": MUTE, "color": _pnl_color(r_today), "bg": "#0b0f14"},
        {"label": "本周已实现", "value": _signed(r_week), "sub": f"自 {week_start.month}/{week_start.day}",
         "subColor": MUTE, "color": _pnl_color(r_week), "bg": "#0b0f14"},
        {"label": "本月已实现", "value": _signed(r_month), "sub": f"{today.year}/{today.month:02d}",
         "subColor": MUTE, "color": _pnl_color(r_month), "bg": "#0b0f14"},
        {"label": "本月笔数", "value": str(sum(1 for t in closes
                                             if _in_month(t, today))),
         "sub": f"累计平仓 {n_close} 笔", "subColor": MUTE, "color": TEXT, "bg": "#0b0f14"},
        {"label": "胜率", "value": f"{win_rate:.0f}%", "sub": f"{wins}/{n_close} 笔盈利",
         "subColor": MUTE, "color": (GREEN if win_rate >= 50 else GOLD), "bg": "#0b0f14"},
    ]

    # open intraday / hedge legs currently carried
    open_positions = [{
        "t": lg.ticker, "detail": lg.detail,
        "mvText": _signed(lg.mark),
        "upnlText": _signed(lg.unrealized_pnl),
        "upnlColor": _pnl_color(lg.unrealized_pnl),
    } for lg in pf.intraday]

    # per-instrument realized P&L (biggest magnitude first)
    ranked = sorted(by_sym.items(), key=lambda kv: abs(kv[1]["pnl"]), reverse=True)
    by_symbol = [{
        "t": sym, "realizedText": _signed(v["pnl"]),
        "realizedColor": _pnl_color(v["pnl"]), "trades": f"{int(v['n'])} 笔",
    } for sym, v in ranked]

    # daily realized bars (last 14 active days), colored by sign
    day_rows = sorted(by_day.items())[-14:]
    dvals = [v for _, v in day_rows]
    hi = max([abs(v) for v in dvals] + [1.0])
    daily = [{
        "date": d[5:], "text": _signed(v),
        "h": f"{max(abs(v) / hi * 100, 6):.0f}%",
        "color": GREEN if v >= 0 else RED,
    } for d, v in day_rows]

    # recent intraday trade log (most recent first)
    log = sorted(trades, key=lambda t: t.get("trade_time") or "", reverse=True)[:60]
    ledger = [{
        "date": _date(t.get("trade_time", ""))[5:],
        "t": t.get("symbol", "?"),
        "right": (t.get("right") or ""),
        "side": t.get("side", ""),
        "sideColor": GREEN if t.get("side") == "BUY" else RED,
        "sizePrice": f"{abs(float(t.get('size') or 0)):g} @ ${float(t.get('price') or 0):g}",
        "realizedText": (_signed(float(t.get("realized_pnl") or 0))
                         if float(t.get("realized_pnl") or 0) != 0 else "—"),
        "realizedColor": _pnl_color(float(t.get("realized_pnl") or 0)),
    } for t in log]

    return {
        "meta": {
            "source": pf.source, "accountId": pf.account_id, "status": pf.status,
            "symbols": sorted(syms),
        },
        "kpis": kpis,
        "openPositions": open_positions,
        "bySymbol": by_symbol,
        "daily": daily,
        "ledger": ledger,
        "hasData": bool(trades or pf.intraday),
    }


def _in_month(t: dict[str, Any], today: dt.date) -> bool:
    try:
        td = dt.date.fromisoformat(_date(t.get("trade_time", "")))
    except ValueError:
        return False
    return td.year == today.year and td.month == today.month
