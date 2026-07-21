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
    ap.add_argument("--token", default=None)
    ap.add_argument("--query", default=None)
    ap.add_argument("--account", default=None)
    ap.add_argument("--out-dir", default=str(_DATA))
    ap.add_argument("--date", default=dt.date.today().isoformat())
    ap.add_argument("--period", default="Flex")
    ap.add_argument("--intraday", action="store_true",
                    help="pull the dedicated intraday sub-account into separate files")
    args = ap.parse_args()

    # main (wheel) account vs the dedicated intraday sub-account → separate files
    if args.intraday:
        token = args.token or settings.flex_token_intraday
        query = args.query or settings.flex_query_id_intraday
        account = args.account or "IBKR-Intraday"
        snap_name, trades_name, xml_name = ("intraday_snapshot.json",
                                            "intraday_trades.json", "intraday_flex_last.xml")
    else:
        token = args.token or settings.flex_token
        query = args.query or settings.flex_query_id
        account = args.account or "IBKR"
        snap_name, trades_name, xml_name = ("ibkr_snapshot.json",
                                            "ibkr_trades.json", "flex_last.xml")

    xml = flex.fetch_statement(token, query, settings.flex_base_url,
                               max_wait=settings.flex_max_wait)

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    # keep the raw statement so field names can be inspected when parsing looks off
    (out / xml_name).write_text(xml)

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
    # order-id coverage — needed to combine spread legs into one round
    from collections import Counter
    n_oid = sum(1 for t in trades if t.get("order_id"))
    oc = Counter(t.get("order_id") for t in trades if t.get("order_id"))
    n_combo = sum(1 for v in oc.values() if v > 1)
    print(f"  订单号: {n_oid}/{len(trades)} 笔带 ibOrderID · 识别多腿组合单 {n_combo} 个")
    if trades and n_oid == 0:
        print(f"    ⚠ 无订单号,价差无法合并 —— 成交样本属性: "
              f"{ {k: v for k, v in trades[0].items() if k in ('symbol','order_id','trade_id','strike')} }")
    # do intraday spread legs actually share one order id?
    intr = [t for t in trades if (t.get("symbol") or "").upper() in settings.intraday_symbols]
    by_order: dict[str, list] = {}
    for t in intr:
        if t.get("order_id"):
            by_order.setdefault(t["order_id"], []).append(t)
    multi = {k: v for k, v in by_order.items() if len(v) > 1}
    spreads = {k: v for k, v in multi.items()
               if len({(x.get("right"), x.get("strike")) for x in v}) > 1}
    print(f"  日内: {len(intr)} 笔 · 同订单多腿 {len(multi)} 单 · "
          f"其中含≥2不同行权(价差) {len(spreads)} 单")
    _samp = next(iter(spreads.values()), None) or next(iter(multi.values()), None)
    if _samp:
        print("    样本单腿: " + " | ".join(
            f"{x.get('side')} {x.get('sec_type')} {x.get('right')} {x.get('strike'):g} oid={x.get('order_id')}"
            for x in _samp[:4]))
    # raw XML attrs of a couple intraday trades — reveals real field names
    for a in flex.sample_trade_attrs(xml, set(settings.intraday_symbols), limit=2):
        keep = {k: a[k] for k in a if k in (
            "assetCategory", "symbol", "underlyingSymbol", "putCall", "strike",
            "expiry", "multiplier", "buySell", "quantity", "tradePrice", "ibOrderID")}
        print(f"    原始成交属性: {keep}")
    print("─────────────────────────────────────────────")

    total_upnl = sum(p.get("unrealized_pnl", 0.0) for p in positions)

    snapshot = {
        "captured_at": args.date, "account_id": account,
        "summary": nav,
        "balances": {"unrealized_pnl": total_upnl},
        "positions": positions,
    }
    (out / snap_name).write_text(json.dumps(snapshot, ensure_ascii=False))

    # ---- accumulate trades across daily pulls (never lose history) ----------
    # Each Flex pull only covers the query's date window; overwriting would drop
    # older closed premium, making cumulative 收租 too low. So merge into the
    # existing file, de-duplicating by trade id (or a composite fallback).
    _KEYS = ("symbol", "sec_type", "right", "strike", "side", "size", "price",
             "net_amount", "realized_pnl", "commission", "trade_time", "trade_id",
             "open_close", "order_id")

    def _key(t: dict) -> str:
        return t.get("trade_id") or "|".join(str(t.get(k, "")) for k in
                                              ("symbol", "right", "side", "size", "price", "trade_time"))

    merged: dict[str, dict] = {}
    trades_file = out / trades_name
    if trades_file.exists():
        try:
            prev = json.loads(trades_file.read_text()).get("trades", [])
            for t in prev:
                merged[_key(t)] = {k: t.get(k) for k in _KEYS}
        except (json.JSONDecodeError, OSError):
            pass
    n_prev = len(merged)
    for t in trades:
        merged[_key(t)] = {k: t.get(k) for k in _KEYS}
    all_trades = sorted(merged.values(), key=lambda t: t.get("trade_time") or "")
    n_new = len(all_trades) - n_prev

    # human date-range for the accumulated realized-premium window
    tdates = sorted(d for d in ((t.get("trade_time") or "")[:10] for t in all_trades) if d)
    if args.period == "Flex" and tdates:
        period = f"{tdates[0][5:]}~{tdates[-1][5:]}" if tdates[0] != tdates[-1] else tdates[-1][5:]
    else:
        period = args.period

    trades_out = {"period": period, "captured_at": args.date, "trades": all_trades}
    trades_file.write_text(json.dumps(trades_out, ensure_ascii=False))

    n_held = sum(1 for p in positions if "days_held" in p)
    print(f"Flex refresh: {len(positions)} positions ({n_held} with exact days-held), "
          f"本次 {len(trades)} 笔成交 · 新增 {n_new} 笔 · 累计 {len(all_trades)} 笔 "
          f"({tdates[0] if tdates else '—'} ~ {tdates[-1] if tdates else '—'}) -> {out}")


if __name__ == "__main__":
    main()
