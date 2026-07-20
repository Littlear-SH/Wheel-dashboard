"""Assemble data/ibkr_trades.json from a raw IBKR get_account_trades dump.

Companion to refresh_snapshot. From a Claude session with the IBKR MCP, call
`get_account_trades` (period DAYS_30 / DAYS_90 / MONTH_TO_DATE / YEAR_TO_DATE),
save the JSON, then:

    python -m app.refresh_trades raw_trades.json --period DAYS_30

Keeps OPT/STK legs and the fields the blotter parser needs. The file is
git-ignored (it derives from your real account).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

_OUT = Path(__file__).resolve().parent.parent / "data" / "ibkr_trades.json"
_FIELDS = ("symbol", "sec_type", "side", "size", "price", "net_amount",
          "realized_pnl", "commission", "trade_time")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("raw", help="JSON file from get_account_trades")
    ap.add_argument("--period", default="DAYS_30")
    ap.add_argument("--out", default=str(_OUT))
    ap.add_argument("--date", default=dt.date.today().isoformat())
    args = ap.parse_args()

    data = json.loads(Path(args.raw).read_text())
    trades = data.get("trades", data if isinstance(data, list) else [])
    keep = [{k: t.get(k) for k in _FIELDS}
            for t in trades if (t.get("sec_type") or "").upper() in ("OPT", "STK")]
    out = {"period": args.period, "captured_at": args.date, "trades": keep}
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False))
    print(f"wrote {len(keep)} trades -> {args.out}")


if __name__ == "__main__":
    main()
