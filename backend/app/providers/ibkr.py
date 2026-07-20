"""Live IBKR provider — reads the Client Portal gateway and reuses the shared
classifier (ibkr_parse). It normalizes the gateway's position rows into the
same shape the snapshot uses, so wheel/PMCC/spread classification is identical
across mock, snapshot and live.

Setup:
  1. Run the Client Portal Gateway (clientportal.gw) and authenticate in the
     browser (2FA via the IBKR mobile app).
  2. export WHEELDECK_PROVIDER=ibkr  IBKR_ACCOUNT_ID=U1234567
  3. Start this backend on the same machine as the gateway.

This path can't be exercised from a cloud container (the gateway runs on your
machine), so treat the field mapping below as the reference to verify against
your own gateway output.
"""
from __future__ import annotations

import datetime as dt
from typing import Any

import httpx

from ..config import settings
from ..domain import Portfolio
from .base import PortfolioProvider
from .ibkr_parse import parse_portfolio

_MONTHS = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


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

    def _raw_positions(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        page = 0
        while True:
            batch = self._get(f"/portfolio/{self.account}/positions/{page}")
            if not batch:
                break
            rows.extend(batch)
            if len(batch) < 30:
                break
            page += 1
        return [self._normalize(p) for p in rows]

    @staticmethod
    def _normalize(p: dict[str, Any]) -> dict[str, Any]:
        """CPAPI position row -> the {contract_description, position, average_price,
        market_price, unrealized_pnl, asset_class} shape ibkr_parse expects."""
        asset = (p.get("assetClass") or "").upper()
        desc = p.get("contractDesc") or p.get("ticker") or "?"
        if asset == "OPT":
            sym = p.get("ticker") or desc.split()[0]
            strike = p.get("strike")
            right = "PUT" if str(p.get("putOrCall", "")).upper().startswith("P") else "CALL"
            exp = _fmt_expiry(p.get("expiry") or p.get("lastTradeDateOrContractMonth"))
            desc = f"{sym} {exp} {strike:g} {right} @{p.get('listingExchange', 'SMART')}"
        return {
            "contract_description": desc,
            "position": p.get("position"),
            "average_price": p.get("avgPrice") or p.get("avgCost"),
            "market_price": p.get("mktPrice"),
            "unrealized_pnl": p.get("unrealizedPnl"),
            "asset_class": asset,
        }

    def _summary(self) -> dict[str, Any]:
        s = self._get(f"/portfolio/{self.account}/summary")

        def amt(*keys: str) -> float:
            for k in keys:
                node = s.get(k)
                if isinstance(node, dict) and node.get("amount") is not None:
                    return float(node["amount"])
            return 0.0

        equity = amt("netliquidation", "equitywithloanvalue")
        return {
            "summary": {
                "net_liquidation": equity,
                "total_cash_value": amt("totalcashvalue", "availablefunds"),
                "buying_power": amt("buyingpower"),
            },
            "balances": {"unrealized_pnl": amt("unrealizedpnl")},
        }

    def get_portfolio(self) -> Portfolio:
        meta = self._summary()
        raw = {"positions": self._raw_positions(), **meta}
        return parse_portfolio(raw, account_id=self.account)


def _fmt_expiry(expiry: Any) -> str:
    """'YYYYMMDD' -> "Aug21'26" for the shared parser's regex."""
    try:
        d = dt.datetime.strptime(str(expiry), "%Y%m%d").date()
        return f"{_MONTHS[d.month]}{d.day:02d}'{d.year % 100:02d}"
    except (ValueError, TypeError):
        # already a display string; hand it back and let the parser try
        return str(expiry or "")
