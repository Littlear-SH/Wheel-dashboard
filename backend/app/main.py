"""FastAPI app — serves the computed Wheel Deck dashboard view model."""
from __future__ import annotations

from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .intraday import build_intraday
from .metrics import build_dashboard
from .providers import get_provider
from .providers.mock import MockProvider

app = FastAPI(title="Wheel Deck API", version="0.1.0")

# Vite dev server runs on 5173; allow it during development.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "provider": settings.provider}


@app.get("/api/dashboard")
def dashboard(response: Response) -> dict:
    """Full dashboard view model.

    The take-profit target is fixed at 50% (see metrics.TP_TARGET); positions
    that captured a lot of premium quickly are surfaced as early-take-profit
    signals. Falls back to the mock portfolio if the live provider is
    unavailable, so the UI never goes blank; `meta.source` / `meta.warning`
    say which happened.
    """
    warning = None
    try:
        provider = get_provider()
        portfolio = provider.get_portfolio()
    except Exception as exc:  # noqa: BLE001 — surface as a soft fallback
        if settings.provider == "mock":
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        portfolio = MockProvider().get_portfolio()
        warning = f"IBKR 数据不可用,已回退到演示数据: {exc}"

    data = build_dashboard(portfolio)
    if warning:
        data["meta"]["warning"] = warning
    response.headers["Cache-Control"] = "no-store"
    return data


@app.get("/api/intraday")
def intraday(response: Response) -> dict:
    """Intraday / hedge deck — day-trade activity on the index & broad-ETF
    instruments kept out of the Wheel deck (see config.intraday_symbols)."""
    warning = None
    try:
        provider = get_provider()
        portfolio = provider.get_portfolio()
    except Exception as exc:  # noqa: BLE001 — surface as a soft fallback
        if settings.provider == "mock":
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        portfolio = MockProvider().get_portfolio()
        warning = f"IBKR 数据不可用,已回退到演示数据: {exc}"

    data = build_intraday(portfolio)
    if warning:
        data["meta"]["warning"] = warning
    response.headers["Cache-Control"] = "no-store"
    return data
