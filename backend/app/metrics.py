"""Metrics engine.

Turns raw domain facts (domain.Portfolio) into the fully-computed view model
the dashboard renders. This is a faithful Python port of the take-profit /
signal / annualization logic from the original "Wheel Deck" design so the live
platform behaves identically to the mock. All take-profit-dependent fields are
recomputed for the `tp` the client requests.
"""
from __future__ import annotations

import datetime as dt
from typing import Any, Optional

from . import history
from .config import settings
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
# Two primary exits (classic Wheel):
#   1. 50% profit target — close once half the credit is captured.
#   2. 21-DTE management — at 21 days to expiration, close/roll regardless of
#      P&L (gamma risk rises into expiry).
# Plus an EARLY exit when premium came in fast: if you've banked a lot per unit
# of time, lock it in before the target. "Per unit time" needs a holding period;
# when that's unknown (a live positions snapshot has no open date) we use a
# capture-vs-time-remaining proxy — a lot captured with lots of DTE still left
# means it came in fast.
TP_TARGET = 0.50            # 50% profit target
EARLY_FLOOR = 0.40          # early exit considered from 40% up
EARLY_VELOCITY = 2.0        # "fast" = captured ≥ 2× as quickly as time elapsed
MANAGE_DTE = 21             # 21-DTE management rule
EARLY_DTE_REMAIN = 25       # proxy: ≥40% captured while still ≥25 DTE left ⇒ fast


def _fmt_usd(n: float) -> str:
    """$1,234 with thousands separators, matching toLocaleString('en-US')."""
    return "$" + f"{round(n):,}"


def _signed(n: float) -> str:
    """+$1,234 / -$1,234 with a leading sign."""
    return ("+$" if n >= 0 else "-$") + f"{abs(round(n)):,}"


def _mmdd(iso: str) -> str:
    """'2026-07-20' -> '7/20' for the curve's x-axis labels."""
    try:
        d = dt.date.fromisoformat(iso)
        return f"{d.month}/{d.day}"
    except (ValueError, TypeError):
        return iso


def _signal(cap: float, held: Optional[int], total_dte: Optional[int],
            dte_left: Optional[int]) -> dict[str, Any]:
    """Take-profit signal for a short option.

    Priority (first match wins):
      1. underwater                 -> monitor
      2. captured fast (efficiency) -> take profit EARLY, before the 50% target.
         - known holding period: velocity = captured% ÷ time-elapsed ≥ 2×
           (e.g. 40% in 2 days with 30 DTE left).
         - unknown holding period (live snapshot): proxy — ≥40% captured while
           still ≥25 DTE from expiry ⇒ it came in fast, bank it.
      3. reached 50%                -> take profit (★ if it was also quick)
      4. ≤21 DTE                    -> manage / roll (gamma risk into expiry)
      5. approaching (≥40%)          -> watch
      6. otherwise                  -> hold
    """
    tp_pct = round(TP_TARGET * 100)
    known = held is not None and total_dte
    time_frac = (held / total_dte) if known else 0.0
    # efficiency: profit captured relative to time spent. >1 means you're
    # collecting premium faster than the clock is running.
    vel = cap / time_frac if cap > 0 and time_frac > 0 else 0.0
    fast_known = known and cap >= EARLY_FLOOR and vel >= EARLY_VELOCITY
    fast_proxy = (not known and cap >= EARLY_FLOOR
                  and dte_left is not None and dte_left >= EARLY_DTE_REMAIN)
    fast = fast_known or fast_proxy

    if cap < 0:
        return dict(sigLabel="监控 ▼", sigBg="#2a1416", sigTxt=RED, sigBd="#4a1d20",
                    tp=False, accent=RED, reason="期权浮亏 · 标的逼近行权价")
    # 2. fast winner — take profit early even before the 50% target
    if fast and cap < TP_TARGET:
        reason = (f"{held} 天已收 {cap * 100:.0f}% · 效率 {vel:.1f}× · 时间价值大头已到手,建议提前止盈"
                  if fast_known else
                  f"已收 {cap * 100:.0f}% 且仍剩 {dte_left} DTE · 权利金收得快,建议提前止盈")
        return dict(sigLabel="提前止盈 ★", sigBg="#12261a", sigTxt=GREEN, sigBd="#1c5a30",
                    tp=True, accent=GREEN, reason=reason)
    # 3. reached the 50% target
    if cap >= TP_TARGET:
        if fast or (held is not None and held <= 7):
            return dict(sigLabel="提前止盈 ★", sigBg="#12261a", sigTxt=GREEN, sigBd="#1c5a30",
                        tp=True, accent=GREEN,
                        reason=(f"已达 {tp_pct}% 且仅持有 {held} 天 · 效率极高" if held is not None
                                else f"已达 {tp_pct}% · 效率极高"))
        return dict(sigLabel="达标 · 可止盈", sigBg="#12261a", sigTxt=GREEN, sigBd="#1c3a26",
                    tp=True, accent=GREEN, reason=f"已达 {tp_pct}% 止盈目标")
    # 4. 21-DTE management rule
    if dte_left is not None and dte_left <= MANAGE_DTE:
        return dict(sigLabel=f"{dte_left}DTE · 建议平/展", sigBg="#241d10", sigTxt=GOLD, sigBd="#3a2f18",
                    tp=True, accent=GOLD, reason=f"剩 {dte_left} DTE · 进入 21 DTE 管理区 · 平仓或展期")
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
        ann = ((captured / p.collateral) * (365 / p.held)
               if p.collateral and p.held else None)
        # prefer an explicit days-to-expiry from the contract; else derive it
        dte_left = p.dte_left if p.dte_left is not None else (
            (p.total_dte - p.held) if p.total_dte is not None and p.held is not None else None)
        sig = _signal(cap, p.held, p.total_dte, dte_left)
        ev = pf.events.get(p.ticker)

        # per-leg delta / theta — shown in their own columns (Δ, Θ/日)
        delta_text = f"{p.delta:.2f}" if p.delta is not None else "—"
        theta_text = _signed(p.theta) if p.theta is not None else "—"
        theta_color = (GREEN if (p.theta or 0) >= 0 else RED) if p.theta is not None else GRAY

        has_event, ev_label = False, ""
        ev_color, ev_bg, ev_bd = GRAY, "#12181f", "#1c242e"
        if ev and ev.earnings_in is not None:
            has_event, ev_label = True, f"⚡{ev.earnings_in}d"
            if dte_left is not None and ev.earnings_in <= dte_left:
                ev_color, ev_bg, ev_bd = RED, "#2a1416", "#4a1d20"
        elif ev and ev.exdiv_in is not None:
            has_event, ev_label = True, f"💲{ev.exdiv_in}d"
            if dte_left is not None and ev.exdiv_in <= dte_left and p.kind == "CALL":
                ev_color, ev_bg, ev_bd = GOLD, "#241d10", "#3a2f18"

        is_pmcc = p.strategy == "PMCC"
        # group + badge by option role: 卖PUT / 备兑CALL (PMCC and naked flagged)
        group = "卖PUT" if p.kind == "PUT" else "备兑CALL"
        if p.kind == "PUT":
            badge, b_col, b_bg, b_bd = "卖PUT", BLUE, "#12233a", "#1c3a5a"
        elif is_pmcc:
            badge, b_col, b_bg, b_bd = "PMCC", TEAL, "#0f2320", "#1a3a35"
        elif not p.covered:
            badge, b_col, b_bg, b_bd = "裸CALL", RED, "#2a1416", "#4a1d20"
        else:
            badge, b_col, b_bg, b_bd = "备兑", GREEN, "#12261a", "#1c3a26"
        qty = f" ×{p.contracts}" if p.contracts and p.contracts != 1 else ""
        contract_text = f"{p.kind} ${p.strike:g}{qty}"
        out.append({
            "t": p.ticker,
            "strat": p.strategy,
            "group": group,
            "kind": p.kind,
            "hasEvent": has_event, "evLabel": ev_label,
            "evColor": ev_color, "evBg": ev_bg, "evBd": ev_bd,
            "stratBadge": badge,
            "stratColor": b_col,
            "stratBg": b_bg,
            "stratBd": b_bd,
            "kindColor": BLUE if p.kind == "PUT" else GREEN,
            "contractText": contract_text,
            "capW": f"{max(0.0, min(1.0, cap)) * 100:.4g}%",
            "capColor": _cap_color(cap),
            "capText": f"{cap * 100:.0f}%",
            "capTextColor": RED if cap < 0 else TEXT,
            "tpLineW": f"{round(TP_TARGET * 100)}%",
            # time marker only when the holding period is known
            "timeW": (f"{p.held / p.total_dte * 100:.4g}%"
                      if p.held is not None and p.total_dte else None),
            "collectedText": f"+${captured:,.0f}" if captured >= 0 else f"-${abs(captured):,.0f}",
            "collectedColor": GREEN if captured >= 0 else RED,
            "entryText": f"${p.entry:,.0f}",
            "timeText": (f"{'~' if p.held_approx else ''}持有{p.held}d"
                         if p.held is not None and p.total_dte else "—"),
            "dteLeftText": (f"DTE {dte_left}" if dte_left is not None else "—"),
            "dteColor": GOLD if (dte_left is not None and dte_left <= MANAGE_DTE) else MUTE,
            "sigLabel": sig["sigLabel"], "sigBg": sig["sigBg"],
            "sigTxt": sig["sigTxt"], "sigBd": sig["sigBd"],
            "annText": (f"{ann * 100:.0f}%" if ann is not None else "—"),
            "annColor": GREEN if cap >= EARLY_FLOOR else SUB,
            "deltaText": delta_text,
            "thetaText": theta_text, "thetaColor": theta_color,
            # numeric keys for client-side sorting
            "capNum": cap, "dteNum": (dte_left if dte_left is not None else 99999),
            # carried for alerts / events
            "_tp": sig["tp"], "_accent": sig["accent"], "_reason": sig["reason"],
            "_cap": cap, "_contract": contract_text, "_dteLeft": dte_left,
            # carried for the action list
            "_kind": p.kind, "_delta": p.delta, "_collateral": p.collateral,
            "_contracts": p.contracts, "_strike": p.strike,
        })
    # default order: biggest opportunities first (client can re-sort)
    out.sort(key=lambda r: (not r["_tp"], -r["_cap"]))
    return out


def _leaps(pf: Portfolio) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    # covered (PMCC) first, then uncovered — matches design ordering
    ordered = [l for l in pf.leaps if l.covered] + [l for l in pf.leaps if not l.covered]
    for o in ordered:
        pl = o.now - o.cost
        plpct = pl / o.cost if o.cost else 0.0
        roll = o.dte < 120 or (o.delta is not None and o.delta < 0.70)
        qty = f" ×{o.contracts}" if o.contracts and o.contracts != 1 else ""

        row: dict[str, Any] = {
            "t": o.ticker,
            "contract": f"CALL ${o.strike:g}{qty}",
            "meta": f"{o.dte}d · Δ {o.delta:.2f}" if o.delta is not None else f"{o.dte}d",
            "cost": _fmt_usd(o.cost),
            "now": _fmt_usd(o.now),
            "pl": (f"+${abs(pl):,.0f}" if pl >= 0 else f"-${abs(pl):,.0f}")
                  + f" ({'+' if plpct >= 0 else ''}{plpct * 100:.1f}%)",
            "plColor": GREEN if pl >= 0 else RED,
            "plW": f"{min(abs(plpct), 0.6) / 0.6 * 100:.4g}%",
            "extrinsic": f"${o.extrinsic:g}" if o.extrinsic is not None else "—",
            "theta": f"θ {o.theta:g}/d" if o.theta is not None else "",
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
        pnl_pct = (h.last - h.orig_cost) / h.orig_cost if h.orig_cost else 0.0

        if h.collected <= 0:
            # No premium attributed yet (fresh live snapshot) — show plain P&L,
            # not a misleading "0% 追租" bar.
            up = h.last >= h.orig_cost
            out.append({
                "t": h.ticker, "sh": f"{h.shares} 股",
                "origText": f"${h.orig_cost:.2f}", "effText": f"${h.orig_cost:.2f}",
                "perShText": "收租待接入", "collectedText": "—",
                "lastText": f"${h.last:.2f}",
                "barW": f"{min(abs(pnl_pct), 0.5) / 0.5 * 100:.4g}%",
                "barColor": GREEN if up else RED,
                "barLabel": f"浮动 {'+' if pnl_pct >= 0 else ''}{pnl_pct * 100:.1f}%",
                "statusL": "浮盈" if up else "浮亏",
                "statusBg": "#12261a" if up else "#2a1416",
                "statusTx": GREEN if up else RED,
                "statusBd": "#1c3a26" if up else "#4a1d20",
                "beText": f"现价 vs 成本 {'+' if pnl_pct >= 0 else ''}{pnl_pct * 100:.1f}%",
            })
            continue

        label = ("现价已高于原始成本" if h.last >= h.orig_cost else "收租已覆盖浮亏") \
            if covered else f"收租覆盖浮亏 {cover_pct * 100:.0f}%"
        out.append({
            "t": h.ticker, "sh": f"{h.shares} 股",
            "origText": f"${h.orig_cost:.2f}", "effText": f"${eff:.2f}",
            "perShText": f"−${per_sh:.2f}/股", "collectedText": f"+${h.collected:,.0f}",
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
    """Earnings / ex-div reminders derived from open positions. Sorted by day.
    One row per (name, event) — the riskiest leg's coloring wins."""
    out: list[dict[str, Any]] = []
    seen: dict[tuple, int] = {}
    for p in positions:
        ev = pf.events.get(p["t"])
        if not ev:
            continue
        is_call = p.get("_kind") == "CALL"
        dl = p.get("_dteLeft") if p.get("_dteLeft") is not None else 99
        if ev.earnings_in is not None:
            risk = ev.earnings_in <= dl
            row = {
                "t": p["t"], "icon": "⚡", "type": "财报", "day": ev.earnings_in,
                "tag": f"T-{ev.earnings_in}d",
                "note": "到期前 · 缺口/被指派风险↑" if risk else "到期后 · 影响小",
                "accent": RED if risk else MUTE,
            }
            k = (p["t"], "财报")
            if k not in seen:
                seen[k] = len(out)
                out.append(row)
            elif risk and out[seen[k]]["accent"] == MUTE:
                out[seen[k]] = row          # a riskier leg upgrades the row
        if ev.exdiv_in is not None:
            risk = ev.exdiv_in <= dl and is_call
            row = {
                "t": p["t"], "icon": "💲",
                "type": f"除息 ${ev.dividend:g}" if ev.dividend else "除息",
                "day": ev.exdiv_in, "tag": f"T-{ev.exdiv_in}d",
                "note": "短 CALL 早期被指派风险" if risk else "对短 PUT 影响小",
                "accent": GOLD if risk else MUTE,
            }
            k = (p["t"], "除息")
            if k not in seen:
                seen[k] = len(out)
                out.append(row)
            elif risk and out[seen[k]]["accent"] == MUTE:
                out[seen[k]] = row
    out.sort(key=lambda e: e["day"])
    return out


def _autoscale(vals: list[float], pad: float = 0.08) -> tuple[float, float]:
    """A [lo, hi] band around the values with a little headroom, never zero-width."""
    lo, hi = min(vals), max(vals)
    if hi == lo:
        span = abs(hi) or 1.0
        return lo - span * 0.5, hi + span * 0.5
    span = hi - lo
    return lo - span * pad, hi + span * pad


def _equity(series: list[tuple[str, float, float]], eq_name: str, prem_name: str,
            nlv_fallback: float) -> dict[str, Any]:
    """Build the equity curve from a (label, equity, premium) series.

    Both lines auto-scale to their own range, so it works for the demo's
    monthly history and a fresh daily-snapshot series alike.
    """
    labels = [s[0] for s in series]
    eq_vals = [s[1] for s in series]
    pr_vals = [s[2] for s in series]
    n = len(series)
    base = {"grid": [{"y": 40}, {"y": 100}, {"y": 160}],
            "months": labels, "eqName": eq_name, "premName": prem_name,
            "xFirst": labels[0] if labels else "", "xLast": labels[-1] if labels else ""}
    if n < 2:
        return {**base, "eqLine": "", "premLine": "", "eqArea": "",
                "eqLabel": _fmt_usd(eq_vals[-1] if eq_vals else nlv_fallback),
                "premLabel": _signed(pr_vals[-1]) if pr_vals else "—",
                "eqTop": "", "eqBot": "", "premTop": "", "premBot": ""}

    eq_lo, eq_hi = _autoscale(eq_vals)
    pr_lo, pr_hi = _autoscale(pr_vals)

    def X(i: int) -> float:
        return 20 + i / (n - 1) * 960

    def Y(v: float, lo: float, hi: float) -> float:
        return 180 - (v - lo) / (hi - lo) * 160

    eq_pts = [f"{X(i):.1f},{Y(v, eq_lo, eq_hi):.1f}" for i, v in enumerate(eq_vals)]
    pr_pts = [f"{X(i):.1f},{Y(v, pr_lo, pr_hi):.1f}" for i, v in enumerate(pr_vals)]
    return {
        **base,
        "eqLine": " ".join(eq_pts),
        "premLine": " ".join(pr_pts),
        "eqArea": "M20,180 L" + " L".join(eq_pts) + " L980,180 Z",
        "eqLabel": _fmt_usd(eq_vals[-1]),
        "premLabel": _signed(pr_vals[-1]),
        # y-axis bounds (the actual data range, not the padded scale)
        "eqTop": _fmt_usd(max(eq_vals)), "eqBot": _fmt_usd(min(eq_vals)),
        "premTop": _signed(max(pr_vals)), "premBot": _signed(min(pr_vals)),
    }


def _prem_bars(series: list[tuple[str, float, float]]) -> list[dict[str, str]]:
    """Recent premium trend as a small sparkline of bar heights + color ramp.

    For the demo (monthly cumulative premium) this is month-over-month growth;
    for a live snapshot series it's the last points of the premium value.
    """
    if len(series) < 2:
        return []
    pr = [s[2] for s in series]
    # if the series is monotonic cumulative (demo), show deltas; else show levels
    deltas = [pr[i] - pr[i - 1] for i in range(1, len(pr))]
    monotonic = all(d >= 0 for d in deltas)
    vals = deltas[-7:] if monotonic else pr[-7:]
    lo = min(vals + [0.0])
    hi = max(vals + [0.0])
    rng = (hi - lo) or 1.0
    bars = []
    for i, v in enumerate(vals):
        frac = i / max(len(vals) - 1, 1)
        color = GREEN if frac >= 0.7 else ("#2a5a3a" if frac >= 0.45 else "#1c3a26")
        bars.append({"h": f"{max((v - lo) / rng * 100, 8):.0f}%", "color": color})
    return bars


def _premium_kpi(pf: Portfolio, b: Any) -> dict[str, Any]:
    """The '权利金 · 本月' KPI — real realized from the blotter when available."""
    if pf.has_trades:
        color = GREEN if pf.realized_month >= 0 else RED
        return {"label": "权利金 · 本月(已实现)", "value": _signed(pf.realized_month),
                "sub": f"{pf.realized_period} {_signed(pf.realized_window)}",
                "subColor": color, "color": color, "bg": "#0e1a12"}
    if b.premium_month:
        return {"label": "权利金 · 本月", "value": _signed(b.premium_month),
                "sub": f"YTD {_fmt_usd(b.premium_ytd)}", "subColor": GREEN,
                "color": GREEN, "bg": "#0b0f14"}
    return {"label": "权利金 · 本月", "value": "待接入", "sub": "由平仓成交累计",
            "subColor": MUTE, "color": MUTE, "bg": "#0b0f14"}


def _weekday_gap(as_of: str, today: dt.date) -> int:
    """Trading (weekday) days from as_of (exclusive) to today (inclusive)."""
    try:
        d = dt.date.fromisoformat(as_of)
    except (ValueError, TypeError):
        return 0
    gap, cur = 0, d
    while cur < today:
        cur += dt.timedelta(days=1)
        if cur.weekday() < 5:  # Mon–Fri
            gap += 1
    return gap


def staleness_warning(as_of: str, label: str = "数据") -> Optional[str]:
    """Warn when the snapshot's settled date is >1 trading day behind today —
    i.e. a refresh likely didn't run or Flex didn't update (weekends handled)."""
    gap = _weekday_gap(as_of, dt.date.today())
    if gap > 1:
        return (f"{label}可能陈旧:最新结算日 {as_of},已落后 {gap} 个交易日 "
                f"—— 检查 ./refresh.sh 是否运行、Flex 是否更新")
    return None


def data_health() -> list[dict[str, Any]]:
    """Per-account refresh outcome — answers "can I trust these numbers?".

    Reads the pull log rather than the snapshot's own date: a failed pull
    leaves the previous snapshot in place, which on its own still looks fresh.
    """
    from . import pull_state

    rows: list[dict[str, Any]] = []
    for acct, s in sorted(pull_state.load().items()):
        stmt = s.get("statementDate") or "—"
        gap = _weekday_gap(stmt, dt.date.today()) if stmt != "—" else 99
        ok = bool(s.get("ok"))
        if not ok:
            status, color = "拉取失败", RED
        elif gap > 1:
            status, color = f"落后 {gap} 个交易日", GOLD
        else:
            status, color = "最新", GREEN
        rows.append({
            "account": acct,
            "statementDate": stmt,
            "positions": int(s.get("positions") or 0),
            "at": (s.get("at") or "").replace("T", " ")[:16],
            "lastOk": (s.get("lastOk") or "").replace("T", " ")[:16],
            "ok": ok,
            "error": s.get("error") or "",
            "status": status,
            "color": color,
        })
    return rows


def _assignment_risk(pf: Portfolio) -> dict[str, Any]:
    """接货预警 — short puts whose |Δ| ≥ 0.45 are near/into the money and at real
    risk of assignment. Value = count, status = total assignment principal."""
    puts = [p for p in pf.positions if p.kind == "PUT"]
    have_delta = [p for p in puts if p.delta is not None]
    if not have_delta:
        return {"label": "接货预警", "value": "—", "status": "待接入 Δ", "color": MUTE,
                "target": "卖PUT |Δ|≥0.45 视为逼近接货 · 数值=张数,状态=接货本金"}
    at_risk = [p for p in have_delta if p.delta >= 0.45]
    n = sum(p.contracts for p in at_risk)
    principal = sum(p.collateral for p in at_risk)
    # Time matters: a high-Δ put inside the roll window needs a decision now,
    # while the same Δ two months out still has time to recover.
    win = settings.assignment_dte
    urgent = [p for p in at_risk if (p.dte_left or 999) <= win]
    n_urgent = sum(p.contracts for p in urgent)
    principal_urgent = sum(p.collateral for p in urgent)
    nlv = pf.balances.portfolio_value or 1

    # Deep ITM — Δ this high is effectively already assigned; rolling for a
    # credit gets hard and the shares are the realistic outcome.
    deep_d = settings.assignment_deep_delta
    deep = [p for p in at_risk if p.delta >= deep_d]
    n_deep = sum(p.contracts for p in deep)
    principal_deep = sum(p.collateral for p in deep)

    if n == 0:
        status, color = "无逼近", GREEN
    else:
        status = f"本金 {_fmt_usd(principal)}"
        if n_urgent:
            status += f" · {win}日内 {n_urgent}张"
        if n_deep:
            status += f" · 深ITM {n_deep}张 {_fmt_usd(principal_deep)}"
        # red when an actionable slice is material, or the whole book is heavy
        if (principal_urgent > nlv * 0.10 or principal_deep > nlv * 0.05
                or principal > nlv * 0.3):
            color = RED
        else:
            color = GOLD
    return {"label": "接货预警", "value": f"{n} 张逼近", "status": status, "color": color,
            "target": f"卖PUT Δ≥0.45 逼近接货 · 数值=张数,状态=接货本金 · "
                      f"{win}日内=进入处理窗口(需 roll 或备接货) · "
                      f"深ITM=Δ≥{deep_d:.2f} 实质已接货,需备 {_fmt_usd(principal_deep)} 现金"}


def _underlying_capital(pf: Portfolio) -> dict[str, float]:
    """Worst-case capital committed per underlying = cash-secured put principal
    (if assigned) + held shares + LEAP market value."""
    cap: dict[str, float] = {}
    for p in pf.positions:
        if p.kind == "PUT":
            cap[p.ticker] = cap.get(p.ticker, 0.0) + p.collateral
    for h in pf.lots:
        cap[h.ticker] = cap.get(h.ticker, 0.0) + h.shares * h.last
    for l in pf.leaps:
        cap[l.ticker] = cap.get(l.ticker, 0.0) + l.now
    return cap


def _wcea(pf: Portfolio) -> dict[str, Any]:
    """Worst-case Equity Allocation — leverage gauge. If EVERY short put were
    assigned, total long exposure ÷ NLV: ≤100% equity-covered (no leverage),
    above needs margin — the excess is the leverage."""
    nlv = pf.balances.portfolio_value or 1
    exposure = sum(_underlying_capital(pf).values())
    pct = exposure / nlv * 100

    # How much exposure must come off to land under each threshold.
    def _cut(target_pct: float) -> float:
        return max(0.0, exposure - nlv * target_pct / 100)

    cut150, cut130 = _cut(150), _cut(130)

    if pct <= 100:
        status, color = "无杠杆", GREEN
    elif pct <= 130:
        status, color = "温和杠杆", TEAL
    elif pct <= 150:
        status, color = f"提醒 · 减 {_fmt_usd(cut130)}→130%", GOLD
    else:
        status, color = f"警报 · 减 {_fmt_usd(cut150)}→150%", RED

    target = "全PUT接货+持仓 ÷ 净值 · >130% 提醒 · >150% 警报"
    if cut130 > 0:
        target += (f" · 当前敞口 {_fmt_usd(exposure)}:降至150%需减 "
                   f"{_fmt_usd(cut150)},降至130%需减 {_fmt_usd(cut130)}")
    return {"label": "最坏情况权益占用", "value": f"{pct:.0f}%",
            "target": target, "status": status, "color": color}


def _cash_coverage(pf: Portfolio) -> dict[str, Any]:
    """现金覆盖率 = (现金 + BOXX) ÷ 全部卖PUT接货本金 — can you take assignment?"""
    b = pf.balances
    put_principal = sum(p.collateral for p in pf.positions if p.kind == "PUT")
    cash = b.cash + b.boxx
    if put_principal <= 0:
        return {"label": "现金覆盖率(接货)", "value": "—", "target": "现金+BOXX ÷ 接货本金",
                "status": "无卖PUT", "color": MUTE}
    pct = cash / put_principal * 100
    if pct >= 100:
        status, color = "全额可接", GREEN
    elif pct >= 50:
        status, color = "部分覆盖", GOLD
    else:
        status, color = "缺口大", RED
    return {"label": "现金覆盖率(接货)", "value": f"{pct:.0f}%",
            "target": "现金+BOXX ÷ 接货本金", "status": status, "color": color}


def action_list(positions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """今日待处理 — turns the deck's state into a ranked to-do list.

    The panel already knows each leg's take-profit signal, Δ and DTE; what it
    never did was say "so do this". Rules, most urgent first:

      1 深度实值 (Δ≥deep)      → 接货 or roll down/out; the shares are coming
      2 管理窗口 (≤21DTE, Δ高) → roll before gamma bites
      3 达到止盈线              → close and free the collateral
      4 浮亏且逼近行权          → watch / prepare

    A leg matches at most once, at its highest-priority rule.
    """
    deep_d = settings.assignment_deep_delta
    win = settings.assignment_dte
    out: list[dict[str, Any]] = []
    for p in positions:
        d, dte, cap = p.get("_delta"), p.get("_dteLeft"), p.get("_cap") or 0.0
        short_put = p.get("_kind") == "PUT"
        base = {
            "t": p["t"], "contract": p["_contract"],
            "capText": f"{cap * 100:.0f}%",
            "dteText": (f"{dte}d" if dte is not None else "—"),
            "deltaText": (f"Δ{d:.2f}" if d is not None else "Δ—"),
            "amountText": _fmt_usd(p.get("_collateral") or 0),
        }
        amt = float(p.get("_collateral") or 0)
        if short_put and d is not None and d >= deep_d:
            out.append({**base, "prio": 1, "action": "接货 / 下移展期", "color": RED,
                        "amount": amt,
                        "reason": f"Δ{d:.2f} 深度实值 · 需备 {_fmt_usd(amt)} 现金"})
        elif d is not None and d >= 0.45 and dte is not None and dte <= win:
            out.append({**base, "prio": 2, "action": "展期 (roll)", "color": GOLD,
                        "amount": amt,
                        "reason": f"剩 {dte} DTE 且 Δ{d:.2f} · 进入管理窗口,gamma 加速"})
        elif p.get("_tp"):
            out.append({**base, "prio": 3, "action": "平仓止盈", "color": GREEN,
                        "amount": amt,
                        "reason": p.get("_reason") or f"已收 {cap * 100:.0f}%"})
        elif cap < 0 and d is not None and d >= 0.45:
            out.append({**base, "prio": 4, "action": "监控", "color": TEAL,
                        "amount": amt,
                        "reason": f"浮亏且 Δ{d:.2f} 逼近行权价"})
    # within a priority, biggest capital at stake first
    out.sort(key=lambda r: (r["prio"], -r["amount"]))
    return out


def assignment_cash(pf: Portfolio) -> dict[str, Any]:
    """接货现金准备 — 现金覆盖率与接货预警本是一组数,分开看不出"还差多少钱"。

    Near-term = the short puts already flagged as 逼近接货 (Δ≥0.45) that fall
    inside the roll window, i.e. what could actually land in the account soon.
    The gap is then measured against real cash, and against what could be
    liquidated (shares + LEAPs) if the gap has to be closed.
    """
    b = pf.balances
    win = settings.assignment_dte
    puts = [p for p in pf.positions if p.kind == "PUT"]
    near = [p for p in puts
            if p.delta is not None and p.delta >= 0.45 and (p.dte_left or 999) <= win]

    need_near = sum(p.collateral for p in near)
    need_all = sum(p.collateral for p in puts)
    cash = b.cash + b.boxx
    liquid = (sum(h.shares * h.last for h in pf.lots) + sum(l.now for l in pf.leaps))
    gap = max(0.0, need_near - cash)

    if need_near <= 0:
        verdict, vcolor = f"{win} 日内无逼近接货", GREEN
    elif gap <= 0:
        verdict, vcolor = "现金足以接货", GREEN
    elif gap <= liquid:
        pct = gap / liquid * 100 if liquid else 0
        verdict, vcolor = f"需变现 {_fmt_usd(gap)}(约持仓的 {pct:.0f}%)", GOLD
    else:
        verdict, vcolor = f"现金+可变现仍缺 {_fmt_usd(gap - liquid)}", RED

    rows = [
        {"label": f"{win} 日内接货本金", "value": _fmt_usd(need_near),
         "color": GOLD if need_near else MUTE,
         "hint": f"Δ≥0.45 且 {win} 日内到期的卖PUT · {len(near)} 张"},
        {"label": "全部卖PUT接货本金", "value": _fmt_usd(need_all), "color": SUB,
         "hint": "所有在场卖PUT全被接的极端情形"},
        {"label": "可用现金", "value": _fmt_usd(cash), "color": TEAL,
         "hint": "现金 + BOXX 等现金等价物"},
        {"label": "缺口", "value": _fmt_usd(gap),
         "color": RED if gap > 0 else GREEN,
         "hint": f"{win} 日内接货本金 − 可用现金"},
        {"label": "可变现(正股+LEAP)", "value": _fmt_usd(liquid), "color": SUB,
         "hint": "缺口需要平仓时能动用的资产"},
    ]
    return {"rows": rows, "verdict": verdict, "verdictColor": vcolor,
            "gap": round(gap, 2)}


def _concentration(pf: Portfolio) -> dict[str, Any]:
    """集中度 = 最大单一标的敞口 ÷ 净值."""
    nlv = pf.balances.portfolio_value or 1
    cap = _underlying_capital(pf)
    if not cap:
        return {"label": "最大单标的集中度", "value": "—", "target": "最大标的 ÷ 净值 · ≤25%",
                "status": "无持仓", "color": MUTE}
    top_sym = max(cap, key=cap.get)
    pct = cap[top_sym] / nlv * 100
    if pct <= 25:
        status, color = "分散", GREEN
    elif pct <= 40:
        status, color = "偏集中", GOLD
    else:
        status, color = "过度集中", RED
    return {"label": "最大单标的集中度", "value": f"{top_sym} {pct:.0f}%",
            "target": "最大标的 ÷ 净值 · ≤25%", "status": status, "color": color}


def _health(b: Any, net_theta: Optional[float]) -> list[dict[str, Any]]:
    """Portfolio-health gauges with target bands (as hints, not hard rules)."""
    nlv = b.portfolio_value
    items: list[dict[str, Any]] = []

    # daily theta ÷ NLV — target 0.05–0.10%/day
    if net_theta is not None and nlv:
        tp = net_theta / nlv * 100
        if tp < 0.10:
            status, color = "偏低", TEAL
        elif tp <= 0.20:
            status, color = "合理", GREEN
        else:
            status, color = "偏高", GOLD
        items.append({"label": "每日 Theta / 净值", "value": f"{tp:.2f}%/日",
                      "target": "目标 0.10–0.20%", "status": status, "color": color})
    else:
        items.append({"label": "每日 Theta / 净值", "value": "—",
                      "target": "目标 0.10–0.20%", "status": "待接入 Greeks", "color": MUTE})

    return items


def _daily_chart(day_rows: list[tuple[str, float]], keep: int = 14) -> dict[str, Any]:
    """Daily realized values as a zero-baseline chart: green up / red down,
    with y-axis value labels (same shape the Intraday deck's chart uses)."""
    day_rows = list(day_rows)[-keep:]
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


_DIST_COLORS = [BLUE, GREEN, TEAL, GOLD, "#7dbcff", "#a371f7", GRAY]


def _bars(pairs: list[tuple[str, float]]) -> list[dict[str, Any]]:
    total = sum(v for _, v in pairs) or 1.0
    out = []
    for i, (label, v) in enumerate(pairs):
        out.append({"label": label, "value": _fmt_usd(v),
                    "pct": f"{v / total * 100:.0f}%",
                    "w": f"{v / total * 100:.4g}%",
                    "color": _DIST_COLORS[i % len(_DIST_COLORS)]})
    return out


def _top_bars(pairs: list[tuple[str, float]]) -> list[dict[str, Any]]:
    """All underlyings by value (descending), as distribution bars."""
    ranked = sorted(((s, v) for s, v in pairs if v > 0), key=lambda kv: kv[1], reverse=True)
    return _bars(ranked) if ranked else []


def _distributions(pf: Portfolio) -> list[dict[str, Any]]:
    """Right-rail charts — collateral usage and holdings kept as SEPARATE views."""
    dists: list[dict[str, Any]] = []

    # 1) 担保占用 · 按标的 — cash-secured PUT principal only (真正锁定的担保).
    #    Covered calls are backed by owned shares, not cash, so they don't appear.
    csp: dict[str, float] = {}
    for p in pf.positions:
        if p.kind == "PUT":
            csp[p.ticker] = csp.get(p.ticker, 0.0) + p.collateral
    bars = _top_bars(list(csp.items()))
    if bars:
        dists.append({"title": "现金担保占用 · 卖PUT", "bars": bars})

    # 2) 持仓分布 — what you actually hold: shares + LEAP market value + cash(含BOXX)
    hold: dict[str, float] = {}
    for h in pf.lots:
        hold[h.ticker] = hold.get(h.ticker, 0.0) + h.shares * h.last
    for l in pf.leaps:
        hold[l.ticker] = hold.get(l.ticker, 0.0) + l.now
    cash = pf.balances.cash + pf.balances.boxx
    if cash > 0:
        hold["现金+BOXX"] = cash
    bars = _top_bars(list(hold.items()))
    if bars:
        dists.append({"title": "持仓分布 · 正股 + LEAP + 现金", "bars": bars})

    # 3) 板块资金分布 — worst-case capital per underlying (put principal +
    #    shares + LEAP, same口径 as WCEA) grouped by sector, so hidden sector
    #    concentration (e.g. semis via 5 different tickers) becomes visible.
    sec = _sector_capital(pf)
    bars = _top_bars(list(sec.items()))
    if bars:
        dists.append({"title": "板块资金分布 · 最坏情况占用", "bars": bars})

    return dists


def _sector_of(pf: Portfolio, sym: str) -> str:
    """Resolve a symbol's sector: manual override > market-file sector >
    builtin ETF map > 未分类. The builtin map matters as a read-side fallback:
    the market file only carries sectors after a refresh has fetched them."""
    from .refresh_market import _ETF_SECTOR  # local: avoids import at startup

    ov = settings.sector_overrides.get(sym.upper())
    if ov:
        return ov
    md = pf.market.get(sym) or {}
    return md.get("sector") or _ETF_SECTOR.get(sym.upper()) or "未分类"


def _sector_capital(pf: Portfolio) -> dict[str, float]:
    """Worst-case capital per SECTOR (put principal + shares + LEAP MV)."""
    out: dict[str, float] = {}
    for sym, cap in _underlying_capital(pf).items():
        s = _sector_of(pf, sym)
        out[s] = out.get(s, 0.0) + cap
    return out


def _sector_concentration(pf: Portfolio) -> dict[str, Any]:
    """板块集中度 — largest sector's share of worst-case exposure."""
    sec = {s: v for s, v in _sector_capital(pf).items() if s != "未分类"}
    total = sum(_sector_capital(pf).values())
    if not sec or total <= 0:
        return {"label": "板块集中度", "value": "—", "status": "待接入板块数据",
                "color": MUTE, "target": "最大板块 ÷ 总敞口 · ≤35% 分散"}
    top, top_v = max(sec.items(), key=lambda kv: kv[1])
    pct = top_v / total * 100
    if pct <= 35:
        status, color = "分散", GREEN
    elif pct <= 50:
        status, color = "偏集中", GOLD
    else:
        status, color = "过度集中", RED
    return {"label": "板块集中度", "value": f"{top} {pct:.0f}%",
            "target": "最大板块占最坏情况总敞口 · ≤35% 分散 · >50% 警报",
            "status": status, "color": color}


def build_dashboard(pf: Portfolio) -> dict[str, Any]:
    """Assemble the full view model. The take-profit target is fixed at 50%
    (see TP_TARGET); efficient winners are surfaced early via the velocity
    rule in _signal()."""
    b = pf.balances

    positions = _positions(pf)
    leaps = _leaps(pf)
    holdings = _holdings(pf)

    # ---- time-series: equity + premium trend ----
    # premium currently at work on open short legs (mark-to-market, unrealized).
    prem_open = sum(p.entry - p.mark for p in pf.positions)
    prem_daily = _daily_chart([])  # per-day realized bars (zero-baseline chart)
    if pf.equity_history:  # demo carries its own monthly history
        series = [(h[0], h[1], h[2]) for h in pf.equity_history]
        eq_name, prem_name = "账户权益", "累计权利金"
        prem_head_label = "YTD"
        prem_head = _fmt_usd(b.premium_ytd)
        prem_note = f"本月 {_signed(b.premium_month)} · 目标 {_fmt_usd(pf.premium_target)}"
    else:  # live/snapshot — record one point per day and plot the growing series
        # cumulative realized premium (banked from closes) when the blotter is
        # attached; the curve plots this, not the fluctuating in-place value.
        realized_total = pf.realized_window if pf.has_trades else None
        pts = history.record(dt.date.today().isoformat(), b.portfolio_value,
                             prem_open, realized=realized_total)
        # prefer the realized series for the premium line; fall back to in-place
        series = [(_mmdd(p["date"]), float(p["nlv"]),
                   float(p["realized"]) if p.get("realized") is not None else float(p["prem"]))
                  for p in pts]
        eq_name = "账户权益"
        if pf.has_trades:  # real realized premium from the trade blotter
            prem_name = "累计已实现权利金"
            prem_daily = _daily_chart(pf.realized_bars)
            prem_head_label = f"已实现 · {pf.realized_period}"
            prem_head = _signed(pf.realized_window)
            prem_note = f"本月 {_signed(pf.realized_month)} · 平仓落袋累计"
        else:
            prem_name = "期权权利金(在场浮动)"
            prem_head_label = "期权权利金 · 在场浮动"
            prem_head = _signed(prem_open)
            prem_note = (f"较上次快照 {_signed(series[-1][2] - series[-2][2])}"
                         if len(series) >= 2 else "多记录几天后开始绘制 · 已实现流水待接入成交")
    equity = _equity(series, eq_name, prem_name, b.portfolio_value)

    alerts = [{
        "t": p["t"], "contract": p["_contract"], "cap": f"{p['_cap'] * 100:.0f}%",
        "accent": p["_accent"], "reason": p["_reason"],
    } for p in positions if p["_tp"]]
    tp_count = len(alerts)

    # strategy allocation (computed from actual collateral vs LEAP market value)
    wheel_n = sum(1 for p in pf.positions if p.strategy == "Wheel")
    leap_mv = sum(l.now for l in pf.leaps)
    covered_n = sum(1 for l in pf.leaps if l.covered)
    total_leaps = len(pf.leaps)
    # 接货本金 = cash-secured PUT principal only. Covered calls are backed by
    # owned shares, not cash, so they don't add to the assignment principal.
    wheel_collat = sum(p.collateral for p in pf.positions if p.kind == "PUT")
    # each strategy's capital as a % of net liquidation value (consistent basis;
    # Wheel uses full cash-secured principal, so it can exceed 100%).
    nlv = b.portfolio_value or 1
    wheel_pct = wheel_collat / nlv * 100
    leap_pct = leap_mv / nlv * 100
    cover_pct = round(covered_n / total_leaps * 100) if total_leaps else 0
    stock_mv = sum(h.shares * h.last for h in pf.lots)
    stock_pct = stock_mv / nlv * 100
    stock_unreal = sum((h.last - h.orig_cost) * h.shares for h in pf.lots)
    stock_rent = sum(h.collected for h in pf.lots)
    strat_alloc = [
        {"name": "Wheel · 现金担保", "sub": f"{wheel_n} 合约 · 短 PUT / 备兑 CALL",
         "mainLabel": "全额担保(接货本金)", "main": _fmt_usd(wheel_collat),
         "foot": f"未实现权利金 {_signed(sum((p.entry - p.mark) for p in pf.positions if p.strategy == 'Wheel'))}",
         "color": BLUE, "pct": f"占净值 {wheel_pct:.0f}%", "pctW": f"{min(wheel_pct, 100):.0f}%",
         "coverLabel": "", "coverW": "0%", "coverColor": BLUE},
        {"name": "正股持仓", "sub": f"{len(pf.lots)} 个标的 · 接货所得 / 底仓",
         "mainLabel": "市值", "main": _fmt_usd(stock_mv),
         "foot": f"浮盈 {_signed(stock_unreal)} · 收租已降本 {_fmt_usd(stock_rent)}",
         "color": GOLD, "pct": f"占净值 {stock_pct:.0f}%", "pctW": f"{min(stock_pct, 100):.0f}%",
         "coverLabel": "", "coverW": "0%", "coverColor": GOLD},
        {"name": "LEAP 多头(含 PMCC)", "sub": f"{total_leaps} 张 LEAP · 长期看涨底仓",
         "mainLabel": "市值", "main": _fmt_usd(leap_mv),
         "foot": f"LEAP 浮盈 {_signed(sum(l.now - l.cost for l in pf.leaps))}",
         "color": GREEN, "pct": f"占净值 {leap_pct:.0f}%", "pctW": f"{min(leap_pct, 100):.0f}%",
         "coverLabel": f"备兑覆盖 {cover_pct}% · {covered_n}/{total_leaps} 张已写短 CALL(PMCC)",
         "coverW": f"{cover_pct}%", "coverColor": TEAL},
    ]

    # Greeks strip: real Black-Scholes aggregation when market data (spot/IV) is
    # attached; the demo's illustrative values for the mock; else a "待接入"
    # placeholder rather than faking it.
    net_theta: Optional[float] = None
    stress = {"available": False, "rows": [], "note": "待接入行情后估算"}
    if pf.market:
        from .greeks import portfolio_greeks, stress_test
        gres = portfolio_greeks(pf, pf.market)
        greeks = gres["tiles"]
        net_theta = gres.get("net_theta")
        nlv_s = b.portfolio_value or 1
        stress = {
            "available": True,
            "note": "β加权价格冲击 · 期权按BS重定价(含gamma) · 未计IV上升",
            "rows": [{"label": f"SPX {m * 100:.0f}%", "pnl": _signed(pnl),
                      "pct": f"{pnl / nlv_s * 100:+.1f}%",
                      "color": RED if pnl < 0 else GREEN}
                     for m, pnl in stress_test(pf, pf.market)],
        }
    elif pf.greeks_available:
        greeks = [
            {"label": "净 Delta", "value": "+142", "sub": "看涨敞口 · 短PUT+LEAP", "color": TEXT},
            {"label": "Beta加权Δ (SPY)", "value": "+1.8", "sub": "≈ 1.8 手 SPY", "color": TEXT},
            {"label": "净 Theta", "value": "+$86/日", "sub": "时间价值净流入", "color": GREEN},
        ]
    else:
        greeks = [{"label": lbl, "value": "—", "sub": "待接入希腊字母源", "color": MUTE}
                  for lbl in ("净 Delta", "Beta加权Δ", "净 Theta")]

    n_tickers = len({p.ticker for p in pf.positions} | {l.ticker for l in pf.leaps}
                    | {h.ticker for h in pf.lots})
    # count option legs (Wheel/PMCC short legs + LEAPs)
    n_contracts = len(pf.positions) + len(pf.leaps)
    upnl_color = GREEN if b.unrealized_pnl >= 0 else RED
    kpis = [
        {"label": "组合市值", "value": _fmt_usd(b.portfolio_value),
         "sub": f"{n_tickers} 标的 · {n_contracts} 合约",
         "subColor": MUTE, "color": TEXT, "bg": "#0b0f14"},
        {"label": "未实现盈亏", "value": _signed(b.unrealized_pnl),
         "sub": f"{'+' if b.unrealized_pnl_pct >= 0 else ''}{b.unrealized_pnl_pct:.2f}%",
         "subColor": upnl_color, "color": upnl_color, "bg": "#0b0f14"},
        {"label": "可用现金(含 BOXX)", "value": _fmt_usd(b.cash + b.boxx),
         "sub": f"现金 {_fmt_usd(b.cash)} + BOXX {_fmt_usd(b.boxx)}",
         "subColor": MUTE, "color": TEXT, "bg": "#0b0f14"},
        _premium_kpi(pf, b),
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
        "卖PUT": sum(1 for p in pf.positions if p.kind == "PUT"),
        "备兑CALL": sum(1 for p in pf.positions if p.kind == "CALL"),
    }

    return {
        "meta": {
            "source": pf.source, "accountId": pf.account_id, "status": pf.status,
            "tpPct": round(TP_TARGET * 100),
            "earlyFloorPct": round(EARLY_FLOOR * 100),
            "greeksAvailable": pf.greeks_available,
            "asOf": pf.captured_at,
            "warning": staleness_warning(pf.captured_at) if pf.source == "ibkr" else None,
            "dataHealth": data_health(),
        },
        "kpis": kpis,
        "stratAlloc": strat_alloc,
        "greeks": greeks,
        "health": [_wcea(pf), _assignment_risk(pf), _cash_coverage(pf), _concentration(pf),
                   _sector_concentration(pf)]
                  + _health(b, net_theta),
        "positions": positions,
        "posCount": len(positions),
        "stratCounts": strat_counts,
        "premAccum": {
            "headline": prem_head,
            "headlineLabel": prem_head_label,
            "daily": prem_daily,
            "note": prem_note,
        },
        "distributions": _distributions(pf),
        "stress": stress,
        "assignmentCash": assignment_cash(pf),
        "actions": action_list(positions),
        "events": _events(pf, positions),
        "alerts": alerts,
        "alertCount": tp_count,
        "leaps": leaps,
        "holdings": holdings,
        "equity": equity,
        "ledger": ledger,
        "apiRows": API_ROWS,
    }
