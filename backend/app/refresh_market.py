"""Assemble data/ibkr_market.json — per-underlying spot + implied vol for greeks.

Greeks are Black-Scholes-computed in the backend; they need each underlying's
spot price and implied volatility. Two ways to fill the file:

1) Yahoo Finance (free, no auth — good for cron alongside Flex):

       pip install yfinance
       python -m app.refresh_market --yahoo

   Reads the current snapshot (data/ibkr_snapshot.json), and for each option
   underlying pulls spot + the ATM implied vol of the nearest position expiry
   from Yahoo. This runs anywhere with internet — no IBKR gateway / MCP.
   (Yahoo IV is end-of-day-ish; fine for a close-of-day greeks refresh.)

2) A manual {SYM:{spot,iv}} dump (e.g. gathered via the IBKR MCP):

       python -m app.refresh_market market_raw.json

The file is git-ignored (derives from your real account's positions).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
from pathlib import Path

_DATA = Path(__file__).resolve().parent.parent / "data"
_OUT = _DATA / "ibkr_market.json"
_SNAPSHOT = _DATA / "ibkr_snapshot.json"

_MONTHS = {m: i for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
     "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], start=1)}
# "AAPL Aug21'26 165 PUT @AMEX"
_OPT_RE = re.compile(r"^(\S+)\s+([A-Z][a-z]{2})(\d{1,2})'(\d{2})\s+([\d.]+)\s+(PUT|CALL)\b")
_INDEX = {"SPX", "SPXW", "NDX", "RUT", "VIX"}
_CASH_EQUIV = {"BOXX", "SGOV", "BIL", "SHV", "USFR", "TFLO"}


def _underlyings(snapshot: dict) -> dict[str, dt.date]:
    """Map each option underlying -> its nearest (soonest) position expiry."""
    out: dict[str, dt.date] = {}
    for p in snapshot.get("positions", []):
        if (p.get("asset_class") or "").upper() != "OPT":
            continue
        m = _OPT_RE.match(p.get("contract_description", ""))
        if not m:
            continue
        sym = m.group(1)
        if sym in _INDEX or sym in _CASH_EQUIV:
            continue
        exp = dt.date(2000 + int(m.group(4)), _MONTHS[m.group(2)], int(m.group(3)))
        if sym not in out or exp < out[sym]:
            out[sym] = exp
    return out


def _atm_iv(chain, spot: float):
    """Robust ATM implied vol: median IV of near-the-money call+put strikes that
    actually have a market (bid/last/volume/OI > 0), dropping Yahoo's stale
    near-zero placeholders. Returns None if the chain has no usable IV — the
    caller then tries another expiry.
    """
    import pandas as pd

    frames = [df for df in (getattr(chain, "calls", None), getattr(chain, "puts", None))
              if df is not None and len(df)]
    if not frames:
        return None
    allo = pd.concat(frames, ignore_index=True)
    if "impliedVolatility" not in allo or "strike" not in allo:
        return None

    sane = (allo["impliedVolatility"] > 0.02) & (allo["impliedVolatility"] < 5.0)
    near = (allo["strike"] >= 0.85 * spot) & (allo["strike"] <= 1.15 * spot)
    # a real market: any of bid / lastPrice / volume / openInterest > 0
    traded = pd.Series(False, index=allo.index)
    for col in ("bid", "lastPrice", "volume", "openInterest"):
        if col in allo:
            traded = traded | (allo[col].fillna(0) > 0)

    for mask in (sane & near & traded, sane & traded, sane & near):
        sel = allo[mask]
        if len(sel) >= 3:
            return float(sel["impliedVolatility"].median())
    return None


def _hist_vol(t, window: int = 21):
    """Annualized historical volatility from ~1 month of daily returns.

    Always available (needs only price history) and sane — used when Yahoo's
    option implied-vol is missing or garbage. A reasonable vol proxy for greeks.
    """
    try:
        import numpy as np
        hist = t.history(period="3mo")
    except Exception:  # noqa: BLE001
        return None
    if hist is None or "Close" not in hist:
        return None
    closes = hist["Close"].dropna()
    if len(closes) < 10:
        return None
    rets = np.log(closes / closes.shift(1)).dropna().tail(window)
    if len(rets) < 5:
        return None
    hv = float(rets.std(ddof=1)) * (252 ** 0.5)
    return hv if hv > 0 else None


def _from_yahoo(underlyings: dict[str, dt.date]) -> dict[str, dict]:
    try:
        import yfinance as yf
    except ImportError:
        raise SystemExit("Yahoo mode needs yfinance:  pip install yfinance")

    result: dict[str, dict] = {}
    for sym, target in underlyings.items():
        try:
            t = yf.Ticker(sym)
            spot = None
            try:
                spot = float(t.fast_info["lastPrice"])
            except Exception:  # noqa: BLE001
                hist = t.history(period="1d")
                if len(hist):
                    spot = float(hist["Close"].iloc[-1])
            exps = list(t.options or [])
            if not spot or not exps:
                print(f"  {sym}: no spot/expiries, skipped")
                continue
            today = dt.date.today()
            # Candidate expiries: the one nearest the position's expiry, then a
            # liquid near-term one (~20-45 DTE, most reliable IV). Try in order
            # until a chain yields a real ATM IV.
            near_target = min(exps, key=lambda e: abs((dt.date.fromisoformat(e) - target).days))
            liquid = min(exps, key=lambda e: abs(
                (dt.date.fromisoformat(e) - today).days - 30))
            iv_opt, exp = None, None
            for e in dict.fromkeys([near_target, liquid]):  # ordered, deduped
                iv_opt = _atm_iv(t.option_chain(e), spot)
                if iv_opt is not None:
                    exp = e
                    break
            # Prefer a plausible option IV; otherwise fall back to historical vol.
            if iv_opt is not None and 0.10 <= iv_opt <= 3.0:
                iv, src = iv_opt, f"IV {exp}"
            else:
                hv = _hist_vol(t)
                if hv is not None:
                    iv, src = hv, "HV·1m"
                elif iv_opt is not None:
                    iv, src = iv_opt, f"IV {exp}"
                else:
                    print(f"  {sym}: iv/hv unavailable, skipped")
                    continue
            result[sym] = {"spot": round(spot, 4), "iv": round(iv, 4)}
            print(f"  {sym}: spot {spot:.2f} · vol {iv:.1%} ({src})")
        except Exception as exc:  # noqa: BLE001
            print(f"  {sym}: {exc}")
    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("raw", nargs="?", help="JSON {SYM:{spot,iv}} (manual mode)")
    ap.add_argument("--yahoo", action="store_true", help="pull spot+IV from Yahoo Finance")
    ap.add_argument("--snapshot", default=str(_SNAPSHOT))
    ap.add_argument("--out", default=str(_OUT))
    ap.add_argument("--date", default=dt.date.today().isoformat())
    args = ap.parse_args()

    if args.yahoo:
        snap = json.loads(Path(args.snapshot).read_text())
        unders = _underlyings(snap)
        print(f"fetching spot+IV for {len(unders)} underlyings from Yahoo…")
        clean = _from_yahoo(unders)
    elif args.raw:
        data = json.loads(Path(args.raw).read_text())
        underlyings = data.get("underlyings", data)
        clean = {sym: {"spot": float(v["spot"]), "iv": round(float(v["iv"]), 4)}
                 for sym, v in underlyings.items() if v.get("spot") and v.get("iv")}
    else:
        raise SystemExit("give a raw JSON file, or use --yahoo")

    out = {"captured_at": args.date, "source": "yahoo" if args.yahoo else "manual",
           "underlyings": clean}
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(f"wrote {len(clean)} underlyings -> {args.out}")


if __name__ == "__main__":
    main()
