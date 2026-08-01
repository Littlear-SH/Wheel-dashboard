"""FastAPI app — serves the computed Wheel Deck dashboard view model."""
from __future__ import annotations

import datetime as dt
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.responses import JSONResponse

from .config import settings
from .intraday import build_intraday
from .metrics import build_dashboard
from .providers import get_provider
from .providers.mock import MockProvider
from .providers.snapshot import SnapshotProvider

_DATA = Path(__file__).resolve().parent.parent / "data"
_FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"

app = FastAPI(title="Wheel Deck API", version="0.1.0")

# Vite dev server runs on 5173; allow it during development.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.middleware("http")
async def _access_token(request: Request, call_next):
    """Optional gate for public/remote deploys. If WHEELDECK_ACCESS_TOKEN is
    set, require it via cookie or ?token=... (first hit sets the cookie).
    No-op when empty (localhost / private Tailscale)."""
    tok = settings.access_token
    if not tok:
        return await call_next(request)
    q = request.query_params.get("token")
    if request.cookies.get("wd_token") != tok and q != tok:
        return JSONResponse({"detail": "unauthorized"}, status_code=401)
    resp = await call_next(request)
    if q == tok:
        resp.set_cookie("wd_token", tok, max_age=31536000, httponly=True, samesite="lax")
    return resp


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
    """Intraday / hedge deck.

    When a dedicated intraday sub-account has been pulled (data/
    intraday_snapshot.json), read it directly — that whole account is
    intraday. Otherwise fall back to the main account, filtered to the
    intraday/hedge instruments (single-account mode)."""
    warning = None
    intr_snap = _DATA / "intraday_snapshot.json"
    try:
        if intr_snap.exists():
            provider = SnapshotProvider(path=intr_snap,
                                        trades_path=_DATA / "intraday_trades.json",
                                        all_intraday=True)
        else:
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


@app.post("/api/sweep/confirm")
async def sweep_confirm(request: Request, response: Response) -> dict:
    """Record a profit sweep from the UI — the same ledger entry the
    `confirm_sweep` CLI writes, so the high-water baseline ratchets up.

    Body: {"amount": 2900, "note": "..."} — amount omitted means "the suggested
    amount". This only RECORDS a transfer you already made in IBKR; it moves no
    money itself.
    """
    from . import sweeps as store
    from .intraday import intraday_portfolio, intraday_total_realized, sweep_state

    body = await request.json() if await request.body() else {}
    if not settings.intraday_principal:
        raise HTTPException(status_code=400,
                            detail="未设置 WHEELDECK_INTRADAY_PRINCIPAL")

    st = sweep_state(intraday_total_realized(intraday_portfolio()))
    raw = body.get("amount")
    amount = float(raw) if raw not in (None, "") else float(st["suggested"])
    if amount <= 0:
        raise HTTPException(status_code=400, detail="归集金额需大于 0")
    if amount > st["account"]:
        raise HTTPException(status_code=400, detail="归集金额超过账户余额")

    baseline_after = st["account"] - amount
    store.append(dt.date.today().isoformat(), amount, st["account"],
                 baseline_after, str(body.get("note") or "面板确认"))
    response.headers["Cache-Control"] = "no-store"
    return {"ok": True, "amount": amount, "baselineAfter": baseline_after}


@app.post("/api/sweep/undo")
def sweep_undo(response: Response) -> dict:
    """Undo the MOST RECENT confirmed sweep (remove its ledger line). The
    baseline falls back to the previous entry automatically."""
    from . import sweeps as store

    removed = store.pop_last()
    if removed is None:
        raise HTTPException(status_code=400, detail="没有可撤销的归集记录")
    response.headers["Cache-Control"] = "no-store"
    return {"ok": True, "removed": removed}


# Serve the built frontend (single-port production) when it exists — run
# `npm run build` first (see serve.sh). Mounted last so /api routes win.
if _FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=str(_FRONTEND_DIST), html=True), name="app")
