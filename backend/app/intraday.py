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
import math
from collections import defaultdict
from typing import Any

from .config import settings
from .domain import Portfolio
from .metrics import data_health as _data_health
from .metrics import staleness_warning as _staleness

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


def _stat(label: str, value: str, sub: str, color: str) -> dict[str, str]:
    return {"label": label, "value": value, "sub": sub, "color": color}


def build_intraday(pf: Portfolio, today: dt.date | None = None) -> dict[str, Any]:
    today = today or dt.date.today()
    if pf.all_intraday:
        trades = list(pf.trades)
        syms = {(t.get("symbol") or "").upper() for t in trades} - {""}
    else:
        syms = settings.intraday_symbols
        trades = [t for t in pf.trades if (t.get("symbol") or "").upper() in syms]

    # Group fills into ROUNDS (a credit spread's two legs close together as one
    # round) so every stat is per round-trip, not per single leg — otherwise a
    # spread's short leg (+2,102) and long leg (-1,418) look like a huge win and
    # loss when the round only netted +684.
    all_fills = sorted(trades, key=lambda t: t.get("trade_time") or "")
    close_rounds: list[tuple[str, str, float]] = []  # (date, symbol, net realized)
    for g in _group_fills(all_fills):
        realized = sum(float(t.get("realized_pnl") or 0) for t in g)
        is_close = (any((t.get("open_close") or "").upper().startswith("C") for t in g)
                    or realized != 0)
        if is_close:
            close_rounds.append((_date(g[0].get("trade_time", "")),
                                 g[0].get("symbol", "?"), realized))

    rps = [r for _, _, r in close_rounds]
    week_start = today - dt.timedelta(days=today.weekday())
    r_today = r_week = r_month = 0.0
    n_month = 0
    by_sym: dict[str, dict[str, float]] = defaultdict(lambda: {"pnl": 0.0, "n": 0})
    by_day: dict[str, float] = defaultdict(float)

    for d, sym, rp in close_rounds:
        by_sym[sym]["pnl"] += rp
        by_sym[sym]["n"] += 1
        by_day[d] += rp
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

    # Expectancy — what one round is WORTH on average, the number that decides
    # whether the strategy is worth running at all:
    #   E = 胜率×平均盈利 − 败率×平均亏损   (= avg_trade, but stated as edge)
    # Also expressed in R (per unit of average loss) so it compares across sizes.
    p_win = (len(wins) / n) if n else 0.0
    expectancy = p_win * avg_win - (1 - p_win) * avg_loss
    exp_r = (expectancy / avg_loss) if avg_loss else 0.0

    # Consecutive losses — the streak that actually breaks discipline//capital.
    streak = worst_streak = 0
    cur_streak_live = 0
    for r in rps:
        if r < 0:
            streak += 1
            worst_streak = max(worst_streak, streak)
        else:
            streak = 0
    cur_streak_live = streak  # trailing run at the end of the series

    def _ratio(x: float) -> str:
        return "∞" if x == float("inf") else f"{x:.2f}"

    kpis = [
        {"label": "今日已实现", "value": _signed(r_today), "sub": "日内平仓盈亏",
         "subColor": MUTE, "color": _pnl_color(r_today), "bg": "#0b0f14"},
        {"label": "本周已实现", "value": _signed(r_week), "sub": f"自 {week_start.month}/{week_start.day}",
         "subColor": MUTE, "color": _pnl_color(r_week), "bg": "#0b0f14"},
        {"label": "本月已实现", "value": _signed(r_month), "sub": f"{today.year}/{today.month:02d} · {n_month} 回合",
         "subColor": MUTE, "color": _pnl_color(r_month), "bg": "#0b0f14"},
        {"label": "累计已实现", "value": _signed(sum(rps)), "sub": f"{n} 回合 · {n_days} 个交易日",
         "subColor": MUTE, "color": _pnl_color(sum(rps)), "bg": "#0b0f14"},
    ]

    stats = [
        _stat("按回合胜率", f"{wr_trade:.0f}%", f"{len(wins)}/{n} 回合盈利",
              GREEN if wr_trade >= 50 else GOLD),
        _stat("按日胜率", f"{wr_day:.0f}%", f"{win_days}/{n_days} 天盈利",
              GREEN if wr_day >= 50 else GOLD),
        _stat("平均每回合", _signed(avg_trade), "每个回合净盈亏", _pnl_color(avg_trade)),
        _stat("平均每日", _signed(avg_day), "每个交易日盈亏", _pnl_color(avg_day)),
        _stat("最大盈利(回合)", _signed(max_win), "最佳一个回合净额", GREEN),
        _stat("最大亏损(回合)", _signed(max_loss), "最差一个回合净额", RED),
        _stat("盈亏比", _ratio(wl_ratio), f"盈利因子 {_ratio(profit_factor)}",
              GREEN if wl_ratio >= 1 else GOLD),
        _stat("最大回撤", _signed(-max_dd), f"最差单日 {_signed(worst_day)}", RED),
        _stat("期望值 / 回合", _signed(expectancy),
              f"{exp_r:+.2f}R · 胜率{wr_trade:.0f}%×均盈{_signed(avg_win)} − 败率×均亏{_signed(-avg_loss)}",
              GREEN if expectancy > 0 else RED),
        _stat("最大连亏", f"{worst_streak} 回合",
              (f"当前连亏 {cur_streak_live}" if cur_streak_live else "当前无连亏"),
              RED if worst_streak >= 4 else GOLD),
    ]

    # ---- open legs, options grouped into spreads by expiry -----------------
    open_spreads = _open_spreads(pf)

    # per-instrument realized P&L (biggest magnitude first)
    ranked = sorted(by_sym.items(), key=lambda kv: abs(kv[1]["pnl"]), reverse=True)
    by_symbol = [{
        "t": sym, "realizedText": _signed(v["pnl"]),
        "realizedColor": _pnl_color(v["pnl"]), "trades": f"{int(v['n'])} 笔",
    } for sym, v in ranked]

    # daily realized bars (last 30 active days) with a zero-baseline axis
    day_rows = sorted(by_day.items())[-30:]
    daily = _daily_chart(day_rows)

    # cumulative realized curve over ALL trading days (the running equity line)
    cumulative = _cum_curve(sorted(by_day.items()))

    # high-water-mark profit sweep plan (move a % of profit above the baseline)
    sweep = sweep_plan(sum(rps))

    # trade log grouped by day (summary + expandable executions) for review
    days = _daily_log(trades)

    return {
        "meta": {
            "source": pf.source, "accountId": pf.account_id, "status": pf.status,
            "symbols": sorted(syms), "asOf": pf.captured_at,
            "warning": (_staleness(pf.captured_at, "日内数据")
                        if pf.source == "ibkr" else None),
            "dataHealth": _data_health(),
        },
        "kpis": kpis,
        "stats": stats,
        "openSpreads": open_spreads,
        "bySymbol": by_symbol,
        "daily": daily,
        "cumulative": cumulative,
        "sweep": sweep,
        "days": days,
        "hasData": bool(trades or pf.intraday),
    }


def _group_fills(fills: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """Group fills that belong to ONE action into a round: same symbol, same
    execution instant, same open/close direction. Spreads are usually legged as
    separate orders (no shared order id) but their legs fill at the same moment,
    so time+symbol pairs them; it also folds stock partial fills. Falls back to
    a per-fill key when a timestamp is missing. Preserves first-seen order."""
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    order: list[str] = []
    for i, t in enumerate(fills):
        rp = float(t.get("realized_pnl") or 0)
        oc = (t.get("open_close") or "").upper()
        is_close = oc.startswith("C") if oc else (rp != 0)
        tm = t.get("trade_time") or ""
        key = f"{t.get('symbol')}|{tm}|{'C' if is_close else 'O'}" if tm else f"t:{t.get('trade_id') or i}"
        if key not in groups:
            order.append(key)
        groups[key].append(t)
    return [groups[k] for k in order]


def _daily_log(trades: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Group executions by day, then pair the legs of one combo/spread order
    into a single row (a 2-leg credit spread shows as one entry), so review
    reads as: 几点 · 什么价开的价差 · 几点平的 · 净赚多少."""
    by_day: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for t in trades:
        by_day[_date(t.get("trade_time", ""))].append(t)

    days: list[dict[str, Any]] = []
    # keep a long tail so the calendar can page back through past months
    for d in sorted(by_day, reverse=True)[:400]:
        fills = sorted(by_day[d], key=lambda t: t.get("trade_time") or "")
        legs = []
        day_realized = 0.0
        n_close = wins = n_round = 0
        for grp in _group_fills(fills):
            g = sorted(grp, key=lambda t: float(t.get("strike") or 0))
            realized = sum(float(t.get("realized_pnl") or 0) for t in g)
            net = sum(float(t.get("net_amount") or 0) for t in g)
            any_close_flag = any((t.get("open_close") or "").upper().startswith("C") for t in g)
            is_close = any_close_flag or realized != 0
            if is_close:
                n_close += 1
                day_realized += realized
                if realized > 0:
                    wins += 1
            n_round += 1
            tm = g[0].get("trade_time", "")
            legs.append(_combo_row(g, tm, is_close, realized, net))

        days.append({
            "date": d[5:],
            "iso": d,                       # full YYYY-MM-DD, for calendar layout
            "realized": round(day_realized, 2),   # numeric, for weekly subtotals
            "nFills": len(fills),
            "nRound": n_round,
            "nClose": n_close,
            "winText": (f"{wins}/{n_close} 盈" if n_close else "—"),
            "realizedText": _signed(day_realized),
            "realizedColor": _pnl_color(day_realized),
            "legs": legs,
        })
    return days


def _combo_row(g: list[dict[str, Any]], tm: str, is_close: bool,
               realized: float, net: float) -> dict[str, Any]:
    sym = g[0].get("symbol", "?")
    time = tm[11:16] if len(tm) >= 16 else ""
    action = "平" if is_close else "开"
    action_color = GOLD if is_close else BLUE

    # aggregate partial fills of the SAME contract (right+strike+side) into one
    # leg — so a 2-lot filled as 1+1 reads as "卖2×$7500", not a duplicate.
    agg: dict[tuple, dict[str, Any]] = {}
    order: list[tuple] = []
    for t in g:
        k = (t.get("right") or "", float(t.get("strike") or 0), t.get("side") or "")
        if k not in agg:
            agg[k] = {"size": 0.0, "notional": 0.0, "right": k[0],
                      "strike": k[1], "side": k[2], "sec": t.get("sec_type") or ""}
            order.append(k)
        sz = abs(float(t.get("size") or 0))
        agg[k]["size"] += sz
        agg[k]["notional"] += sz * float(t.get("price") or 0)
    legs = [agg[k] for k in order]

    rights = {l["right"] for l in legs if l["right"]}
    sides = {l["side"] for l in legs}
    if len(legs) == 1:
        tag = legs[0]["right"] or legs[0]["sec"]
    elif len(rights) == 1:
        r = next(iter(rights))
        tag = f"{r} 价差" if len(sides) > 1 else f"{r} 组合"
    else:
        tag = "组合"

    parts = []
    for l in legs:
        sd = "卖" if l["side"] == "SELL" else "买"
        avg = (l["notional"] / l["size"]) if l["size"] else 0.0
        sz = int(l["size"]) if l["size"] == int(l["size"]) else round(l["size"], 4)
        if l["strike"]:                       # option leg
            head = f"{sd}{sz}×${l['strike']:g}"
        elif (l["sec"] or "").upper() == "STK":  # shares
            head = f"{sd}{sz}股"
        else:                                  # future / other
            head = f"{sd}{sz}"
        parts.append(head + (f" @${avg:g}" if avg else ""))
    desc = " / ".join(parts)

    extra = f"净收 ${abs(net):,.0f}" if net >= 0 else f"净付 ${abs(net):,.0f}"
    return {
        "time": time, "t": sym, "tag": tag,
        "action": action, "actionColor": action_color,
        "desc": desc, "extra": extra,
        "realizedText": (_signed(realized) if is_close else "—"),
        "realizedColor": _pnl_color(realized),
    }


def _daily_chart(day_rows: list[tuple[str, float]]) -> dict[str, Any]:
    """Daily realized bars around a zero baseline, with axis value labels."""
    if not day_rows:
        return {"bars": [], "baseline": 0.5, "top": "$0", "bottom": "$0"}
    vals = [v for _, v in day_rows]
    hi = max(vals + [0.0])
    lo = min(vals + [0.0])
    rng = (hi - lo) or 1.0
    bars = [{
        "date": d[5:], "text": _signed(v),
        "hFrac": abs(v) / rng, "up": v >= 0,
        "color": GREEN if v >= 0 else RED,
    } for d, v in day_rows]
    return {"bars": bars, "baseline": hi / rng, "top": _signed(hi), "bottom": _signed(lo)}


def _cum_curve(day_rows: list[tuple[str, float]]) -> dict[str, Any]:
    """Running-sum equity line of daily realized P&L, as an SVG polyline."""
    if len(day_rows) < 2:
        last = day_rows[-1][1] if day_rows else 0.0
        return {"line": "", "area": "", "yTop": _signed(last), "yBot": "$0",
                "last": _signed(last), "xFirst": "", "xLast": "", "zeroFrac": None}
    cum, series = 0.0, []
    for d, v in day_rows:
        cum += v
        series.append((d, cum))
    ys = [c for _, c in series]
    lo = min(ys + [0.0])
    hi = max(ys + [0.0])
    rng = (hi - lo) or 1.0
    n = len(series)
    W, H = 960.0, 160.0

    def X(i: int) -> float:
        return 20 + i / (n - 1) * W

    def Y(c: float) -> float:
        return 10 + (hi - c) / rng * H

    pts = [f"{X(i):.1f},{Y(c):.1f}" for i, (_, c) in enumerate(series)]
    return {
        "line": " ".join(pts),
        "area": "M20,180 L" + " L".join(pts) + f" L{X(n - 1):.1f},180 Z",
        "yTop": _signed(hi), "yBot": _signed(lo), "last": _signed(cum),
        "xFirst": series[0][0][5:], "xLast": series[-1][0][5:],
        "zeroFrac": (10 + (hi - 0.0) / rng * H) / 180 if lo < 0 < hi else None,
    }


def intraday_portfolio() -> Portfolio:
    """The intraday portfolio the CLI tools should sweep on — SAME source as the
    /api/intraday endpoint. Prefers the isolated intraday sub-account snapshot
    (data/intraday_snapshot.json + intraday_trades.json); falls back to the
    default provider only in single-account mode.

    This is critical: the default provider is the WHEEL account, whose blotter
    may contain SPX/ES trades that would be wrongly counted as intraday P&L.
    """
    import pathlib
    from .providers import get_provider
    from .providers.snapshot import SnapshotProvider

    data_dir = pathlib.Path(__file__).resolve().parent.parent / "data"
    intr_snap = data_dir / "intraday_snapshot.json"
    if intr_snap.exists():
        return SnapshotProvider(
            path=intr_snap, trades_path=data_dir / "intraday_trades.json",
            all_intraday=True,
        ).get_portfolio()
    return get_provider().get_portfolio()


def intraday_total_realized(pf: Portfolio) -> float:
    """Total realized P&L on the intraday/hedge instruments (all history)."""
    if pf.all_intraday:
        return sum(float(t.get("realized_pnl") or 0) for t in pf.trades)
    syms = settings.intraday_symbols
    return sum(float(t.get("realized_pnl") or 0) for t in pf.trades
               if (t.get("symbol") or "").upper() in syms)


def sweep_state(total_realized: float) -> dict[str, float]:
    """Core high-water-mark math (shared by the API and the confirm CLI).

    account   = principal + total realized − total already withdrawn
    baseline  = post-withdrawal balance after the last confirmed sweep
                (or the principal if none) — it only ever ratchets up
    eligible  = profit above the baseline (0 when under water)
    suggested = ratio × eligible
    """
    from . import sweeps as store  # local import avoids a cycle at module load

    principal = settings.intraday_principal
    ratio = settings.sweep_ratio
    confirmed = store.load()
    total_withdrawn = sum(float(r.get("amount") or 0) for r in confirmed)
    baseline = (float(confirmed[-1].get("baseline_after") or principal)
                if confirmed else principal)
    account = principal + total_realized - total_withdrawn
    eligible = max(0.0, account - baseline)
    # half of profit-above-baseline, rounded DOWN to 百位 (5852→2926→2900)
    step = settings.sweep_round or 1
    suggested = math.floor(eligible * ratio / step) * step
    return {
        "principal": principal, "ratio": ratio, "account": account,
        "baseline": baseline, "eligible": eligible, "suggested": suggested,
        "total_withdrawn": total_withdrawn,
    }


def sweep_plan(total_realized: float) -> dict[str, Any]:
    """View model for the sweep panel: the current suggestion + confirmed log."""
    from . import sweeps as store

    s = sweep_state(total_realized)
    configured = s["principal"] > 0
    rows = [{
        "date": r.get("date", ""),
        "amountText": _signed(float(r.get("amount") or 0)),
        "accountText": _fmt_usd(float(r.get("account_before") or 0)),
        "note": r.get("note", ""),
    } for r in reversed(store.load())]
    next_baseline = s["account"] - s["suggested"] if s["suggested"] > 0 else s["baseline"]
    return {
        "configured": configured,
        "ratioPct": round(s["ratio"] * 100),
        "principalText": _fmt_usd(s["principal"]),
        "accountText": _fmt_usd(s["account"]),
        "baselineText": _fmt_usd(s["baseline"]),
        "eligibleText": _signed(s["eligible"]),
        "suggestedText": _signed(s["suggested"]),
        "suggestedColor": TEAL if s["suggested"] > 0 else MUTE,
        "totalWithdrawnText": _fmt_usd(s["total_withdrawn"]),
        "nextBaselineText": _fmt_usd(next_baseline),
        "rows": rows[:16],
        "hint": ("每周五收盘后取 ½ 基线上盈利(百位取整)转入 Wheel;周末/周一数据结算后 "
                 "python -m app.weekly_sweep 自动记录并抬升高水位基线。" if configured
                 else "设置 WHEELDECK_INTRADAY_PRINCIPAL=本金 后启用"),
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
