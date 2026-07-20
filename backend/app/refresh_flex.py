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

    positions = flex.parse_positions(xml)
    trades = flex.parse_trades(xml)
    nav = flex.parse_nav(xml)

    # exact days-held per position via conid ← opening trades
    held = flex.days_held_by_conid(trades, args.date)
    for p in positions:
        d = held.get(p.get("conid", ""))
        if d is not None:
            p["days_held"] = d

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    snapshot = {
        "captured_at": args.date, "account_id": args.account,
        "summary": nav, "balances": {}, "positions": positions,
    }
    (out / "ibkr_snapshot.json").write_text(json.dumps(snapshot, ensure_ascii=False))

    trades_out = {
        "period": args.period, "captured_at": args.date,
        "trades": [{k: t[k] for k in ("symbol", "sec_type", "side", "size", "price",
                                      "net_amount", "realized_pnl", "commission",
                                      "trade_time")}
                   for t in trades],
    }
    (out / "ibkr_trades.json").write_text(json.dumps(trades_out, ensure_ascii=False))

    n_held = sum(1 for p in positions if "days_held" in p)
    print(f"Flex refresh: {len(positions)} positions ({n_held} with exact days-held), "
          f"{len(trades)} trades -> {out}")


if __name__ == "__main__":
    main()
