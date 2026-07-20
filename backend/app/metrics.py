"""Metrics engine.

Turns raw domain facts (domain.Portfolio) into the fully-computed view model
the dashboard renders. This is a faithful Python port of the take-profit /
signal / annualization logic from the original "Wheel Deck" design so the live
platform behaves identically to the mock. All take-profit-dependent fields are
recomputed for the `tp` the client requests.
"""
from __future__ import annotations

from typing import Any

from .domain import Portfolio

# ---- palette (mirrors the design tokens) ------------------------------------
GREEN = "#3fb950"
RED = "#f85149"
GOLD = "#d9a441"
TEAL = "#2bb3a3"
BLUE = "#4a9eff"
GRAY = "#8b96a2"
MUTE = "#6b7783"
TEXT = "#e6edf3"
SUB = "#c4cdd6"

# ---- take-profit policy -----------------------------------------------------
# Fixed 50% take-profit — the classic Wheel rule. We deliberately do NOT offer
# higher targets: holding for the last dollars of premium trades a lot of extra
# time/gamma risk for little gain. The early-take-profit rule below is what
# handles the opposite case — a lot of premium captured very fast.
TP_TARGET = 0.50            # close a short option once 50% of the credit is captured
EARLY_FLOOR = 0.40          # ...or earlier, from 40% up, if it came in fast
EARLY_VELOCITY = 2.0        # "fast" = captured profit ≥ 2× as quickly as time elapsed


def _fmt_usd(n: float) -> str:
    """$1,234 with thousands separators, matching toLocaleString('en-US')."""
    return "$" + f"{round(n):,}"


def _signal(cap: float, held: int, total_dte: int) -> dict[str, Any]:
    """Take-profit signal for a short option, against a fixed 50% target.

    Priority (first match wins):
      1. underwater            -> monitor
      2. captured fast         -> take profit EARLY (the ">=40% & came in fast"
                                  case, e.g. 40% in 2 days with 30 DTE left).
                                  This is checked before the plain 50% target so
                                  an efficient winner is flagged as ★, not merely
                                  "on target".
      3. reached 50%           -> take profit (★ if it was also quick, <=7 days)
      4. held >= 21 days       -> close (time decay has slowed regardless)
      5. approaching (>=40%)    -> watch
      6. otherwise             -> hold
    """
    tp_pct = round(TP_TARGET * 100)
    time_frac = held / total_dte if total_dte else 0.0
    # efficiency: profit captured relative to time spent. >1 means you're
    # collecting premium faster than the clock is running.
    vel = cap / time_frac if cap > 0 and time_frac > 0 else 0.0
    fast = cap >= EARLY_FLOOR and vel >= EARLY_VELOCITY

    if cap < 0:
        return dict(sigLabel="监控 ▼", sigBg="#2a1416", sigTxt=RED, sigBd="#4a1d20",
                    tp=False, accent=RED, reason="期权浮亏 · 标的逼近行权价")
    # 2. fast winner — take profit early even before the 50% target
    if fast and cap < TP_TARGET:
        return dict(sigLabel="提前止盈 ★", sigBg="#12261a", sigTxt=GREEN, sigBd="#1c5a30",
                    tp=True, accent=GREEN,
                    reason=f"{held} 天已收 {cap * 100:.0f}% · 效率 {vel:.1f}× · 时间价值大头已到手,建议提前止盈")
    # 3. reached the 50% target
    if cap >= TP_TARGET:
        if held <= 7 or fast:
            return dict(sigLabel="提前止盈 ★", sigBg="#12261a", sigTxt=GREEN, sigBd="#1c5a30",
                        tp=True, accent=GREEN,
                        reason=f"已达 {tp_pct}% 且仅持有 {held} 天 · 效率极高")
        return dict(sigLabel="达标 · 可止盈", sigBg="#12261a", sigTxt=GREEN, sigBd="#1c3a26",
                    tp=True, accent=GREEN, reason=f"已达 {tp_pct}% 止盈目标")
    # 4. 21-day rule
    if held >= 21:
        return dict(sigLabel=f"已{held}天 · 建议平", sigBg="#241d10", sigTxt=GOLD, sigBd="#3a2f18",
                    tp=True, accent=GOLD, reason="持有超 21 天 · 时间价值衰减放缓")
    # 5. approaching the target
    if cap >= EARLY_FLOOR:
        return dict(sigLabel="接近目标", sigBg="#0f2320", sigTxt=TEAL, sigBd="#1a3a35",
                    tp=False, accent=TEAL, reason=f"接近 {tp_pct}% · 继续观察")
    return dict(sigLabel="持有", sigBg="#12181f", sigTxt=GRAY, sigBd="#1c242e",
                tp=False, accent=GRAY, reason="")


def _cap_color(cap: float) -> str:
    if cap < 0:
        return RED
    if cap >= TP_TARGET:
        return "#1f5a30"
    if cap >= EARLY_FLOOR:
        return "#1a4a44"
    return "#22384a"


def _positions(pf: Portfolio) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for p in pf.positions:
        captured = p.entry - p.mark
        cap = captured / p.entry if p.entry else 0.0
        ann = (captured / p.collateral) * (365 / p.held) if p.collateral and p.held else 0.0
        dte_left = p.total_dte - p.held
        sig = _signal(cap, p.held, p.total_dte)
        ev = pf.events.get(p.ticker)

        has_event, ev_label = False, ""
        ev_color, ev_bg, ev_bd = GRAY, "#12181f", "#1c242e"
        if ev and ev.earnings_in is not None:
            has_event, ev_label = True, f"⚡{ev.earnings_in}d"
            if ev.earnings_in <= dte_left:
                ev_color, ev_bg, ev_bd = RED, "#2a1416", "#4a1d20"
        elif ev and ev.exdiv_in is not None:
            has_event, ev_label = True, f"💲{ev.exdiv_in}d"
            if ev.exdiv_in <= dte_left and p.kind == "CALL":
                ev_color, ev_bg, ev_bd = GOLD, "#241d10", "#3a2f18"

        is_pmcc = p.strategy == "PMCC"
        out.append({
            "t": p.ticker,
            "strat": p.strategy,
            "kind": p.kind,
            "hasEvent": has_event, "evLabel": ev_label,
            "evColor": ev_color, "evBg": ev_bg, "evBd": ev_bd,
            "stratBadge": "PMCC" if is_pmcc else "WHEEL",
            "stratColor": TEAL if is_pmcc else BLUE,
            "stratBg": "#0f2320" if is_pmcc else "#12233a",
            "stratBd": "#1a3a35" if is_pmcc else "#1c3a5a",
            "kindColor": BLUE if p.kind == "PUT" else GREEN,
            "contractText": f"{p.kind} ${p.strike:g}",
            "capW": f"{max(0.0, min(1.0, cap)) * 100:.4g}%",
            "capColor": _cap_color(cap),
            "capText": f"{cap * 100:.0f}%",
            "capTextColor": RED if cap < 0 else TEXT,
            "tpLineW": f"{round(TP_TARGET * 100)}%",
            "timeW": f"{p.held / p.total_dte * 100:.4g}%",
            "collectedText": f"+${captured:g}" if captured >= 0 else f"-${abs(captured):g}",
            "collectedColor": GREEN if captured >= 0 else RED,
            "entryText": f"${p.entry:g}",
            "timeText": f"{p.held}/{p.total_dte}d",
            "dteLeftText": f"DTE {dte_left}",
            "dteColor": GOLD if dte_left <= 7 else MUTE,
            "sigLabel": sig["sigLabel"], "sigBg": sig["sigBg"],
            "sigTxt": sig["sigTxt"], "sigBd": sig["sigBd"],
            "annText": f"{ann * 100:.0f}%",
            "annColor": GREEN if cap >= EARLY_FLOOR else SUB,
            "deltaText": f"Δ {p.delta:.2f}",
            # carried for alerts / events
            "_tp": sig["tp"], "_accent": sig["accent"], "_reason": sig["reason"],
            "_cap": cap, "_contract": f"{p.kind} ${p.strike:g}", "_dteLeft": dte_left,
        })
    return out


def _leaps(pf: Portfolio) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    # covered (PMCC) first, then uncovered — matches design ordering
    ordered = [l for l in pf.leaps if l.covered] + [l for l in pf.leaps if not l.covered]
    for o in ordered:
        pl = o.now - o.cost
        plpct = pl / o.cost if o.cost else 0.0
        roll = o.dte < 120 or o.delta < 0.70

        row: dict[str, Any] = {
            "t": o.ticker,
            "contract": f"CALL ${o.strike:g}",
            "meta": f"{o.dte}d · Δ {o.delta:.2f}",
            "cost": _fmt_usd(o.cost),
            "now": _fmt_usd(o.now),
            "pl": (f"+${abs(pl):,.0f}" if pl >= 0 else f"-${abs(pl):,.0f}")
                  + f" ({'+' if plpct >= 0 else ''}{plpct * 100:.1f}%)",
            "plColor": GREEN if pl >= 0 else RED,
            "plW": f"{min(abs(plpct), 0.6) / 0.6 * 100:.4g}%",
            "extrinsic": f"${o.extrinsic:g}",
            "theta": f"θ {o.theta:g}/d",
            "roll": roll,
            "rollColor": GOLD if roll else MUTE,
            "dteColor": GOLD if o.dte < 120 else GRAY,
            "covered": o.covered,
            "uncovered": not o.covered,
            "tag": "PMCC" if o.covered else "纯多头",
            "tagBg": "#0f2320" if o.covered else "#12181f",
            "tagTx": TEAL if o.covered else MUTE,
            "tagBd": "#1a3a35" if o.covered else "#1c242e",
            "shText": "未备兑", "shColor": "#556170",
            "sigL": "", "sigBg": "", "sigTx": "", "sigBd": "",
            "beText": "", "safeL": "", "safeBg": "", "safeTx": "", "safeBd": "",
        }

        if o.covered and o.short_entry:
            sh_cap = (o.short_entry - (o.short_mark or 0)) / o.short_entry
            net_debit = o.cost - o.short_entry
            be = o.strike + net_debit / 100
            safe = (o.short_strike or 0) > be
            if sh_cap >= TP_TARGET:
                sig = ("短腿可止盈", "#12261a", GREEN, "#1c3a26")
            elif sh_cap >= EARLY_FLOOR:
                sig = ("接近", "#0f2320", TEAL, "#1a3a35")
            else:
                sig = ("持有", "#12181f", GRAY, "#1c242e")
            row.update({
                "shText": f"CALL ${o.short_strike:g} · {o.short_dte}d",
                "shColor": BLUE,
                "sigL": sig[0], "sigBg": sig[1], "sigTx": sig[2], "sigBd": sig[3],
                "beText": f"BE ${be:.1f}",
                "safeL": "安全 ✓" if safe else "⚠ 低于平衡",
                "safeBg": "#12261a" if safe else "#2a1416",
                "safeTx": GREEN if safe else RED,
                "safeBd": "#1c3a26" if safe else "#4a1d20",
            })
        out.append(row)
    return out


def _holdings(pf: Portfolio) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for h in pf.lots:
        per_sh = h.collected / h.shares if h.shares else 0.0
        eff = h.orig_cost - per_sh
        gap = h.orig_cost - h.last
        covered = h.last >= eff
        cover_pct = min(per_sh / gap, 1.0) if gap > 0 else 1.0
        if covered:
            label = "现价已高于原始成本" if h.last >= h.orig_cost else "收租已覆盖浮亏"
        else:
            label = f"收租覆盖浮亏 {cover_pct * 100:.0f}%"
        out.append({
            "t": h.ticker, "sh": f"{h.shares} 股",
            "origText": f"${h.orig_cost:.2f}", "effText": f"${eff:.2f}",
            "perShText": f"−${per_sh:.2f}/股", "collectedText": f"+${h.collected:g}",
            "lastText": f"${h.last:.2f}",
            "barW": f"{(100 if covered else cover_pct * 100):.4g}%",
            "barColor": GREEN if covered else GOLD,
            "barLabel": label,
            "statusL": "已回本 ✓" if covered else "追租中",
            "statusBg": "#12261a" if covered else "#241d10",
            "statusTx": GREEN if covered else GOLD,
            "statusBd": "#1c3a26" if covered else "#3a2f18",
            "beText": (f"有效成本 ${eff:.2f}" if covered else f"距回本 ${eff - h.last:.2f}"),
        })
    return out


def _events(pf: Portfolio, positions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Earnings / ex-div reminders derived from open positions. Sorted by day."""
    out: list[dict[str, Any]] = []
    for p in positions:
        ev = pf.events.get(p["t"])
        if not ev:
            continue
        is_call = p["kind"] == "CALL"
        dl = p["_dteLeft"]
        if ev.earnings_in is not None:
            risk = ev.earnings_in <= dl
            out.append({
                "t": p["t"], "icon": "⚡", "type": "财报", "day": ev.earnings_in,
                "tag": f"T-{ev.earnings_in}d",
                "note": "到期前 · 缺口/被指派风险↑" if risk else "到期后 · 影响小",
                "accent": RED if risk else MUTE,
            })
        if ev.exdiv_in is not None:
            risk = ev.exdiv_in <= dl and is_call
            out.append({
                "t": p["t"], "icon": "💲", "type": f"除息 ${ev.dividend:g}",
                "day": ev.exdiv_in, "tag": f"T-{ev.exdiv_in}d",
                "note": "短 CALL 早期被指派风险" if risk else "对短 PUT 影响小",
                "accent": GOLD if risk else MUTE,
            })
    out.sort(key=lambda e: e["day"])
    return out


def _equity(pf: Portfolio) -> dict[str, Any]:
    hist = pf.equity_history
    months = [h[0] for h in hist]
    eq_vals = [h[1] for h in hist]
    pr_vals = [h[2] for h in hist]
    n = len(hist)
    if n < 2:
        return {"eqLine": "", "premLine": "", "eqArea": "", "months": months,
                "grid": [{"y": 40}, {"y": 100}, {"y": 160}],
                "eqLabel": _fmt_usd(eq_vals[-1]) if eq_vals else "$0",
                "premLabel": _fmt_usd(pr_vals[-1]) if pr_vals else "$0"}
    eq_lo, eq_hi = 128000, 150000
    pr_hi = max(max(pr_vals), 1) * (9500 / 8940)  # keep design scaling

    def X(i: int) -> float:
        return 20 + i / (n - 1) * 960

    def Yeq(v: float) -> float:
        return 180 - (v - eq_lo) / (eq_hi - eq_lo) * 160

    def Ypr(v: float) -> float:
        return 180 - v / pr_hi * 160

    eq_line = " ".join(f"{X(i):.1f},{Yeq(v):.1f}" for i, v in enumerate(eq_vals))
    prem_line = " ".join(f"{X(i):.1f},{Ypr(v):.1f}" for i, v in enumerate(pr_vals))
    eq_area = "M20,180 L" + " L".join(f"{X(i):.1f},{Yeq(v):.1f}" for i, v in enumerate(eq_vals)) + " L980,180 Z"
    return {
        "eqLine": eq_line, "premLine": prem_line, "eqArea": eq_area, "months": months,
        "grid": [{"y": 40}, {"y": 100}, {"y": 160}],
        "eqLabel": _fmt_usd(eq_vals[-1]), "premLabel": _fmt_usd(pr_vals[-1]),
    }


def _prem_bars(pf: Portfolio) -> list[dict[str, str]]:
    """Last 7 months of realized premium, scaled to bar heights + color ramp."""
    hist = pf.equity_history[-8:]
    monthly = []
    for i in range(1, len(hist)):
        monthly.append(max(0.0, hist[i][2] - hist[i - 1][2]))
    monthly = monthly[-7:]
    if not monthly:
        return []
    hi = max(monthly) or 1
    bars = []
    for i, v in enumerate(monthly):
        frac = i / max(len(monthly) - 1, 1)
        color = GREEN if frac >= 0.7 else ("#2a5a3a" if frac >= 0.45 else "#1c3a26")
        bars.append({"h": f"{max(v / hi * 100, 8):.0f}%", "color": color})
    return bars


API_ROWS = [
    {"f": "现价 Last", "d": "标的最新成交价", "tradier": "quotes.last",
     "ib": "reqMktData → LAST", "src": "行情快照"},
    {"f": "入场权利金", "d": "开仓时收到的信用", "tradier": "orders.avg_fill_price ×100",
     "ib": "execDetails.avgPrice", "src": "成交回报"},
    {"f": "当前市价 Mark", "d": "期权当前买回成本", "tradier": "options.mark",
     "ib": "reqMktData → MODEL", "src": "期权行情"},
    {"f": "Delta / IV", "d": "希腊字母与隐波", "tradier": "greeks.delta / greeks.mid_iv",
     "ib": "tickOptionComputation", "src": "期权链"},
    {"f": "DTE", "d": "距到期天数", "tradier": "expiration_date 计算",
     "ib": "lastTradeDateOrContractMonth", "src": "合约定义"},
    {"f": "担保 Collateral", "d": "现金担保占用", "tradier": "strike ×100 ×张数",
     "ib": "strike ×100 ×qty", "src": "本地计算"},
    {"f": "已实现盈亏", "d": "平仓/到期收益", "tradier": "gainloss.gain_loss",
     "ib": "pnlSingle / execDetails", "src": "账户历史"},
]


def build_dashboard(pf: Portfolio) -> dict[str, Any]:
    """Assemble the full view model. The take-profit target is fixed at 50%
    (see TP_TARGET); efficient winners are surfaced early via the velocity
    rule in _signal()."""
    b = pf.balances

    positions = _positions(pf)
    leaps = _leaps(pf)
    holdings = _holdings(pf)
    events = _events(pf, positions)

    alerts = [{
        "t": p["t"], "contract": p["_contract"], "cap": f"{p['_cap'] * 100:.0f}%",
        "accent": p["_accent"], "reason": p["_reason"],
    } for p in positions if p["_tp"]]
    tp_count = len(alerts)

    # strategy allocation
    wheel_n = sum(1 for p in pf.positions if p.strategy == "Wheel")
    leap_mv = sum(l.now for l in pf.leaps)
    covered_n = sum(1 for l in pf.leaps if l.covered)
    total_leaps = len(pf.leaps)
    strat_alloc = [
        {"name": "Wheel · 现金担保", "sub": f"{wheel_n} 合约 · 短 PUT / 备兑 CALL",
         "mainLabel": "担保占用", "main": _fmt_usd(sum(p.collateral for p in pf.positions if p.strategy == "Wheel")),
         "foot": f"本月租金 +${b.premium_month:,.0f}", "color": BLUE, "pct": "56%", "pctW": "56%",
         "coverLabel": "", "coverW": "0%", "coverColor": BLUE},
        {"name": "LEAP 多头(含 PMCC)", "sub": f"{total_leaps} 张 LEAP · 长期看涨底仓",
         "mainLabel": "市值", "main": _fmt_usd(leap_mv),
         "foot": "短腿租金 +$610 · 浮盈 +$2,160", "color": GREEN, "pct": "44%", "pctW": "44%",
         "coverLabel": f"备兑覆盖 {round(covered_n / total_leaps * 100) if total_leaps else 0}% · "
                       f"{covered_n}/{total_leaps} 张已写短 CALL(PMCC)",
         "coverW": f"{round(covered_n / total_leaps * 100) if total_leaps else 0}%", "coverColor": TEAL},
    ]

    greeks = [
        {"label": "净 Delta", "value": "+142", "sub": "看涨敞口 · 短PUT+LEAP", "color": TEXT},
        {"label": "Beta加权Δ (SPY)", "value": "+1.8", "sub": "≈ 1.8 手 SPY", "color": TEXT},
        {"label": "净 Theta", "value": "+$86/日", "sub": "时间价值净流入", "color": GREEN},
        {"label": "净 Vega", "value": "-$210", "sub": "IV 上升不利", "color": GOLD},
        {"label": "净 Gamma", "value": "-12", "sub": "临近到期加速", "color": GRAY},
    ]

    kpis = [
        {"label": "组合市值", "value": _fmt_usd(b.portfolio_value),
         "sub": f"{len({p.ticker for p in pf.positions})} 标的 · {len(pf.positions) + total_leaps} 合约",
         "subColor": MUTE, "color": TEXT, "bg": "#0b0f14"},
        {"label": "未实现盈亏", "value": f"+${b.unrealized_pnl:,.0f}",
         "sub": f"+{b.unrealized_pnl_pct:.2f}% 今日", "subColor": GREEN, "color": GREEN, "bg": "#0b0f14"},
        {"label": "可用现金(含 BOXX)", "value": _fmt_usd(b.cash + b.boxx),
         "sub": f"现金 {_fmt_usd(b.cash)} + BOXX {_fmt_usd(b.boxx)}",
         "subColor": MUTE, "color": TEXT, "bg": "#0b0f14"},
        {"label": "权利金 · 本月", "value": f"+${b.premium_month:,.0f}",
         "sub": f"YTD {_fmt_usd(b.premium_ytd)}", "subColor": GREEN, "color": GREEN, "bg": "#0b0f14"},
        {"label": "待止盈信号", "value": f"{tp_count} 合约",
         "sub": "见右侧提醒 →", "subColor": GREEN, "color": GREEN, "bg": "#0e1a12"},
    ]

    def kind_color(contract: str) -> str:
        return BLUE if contract.startswith("PUT") else GREEN

    ledger = [{
        "date": l.date, "t": l.ticker, "contract": l.contract, "act": l.action,
        "type": l.action_type, "held": l.held, "kindColor": kind_color(l.contract),
        "actColor": {"止盈": GREEN, "到期": GRAY, "滚仓": BLUE, "21天": GOLD}.get(l.action_type, GRAY),
        "prem": (f"+${l.premium:g}" if l.premium >= 0 else f"-${abs(l.premium):g}"),
        "premColor": GREEN if l.premium >= 0 else RED,
        "ann": l.annualized,
    } for l in pf.ledger]

    strat_counts = {
        "全部": len(pf.positions),
        "Wheel": wheel_n,
        "PMCC": sum(1 for p in pf.positions if p.strategy == "PMCC"),
    }

    return {
        "meta": {
            "source": pf.source, "accountId": pf.account_id, "status": pf.status,
            "tpPct": round(TP_TARGET * 100),
            "earlyFloorPct": round(EARLY_FLOOR * 100),
        },
        "kpis": kpis,
        "stratAlloc": strat_alloc,
        "greeks": greeks,
        "positions": positions,
        "posCount": len(positions),
        "stratCounts": strat_counts,
        "premAccum": {
            "ytd": _fmt_usd(b.premium_ytd),
            "bars": _prem_bars(pf),
            "monthDelta": f"+${b.premium_month:,.0f}",
            "target": _fmt_usd(pf.premium_target),
        },
        "alerts": alerts,
        "alertCount": tp_count,
        "events": events,
        "leaps": leaps,
        "holdings": holdings,
        "equity": _equity(pf),
        "ledger": ledger,
        "apiRows": API_ROWS,
    }
