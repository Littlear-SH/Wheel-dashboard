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
import time
from pathlib import Path
from typing import Optional

from . import pull_state
from .config import settings
from .providers import flex

_DATA = Path(__file__).resolve().parent.parent / "data"


_KEYS = ("symbol", "sec_type", "right", "strike", "side", "size", "price",
         "net_amount", "realized_pnl", "commission", "trade_time", "trade_id",
         "open_close", "order_id")


def _is_degenerate(snapshot: dict) -> bool:
    """An empty statement: no positions AND no net liquidation value. IBKR
    returns these for a day that hasn't settled yet."""
    if snapshot.get("positions"):
        return False
    nav = snapshot.get("summary") or {}
    return not float(nav.get("net_liquidation") or 0)


def _has_data(path: Path) -> bool:
    """True when an existing snapshot on disk carries real positions/NAV worth
    protecting from an empty overwrite."""
    if not path.exists():
        return False
    try:
        prev = json.loads(path.read_text())
    except (json.JSONDecodeError, OSError):
        return False
    return not _is_degenerate(prev)


def _diagnostics(xml: str) -> None:
    """Whole-statement diagnostics (run once per pull)."""
    diag = flex.diagnose_positions(xml)
    print("── Flex 诊断 ────────────────────────────────")
    print(f"  原始 OpenPosition 按类别: {diag['raw_by_category']}")
    print(f"  按明细级别 levelOfDetail: {diag['raw_by_level_of_detail']}")
    print(f"  解析后(全账户): STK={diag['parsed_stk']}  OPT={diag['parsed_opt']}  "
          f"合计={diag['parsed_total']}")
    rp = flex.diagnose_realized_premium(xml)
    if rp:
        print("  已实现权利金 · 按标的(PUT / CALL / 合计 · 笔数):")
        for sym, r in sorted(rp.items(), key=lambda kv: kv[1]["total"], reverse=True):
            print(f"    {sym:<6} PUT {r['PUT']:>9.0f}  CALL {r['CALL']:>9.0f}  "
                  f"合计 {r['total']:>9.0f}  ({r['n']} 笔)")
    print("─────────────────────────────────────────────")


def _process(xml: str, account_id: Optional[str], snap_name: str, trades_name: str,
             account: str, out: Path, args) -> None:
    """Parse the statement for one account and write its snapshot + merged trades."""
    # An account entirely absent from the statement means the Flex Query isn't
    # scoped to it — NOT an empty trading day. Writing anything here would stamp
    # a fabricated as-of date onto empty data and wipe the deck, so bail loudly.
    if account_id:
        covered = flex.statement_accounts(xml)
        if account_id not in covered:
            msg = (f"该账户不在本次 Flex 报表内(报表仅含: "
                   f"{', '.join(sorted(covered)) or '无'})")
            print(f"  [{account_id}] ⚠ {msg}。"
                  f"请在 IBKR 后台把该 Flex Query 的账户范围勾选上此账户。"
                  f"本次跳过,不改动已有数据。")
            pull_state.record(account, ok=False, error=msg)
            return

    positions = flex.parse_positions(xml, account_id)
    trades = flex.parse_trades(xml, account_id)
    nav = flex.parse_nav(xml, account_id)

    # the report's actual as-of date (settled day it reflects), not the pull day
    as_of = flex.parse_statement_date(xml, account_id) or args.date

    held = flex.days_held_by_conid(trades, as_of)
    for p in positions:
        d = held.get(p.get("conid", ""))
        if d is not None:
            p["days_held"] = d

    total_upnl = sum(p.get("unrealized_pnl", 0.0) for p in positions)
    snapshot = {
        "captured_at": as_of, "account_id": account,
        "pulled_at": args.date,
        "summary": nav, "balances": {"unrealized_pnl": total_upnl},
        "positions": positions,
    }
    # NEVER overwrite a good snapshot with a degenerate one. IBKR happily
    # returns a statement dated "today" that is still completely empty when the
    # day hasn't settled yet (e.g. a 06:00 CET cron = midnight in New York) —
    # writing that would wipe the dashboard until the next successful pull.
    snap_file = out / snap_name
    if _is_degenerate(snapshot) and _has_data(snap_file):
        print(f"  [{account}] ⚠ 报表为空(结算日 {as_of} · 0 持仓 · NLV 0),"
              f"保留原有快照不覆盖。稍后数据结算完再刷新即可。")
        pull_state.record(account, ok=False,
                          error=f"IBKR 报表为空(结算日 {as_of}),已保留原快照")
    else:
        # keep the last KNOWN-GOOD snapshot around, so even a bad write (or a
        # bug in the guard above) stays recoverable: `python -m app.restore_snapshot`
        if not _is_degenerate(snapshot) and _has_data(snap_file):
            (out / f"{snap_file.stem}.bak.json").write_text(snap_file.read_text())
        snap_file.write_text(json.dumps(snapshot, ensure_ascii=False))

    # accumulate trades across daily pulls (merge + de-dupe), never lose history
    def _key(t: dict) -> str:
        return t.get("trade_id") or "|".join(str(t.get(k, "")) for k in
                                              ("symbol", "right", "side", "size", "price", "trade_time"))

    merged: dict[str, dict] = {}
    trades_file = out / trades_name
    if trades_file.exists():
        try:
            for t in json.loads(trades_file.read_text()).get("trades", []):
                merged[_key(t)] = {k: t.get(k) for k in _KEYS}
        except (json.JSONDecodeError, OSError):
            pass
    n_prev = len(merged)
    for t in trades:
        merged[_key(t)] = {k: t.get(k) for k in _KEYS}
    all_trades = sorted(merged.values(), key=lambda t: t.get("trade_time") or "")

    tdates = sorted(d for d in ((t.get("trade_time") or "")[:10] for t in all_trades) if d)
    period = args.period
    if args.period == "Flex" and tdates:
        period = f"{tdates[0][5:]}~{tdates[-1][5:]}" if tdates[0] != tdates[-1] else tdates[-1][5:]
    trades_file.write_text(json.dumps(
        {"period": period, "captured_at": as_of, "trades": all_trades}, ensure_ascii=False))

    print(f"  [{account}] 结算日 {as_of} · {len(positions)} 持仓 · 本次 {len(trades)} 成交 · "
          f"新增 {len(all_trades) - n_prev} · 累计 {len(all_trades)} "
          f"({tdates[0] if tdates else '—'} ~ {tdates[-1] if tdates else '—'})")
    pull_state.record(account, ok=True, statement_date=as_of,
                      positions=len(positions))


def _fetch_covering(want: set[str], args) -> str:
    """Fetch the statement, retrying while it's missing an expected account.

    IBKR omits an account entirely when that account's statement for the period
    isn't ready yet — an early-morning cron can therefore get a statement with
    only the sub-account in it. Accepting that would leave the other deck stale
    (and used to wipe it), so treat a missing account like "not ready yet" and
    re-fetch a few times before settling for what we got.
    """
    tries = max(1, settings.flex_account_retries)
    xml = ""
    for attempt in range(1, tries + 1):
        xml = flex.fetch_statement(settings.flex_token, settings.flex_query_id,
                                   settings.flex_base_url,
                                   max_wait=settings.flex_max_wait,
                                   retries=settings.flex_retries,
                                   retry_wait=settings.flex_retry_wait)
        missing = want - flex.statement_accounts(xml)
        if not missing:
            return xml
        if attempt < tries:
            print(f"  报表缺少账户 {', '.join(sorted(missing))}(IBKR 尚未生成完),"
                  f"{settings.flex_account_retry_wait:.0f}s 后重取 ({attempt}/{tries - 1})…")
            time.sleep(settings.flex_account_retry_wait)
    return xml


def _pull_one(token: str, query: str, account_id: Optional[str], snap_name: str,
              trades_name: str, xml_name: str, account: str, out: Path, args) -> None:
    """Fetch ONE Flex query (scoped to a single account) and process it.

    A failure on one account must not abort the other, so errors are reported
    and swallowed — the other deck still gets its refresh.
    """
    if not query:
        print(f"  [{account}] 跳过:未配置 Flex Query ID")
        pull_state.record(account, ok=False, error="未配置 Flex Query ID")
        return
    try:
        xml = flex.fetch_statement(token, query, settings.flex_base_url,
                                   max_wait=settings.flex_max_wait,
                                   retries=settings.flex_retries,
                                   retry_wait=settings.flex_retry_wait)
    except flex.FlexError as exc:
        print(f"  [{account}] ⚠ 拉取失败:{exc}")
        pull_state.record(account, ok=False, error=str(exc))
        return
    (out / xml_name).write_text(xml)
    _diagnostics(xml)
    _process(xml, account_id, snap_name, trades_name, account, out, args)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--token", default=None)
    ap.add_argument("--query", default=None)
    ap.add_argument("--account", default=None)
    ap.add_argument("--out-dir", default=str(_DATA))
    ap.add_argument("--date", default=dt.date.today().isoformat())
    ap.add_argument("--period", default="Flex")
    ap.add_argument("--intraday", action="store_true",
                    help="two-query mode: pull the intraday sub-account query into its files")
    ap.add_argument("--xml", default=None, metavar="FILE",
                    help="offline mode: process a manually-downloaded Flex XML "
                         "instead of fetching (same parsing/merge/guards). The "
                         "target account is auto-detected from the statement; "
                         "use --intraday to force the intraday files.")
    args = ap.parse_args()

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    # Offline: a statement you downloaded from IBKR's website — for when the
    # Flex Web Service refuses (maintenance, empty-period, lockout) but the
    # web UI still generates fine.
    if args.xml:
        xml = Path(args.xml).read_text()
        _diagnostics(xml)
        covered = flex.statement_accounts(xml)
        intr = settings.flex_account_intraday
        wheel = settings.flex_account_wheel
        did = 0
        if wheel and wheel in covered:
            _process(xml, wheel, "ibkr_snapshot.json", "ibkr_trades.json",
                     wheel, out, args)
            did += 1
        if intr and intr in covered:
            _process(xml, intr, "intraday_snapshot.json", "intraday_trades.json",
                     intr, out, args)
            did += 1
        if not did:  # accounts not configured — treat the whole file as main
            target = ("intraday_snapshot.json", "intraday_trades.json") \
                if args.intraday else ("ibkr_snapshot.json", "ibkr_trades.json")
            _process(xml, None, target[0], target[1],
                     args.account or (sorted(covered)[0] if covered else "IBKR"),
                     out, args)
        return

    # Two-query mode wins whenever a dedicated intraday query id is configured:
    # each account has its OWN Flex query, so neither can be dropped because the
    # other isn't ready. This is the robust setup when one combined query keeps
    # returning only part of the accounts.
    two_query = bool(settings.flex_query_id_intraday) and not args.intraday and not args.query
    if two_query:
        print("== 双查询模式:两个账户各用各的 Flex Query ==")
        _pull_one(settings.flex_token, settings.flex_query_id,
                  settings.flex_account_wheel or None, "ibkr_snapshot.json",
                  "ibkr_trades.json", "flex_last.xml",
                  settings.flex_account_wheel or "IBKR", out, args)
        _pull_one(settings.flex_token_intraday or settings.flex_token,
                  settings.flex_query_id_intraday,
                  settings.flex_account_intraday or None, "intraday_snapshot.json",
                  "intraday_trades.json", "intraday_flex_last.xml",
                  settings.flex_account_intraday or "IBKR-Intraday", out, args)
        return

    # Split mode: ONE query carries both accounts, partitioned by accountId.
    split = bool(settings.flex_account_intraday) and not args.intraday and not args.query
    if split:
        want = {a for a in (settings.flex_account_wheel,
                            settings.flex_account_intraday) if a}
        xml = _fetch_covering(want, args)
        (out / "flex_last.xml").write_text(xml)
        _diagnostics(xml)
        _process(xml, settings.flex_account_wheel or None, "ibkr_snapshot.json",
                 "ibkr_trades.json", settings.flex_account_wheel or "IBKR", out, args)
        _process(xml, settings.flex_account_intraday, "intraday_snapshot.json",
                 "intraday_trades.json", settings.flex_account_intraday, out, args)
        return

    # Single-target: main account, or the intraday sub-account via its own query.
    if args.intraday:
        token = args.token or settings.flex_token_intraday
        query = args.query or settings.flex_query_id_intraday
        account = args.account or "IBKR-Intraday"
        snap_name, trades_name, xml_name = ("intraday_snapshot.json",
                                            "intraday_trades.json", "intraday_flex_last.xml")
    else:
        token = args.token or settings.flex_token
        query = args.query or settings.flex_query_id
        account = args.account or "IBKR"
        snap_name, trades_name, xml_name = ("ibkr_snapshot.json",
                                            "ibkr_trades.json", "flex_last.xml")

    xml = flex.fetch_statement(token, query, settings.flex_base_url,
                               max_wait=settings.flex_max_wait,
                                   retries=settings.flex_retries,
                                   retry_wait=settings.flex_retry_wait)
    (out / xml_name).write_text(xml)
    _diagnostics(xml)
    _process(xml, None, snap_name, trades_name, account, out, args)


if __name__ == "__main__":
    main()
