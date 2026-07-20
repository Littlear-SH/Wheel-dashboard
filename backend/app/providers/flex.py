"""IBKR Flex Web Service — token-based daily data pull (no gateway, no 2FA).

The Flex Web Service returns an end-of-day XML report. Two-step protocol:
  1. SendRequest?t=TOKEN&q=QUERY_ID&v=3  -> a ReferenceCode
  2. GetStatement?t=TOKEN&q=REFERENCE&v=3 -> the report XML (retry while
     "Statement generation in progress").

Set up a Flex Query in IBKR Account Management that includes **Open Positions**
and **Trades** (and optionally Cash Report / NAV). Enable the Flex Web Service
and copy the token. Then:  FLEX_TOKEN + FLEX_QUERY_ID  ->  refresh_flex.

Why Flex for daily automation:
  - stateless token fetch → runs in cron with no gateway session / 2FA;
  - trades carry full contract detail (conid, strike, expiry, open/close) →
    EXACT days-held per position, not the symbol-based approximation.

This module turns the Flex XML into the same normalized shapes the snapshot
pipeline already uses (ibkr_parse / trades_parse), so nothing downstream changes.
"""
from __future__ import annotations

import time
import xml.etree.ElementTree as ET
from typing import Any, Optional

import httpx

_MONTHS = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


class FlexError(RuntimeError):
    pass


# ---- fetch -----------------------------------------------------------------
def fetch_statement(token: str, query_id: str, base_url: str,
                    max_wait: float = 30.0) -> str:
    """Run the two-step Flex protocol and return the statement XML."""
    if not token or not query_id:
        raise FlexError("FLEX_TOKEN and FLEX_QUERY_ID must be set.")
    with httpx.Client(timeout=30.0) as c:
        r = c.get(f"{base_url}/SendRequest", params={"t": token, "q": query_id, "v": "3"})
        r.raise_for_status()
        ref, url = _parse_send_response(r.text)

        deadline = time.monotonic() + max_wait
        while True:
            g = c.get(url, params={"t": token, "q": ref, "v": "3"})
            g.raise_for_status()
            text = g.text
            if "Statement generation in progress" in text:
                if time.monotonic() > deadline:
                    raise FlexError("Flex statement timed out (still generating).")
                time.sleep(3.0)
                continue
            if "<FlexQueryResponse" not in text:
                raise FlexError(f"Unexpected Flex response: {text[:200]}")
            return text


def _parse_send_response(xml: str) -> tuple[str, str]:
    root = ET.fromstring(xml)
    status = (root.findtext("Status") or "").strip()
    if status != "Success":
        msg = root.findtext("ErrorMessage") or xml[:200]
        raise FlexError(f"Flex SendRequest failed: {msg}")
    ref = (root.findtext("ReferenceCode") or "").strip()
    url = (root.findtext("Url") or "").strip()
    if not ref or not url:
        raise FlexError("Flex SendRequest missing ReferenceCode/Url.")
    return ref, url


# ---- parse -----------------------------------------------------------------
def _expiry_label(raw: str) -> Optional[str]:
    """Flex expiry 'YYYYMMDD' or 'YYYY-MM-DD' -> "Aug21'26"."""
    if not raw:
        return None
    digits = raw.replace("-", "")
    if len(digits) != 8:
        return None
    y, m, d = int(digits[:4]), int(digits[4:6]), int(digits[6:8])
    if not (1 <= m <= 12):
        return None
    return f"{_MONTHS[m]}{d:02d}'{y % 100:02d}"


def _f(el: ET.Element, *names: str) -> float:
    for n in names:
        v = el.get(n)
        if v not in (None, ""):
            try:
                return float(v)
            except ValueError:
                pass
    return 0.0


def parse_positions(xml: str) -> list[dict[str, Any]]:
    """OpenPositions -> normalized rows (ibkr_parse shape) + conid."""
    root = ET.fromstring(xml)
    out: list[dict[str, Any]] = []
    for el in root.iter("OpenPosition"):
        asset = (el.get("assetCategory") or "").upper()
        sym = el.get("symbol") or el.get("underlyingSymbol") or "?"
        qty = _f(el, "position")
        cost = abs(_f(el, "costBasisPrice", "openPrice"))
        mark = _f(el, "markPrice")
        upnl = _f(el, "fifoPnlUnrealized", "unrealizedPnl")
        conid = el.get("conid") or el.get("conID") or ""
        if asset in ("STK", "ETF", "FUND"):
            desc, ac = sym, "STK"
        elif asset in ("OPT", "FOP"):
            right = "PUT" if (el.get("putCall") or "").upper().startswith("P") else "CALL"
            strike = _f(el, "strike")
            exp = _expiry_label(el.get("expiry") or el.get("expiryDate") or "")
            exch = el.get("listingExchange") or el.get("exchange") or "SMART"
            desc, ac = f"{sym} {exp} {strike:g} {right} @{exch}", "OPT"
        else:
            continue  # skip FUT/CASH/etc. — not part of the wheel view
        out.append({
            "contract_description": desc, "position": qty,
            "average_price": cost, "market_price": mark,
            "unrealized_pnl": upnl, "daily_pnl": 0.0, "asset_class": ac,
            "conid": conid,
        })
    return out


def parse_trades(xml: str) -> list[dict[str, Any]]:
    """Trades -> normalized rows (trades_parse shape) + conid / open-close."""
    root = ET.fromstring(xml)
    out: list[dict[str, Any]] = []
    for el in root.iter("Trade"):
        asset = (el.get("assetCategory") or "").upper()
        ac = "OPT" if asset in ("OPT", "FOP") else ("STK" if asset in ("STK", "ETF", "FUND") else asset)
        dt_raw = el.get("dateTime") or el.get("tradeDate") or ""
        trade_time = _iso(dt_raw)
        out.append({
            "symbol": el.get("symbol") or el.get("underlyingSymbol") or "?",
            "sec_type": ac,
            "side": (el.get("buySell") or "").upper(),
            "size": abs(_f(el, "quantity")),
            "price": _f(el, "tradePrice"),
            "net_amount": _f(el, "proceeds", "netCash"),
            "realized_pnl": _f(el, "fifoPnlRealized"),
            "commission": abs(_f(el, "ibCommission")),
            "trade_time": trade_time,
            "conid": el.get("conid") or el.get("conID") or "",
            "open_close": (el.get("openCloseIndicator") or "").upper(),
        })
    return out


def _iso(raw: str) -> str:
    """Flex date/datetime ('YYYYMMDD;HHMMSS', 'YYYYMMDD', 'YYYY-MM-DD ...')
    -> ISO 'YYYY-MM-DDTHH:MM:SSZ' (best-effort)."""
    if not raw:
        return ""
    digits = "".join(ch for ch in raw if ch.isdigit())
    if len(digits) < 8:
        return raw
    iso = f"{digits[:4]}-{digits[4:6]}-{digits[6:8]}"
    tail = digits[8:14]
    if len(tail) == 6:
        return f"{iso}T{tail[:2]}:{tail[2:4]}:{tail[4:6]}Z"
    return f"{iso}T00:00:00Z"


def parse_nav(xml: str) -> dict[str, float]:
    """NAV / cash / unrealized from EquitySummary or CashReport, if present."""
    root = ET.fromstring(xml)
    summary: dict[str, float] = {}
    # EquitySummaryByReportDateInBase: take the latest row's total
    rows = list(root.iter("EquitySummaryByReportDateInBase"))
    if rows:
        last = rows[-1]
        summary["net_liquidation"] = _f(last, "total")
        summary["total_cash_value"] = _f(last, "cash", "cashSettled")
    for cr in root.iter("CashReportCurrency"):
        if (cr.get("currency") or "").upper() in ("BASE", "USD"):
            summary.setdefault("total_cash_value", _f(cr, "endingCash", "endingSettledCash"))
    return summary


def days_held_by_conid(trades: list[dict[str, Any]], today: str) -> dict[str, int]:
    """Exact days-held per contract: most recent OPENING trade date per conid.

    Uses Flex's openCloseIndicator ('O' = open) when present; otherwise falls
    back to the opening side heuristic is left to the symbol-based path.
    """
    import datetime as dt
    opens: dict[str, str] = {}
    for t in trades:
        if (t.get("sec_type") or "").upper() != "OPT":
            continue
        oc = t.get("open_close", "")
        if oc and not oc.startswith("O"):
            continue  # a close
        conid = t.get("conid") or ""
        if not conid:
            continue
        d = (t.get("trade_time") or "")[:10]
        if d and (conid not in opens or d > opens[conid]):
            opens[conid] = d
    try:
        today_d = dt.date.fromisoformat(today)
    except ValueError:
        today_d = dt.date.today()
    held: dict[str, int] = {}
    for conid, d in opens.items():
        try:
            held[conid] = max((today_d - dt.date.fromisoformat(d)).days, 1)
        except ValueError:
            continue
    return held
