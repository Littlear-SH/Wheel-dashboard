"""Runtime configuration.

The data source is selected with the WHEELDECK_PROVIDER env var:
  - "mock" (default): serve the built-in demo portfolio, no broker needed.
  - "ibkr": pull live positions/balances from an IBKR Client Portal gateway.

Switching providers never requires touching the frontend — both emit the
same domain objects (see providers/base.py), and metrics.py turns those into
the view model the dashboard renders.
"""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    # "snapshot" by default: serve the real IBKR snapshot on disk if present,
    # else the API softly falls back to the mock demo (see main.py).
    provider: str = os.getenv("WHEELDECK_PROVIDER", "snapshot").lower()

    # IBKR Client Portal gateway (only used when provider == "ibkr").
    # The gateway is normally reachable at https://localhost:5000 after you run
    # `clientportal.gw` and authenticate in the browser.
    ibkr_base_url: str = os.getenv("IBKR_BASE_URL", "https://localhost:5000/v1/api")
    ibkr_account_id: str = os.getenv("IBKR_ACCOUNT_ID", "")
    # The gateway ships with a self-signed cert; verification is off by default.
    ibkr_verify_ssl: bool = os.getenv("IBKR_VERIFY_SSL", "false").lower() == "true"

    # IBKR Flex Web Service (for daily automated refresh — no gateway/2FA).
    # Create a Flex Query in Account Management (include Open Positions + Trades),
    # then get a Flex token. See refresh_flex.py.
    flex_token: str = os.getenv("FLEX_TOKEN", "")
    flex_query_id: str = os.getenv("FLEX_QUERY_ID", "")
    flex_base_url: str = os.getenv(
        "FLEX_BASE_URL",
        "https://ndcdyn.interactivebrokers.com/AccountManagement/FlexWebService",
    )
    # Optional manual margin (Flex EOD statements don't carry live maintenance
    # margin). Read these off IBKR once and drop them in backend/.env so the
    # 维持保证金 KPI + BP-usage health gauge render; leave empty to show 待接入.
    flex_maint_margin: float = float(os.getenv("FLEX_MAINT_MARGIN", "0") or 0)
    flex_init_margin: float = float(os.getenv("FLEX_INIT_MARGIN", "0") or 0)

    # Default take-profit target (percent) when the client does not pass ?tp=.
    default_tp: int = int(os.getenv("WHEELDECK_DEFAULT_TP", "50"))


settings = Settings()
