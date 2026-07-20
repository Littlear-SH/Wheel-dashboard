"""Assemble data/ibkr_market.json — per-underlying spot + implied vol for greeks.

Greeks are Black-Scholes-computed in the backend; they need each underlying's
spot price and implied volatility, which come from IBKR market data. From a
Claude session with the IBKR MCP:
  1. resolve each underlying's conid via search_contracts (exact US symbol row),
  2. get_price_snapshot(conid, ["last", "implied_vol_underlying"]),
  3. collect into a simple {SYM: {"spot": .., "iv": ..}} JSON and run:

     python -m app.refresh_market market_raw.json

`market_raw.json` is either that mapping directly, or {"underlyings": {...}}.
The file is git-ignored (derives from your real account's market data).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

_OUT = Path(__file__).resolve().parent.parent / "data" / "ibkr_market.json"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("raw", help="JSON: {SYM:{spot,iv}} or {underlyings:{...}}")
    ap.add_argument("--out", default=str(_OUT))
    ap.add_argument("--date", default=dt.date.today().isoformat())
    args = ap.parse_args()

    data = json.loads(Path(args.raw).read_text())
    underlyings = data.get("underlyings", data)
    clean = {sym: {"spot": float(v["spot"]), "iv": round(float(v["iv"]), 4)}
             for sym, v in underlyings.items()
             if v.get("spot") and v.get("iv")}
    out = {"captured_at": args.date, "source": "ibkr", "underlyings": clean}
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(f"wrote {len(clean)} underlyings -> {args.out}")


if __name__ == "__main__":
    main()
