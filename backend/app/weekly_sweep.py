"""Weekly high-water-mark profit sweep — automates the Friday-close ritual:
move HALF of the profit-above-baseline from the intraday account into the wheel
account, rounded DOWN to 百位 (e.g. weekly profit 5852 → half 2926 → sweep 2900),
then ratchet the baseline up to the post-sweep balance.

    python -m app.weekly_sweep --dry-run   # show what WOULD be recorded
    python -m app.weekly_sweep             # record the sweep + ratchet baseline

Intended to run once a week AFTER Friday's data has settled into Flex (i.e. the
weekend / Monday refresh). Records nothing when there's no profit above the
baseline or when the rounded amount is 0. The dollar figures come from the
settled Flex realized-P&L, so run it after ./refresh.sh has pulled the week.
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
    ap.add_argument("--date", default=dt.date.today().isoformat(),
                    help="记录日期(默认今天)")
    ap.add_argument("--note", default="每周自动归集")
    ap.add_argument("--dry-run", action="store_true",
                    help="只显示将要记录的内容,不写入")
    args = ap.parse_args()

    if not settings.intraday_principal:
        raise SystemExit("请先设置 WHEELDECK_INTRADAY_PRINCIPAL=本金(见 backend/.env.example)")

    pf = get_provider().get_portfolio()
    tr = intraday_total_realized(pf)
    st = sweep_state(tr)
    amount = st["suggested"]  # already ½ × eligible, floored to 百位

    print(f"本金 {st['principal']:,.0f} · 累计已实现 {tr:,.0f} · 累计已归集 {st['total_withdrawn']:,.0f}")
    print(f"当前账户 {st['account']:,.0f} · 高水位基线 {st['baseline']:,.0f} · "
          f"基线上盈利 {st['eligible']:,.0f}")
    print(f"本次建议归集(½ 取百位) {amount:,.0f}")

    if amount <= 0:
        print("→ 无可归集盈利(账户未超基线或不足百位),不记录。")
        return

    baseline_after = st["account"] - amount
    if args.dry_run:
        print(f"→ [dry-run] 将记录 {args.date} 转入 Wheel {amount:,.0f} → 新基线 {baseline_after:,.0f}")
        return

    store.append(args.date, amount, st["account"], baseline_after, args.note)
    print(f"✅ 已记录:{args.date} 转入 Wheel {amount:,.0f} → 新高水位基线 {baseline_after:,.0f}")


if __name__ == "__main__":
    main()
