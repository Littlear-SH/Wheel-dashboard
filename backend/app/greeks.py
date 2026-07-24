"""Black-Scholes option greeks + portfolio aggregation.

IBKR's MCP exposes implied volatility and spot, but not delta/gamma/theta/vega,
so we compute them. Given per-underlying spot + implied vol (from a market
snapshot) and each leg's strike / DTE / right, this produces per-leg greeks and
aggregates them into the portfolio Greeks strip.

Coverage note: greeks are computed for the Wheel/PMCC book (short legs + LEAPs +
stock). Index hedges (SPX) are excluded unless their market data is present.
"""
from __future__ import annotations

import math
from typing import Any, Optional

from .domain import Portfolio

R = 0.045  # risk-free rate (annual); good enough for greeks


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _norm_pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def bs_greeks(spot: float, strike: float, dte: int, iv: float, is_call: bool,
              q: float = 0.0, r: float = R) -> Optional[dict[str, float]]:
    """Per-share greeks for one option. Returns None if inputs are unusable.

    delta: shares per share; gamma: Δdelta per $1; theta: $/day per share;
    vega: $ per 1 vol-point (1%) per share.
    """
    T = max(dte, 0) / 365.0
    if spot <= 0 or strike <= 0 or iv <= 0 or T <= 0:
        return None
    sig_rt = iv * math.sqrt(T)
    d1 = (math.log(spot / strike) + (r - q + 0.5 * iv * iv) * T) / sig_rt
    d2 = d1 - sig_rt
    pdf = _norm_pdf(d1)
    disc_q = math.exp(-q * T)

    if is_call:
        delta = disc_q * _norm_cdf(d1)
        theta_yr = (-spot * pdf * iv * disc_q / (2 * math.sqrt(T))
                    - r * strike * math.exp(-r * T) * _norm_cdf(d2)
                    + q * spot * disc_q * _norm_cdf(d1))
    else:
        delta = disc_q * (_norm_cdf(d1) - 1.0)
        theta_yr = (-spot * pdf * iv * disc_q / (2 * math.sqrt(T))
                    + r * strike * math.exp(-r * T) * _norm_cdf(-d2)
                    - q * spot * disc_q * _norm_cdf(-d1))

    gamma = disc_q * pdf / (spot * sig_rt)
    vega = spot * disc_q * pdf * math.sqrt(T) / 100.0  # per 1% vol
    return {"delta": delta, "gamma": gamma, "theta": theta_yr / 365.0, "vega": vega}


def bs_price(spot: float, strike: float, dte: int, iv: float, is_call: bool,
             q: float = 0.0, r: float = R) -> float:
    """Black-Scholes option price per share."""
    T = max(dte, 0) / 365.0
    intrinsic = max(0.0, (spot - strike) if is_call else (strike - spot))
    if T <= 0 or iv <= 0 or spot <= 0 or strike <= 0:
        return intrinsic
    sig_rt = iv * math.sqrt(T)
    d1 = (math.log(spot / strike) + (r - q + 0.5 * iv * iv) * T) / sig_rt
    d2 = d1 - sig_rt
    if is_call:
        return spot * math.exp(-q * T) * _norm_cdf(d1) - strike * math.exp(-r * T) * _norm_cdf(d2)
    return strike * math.exp(-r * T) * _norm_cdf(-d2) - spot * math.exp(-q * T) * _norm_cdf(-d1)


def implied_vol(spot: float, strike: float, dte: int, price: float,
                is_call: bool) -> Optional[float]:
    """Back out implied vol from an option's market price by bisection.

    Robust where Yahoo's own impliedVolatility column is garbage — it uses the
    actual traded price. Returns None if the price is below intrinsic (no
    time value to imply a vol from) or the search doesn't bracket.
    """
    T = max(dte, 0) / 365.0
    intrinsic = max(0.0, (spot - strike) if is_call else (strike - spot))
    if T <= 0 or price <= intrinsic or spot <= 0 or strike <= 0:
        return None
    lo, hi = 0.01, 5.0
    if bs_price(spot, strike, dte, hi, is_call) < price:
        return None  # price above what even 500% vol explains — bad quote
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if bs_price(spot, strike, dte, mid, is_call) > price:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


# rough beta-to-SPX for beta-weighting (default 1.3 for unlisted single names)
_BETA = {
    "NVDA": 1.7, "AMD": 1.9, "INTC": 1.1, "IONQ": 2.2, "RKLB": 2.3, "MRVL": 1.7,
    "COHR": 1.6, "SKHY": 1.5, "TSEM": 1.3, "PL": 2.0, "NBIS": 2.4, "TEM": 2.2,
    "DRAM": 2.3, "AVAV": 1.2, "UBER": 1.4, "CEG": 1.1, "TXG": 1.5, "ONDS": 2.5,
    "SLV": 0.4, "GOOGL": 1.1, "META": 1.2, "AMZN": 1.2, "SOFI": 1.8, "HOOD": 2.0,
    "MARA": 3.0, "MSFT": 0.9, "F": 1.2,
}
SPX_LEVEL = 6100.0  # approx SPX index level for beta-weighting to index units


def stress_test(pf: Portfolio, market: dict[str, dict[str, float]],
                moves: tuple[float, ...] = (-0.05, -0.10, -0.20)) -> list[tuple[float, float]]:
    """Estimated portfolio P&L for each SPX down-move. Each underlying moves
    beta×move; options are RE-PRICED with Black-Scholes at the new spot (so the
    short-put gamma losses that accelerate in a selloff are captured), stock
    moves linearly. IV held constant (a real selloff, with vol expansion, is
    worse). Returns [(move, pnl_dollars), ...]."""
    out: list[tuple[float, float]] = []
    for m in moves:
        pnl = 0.0
        for h in pf.lots:                                   # shares: linear
            md = market.get(h.ticker)
            if md:
                pnl += h.shares * md["spot"] * _BETA.get(h.ticker, 1.3) * m
        for p in pf.positions:                              # short options
            md = market.get(p.ticker)
            if not md or p.dte_left is None:
                continue
            ns = md["spot"] * (1 + _BETA.get(p.ticker, 1.3) * m)
            is_call = p.kind == "CALL"
            old = bs_price(md["spot"], p.strike, p.dte_left, md["iv"], is_call)
            new = bs_price(ns, p.strike, p.dte_left, md["iv"], is_call)
            pnl += -(new - old) * 100 * p.contracts          # short → value up = loss
        for l in pf.leaps:                                  # long LEAP calls
            md = market.get(l.ticker)
            if not md:
                continue
            ns = md["spot"] * (1 + _BETA.get(l.ticker, 1.3) * m)
            old = bs_price(md["spot"], l.strike, l.dte, md["iv"], True)
            new = bs_price(ns, l.strike, l.dte, md["iv"], True)
            pnl += (new - old) * 100 * l.contracts
        out.append((m, pnl))
    return out


def portfolio_greeks(pf: Portfolio, market: dict[str, dict[str, float]]) -> dict[str, Any]:
    """Aggregate portfolio greeks from per-underlying market data
    (market[sym] = {"spot": .., "iv": ..}). Returns tiles + coverage."""
    net_delta = 0.0          # share-equivalents
    net_gamma = 0.0          # shares per $1
    net_theta = 0.0          # $/day
    net_vega = 0.0           # $ per 1% vol
    beta_delta_usd = 0.0     # beta-weighted $ delta
    covered, missing = 0, 0

    def leg(sym: str, strike: float, dte: Optional[int], is_call: bool,
            signed_contracts: float) -> None:
        nonlocal net_delta, net_gamma, net_theta, net_vega, beta_delta_usd, covered, missing
        md = market.get(sym)
        if not md or dte is None:
            missing += 1
            return
        g = bs_greeks(md["spot"], strike, dte, md["iv"], is_call)
        if not g:
            missing += 1
            return
        covered += 1
        mult = signed_contracts * 100
        net_delta += g["delta"] * mult
        net_gamma += g["gamma"] * mult
        net_theta += g["theta"] * mult
        net_vega += g["vega"] * mult
        beta_delta_usd += g["delta"] * mult * md["spot"] * _BETA.get(sym, 1.3)

    for p in pf.positions:                       # short legs
        leg(p.ticker, p.strike, p.dte_left, p.kind == "CALL", -p.contracts)
    for l in pf.leaps:                           # long LEAP calls
        leg(l.ticker, l.strike, l.dte, True, +l.contracts)
    for h in pf.lots:                            # stock: delta 1/share, no gamma/theta/vega
        md = market.get(h.ticker)
        net_delta += h.shares
        if md:
            beta_delta_usd += h.shares * md["spot"] * _BETA.get(h.ticker, 1.3)

    beta_delta_spx = beta_delta_usd / (SPX_LEVEL * 100)  # in SPX-index option units
    _ = (net_vega, net_gamma)  # computed but not surfaced (Delta/Theta only)
    return {
        "available": covered > 0,
        "covered": covered, "missing": missing,
        "net_theta": net_theta, "net_delta": net_delta,
        "tiles": [
            {"label": "净 Delta", "value": f"{net_delta:+,.0f}",
             "sub": "股数当量 · 不含 SPX 对冲", "color": "#e6edf3"},
            {"label": "Beta加权Δ (SPX)", "value": f"{beta_delta_spx:+.1f}",
             "sub": "≈ SPX 指数期权手数", "color": "#e6edf3"},
            {"label": "净 Theta", "value": f"{'+' if net_theta >= 0 else '-'}${abs(net_theta):,.0f}/日",
             "sub": "时间价值净流入" if net_theta >= 0 else "时间价值净流出",
             "color": "#3fb950" if net_theta >= 0 else "#f85149"},
        ],
    }
