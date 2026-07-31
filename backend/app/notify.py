"""Threshold alerts — run after the daily refresh, notify only on what matters.

    python -m app.notify            # evaluate + send macOS notifications
    python -m app.notify --dry-run  # print what WOULD fire, send nothing

Checks, in severity order:
  - data pull failed (from pull_state)          — the deck may be lying to you
  - WCEA leverage above alert/warn thresholds
  - deep-ITM assignment principal (Δ≥deep)
  - near-term assignment cash gap (>0)
  - intraday max losing streak currently active (≥3)

Each alert carries a stable key; a state file (data/notify_state.json) records
the last value sent per key so a condition only re-notifies when it CHANGES
materially (crosses a band / grows >10%), not every morning it persists.
Delivery is macOS `osascript` notifications — fits the always-on Mac mini; on
other platforms it degrades to printing.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

_DATA = Path(__file__).resolve().parent.parent / "data"
_STATE = _DATA / "notify_state.json"


def _collect() -> list[dict]:
    """Evaluate all thresholds against the freshly-refreshed data."""
    from . import pull_state
    from .config import settings
    from .intraday import intraday_portfolio, intraday_total_realized, sweep_state
    from .metrics import _underlying_capital, assignment_cash
    from .providers import get_provider

    alerts: list[dict] = []

    # 1) data health — a failed pull outranks every portfolio number
    for acct, s in sorted(pull_state.load().items()):
        if not s.get("ok"):
            alerts.append({"key": f"pull:{acct}", "value": 1,
                           "title": f"数据拉取失败 · {acct}",
                           "body": (s.get("error") or "未知错误")[:120]})

    try:
        pf = get_provider().get_portfolio()
    except Exception as exc:  # noqa: BLE001 — still deliver the pull alerts
        alerts.append({"key": "provider", "value": 1,
                       "title": "无法加载组合数据", "body": str(exc)[:120]})
        return alerts

    nlv = pf.balances.portfolio_value or 1

    # 2) WCEA leverage
    pct = sum(_underlying_capital(pf).values()) / nlv * 100
    if pct > 150:
        alerts.append({"key": "wcea", "value": round(pct),
                       "title": f"杠杆警报 · WCEA {pct:.0f}%",
                       "body": f"超过 150% 警报线,降至 150% 需减 ${max(0, sum(_underlying_capital(pf).values()) - nlv * 1.5):,.0f} 敞口"})
    elif pct > 130:
        alerts.append({"key": "wcea", "value": round(pct),
                       "title": f"杠杆提醒 · WCEA {pct:.0f}%",
                       "body": "超过 130% 提醒线"})

    # 3) deep-ITM assignment principal
    deep = [p for p in pf.positions
            if p.kind == "PUT" and p.delta is not None
            and p.delta >= settings.assignment_deep_delta]
    principal = sum(p.collateral for p in deep)
    if principal > nlv * 0.05:
        names = "、".join(sorted({p.ticker for p in deep}))
        alerts.append({"key": "deepitm", "value": round(principal),
                       "title": f"深度实值 PUT · ${principal:,.0f}",
                       "body": f"{names} 实质已接货,现金需备妥"})

    # 4) near-term assignment cash gap
    ac = assignment_cash(pf)
    if ac["gap"] > 0:
        alerts.append({"key": "cashgap", "value": round(ac["gap"]),
                       "title": f"接货现金缺口 ${ac['gap']:,.0f}",
                       "body": ac["verdict"]})

    # 5) intraday losing streak
    try:
        ipf = intraday_portfolio()
        rps: list[float] = []
        for t in sorted(ipf.trades, key=lambda x: x.get("trade_time") or ""):
            rp = float(t.get("realized_pnl") or 0)
            if rp:
                rps.append(rp)
        streak = 0
        for r in reversed(rps):
            if r < 0:
                streak += 1
            else:
                break
        if streak >= 3:
            alerts.append({"key": "streak", "value": streak,
                           "title": f"日内连亏 {streak} 笔",
                           "body": "考虑降低仓位或暂停,检查期望值"})
        # bonus: sweep suggestion ready (fires when it changes)
        st = sweep_state(intraday_total_realized(ipf))
        if st["suggested"] > 0:
            alerts.append({"key": "sweep", "value": round(st["suggested"]),
                           "title": f"可归集盈利 ${st['suggested']:,.0f}",
                           "body": "高于高水位基线,周五收盘后可转入 Wheel"})
    except Exception:  # noqa: BLE001 — intraday data optional
        pass

    return alerts


def _changed(alerts: list[dict]) -> list[dict]:
    """Only alerts whose value moved materially since the last send."""
    try:
        prev = json.loads(_STATE.read_text())
    except (OSError, json.JSONDecodeError):
        prev = {}
    out = []
    for a in alerts:
        last = prev.get(a["key"])
        v = a["value"]
        if last is None or v > last * 1.1 or v < last * 0.9:
            out.append(a)
    return out


def _remember(alerts: list[dict]) -> None:
    try:
        prev = json.loads(_STATE.read_text())
    except (OSError, json.JSONDecodeError):
        prev = {}
    for a in alerts:
        prev[a["key"]] = a["value"]
    _STATE.parent.mkdir(parents=True, exist_ok=True)
    _STATE.write_text(json.dumps(prev))


def _send_mac(title: str, body: str) -> bool:
    try:
        subprocess.run(
            ["osascript", "-e",
             f'display notification "{body}" with title "Wheel Deck" '
             f'subtitle "{title}" sound name "Submarine"'],
            check=True, capture_output=True, timeout=10)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="只打印,不发送不记录")
    ap.add_argument("--all", action="store_true", help="忽略去重,全部发送")
    args = ap.parse_args()

    alerts = _collect()
    to_send = alerts if args.all else _changed(alerts)

    if not alerts:
        print("✓ 所有阈值正常,无提醒")
        return
    for a in alerts:
        mark = "→ 发送" if a in to_send else "· 与上次相同,跳过"
        print(f"  [{a['key']}] {a['title']} — {a['body']}  {mark}")

    if args.dry_run:
        return
    sent = 0
    for a in to_send:
        if _send_mac(a["title"], a["body"]):
            sent += 1
        else:
            print(f"  (通知发送失败,仅打印) {a['title']}", file=sys.stderr)
    _remember(to_send)
    print(f"已发送 {sent}/{len(to_send)} 条通知")


if __name__ == "__main__":
    main()
