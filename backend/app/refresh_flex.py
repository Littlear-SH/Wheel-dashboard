"""Daily one-command refresh from IBKR Flex — no gateway, no 2FA.

    export FLEX_TOKEN=xxxxxxxx FLEX_QUERY_ID=123456
    python -m app.refresh_flex

Fetches the Flex statement, then writes:
  - data/ibkr_snapshot.json  (open positions + NAV/cash, with exact days-held)
  - data/ibkr_trades.json    (trades → realized-premium ledger)

The dashboard's default `snapshot` provider serves these, so after running this
just refresh the browser. Greeks still need market data (spot/IV) — run
`refresh_market` separately if you want the Greeks strip.

Set up once in IBKR Account Management:
  1. Reporting → Flex Queries → create an Activity Flex Query.
  2. Include sections: Open Positions, Trades (and optionally Cash Report / NAV).
  3. Format XML. Save and note the Query ID.
  4. Settings → Flex Web Service → enable, generate a token.
Cron it (e.g. weekday mornings) and the panel stays current automatically.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

from .config import settings
from .providers import flex

_DATA = Path(__file__).resolve().parent.parent / "data"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--token", default=settings.flex_token)
    ap.add_argument("--query", default=settings.flex_query_id)
    ap.add_argument("--account", default="IBKR")
    ap.add_argument("--out-dir", default=str(_DATA))
    ap.add_argument("--date", default=dt.date.today().isoformat())
    ap.add_argument("--period", default="Flex")
    args = ap.parse_args()

    xml = flex.fetch_statement(args.token, args.query, settings.flex_base_url)

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    # keep the raw statement so field names can be inspected when parsing looks off
    (out / "flex_last.xml").write_text(xml)

    positions = flex.parse_positions(xml)
    trades = flex.parse_trades(xml)
    nav = flex.parse_nav(xml)

    # exact days-held per position via conid ← opening trades
    held = flex.days_held_by_conid(trades, args.date)
    for p in positions:
        d = held.get(p.get("conid", ""))
        if d is not None:
            p["days_held"] = d

    # ---- diagnostics: raw vs parsed, so missing options are obvious ---------
    diag = flex.diagnose_positions(xml)
    print("── Flex 诊断 ────────────────────────────────")
    print(f"  原始 OpenPosition 按类别: {diag['raw_by_category']}")
    print(f"  按明细级别 levelOfDetail: {diag['raw_by_level_of_detail']}")
    print(f"  解析后: STK={diag['parsed_stk']}  OPT={diag['parsed_opt']}  "
          f"合计={diag['parsed_total']}")
    if diag["parsed_opt"] == 0 and diag["raw_by_category"].get("OPT"):
        print("  ⚠ 有原始期权但解析为 0 —— 期权字段名可能不同,样本属性:")
        print(f"    {diag['sample_opt_attrs']}")
    # per-name realized option premium (PUT vs CALL) — feeds 收租 / 流水
    rp = flex.diagnose_realized_premium(xml)
    if rp:
        print("  已实现权利金 · 按标的(PUT / CALL / 合计 · 笔数):")
        for sym, r in sorted(rp.items(), key=lambda kv: kv[1]["total"], reverse=True):
            print(f"    {sym:<6} PUT {r['PUT']:>9.0f}  CALL {r['CALL']:>9.0f}  "
                  f"合计 {r['total']:>9.0f}  ({r['n']} 笔)")
    print("─────────────────────────────────────────────")

    total_upnl = sum(p.get("unrealized_pnl", 0.0) for p in positions)

    balances: dict[str, float] = {"unrealized_pnl": total_upnl}
    # optional manual margin (Flex EOD has no live maintenance margin)
    if settings.flex_maint_margin:
        balances["maintenance_margin"] = settings.flex_maint_margin
    if settings.flex_init_margin:
        balances["initial_margin"] = settings.flex_init_margin

    snapshot = {
        "captured_at": args.date, "account_id": args.account,
        "summary": nav,
        "balances": balances,
        "positions": positions,
    }
    (out / "ibkr_snapshot.json").write_text(json.dumps(snapshot, ensure_ascii=False))

    # a human date-range for the realized-premium window (instead of "Flex")
    tdates = sorted(d for d in ((t.get("trade_time") or "")[:10] for t in trades) if d)
    if args.period == "Flex" and tdates:
        period = f"{tdates[0][5:]}~{tdates[-1][5:]}" if tdates[0] != tdates[-1] else tdates[-1][5:]
    else:
        period = args.period

    trades_out = {
        "period": period, "captured_at": args.date,
        "trades": [{k: t[k] for k in ("symbol", "sec_type", "right", "side", "size",
                                      "price", "net_amount", "realized_pnl",
                                      "commission", "trade_time")}
                   for t in trades],
    }
    (out / "ibkr_trades.json").write_text(json.dumps(trades_out, ensure_ascii=False))

    n_held = sum(1 for p in positions if "days_held" in p)
    print(f"Flex refresh: {len(positions)} positions ({n_held} with exact days-held), "
          f"{len(trades)} trades -> {out}")


if __name__ == "__main__":
    main()
