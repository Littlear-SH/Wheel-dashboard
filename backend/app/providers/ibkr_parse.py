"""Parse a raw IBKR positions snapshot into a domain.Portfolio.

Shared by the snapshot provider (reads a saved JSON dump) and the live Client
Portal provider (same position shape), so classification lives in one place.

A position row looks like (MCP `get_account_positions` / CPAPI both):
    {"contract_description": "COHR Aug21'26 320 PUT @AMEX",
     "position": -1, "average_price": 32.85, "market_price": 63.44,
     "unrealized_pnl": -3058.8, "asset_class": "OPT"}

Classification per underlying (best-effort, deliberately conservative — genuine
multi-leg structures are bucketed into `others` rather than mislabeled as wheel
trades):
  - index options (SPX/SPXW)                      -> others ("指数/对冲")
  - short puts, no long put on the name           -> cash-secured PUT (Wheel)
  - a long put present on the name                -> whole put side -> others (spread)
  - long call, DTE > 180                          -> LEAP (PMCC if a short call covers it)
  - long call, DTE <= 180, with a short call      -> call vertical -> others
  - short call vs >=100 shares                    -> covered CALL (Wheel)
  - short call, nothing to cover it               -> others ("裸 CALL")
  - stock lots                                    -> cost-basis holdings
"""
from __future__ import annotations

import datetime as dt
import re
from collections import defaultdict
from typing import Any, Optional

from ..config import settings
from ..domain import (
    Balances,
    IntradayLeg,
    LeapPosition,
    OptionPosition,
    OtherPosition,
    Portfolio,
    ShareLot,
)

_MONTHS = {m: i for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
     "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], start=1)}

# "AAPL Aug21'26 165 PUT @AMEX"  /  "SPX Aug20'26 7050 PUT (SPX) @CBOE"
_OPT_RE = re.compile(
    r"^(?P<sym>\S+)\s+(?P<mon>[A-Z][a-z]{2})(?P<day>\d{1,2})'(?P<yr>\d{2})\s+"
    r"(?P<strike>[\d.]+)\s+(?P<right>PUT|CALL)\b"
)
_INDEX_SYMBOLS = {"SPX", "SPXW", "NDX", "RUT", "VIX"}
# T-bill / box-spread ETFs held as a cash substitute — counted as cash, not lots
CASH_EQUIVALENTS = {"BOXX", "SGOV", "BIL", "SHV", "USFR", "TFLO"}
LEAP_DTE = 150  # a long call beyond this is treated as a LEAP (PMCC long leg)


def _expiry(mon: str, day: str, yr: str) -> dt.date:
    return dt.date(2000 + int(yr), _MONTHS[mon], int(day))


def _parse_leg(row: dict[str, Any], today: dt.date) -> dict[str, Any]:
    desc = row.get("contract_description", "")
    asset = (row.get("asset_class") or "").upper()
    qty = float(row.get("position") or 0)
    avg = float(row.get("average_price") or 0)
    mkt = float(row.get("market_price") or 0)
    upnl = float(row.get("unrealized_pnl") or 0)
    dpnl = float(row.get("daily_pnl") or 0)
    # optional exact days-held (e.g. from Flex, matched by conid)
    held = row.get("days_held")
    held = int(held) if held not in (None, "") else None

    if asset == "STK":
        return {"kind": "STK", "sym": desc.strip().split()[0], "qty": qty,
                "avg": avg, "mkt": mkt, "upnl": upnl, "dpnl": dpnl, "desc": desc}

    if asset == "FUT":
        return {"kind": "FUT", "sym": desc.strip().split()[0], "qty": qty,
                "avg": avg, "mkt": mkt, "upnl": upnl, "dpnl": dpnl, "desc": desc,
                "mult": float(row.get("multiplier") or 1) or 1}

    m = _OPT_RE.match(desc)
    if not m:
        return {"kind": "UNKNOWN", "sym": desc.split()[0] if desc else "?",
                "qty": qty, "avg": avg, "mkt": mkt, "upnl": upnl, "dpnl": dpnl, "desc": desc}

    sym = m.group("sym")
    exp = _expiry(m.group("mon"), m.group("day"), m.group("yr"))
    return {
        "kind": "OPT", "sym": sym, "right": m.group("right"),
        "strike": float(m.group("strike")), "qty": qty, "avg": avg, "mkt": mkt,
        "upnl": upnl, "dpnl": dpnl, "held": held,
        "expiry": exp, "dte": max((exp - today).days, 0),
        "is_index": sym in _INDEX_SYMBOLS or "(SPX" in desc or "(SPXW" in desc,
        "desc": desc,
    }


def _total_credit(leg: dict[str, Any]) -> float:
    return leg["avg"] * 100 * abs(leg["qty"])


def _total_mark(leg: dict[str, Any]) -> float:
    return leg["mkt"] * 100 * abs(leg["qty"])


def parse_portfolio(
    raw: dict[str, Any], account_id: str = "IBKR",
    captured_at: Optional[str] = None, all_intraday: bool = False,
) -> Portfolio:
    today = dt.date.fromisoformat(captured_at) if captured_at else dt.date.today()
    legs = [_parse_leg(r, today) for r in raw.get("positions", [])]

    by_sym: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(
        lambda: {"stk": [], "put_s": [], "put_l": [], "call_s": [], "call_l": [],
                 "index": [], "unknown": [], "fut": []})
    for lg in legs:
        b = by_sym[lg["sym"]]
        if lg["kind"] == "STK":
            b["stk"].append(lg)
        elif lg["kind"] == "FUT":
            b["fut"].append(lg)
        elif lg["kind"] == "UNKNOWN":
            b["unknown"].append(lg)
        elif lg.get("is_index"):
            b["index"].append(lg)
        elif lg["right"] == "PUT":
            (b["put_s"] if lg["qty"] < 0 else b["put_l"]).append(lg)
        else:
            (b["call_s"] if lg["qty"] < 0 else b["call_l"]).append(lg)

    positions: list[OptionPosition] = []
    leaps: list[LeapPosition] = []
    lots: list[ShareLot] = []
    others: list[OtherPosition] = []
    intraday: list[IntradayLeg] = []
    cash_equiv = 0.0  # BOXX & other T-bill/box ETFs held as a cash substitute

    for sym, b in by_sym.items():
        shares = sum(s["qty"] for s in b["stk"])

        # intraday / hedge instruments (SPX/SPY/QQQ, ES/MES…) -> Intraday deck.
        # In all_intraday mode (dedicated sub-account) EVERY symbol counts, not
        # just the whitelist — the account itself defines "intraday" here.
        if all_intraday or sym in settings.intraday_symbols:
            for lg in (b["stk"] + b["fut"] + b["put_s"] + b["put_l"] + b["call_s"]
                       + b["call_l"] + b["index"] + b["unknown"]):
                intraday.append(_intraday_leg(lg))
            continue

        # cash-equivalent ETFs -> treated as cash (not a wheel stock lot)
        if sym in CASH_EQUIVALENTS:
            cash_equiv += sum(s["mkt"] * s["qty"] for s in b["stk"])
            continue

        # stock lots -> cost-basis holdings (skip dust / fractional trackers)
        for s in b["stk"]:
            if s["qty"] >= 1:
                lots.append(ShareLot(ticker=sym, shares=int(round(s["qty"])),
                                     orig_cost=s["avg"], collected=0.0, last=s["mkt"]))

        # index / hedge legs -> others
        for lg in b["index"]:
            others.append(_other(lg, "指数/对冲"))
        for lg in b["unknown"]:
            others.append(_other(lg, "其他"))

        # ---- PUT side ----
        if b["put_l"]:  # a long put on the name => spread, don't call it a CSP
            for lg in b["put_s"] + b["put_l"]:
                others.append(_other(lg, "PUT 价差"))
        else:
            for lg in b["put_s"]:
                positions.append(_short_put(sym, lg))

        # ---- CALL side ----
        long_calls = list(b["call_l"])
        short_calls = list(b["call_s"])
        leap_legs = [c for c in long_calls if c["dte"] > LEAP_DTE]
        near_long = [c for c in long_calls if c["dte"] <= LEAP_DTE]

        # A near-dated long call PAIRED WITH a short call (and no LEAP) is a
        # vertical call spread — both legs to others. Without a short call, a
        # long call is a directional long, not a spread.
        if short_calls and near_long and not leap_legs:
            for lg in near_long + short_calls:
                others.append(_other(lg, "CALL 价差"))
            short_calls, near_long = [], []

        short_contracts = sum(abs(c["qty"]) for c in short_calls)
        # One decision for who covers the short calls — STOCK first (standard
        # covered call), only falling back to the LEAP (PMCC) when there aren't
        # enough shares. The LEAP is "covered" iff the short call is a PMCC leg.
        if not short_calls:
            short_strat, pmcc = None, False
        elif shares >= 100 * short_contracts:            # fully covered by stock
            short_strat, pmcc = "Wheel", False
        elif leap_legs:                                  # covered by the LEAP
            short_strat, pmcc = "PMCC", True
        elif shares >= 100 * short_contracts * 0.5:      # partially stock-covered
            short_strat, pmcc = "Wheel", False
        else:
            short_strat, pmcc = None, False              # naked
        rep_short = short_calls[0] if pmcc else None

        # remaining long calls -> LEAP table (covered => PMCC; else pure long)
        for lg in (leap_legs + near_long):
            covered = rep_short is not None
            leaps.append(LeapPosition(
                ticker=sym, strike=lg["strike"], dte=lg["dte"],
                cost=_total_credit(lg), now=_total_mark(lg),
                contracts=int(abs(lg["qty"])), covered=covered,
                short_strike=rep_short["strike"] if covered else None,
                short_dte=rep_short["dte"] if covered else None,
                short_entry=(rep_short["avg"] * 100) if covered else None,
                short_mark=(rep_short["mkt"] * 100) if covered else None,
            ))

        # short calls -> covered call / PMCC short leg / naked
        if short_calls:
            if short_strat:
                for lg in short_calls:
                    positions.append(_short_call(sym, lg, short_strat, covered=True))
            else:
                for lg in short_calls:
                    others.append(_other(lg, "裸 CALL"))

    balances = _balances(raw)
    balances.boxx = cash_equiv  # BOXX / cash-equivalent ETFs held
    return Portfolio(
        account_id=account_id, source="ibkr", status="OPEN",
        balances=balances, captured_at=(captured_at or ""),
        positions=positions, leaps=leaps, lots=lots,
        others=others, intraday=intraday, ledger=[], events={}, equity_history=[],
        premium_target=1500, greeks_available=False, all_intraday=all_intraday,
    )


def _intraday_leg(lg: dict[str, Any]) -> IntradayLeg:
    """One raw leg on an intraday/hedge instrument -> IntradayLeg."""
    kind = lg["kind"] if lg["kind"] in ("OPT", "STK", "FUT") else "OPT"
    is_opt = kind == "OPT"
    side = "空" if lg["qty"] < 0 else "多"
    if is_opt:
        detail = f"{side} {int(abs(lg['qty']))}× {lg['right']} ${lg['strike']:g} · {lg['dte']}d"
        mv = lg["mkt"] * 100 * lg["qty"]
    elif kind == "FUT":
        detail = f"{side} {abs(lg['qty']):g} 手期货"
        mv = lg["mkt"] * lg.get("mult", 1) * lg["qty"]
    else:
        detail = f"{side} {abs(lg['qty']):g} 股"
        mv = lg["mkt"] * lg["qty"]
    return IntradayLeg(
        ticker=lg["sym"], detail=detail, qty=lg["qty"],
        mark=mv, unrealized_pnl=lg["upnl"], is_option=is_opt, kind=kind,
        right=lg.get("right", "") if is_opt else "",
        strike=lg.get("strike", 0.0) if is_opt else 0.0,
        dte=lg.get("dte", 0) if kind in ("OPT", "FUT") else 0,
    )


def _held_fields(lg: dict[str, Any]) -> dict[str, Any]:
    """Exact days-held (from Flex) → held + total_dte, marked non-approximate."""
    held = lg.get("held")
    if held is None:
        return {}
    return {"held": held, "total_dte": held + lg["dte"], "held_approx": False}


def _short_put(sym: str, lg: dict[str, Any]) -> OptionPosition:
    qty = int(abs(lg["qty"]))
    return OptionPosition(
        ticker=sym, kind="PUT", strike=lg["strike"],
        entry=_total_credit(lg), mark=_total_mark(lg),
        collateral=lg["strike"] * 100 * qty, contracts=qty,
        dte_left=lg["dte"], strategy="Wheel", unrealized_pnl=lg["upnl"],
        daily_pnl=lg.get("dpnl", 0.0), **_held_fields(lg),
    )


def _short_call(sym: str, lg: dict[str, Any], strategy: str, covered: bool) -> OptionPosition:
    qty = int(abs(lg["qty"]))
    return OptionPosition(
        ticker=sym, kind="CALL", strike=lg["strike"],
        entry=_total_credit(lg), mark=_total_mark(lg),
        collateral=lg["strike"] * 100 * qty, contracts=qty,
        dte_left=lg["dte"], strategy=strategy, covered=covered,
        unrealized_pnl=lg["upnl"], daily_pnl=lg.get("dpnl", 0.0), **_held_fields(lg),
    )


def _other(lg: dict[str, Any], label: str) -> OtherPosition:
    side = "空" if lg["qty"] < 0 else "多"
    if lg["kind"] == "OPT":
        detail = f"{side} {int(abs(lg['qty']))}× {lg['right']} ${lg['strike']:g} · {lg['dte']}d"
    else:
        detail = lg.get("desc", "")
    return OtherPosition(
        ticker=lg["sym"], label=label, detail=detail,
        market_value=lg["mkt"] * 100 * lg["qty"] if lg["kind"] == "OPT" else lg["mkt"] * lg["qty"],
        unrealized_pnl=lg["upnl"],
    )


def _balances(raw: dict[str, Any]) -> Balances:
    s = raw.get("summary", {}) or {}
    bal = raw.get("balances", {}) or {}
    equity = float(s.get("net_liquidation") or 0)
    upnl = float(bal.get("unrealized_pnl") or 0)
    cash = float(s.get("total_cash_value") or 0)

    def _either(key: str) -> float:
        # margin can arrive via summary (gateway) or balances (Flex manual override)
        return float(s.get(key) or bal.get(key) or 0)

    return Balances(
        portfolio_value=equity,
        unrealized_pnl=upnl,
        unrealized_pnl_pct=(upnl / equity * 100) if equity else 0.0,
        cash=cash, boxx=0.0,
        premium_month=0.0, premium_ytd=0.0,
        buying_power=_either("buying_power"),
        maintenance_margin=_either("maintenance_margin"),
        initial_margin=_either("initial_margin"),
    )
