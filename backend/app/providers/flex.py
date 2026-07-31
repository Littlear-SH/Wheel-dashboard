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
# IBKR intermittently refuses to start a statement ("try again shortly"), which
# would otherwise kill an unattended daily refresh for the whole day.
_TRANSIENT = (
    "could not be generated at this time",
    "please try again shortly",
    "too many requests",
    "service unavailable",
)


def _is_transient(msg: str) -> bool:
    low = msg.lower()
    return any(s in low for s in _TRANSIENT)


def fetch_statement(token: str, query_id: str, base_url: str,
                    max_wait: float = 180.0, retries: int = 4,
                    retry_wait: float = 30.0) -> str:
    """Run the two-step Flex protocol and return the statement XML.

    Wide date ranges (YTD / a year of activity) take IBKR longer to generate,
    so we poll patiently up to `max_wait` seconds (override via FLEX_MAX_WAIT)
    before giving up on ONE attempt. The whole two-step cycle (SendRequest +
    poll) is retried up to `retries` times, `retry_wait` s apart — this covers
    BOTH IBKR refusing to start ("try again shortly") AND generation just
    taking longer than `max_wait` on a given attempt, so an unattended cron
    run survives a slow/overloaded statement instead of failing for the day.
    """
    if not token or not query_id:
        raise FlexError("FLEX_TOKEN and FLEX_QUERY_ID must be set.")
    with httpx.Client(timeout=30.0) as c:
        for attempt in range(retries + 1):
            try:
                return _fetch_once(c, token, query_id, base_url, max_wait)
            except FlexError as exc:
                transient = _is_transient(str(exc)) or "still generating" in str(exc)
                if attempt >= retries or not transient:
                    raise
                print(f"  Flex 未就绪({exc}),{retry_wait:.0f}s 后重试 "
                      f"({attempt + 1}/{retries})…")
                time.sleep(retry_wait)
    raise FlexError("unreachable")


def _fetch_once(c: "httpx.Client", token: str, query_id: str, base_url: str,
                max_wait: float) -> str:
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
                raise FlexError(
                    f"Flex statement still generating after {max_wait:.0f}s.")
            time.sleep(5.0)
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


# Flex attribute-name variants seen across account / report versions.
_EXPIRY_ATTRS = ("expiry", "expiryDate", "lastTradingDay", "maturityDate", "expirationDate")
_STRIKE_ATTRS = ("strike", "strikePrice")


def _norm_position(el: ET.Element) -> Optional[dict[str, Any]]:
    """One OpenPosition element -> normalized row (or None to skip)."""
    asset = (el.get("assetCategory") or "").upper()
    qty = _f(el, "position")
    cost = abs(_f(el, "costBasisPrice", "openPrice"))
    mark = _f(el, "markPrice")
    upnl = _f(el, "fifoPnlUnrealized", "unrealizedPnl")
    conid = el.get("conid") or el.get("conID") or ""
    mult = _f(el, "multiplier") or 1.0
    if asset in ("STK", "ETF", "FUND"):
        sym = el.get("symbol") or el.get("underlyingSymbol") or "?"
        desc, ac = sym, "STK"
    elif asset in ("OPT", "FOP"):
        # options: prefer the underlying ticker (symbol may be the OCC string)
        sym = el.get("underlyingSymbol") or el.get("symbol") or "?"
        right = "PUT" if (el.get("putCall") or el.get("put/Call") or "").upper().startswith("P") else "CALL"
        strike = _f(el, *_STRIKE_ATTRS)
        exp = None
        for a in _EXPIRY_ATTRS:
            exp = _expiry_label(el.get(a) or "")
            if exp:
                break
        exch = el.get("listingExchange") or el.get("exchange") or "SMART"
        desc, ac = f"{sym} {exp} {strike:g} {right} @{exch}", "OPT"
    elif asset == "FUT":
        # futures (ES/MES/NQ…): underlying ticker keeps them with the deck's set
        sym = el.get("underlyingSymbol") or el.get("symbol") or "?"
        desc, ac = sym, "FUT"
    else:
        return None  # skip CASH/BOND/etc. — not part of either deck
    return {
        "contract_description": desc, "position": qty,
        "average_price": cost, "market_price": mark,
        "unrealized_pnl": upnl, "daily_pnl": 0.0, "asset_class": ac,
        "conid": conid, "multiplier": mult,
    }


def parse_positions(xml: str, account_id: Optional[str] = None) -> list[dict[str, Any]]:
    """OpenPositions -> normalized rows, **aggregated by conid**.

    IBKR can report one position as several lots (e.g. 100 + 35 + 65 shares).
    We fold lots that share a conid (or, lacking a conid, a description) into a
    single row: quantity sums, average price is size-weighted, unrealized P&L
    sums, and the mark is carried through.

    Flex may emit both a per-position SUMMARY row and its component LOT rows
    (the `levelOfDetail` attribute). Summing both would double-count, so when
    any SUMMARY row is present we keep only SUMMARY rows.
    """
    root = ET.fromstring(xml)
    els = list(root.iter("OpenPosition"))
    if account_id:  # one statement can carry several accounts — keep just this one
        els = [el for el in els if (el.get("accountId") or "") == account_id]
    if any((el.get("levelOfDetail") or "").upper() == "SUMMARY" for el in els):
        els = [el for el in els if (el.get("levelOfDetail") or "").upper() == "SUMMARY"]
    agg: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for el in els:
        row = _norm_position(el)
        if row is None:
            continue
        key = row["conid"] or f"desc:{row['contract_description']}"
        cur = agg.get(key)
        if cur is None:
            agg[key] = dict(row)
            order.append(key)
            continue
        # merge lot into the running aggregate
        q0, q1 = cur["position"], row["position"]
        tot = q0 + q1
        # size-weighted average cost (guard against net-zero quantity)
        w = abs(q0) + abs(q1)
        if w:
            cur["average_price"] = (
                cur["average_price"] * abs(q0) + row["average_price"] * abs(q1)
            ) / w
        cur["position"] = tot
        cur["market_price"] = row["market_price"] or cur["market_price"]
        cur["unrealized_pnl"] += row["unrealized_pnl"]
    return [agg[k] for k in order if agg[k]["position"] != 0]


def diagnose_positions(xml: str) -> dict[str, Any]:
    """Breakdown for refresh diagnostics: raw OpenPosition counts by
    assetCategory, parsed STK/OPT counts, and a sample OPT element's raw
    attributes when options are present (to reveal real field names)."""
    root = ET.fromstring(xml)
    raw_by_cat: dict[str, int] = {}
    by_lod: dict[str, int] = {}
    sample_opt: Optional[dict[str, str]] = None
    for el in root.iter("OpenPosition"):
        cat = (el.get("assetCategory") or "?").upper()
        raw_by_cat[cat] = raw_by_cat.get(cat, 0) + 1
        lod = (el.get("levelOfDetail") or "—").upper()
        by_lod[lod] = by_lod.get(lod, 0) + 1
        if cat in ("OPT", "FOP") and sample_opt is None:
            sample_opt = dict(el.attrib)
    parsed = parse_positions(xml)
    n_stk = sum(1 for p in parsed if p["asset_class"] == "STK")
    n_opt = sum(1 for p in parsed if p["asset_class"] == "OPT")
    return {
        "raw_by_category": raw_by_cat,
        "raw_by_level_of_detail": by_lod,
        "parsed_stk": n_stk,
        "parsed_opt": n_opt,
        "parsed_total": len(parsed),
        "sample_opt_attrs": sample_opt,
    }


def diagnose_realized_premium(xml: str) -> dict[str, dict[str, Any]]:
    """Per-underlying realized option P&L, split into PUT vs CALL, with a count.

    This is exactly what feeds the cost-basis '收租' and the per-name ledger,
    so it makes any mismatch (missing trades / puts mixed with calls / short
    Flex window) immediately visible.
    """
    root = ET.fromstring(xml)
    out: dict[str, dict[str, Any]] = {}
    for el in root.iter("Trade"):
        if (el.get("assetCategory") or "").upper() not in ("OPT", "FOP"):
            continue
        rp = _f(el, "fifoPnlRealized")
        if rp == 0:
            continue
        sym = el.get("underlyingSymbol") or el.get("symbol") or "?"
        right = "PUT" if (el.get("putCall") or el.get("put/Call") or "").upper().startswith("P") else "CALL"
        rec = out.setdefault(sym, {"PUT": 0.0, "CALL": 0.0, "n": 0, "total": 0.0})
        rec[right] += rp
        rec["total"] += rp
        rec["n"] += 1
    return out


def sample_trade_attrs(xml: str, symbols: set[str], limit: int = 3) -> list[dict[str, str]]:
    """Raw XML attributes of a few Trade elements for the given underlyings —
    reveals the real assetCategory / strike / putCall field names."""
    root = ET.fromstring(xml)
    out: list[dict[str, str]] = []
    for el in root.iter("Trade"):
        us = (el.get("underlyingSymbol") or el.get("symbol") or "").upper()
        if us in symbols:
            out.append(dict(el.attrib))
            if len(out) >= limit:
                break
    return out


def parse_trades(xml: str, account_id: Optional[str] = None) -> list[dict[str, Any]]:
    """Trades -> normalized rows (trades_parse shape) + conid / open-close."""
    root = ET.fromstring(xml)
    out: list[dict[str, Any]] = []
    for el in root.iter("Trade"):
        if account_id and (el.get("accountId") or "") != account_id:
            continue
        asset = (el.get("assetCategory") or "").upper()
        ac = "OPT" if asset in ("OPT", "FOP") else ("STK" if asset in ("STK", "ETF", "FUND") else asset)
        dt_raw = el.get("dateTime") or el.get("tradeDate") or ""
        trade_time = _iso(dt_raw)
        # options: use the underlying ticker (symbol is the OCC contract string),
        # so realized premium aggregates per name and matches the stock lot.
        strike = 0.0
        if asset in ("OPT", "FOP"):
            symbol = el.get("underlyingSymbol") or el.get("symbol") or "?"
            right = "PUT" if (el.get("putCall") or el.get("put/Call") or "").upper().startswith("P") else "CALL"
            strike = _f(el, *_STRIKE_ATTRS)
        elif asset == "FUT":
            symbol = el.get("underlyingSymbol") or el.get("symbol") or "?"
            right = ""
        else:
            symbol = el.get("symbol") or el.get("underlyingSymbol") or "?"
            right = ""
        # a stable per-execution id so daily pulls can be merged without dupes
        trade_id = (el.get("tradeID") or el.get("ibExecID")
                    or el.get("transactionID") or "")
        # the combo/order id groups the legs of one spread order together
        order_id = el.get("ibOrderID") or el.get("orderID") or ""
        out.append({
            "symbol": symbol,
            "sec_type": ac,
            "right": right,
            "strike": strike,
            "side": (el.get("buySell") or "").upper(),
            "size": abs(_f(el, "quantity")),
            "price": _f(el, "tradePrice"),
            "net_amount": _f(el, "proceeds", "netCash"),
            "realized_pnl": _f(el, "fifoPnlRealized"),
            "commission": abs(_f(el, "ibCommission")),
            "trade_time": trade_time,
            "conid": el.get("conid") or el.get("conID") or "",
            "open_close": (el.get("openCloseIndicator") or "").upper(),
            "trade_id": trade_id,
            "order_id": order_id,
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


def statement_accounts(xml: str) -> set[str]:
    """Account ids the statement actually covers. An account missing here is a
    Flex Query SCOPE problem (the query isn't set to include that account) —
    not an empty trading day, and the caller must not treat it as real data."""
    root = ET.fromstring(xml)
    found = {st.get("accountId") or "" for st in root.iter("FlexStatement")}
    found |= {p.get("accountId") or "" for p in root.iter("OpenPosition")}
    found |= {t.get("accountId") or "" for t in root.iter("Trade")}
    return {a for a in found if a}


def parse_statement_date(xml: str, account_id: Optional[str] = None) -> str:
    """The Flex report's actual as-of date (FlexStatement toDate), YYYY-MM-DD.

    This is the settled trading day the data reflects — distinct from when the
    pull ran. For a per-account (split) statement, match the account."""
    root = ET.fromstring(xml)
    for st in root.iter("FlexStatement"):
        if account_id and (st.get("accountId") or "") != account_id:
            continue
        raw = st.get("toDate") or st.get("fromDate") or ""
        digits = "".join(ch for ch in raw if ch.isdigit())[:8]
        if len(digits) == 8:
            return f"{digits[:4]}-{digits[4:6]}-{digits[6:8]}"
    return ""


def parse_nav(xml: str, account_id: Optional[str] = None) -> dict[str, float]:
    """NAV / cash / unrealized from EquitySummary or CashReport, if present."""
    root = ET.fromstring(xml)
    summary: dict[str, float] = {}
    # EquitySummaryByReportDateInBase: latest row's total (for this account)
    rows = list(root.iter("EquitySummaryByReportDateInBase"))
    if account_id:
        rows = [r for r in rows if (r.get("accountId") or "") == account_id]
    if rows:
        last = rows[-1]
        summary["net_liquidation"] = _f(last, "total")
        summary["total_cash_value"] = _f(last, "cash", "cashSettled")
    for cr in root.iter("CashReportCurrency"):
        if account_id and (cr.get("accountId") or "") != account_id:
            continue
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
