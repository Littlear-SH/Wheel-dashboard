"""Intraday deck — a separate view for day-trade / hedge activity.

The Wheel deck deliberately excludes index & broad-ETF instruments and futures
(SPX/SPY/QQQ, ES/MES…, see config.intraday_symbols) because they're hedges /
intraday trades, not wheel positions. This module builds a day-trading view for
exactly those instruments from the same Flex data:
  - open legs currently carried, with SPX option legs grouped into spreads;
  - realized P&L (today / week / month), win rate & average both per-trade and
    per-day, best/worst trade, win/loss ratio & profit factor, max drawdown;
  - per-instrument P&L, a daily-P&L sparkline, an intraday hour-of-day profile
    and a recent trade log.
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


def _fmt_usd(n: float) -> str:
    return "$" + f"{round(n):,}"


def _signed(n: float) -> str:
    return ("+$" if n >= 0 else "-$") + f"{abs(round(n)):,}"


def _pnl_color(n: float) -> str:
    return GREEN if n >= 0 else RED


def _date(trade_time: str) -> str:
    return (trade_time or "")[:10]


def _hour(trade_time: str) -> str | None:
    # ISO "YYYY-MM-DDTHH:MM:SSZ" -> "HH"
    t = trade_time or ""
    return t[11:13] if len(t) >= 13 and t[11:13].isdigit() else None


def _stat(label: str, value: str, sub: str, color: str) -> dict[str, str]:
    return {"label": label, "value": value, "sub": sub, "color": color}


def build_intraday(pf: Portfolio, today: dt.date | None = None) -> dict[str, Any]:
    today = today or dt.date.today()
    syms = settings.intraday_symbols
    trades = [t for t in pf.trades if (t.get("symbol") or "").upper() in syms]

    # realized closes only (an opening fill realizes no P&L), ordered by time
    closes = sorted((t for t in trades if float(t.get("realized_pnl") or 0) != 0),
                    key=lambda t: t.get("trade_time") or "")
    rps = [float(t.get("realized_pnl") or 0) for t in closes]

    week_start = today - dt.timedelta(days=today.weekday())
    r_today = r_week = r_month = 0.0
    n_month = 0
    by_sym: dict[str, dict[str, float]] = defaultdict(lambda: {"pnl": 0.0, "n": 0})
    by_day: dict[str, float] = defaultdict(float)
    by_hour: dict[str, float] = defaultdict(float)

    for t, rp in zip(closes, rps):
        d = _date(t.get("trade_time", ""))
        sym = t.get("symbol", "?")
        by_sym[sym]["pnl"] += rp
        by_sym[sym]["n"] += 1
        by_day[d] += rp
        h = _hour(t.get("trade_time", ""))
        if h is not None:
            by_hour[h] += rp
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
            n_month += 1

    # ---- per-trade & per-day stats -----------------------------------------
    wins = [r for r in rps if r > 0]
    losses = [r for r in rps if r < 0]
    n = len(rps)
    wr_trade = (len(wins) / n * 100) if n else 0.0
    avg_trade = (sum(rps) / n) if n else 0.0

    day_vals = list(by_day.values())
    n_days = len(day_vals)
    win_days = sum(1 for v in day_vals if v > 0)
    wr_day = (win_days / n_days * 100) if n_days else 0.0
    avg_day = (sum(day_vals) / n_days) if n_days else 0.0

    gross_win = sum(wins)
    gross_loss = abs(sum(losses))
    avg_win = (gross_win / len(wins)) if wins else 0.0
    avg_loss = (gross_loss / len(losses)) if losses else 0.0
    profit_factor = (gross_win / gross_loss) if gross_loss else (float("inf") if gross_win else 0.0)
    wl_ratio = (avg_win / avg_loss) if avg_loss else (float("inf") if avg_win else 0.0)
    max_win = max(rps) if rps else 0.0
    max_loss = min(rps) if rps else 0.0

    # max drawdown of the cumulative realized curve (peak-to-trough, dollars)
    cum = peak = 0.0
    max_dd = 0.0
    for r in rps:
        cum += r
        peak = max(peak, cum)
        max_dd = max(max_dd, peak - cum)
    worst_day = min(day_vals) if day_vals else 0.0
    best_day = max(day_vals) if day_vals else 0.0

    def _ratio(x: float) -> str:
        return "∞" if x == float("inf") else f"{x:.2f}"

    kpis = [
        {"label": "今日已实现", "value": _signed(r_today), "sub": "日内平仓盈亏",
         "subColor": MUTE, "color": _pnl_color(r_today), "bg": "#0b0f14"},
        {"label": "本周已实现", "value": _signed(r_week), "sub": f"自 {week_start.month}/{week_start.day}",
         "subColor": MUTE, "color": _pnl_color(r_week), "bg": "#0b0f14"},
        {"label": "本月已实现", "value": _signed(r_month), "sub": f"{today.year}/{today.month:02d} · {n_month} 笔",
         "subColor": MUTE, "color": _pnl_color(r_month), "bg": "#0b0f14"},
        {"label": "累计已实现", "value": _signed(sum(rps)), "sub": f"{n} 笔 · {n_days} 个交易日",
         "subColor": MUTE, "color": _pnl_color(sum(rps)), "bg": "#0b0f14"},
    ]

    stats = [
        _stat("按笔胜率", f"{wr_trade:.0f}%", f"{len(wins)}/{n} 笔盈利",
              GREEN if wr_trade >= 50 else GOLD),
        _stat("按日胜率", f"{wr_day:.0f}%", f"{win_days}/{n_days} 天盈利",
              GREEN if wr_day >= 50 else GOLD),
        _stat("平均每笔", _signed(avg_trade), "每笔平仓盈亏", _pnl_color(avg_trade)),
        _stat("平均每日", _signed(avg_day), "每个交易日盈亏", _pnl_color(avg_day)),
        _stat("单笔最大盈利", _signed(max_win), "最佳一笔", GREEN),
        _stat("单笔最大亏损", _signed(max_loss), "最差一笔", RED),
        _stat("盈亏比", _ratio(wl_ratio), f"盈利因子 {_ratio(profit_factor)}",
              GREEN if wl_ratio >= 1 else GOLD),
        _stat("最大回撤", _signed(-max_dd), f"最差单日 {_signed(worst_day)}", RED),
    ]

    # ---- open legs, options grouped into spreads by expiry -----------------
    open_spreads = _open_spreads(pf)

    # per-instrument realized P&L (biggest magnitude first)
    ranked = sorted(by_sym.items(), key=lambda kv: abs(kv[1]["pnl"]), reverse=True)
    by_symbol = [{
        "t": sym, "realizedText": _signed(v["pnl"]),
        "realizedColor": _pnl_color(v["pnl"]), "trades": f"{int(v['n'])} 笔",
    } for sym, v in ranked]

    # daily realized bars (last 21 active days)
    day_rows = sorted(by_day.items())[-21:]
    hi_d = max([abs(v) for _, v in day_rows] + [1.0])
    daily = [{
        "date": d[5:], "text": _signed(v),
        "h": f"{max(abs(v) / hi_d * 100, 6):.0f}%",
        "color": GREEN if v >= 0 else RED,
    } for d, v in day_rows]

    # hour-of-day profile (realized by hour)
    hi_h = max([abs(v) for v in by_hour.values()] + [1.0])
    hourly = [{
        "label": f"{hh}:00", "text": _signed(by_hour[hh]),
        "h": f"{max(abs(by_hour[hh]) / hi_h * 100, 6):.0f}%",
        "color": GREEN if by_hour[hh] >= 0 else RED,
    } for hh in sorted(by_hour)]

    # recent trade log (most recent first)
    log = sorted(trades, key=lambda t: t.get("trade_time") or "", reverse=True)[:80]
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
        "stats": stats,
        "openSpreads": open_spreads,
        "bySymbol": by_symbol,
        "daily": daily,
        "hourly": hourly,
        "ledger": ledger,
        "hasData": bool(trades or pf.intraday),
    }


def _open_spreads(pf: Portfolio) -> list[dict[str, Any]]:
    """Group open intraday legs: options into spreads by (ticker, expiry, right),
    futures/stock one row each."""
    opt_groups: dict[tuple, list] = defaultdict(list)
    singles: list[dict[str, Any]] = []
    for lg in pf.intraday:
        if lg.is_option:
            opt_groups[(lg.ticker, lg.dte, lg.right)].append(lg)
        else:
            label = "期货" if lg.kind == "FUT" else "股票"
            singles.append({
                "t": lg.ticker, "label": label, "legs": lg.detail, "dteText": "",
                "mvText": _signed(lg.mark), "upnlText": _signed(lg.unrealized_pnl),
                "upnlColor": _pnl_color(lg.unrealized_pnl),
            })

    spreads: list[dict[str, Any]] = []
    for (tkr, dte, right), legs in opt_groups.items():
        legs = sorted(legs, key=lambda l: l.strike)
        has_short = any(l.qty < 0 for l in legs)
        has_long = any(l.qty > 0 for l in legs)
        if len(legs) >= 2 and has_short and has_long:
            label = f"{right} 价差"
        elif len(legs) == 1:
            label = f"{right} 单腿"
        else:
            label = f"{right} 组合"
        parts = [f"{'空' if l.qty < 0 else '多'}{int(abs(l.qty))}× ${l.strike:g}" for l in legs]
        net_mark = sum(l.mark for l in legs)
        net_upnl = sum(l.unrealized_pnl for l in legs)
        spreads.append({
            "t": tkr, "label": label, "legs": " / ".join(parts),
            "dteText": f"{dte}d",
            "mvText": _signed(net_mark),
            "upnlText": _signed(net_upnl),
            "upnlColor": _pnl_color(net_upnl),
        })
    # options first (by ticker/dte), then futures/stock
    spreads.sort(key=lambda s: (s["t"], s["dteText"]))
    return spreads + singles
