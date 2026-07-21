"""Append today's equity point to history.jsonl so the equity curve grows.

Records {date, NLV, in-place option premium} from the current snapshot (upsert
per day, idempotent). Run after refresh_flex; the dashboard also records a point
when served, so this just guarantees a daily point even if you never open the UI.

    python -m app.record_equity
"""
from __future__ import annotations

import datetime as dt
import json

from . import history
from .providers.snapshot import SnapshotProvider


def main() -> None:
    prov = SnapshotProvider()
    try:
        raw = json.loads(prov.path.read_text())
    except FileNotFoundError:
        print(f"  跳过:未找到快照 {prov.path}(先跑 refresh_flex)")
        return
    date = raw.get("captured_at") or dt.date.today().isoformat()

    pf = prov.get_portfolio()
    nlv = pf.balances.portfolio_value
    prem_open = sum(p.entry - p.mark for p in pf.positions)
    realized_total = pf.realized_window if pf.has_trades else None
    pts = history.record(date, nlv, prem_open, realized=realized_total)
    banked = f" · 累计已实现 ${realized_total:,.0f}" if realized_total is not None else ""
    print(f"  记录权益点 {date}:净值 ${nlv:,.0f} · 在场权利金 ${prem_open:,.0f}{banked} "
          f"(共 {len(pts)} 个点)")


if __name__ == "__main__":
    main()
