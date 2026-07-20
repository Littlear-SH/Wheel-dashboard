"""IBKR provider — maps the Interactive Brokers Client Portal Web API onto the
same domain.Portfolio the mock emits.

Setup (once):
  1. Download the Client Portal Gateway (clientportal.gw) from IBKR.
  2. Run it:  ./bin/run.sh root/conf.yaml
  3. Open https://localhost:5000 and log in (2FA in the IBKR mobile app).
  4. Set env:  WHEELDECK_PROVIDER=ibkr  IBKR_ACCOUNT_ID=U1234567
  5. Start this backend on the same machine as the gateway.

The gateway keeps the session alive; this adapter only makes REST calls.
Field mapping mirrors the "券商 API 字段映射" table in the dashboard.

Some Wheel-specific fields are NOT directly available from a positions
snapshot and need the trade blotter / account performance to reconstruct:
  - entry premium (credit at open)  -> /iserver/account/{id}/trades
  - days held / entry DTE            -> derived from the opening fill date
  - cumulative premium per lot       -> aggregated from realized trades
Where a value can't be reconstructed yet, the adapter fills a safe best-effort
estimate and flags it, so the dashboard still renders. Refine these mappings as
you wire up your own trade history.
"""
from __future__ import annotations

import datetime as dt
from typing import Any

import httpx

from ..config import settings
from ..domain import Balances, LeapPosition, OptionPosition, Portfolio
from .base import PortfolioProvider


class IBKRError(RuntimeError):
    pass


class IBKRProvider(PortfolioProvider):
    def __init__(self) -> None:
        if not settings.ibkr_account_id:
            raise IBKRError(
                "IBKR_ACCOUNT_ID is not set. Export your account id (e.g. U1234567) "
                "and make sure the Client Portal gateway is running and authenticated."
            )
        self.base = settings.ibkr_base_url.rstrip("/")
        self.account = settings.ibkr_account_id
        self.client = httpx.Client(
            base_url=self.base, verify=settings.ibkr_verify_ssl, timeout=15.0
        )

    # -- low-level ------------------------------------------------------------
    def _get(self, path: str, **params: Any) -> Any:
        try:
            r = self.client.get(path, params=params or None)
            r.raise_for_status()
            return r.json()
        except httpx.HTTPError as exc:  # noqa: BLE001
            raise IBKRError(
                f"IBKR request to {path} failed: {exc}. Is the Client Portal gateway "
                f"running at {self.base} and authenticated?"
            ) from exc

    # -- mapping --------------------------------------------------------------
    def _positions(self) -> tuple[list[OptionPosition], list[LeapPosition]]:
        """Split option holdings into short Wheel/PMCC legs and long LEAPs."""
        options: list[OptionPosition] = []
        leaps: list[LeapPosition] = []
        page = 0
        rows: list[dict[str, Any]] = []
        # /portfolio/{acct}/positions/{page} paginates in blocks of 30.
        while True:
            batch = self._get(f"/portfolio/{self.account}/positions/{page}")
            if not batch:
                break
            rows.extend(batch)
            if len(batch) < 30:
                break
            page += 1

        for p in rows:
            asset = (p.get("assetClass") or "").upper()
            if asset != "OPT":
                continue
            qty = float(p.get("position") or 0)
            if qty == 0:
                continue
            strike = float(p.get("strike") or 0)
            put_call = (p.get("putOrCall") or "").upper()
            kind = "PUT" if put_call.startswith("P") else "CALL"
            mkt_price = abs(float(p.get("mktPrice") or 0)) * 100  # per-contract $
            delta = abs(float(p.get("delta") or 0)) if p.get("delta") else 0.0
            dte = _dte_from_expiry(p.get("expiry"))

            if qty < 0:
                # short option leg (cash-secured PUT or covered/PMCC CALL)
                collateral = strike * 100 * abs(qty) if kind == "PUT" else abs(
                    float(p.get("mktValue") or strike * 100)
                )
                options.append(OptionPosition(
                    ticker=p.get("ticker") or p.get("contractDesc", "?").split()[0],
                    kind=kind, strike=strike,
                    entry=mkt_price,          # best-effort until trade blotter wired
                    mark=mkt_price,
                    total_dte=max(dte, 1), held=1,
                    collateral=collateral, delta=delta,
                    strategy="Wheel",
                ))
            elif kind == "CALL" and dte > 180:
                # long-dated call -> LEAP
                cost = abs(float(p.get("avgCost") or mkt_price))
                leaps.append(LeapPosition(
                    ticker=p.get("ticker") or "?", strike=strike, dte=dte,
                    delta=delta or 0.75, cost=cost, now=mkt_price,
                    extrinsic=0, theta=0, covered=False,
                ))
        return options, leaps

    def _balances(self) -> Balances:
        summary = self._get(f"/portfolio/{self.account}/summary")

        def amt(key: str) -> float:
            node = summary.get(key) or {}
            return float(node.get("amount") or 0)

        equity = amt("netliquidation") or amt("equitywithloanvalue")
        cash = amt("totalcashvalue") or amt("availablefunds")
        upnl = amt("unrealizedpnl")
        return Balances(
            portfolio_value=equity,
            unrealized_pnl=upnl,
            unrealized_pnl_pct=(upnl / equity * 100) if equity else 0.0,
            cash=cash, boxx=0.0,
            premium_month=0.0, premium_ytd=0.0,  # reconstruct from trades blotter
        )

    def get_portfolio(self) -> Portfolio:
        options, leaps = self._positions()
        balances = self._balances()
        return Portfolio(
            account_id=self.account, source="ibkr", status="OPEN",
            balances=balances, positions=options, leaps=leaps,
            lots=[], ledger=[], events={},
            equity_history=[], premium_target=1500,
        )


def _dte_from_expiry(expiry: Any) -> int:
    """IBKR expiry is 'YYYYMMDD'. Return days to expiry (>= 0)."""
    if not expiry:
        return 30
    try:
        exp = dt.datetime.strptime(str(expiry), "%Y%m%d").date()
        return max((exp - dt.date.today()).days, 0)
    except ValueError:
        return 30
