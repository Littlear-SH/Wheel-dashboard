"""Assemble data/ibkr_snapshot.json from raw IBKR tool output.

The snapshot that drives the "real data" view is a JSON dump of your open
positions (+ account summary / balances). There are two ways to produce it:

1. From a Claude session with the IBKR MCP connected — ask Claude to call
   `get_account_positions`, `get_account_summary`, `get_account_balances` and
   write the result here. (That is how the committed example was made.)

2. From the live Client Portal gateway — set WHEELDECK_PROVIDER=ibkr instead;
   no snapshot file is needed.

This helper is for path 1: point it at a JSON file that contains the raw tool
outputs and it writes a normalized snapshot.

    python -m app.refresh_snapshot raw.json --account U1234567

`raw.json` may be either:
  - the object returned by get_account_positions ({"positions": [...]}) alone, or
  - a combined object: {"positions": {...}, "summary": {...}, "balances": {...}}
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

_OUT = Path(__file__).resolve().parent.parent / "data" / "ibkr_snapshot.json"


def _positions(node: object) -> list:
    if isinstance(node, dict) and "positions" in node:
        return node["positions"]
    if isinstance(node, list):
        return node
    return []


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("raw", help="JSON file with IBKR tool output")
    ap.add_argument("--account", default="IBKR")
    ap.add_argument("--out", default=str(_OUT))
    ap.add_argument("--date", default=dt.date.today().isoformat())
    args = ap.parse_args()

    raw = json.loads(Path(args.raw).read_text())
    positions = _positions(raw.get("positions", raw))
    summary = raw.get("summary", {})
    if isinstance(summary, dict) and "summary" in summary:
        summary = summary
    balances_node = raw.get("balances", {})
    balances = {}
    if isinstance(balances_node, dict):
        bl = balances_node.get("balances")
        if isinstance(bl, list) and bl:
            balances = {"unrealized_pnl": bl[0].get("unrealized_pnl", 0),
                        "stock_market_value": bl[0].get("stock_market_value", 0)}
        else:
            balances = balances_node

    snap = {
        "captured_at": args.date,
        "account_id": args.account,
        "summary": summary if isinstance(summary, dict) else {},
        "balances": balances,
        "positions": positions,
    }
    Path(args.out).write_text(json.dumps(snap, indent=2, ensure_ascii=False))
    print(f"wrote {len(positions)} positions -> {args.out}")


if __name__ == "__main__":
    main()
