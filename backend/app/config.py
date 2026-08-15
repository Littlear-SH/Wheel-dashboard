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
from dataclasses import dataclass, field
from pathlib import Path


def _load_dotenv() -> None:
    """Populate os.environ from backend/.env (KEY=VALUE lines) if present.

    Only sets keys not already in the environment, so real env vars still win.
    This makes settings apply to the API server too — dev.sh starts uvicorn
    without sourcing .env, so without this the server would miss values that
    only refresh.sh (which does load .env) picked up.
    """
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key, val = key.strip(), val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


_load_dotenv()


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
    # Separate Flex query for the dedicated intraday sub-account (Intraday deck
    # reads it, Wheel deck reads the main account). The same Flex token usually
    # works across a user's accounts; override the token only if yours doesn't.
    flex_query_id_intraday: str = os.getenv("FLEX_QUERY_ID_INTRADAY", "")
    flex_token_intraday: str = os.getenv("FLEX_TOKEN_INTRADAY", "") or os.getenv("FLEX_TOKEN", "")
    # Alternatively, ONE Flex query can cover both accounts; split it by account
    # id (Uxxxxxxx). Set the intraday account id (and optionally the wheel one)
    # and a single refresh pull writes both decks' files.
    flex_account_intraday: str = os.getenv("FLEX_ACCOUNT_INTRADAY", "")
    flex_account_wheel: str = os.getenv("FLEX_ACCOUNT_WHEEL", "")
    flex_base_url: str = os.getenv(
        "FLEX_BASE_URL",
        "https://ndcdyn.interactivebrokers.com/AccountManagement/FlexWebService",
    )
    # How long to wait for IBKR to generate the statement (wide date ranges are
    # slower). Raise this if a big backfill query times out.
    flex_max_wait: float = float(os.getenv("FLEX_MAX_WAIT", "180") or 180)
    # Transient "could not be generated" refusals: how many times to re-run the
    # whole SendRequest+poll cycle, and how long between tries. A weekend
    # maintenance window outlasts any sane retry loop anyway — the guards keep
    # data intact and the next scheduled run picks it up.
    flex_retries: int = int(os.getenv("FLEX_RETRIES", "4") or 4)
    flex_retry_wait: float = float(os.getenv("FLEX_RETRY_WAIT", "30") or 30)
    # A statement can come back missing an account IBKR hasn't finished
    # generating. Re-fetch this many times before accepting a partial report.
    flex_account_retries: int = int(os.getenv("FLEX_ACCOUNT_RETRIES", "3") or 3)
    flex_account_retry_wait: float = float(
        os.getenv("FLEX_ACCOUNT_RETRY_WAIT", "120") or 120)

    # Default take-profit target (percent) when the client does not pass ?tp=.
    default_tp: int = int(os.getenv("WHEELDECK_DEFAULT_TP", "50"))

    # Optional access token — REQUIRED if you expose the app beyond a private
    # network (cloud / public tunnel). First visit with ?token=... sets a cookie.
    # Empty = no auth (fine behind Tailscale / on localhost).
    access_token: str = os.getenv("WHEELDECK_ACCESS_TOKEN", "")

    # Only count realized premium (权利金累计 / 流水 / 曲线) from this date on
    # (YYYY-MM-DD). Useful for a clean start when the blotter goes back further.
    realized_since: str = os.getenv("WHEELDECK_REALIZED_SINCE", "")

    # Symbols traded intraday / as hedges (index + broad ETFs). These are kept
    # OUT of the Wheel deck (they're not wheel positions) and shown on the
    # separate Intraday deck instead. Override with a comma list.
    intraday_symbols: frozenset = frozenset(
        s for s in (os.getenv("WHEELDECK_INTRADAY_SYMBOLS")
                    or "SPX,SPXW,SPY,QQQ,IWM,DIA,NDX,RUT,VIX,"
                      "ES,MES,NQ,MNQ,RTY,M2K,YM,MYM,"          # equity-index futures
                      "GC,MGC,SI,SIL,HG,MHG").upper().replace(" ", "").split(",")  # metals
        if s)

    # Profit sweep (high-water-mark): starting capital of the intraday account
    # and the fraction of profit-above-baseline to move into the wheel account.
    # Only profit above the ratcheting high-water baseline is eligible; after a
    # confirmed withdrawal the baseline rises to the post-withdrawal balance.
    # 接货预警:高 Δ 卖PUT 进入"该处理了"窗口的剩余天数。21 DTE 是轮动惯例
    # (gamma 开始加速,通常在此前 roll 或接货)。
    assignment_dte: int = int(os.getenv("WHEELDECK_ASSIGNMENT_DTE", "21") or 21)
    # Δ 之上视为"实质已接货"——深度实值,回到价上方的可能性已很小。
    assignment_deep_delta: float = float(
        os.getenv("WHEELDECK_ASSIGNMENT_DEEP_DELTA", "0.70") or 0.70)

    # Manual sector overrides for names Yahoo misclassifies or can't find,
    # e.g. WHEELDECK_SECTOR_OVERRIDES=SKHY:半导体,DRAM:半导体
    sector_overrides: dict = field(default_factory=lambda: {
        k.strip().upper(): v.strip()
        for k, v in (pair.split(":", 1)
                     for pair in os.getenv("WHEELDECK_SECTOR_OVERRIDES", "").split(",")
                     if ":" in pair)
    })

    intraday_principal: float = float(os.getenv("WHEELDECK_INTRADAY_PRINCIPAL", "0") or 0)
    sweep_ratio: float = float(os.getenv("WHEELDECK_SWEEP_RATIO", "0.5") or 0.5)
    # Round the suggested sweep DOWN to this granularity (100 = 百位取整,
    # e.g. profit 5852 → half 2926 → swept 2900). Set 1 to disable rounding.
    sweep_round: float = float(os.getenv("WHEELDECK_SWEEP_ROUND", "100") or 100)


settings = Settings()
