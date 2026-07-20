"""Confirm a profit sweep — record cash you moved from the intraday account
into the wheel account, updating the high-water baseline.

    python -m app.confirm_sweep                 # record the suggested amount
    python -m app.confirm_sweep --amount 10000  # record a custom amount
    python -m app.confirm_sweep --show          # just print the current plan

The baseline ratchets up to the post-withdrawal balance, so only future profit
above it is eligible next time. Requires WHEELDECK_INTRADAY_PRINCIPAL set.
"""
from __future__ import annotations

import argparse
import datetime as dt

from . import sweeps as store
from .config import settings
from .intraday import intraday_total_realized, sweep_state
from .providers import get_provider


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--amount", type=float, default=None,
                    help="金额;省略则记录建议值(盈利超基线部分的比例)")
    ap.add_argument("--date", default=dt.date.today().isoformat())
    ap.add_argument("--note", default="")
    ap.add_argument("--show", action="store_true", help="只查看当前归集计划,不记录")
    args = ap.parse_args()

    if not settings.intraday_principal:
        raise SystemExit("请先设置 WHEELDECK_INTRADAY_PRINCIPAL=本金(见 backend/.env.example)")

    pf = get_provider().get_portfolio()
    tr = intraday_total_realized(pf)
    st = sweep_state(tr)

    print(f"本金 {st['principal']:,.0f} · 已实现 {tr:,.0f} · 已归集 {st['total_withdrawn']:,.0f}")
    print(f"当前账户 {st['account']:,.0f} · 高水位基线 {st['baseline']:,.0f} · "
          f"可提盈利 {st['eligible']:,.0f} · 建议提取({st['ratio']*100:.0f}%) {st['suggested']:,.0f}")

    if args.show:
        return

    amount = args.amount if args.amount is not None else st["suggested"]
    if amount <= 0:
        print("当前无可提盈利(账户未高于基线),未记录。")
        return

    baseline_after = st["account"] - amount
    store.append(args.date, amount, st["account"], baseline_after, args.note)
    print(f"✅ 已记录:{args.date} 转入 Wheel {amount:,.0f} → 新基线 {baseline_after:,.0f}")


if __name__ == "__main__":
    main()
