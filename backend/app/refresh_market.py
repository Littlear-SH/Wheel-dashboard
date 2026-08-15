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


def _iv_from_chain(chain, spot: float, dte: int):
    """Real ATM implied vol by inverting Black-Scholes on actual option prices
    (median over near-money call+put mids). Robust where Yahoo's own IV column
    is garbage. Returns None if no usable quotes."""
    import pandas as pd  # noqa: F401
    from .greeks import implied_vol

    ivs: list[float] = []
    for df, is_call in ((getattr(chain, "calls", None), True),
                        (getattr(chain, "puts", None), False)):
        if df is None or not len(df):
            continue
        near = df[(df["strike"] >= 0.90 * spot) & (df["strike"] <= 1.10 * spot)]
        for _, row in near.iterrows():
            bid = float(row.get("bid") or 0)
            ask = float(row.get("ask") or 0)
            last = float(row.get("lastPrice") or 0)
            mid = (bid + ask) / 2 if bid > 0 and ask > 0 else (last if last > 0 else 0.0)
            if mid <= 0:
                continue
            iv = implied_vol(spot, float(row["strike"]), dte, mid, is_call)
            if iv and 0.03 < iv < 4.0:
                ivs.append(iv)
    if len(ivs) < 2:
        return None
    ivs.sort()
    return ivs[len(ivs) // 2]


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


# GICS sector names → Chinese; ETFs/cash-equivalents get a builtin category
# since Yahoo has no sector for them.
_SECTOR_ZH = {
    "Technology": "科技", "Communication Services": "通信",
    "Consumer Cyclical": "可选消费", "Consumer Defensive": "必需消费",
    "Energy": "能源", "Financial Services": "金融", "Healthcare": "医疗",
    "Industrials": "工业", "Basic Materials": "原材料",
    "Real Estate": "房地产", "Utilities": "公用事业",
}
_ETF_SECTOR = {
    "SPY": "指数 ETF", "QQQ": "指数 ETF", "IWM": "指数 ETF", "DIA": "指数 ETF",
    "SCHD": "红利 ETF", "GLD": "贵金属", "SLV": "贵金属", "GDX": "贵金属",
    "URA": "铀/核能", "SOXL": "半导体 ETF", "BOXX": "现金等价",
}


def _sector_from_yahoo(t, sym: str) -> str:
    """One symbol's sector label (Chinese), '' when unknown. Sectors never
    change, so callers cache this across daily runs and skip the fetch."""
    if sym in _ETF_SECTOR:
        return _ETF_SECTOR[sym]
    try:
        raw = (t.info or {}).get("sector") or ""
    except Exception:  # noqa: BLE001 — info is flaky for small names
        return ""
    return _SECTOR_ZH.get(raw, raw)


def _events_from_yahoo(t, today: dt.date) -> dict:
    """Next earnings / ex-dividend dates for one ticker, {} when unavailable.

    Earnings gaps are the short-seller's nightmare; the deck flags any leg
    whose expiry sits BEYOND the earnings date. Yahoo's calendar shape varies
    across yfinance versions, so parse defensively and never fail the pull.
    """
    out: dict = {}
    try:
        cal = t.calendar or {}
        if not isinstance(cal, dict):        # older yfinance returns DataFrame
            cal = {}
        edates = cal.get("Earnings Date") or []
        if not isinstance(edates, (list, tuple)):
            edates = [edates]
        future = sorted(d for d in (_as_date(x) for x in edates)
                        if d is not None and d >= today)
        if future:
            out["earnings"] = future[0].isoformat()
        exd = _as_date(cal.get("Ex-Dividend Date"))
        if exd is not None and exd >= today:
            out["exdiv"] = exd.isoformat()
            div = cal.get("Dividend Rate") or cal.get("Dividend")
            try:
                if div:
                    out["dividend"] = round(float(div), 4)
            except (TypeError, ValueError):
                pass
    except Exception:  # noqa: BLE001 — events are best-effort garnish
        pass
    return out


def _as_date(x) -> dt.date | None:
    if x is None:
        return None
    if isinstance(x, dt.datetime):
        return x.date()
    if isinstance(x, dt.date):
        return x
    try:
        return dt.date.fromisoformat(str(x)[:10])
    except ValueError:
        return None


def _from_yahoo(underlyings: dict[str, dt.date],
                known_sectors: dict[str, str] | None = None) -> dict[str, dict]:
    try:
        import yfinance as yf
    except ImportError:
        raise SystemExit("Yahoo mode needs yfinance:  pip install yfinance")

    known_sectors = known_sectors or {}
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
            # Prefer real IV inverted from option prices on a liquid near-term
            # expiry (and the position-nearest one); fall back to historical vol.
            liquid = min(exps, key=lambda e: abs(
                (dt.date.fromisoformat(e) - today).days - 30))
            near_target = min(exps, key=lambda e: abs((dt.date.fromisoformat(e) - target).days))
            iv, src = None, ""
            for e in dict.fromkeys([liquid, near_target]):  # ordered, deduped
                dte = (dt.date.fromisoformat(e) - today).days
                cand = _iv_from_chain(t.option_chain(e), spot, dte)
                if cand is not None and 0.05 <= cand <= 3.5:
                    iv, src = cand, f"IV {e}"
                    break
            if iv is None:                    # option prices unusable → historical vol
                hv = _hist_vol(t)
                if hv is None:
                    print(f"  {sym}: iv/hv unavailable, skipped")
                    continue
                iv, src = hv, "HV·1m"
            result[sym] = {"spot": round(spot, 4), "iv": round(iv, 4)}
            ev = _events_from_yahoo(t, today)
            if ev:
                result[sym].update(ev)
            sector = known_sectors.get(sym) or _sector_from_yahoo(t, sym)
            if sector:
                result[sym]["sector"] = sector
            evs = " · ".join(f"{k} {v}" for k, v in (ev or {}).items() if k != "dividend")
            print(f"  {sym}: spot {spot:.2f} · vol {iv:.1%} ({src})"
                  + (f" · {evs}" if evs else ""))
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
        # sectors never change — carry them over from the previous market file
        # so each name's t.info is fetched at most once, ever.
        known_sectors: dict[str, str] = {}
        try:
            prev = json.loads(Path(args.out).read_text()).get("underlyings", {})
            known_sectors = {s: v["sector"] for s, v in prev.items() if v.get("sector")}
        except (OSError, json.JSONDecodeError):
            pass
        print(f"fetching spot+IV for {len(unders)} underlyings from Yahoo…")
        clean = _from_yahoo(unders, known_sectors)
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
