# Wheel Deck

A Wheel + PMCC options-strategy position management dashboard, wired to
**Interactive Brokers (IBKR)**. It surfaces the whole selling-premium workflow
on one screen: capital allocation, portfolio Greeks, per-contract take-profit
signals, LEAP/PMCC break-even & safety, assigned-share cost-basis drift, an
equity curve, and a realized-premium ledger.

Implemented from the "Wheel Deck" design (the main desktop dashboard). The
watchlist screen from the design is intentionally out of scope for now.

![dashboard](docs/dashboard.png)

## Architecture

```
frontend/  React + TypeScript (Vite)  — renders the dashboard
backend/   FastAPI (Python)           — computes the view model, talks to IBKR
```

The backend is the "brain": a **provider** turns a broker (or a fixture) into
raw portfolio facts (`domain.Portfolio`), and a single **metrics engine**
(`metrics.build_dashboard`) turns those into the fully-computed view model the
UI renders. Swapping the data source never touches the frontend.

- **Take-profit logic** (signals, annualized yield, early-take-profit stars,
  21-day and drawdown warnings) lives in `metrics._signal`. The target is
  **fixed at 50%** (`TP_TARGET`) — higher targets aren't offered, since holding
  for the last dollars of premium adds a lot of time/gamma risk for little gain.
  The opposite case is handled explicitly: a position that captured a lot of
  premium **fast** (≥40% and collected ≥2× as quickly as time elapsed — e.g. 40%
  in 2 days with 30 days left) is flagged **提前止盈 ★** rather than left to ride.
- **Two providers**, selected by `WHEELDECK_PROVIDER`:
  - `mock` (default) — the demo portfolio, no broker needed.
  - `ibkr` — live positions/balances from an IBKR Client Portal gateway.

## Quick start (mock data, zero broker setup)

Backend:

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Frontend (in another terminal):

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173  (proxies /api to :8000)
```

Open http://localhost:5173.

## Connecting your real IBKR account

1. Download the **Client Portal Gateway** (`clientportal.gw`) from IBKR.
2. Run it and authenticate in the browser (2FA via the IBKR mobile app):
   ```bash
   ./bin/run.sh root/conf.yaml   # serves https://localhost:5000
   ```
3. Point the backend at it:
   ```bash
   export WHEELDECK_PROVIDER=ibkr
   export IBKR_ACCOUNT_ID=U1234567
   uvicorn app.main:app --port 8000
   ```
   (see `backend/.env.example`)

The IBKR adapter (`backend/app/providers/ibkr.py`) maps Client Portal responses
onto the same domain objects the mock emits — see the **券商 API 字段映射**
table at the bottom of the dashboard for the field-by-field mapping. If the
gateway is unreachable the API softly falls back to the demo portfolio and flags
it in `meta.warning`, so the UI never goes blank.

### Fields that need the trade blotter

A positions snapshot alone doesn't carry entry premium, days held, entry DTE, or
cumulative premium per lot. Those are reconstructed from the trade history
(`/iserver/account/{id}/trades`) — the adapter fills best-effort values and
flags the gaps, so wiring your own blotter is where to refine next.

## API

| Endpoint | Description |
| --- | --- |
| `GET /api/health` | liveness + active provider |
| `GET /api/dashboard` | full dashboard view model (take-profit fixed at 50%) |

## Roadmap

- Trade-blotter ingestion for exact entry premium / days held / per-lot premium.
- One-click roll / take-profit order tickets via the IBKR order API.
- The watchlist screen (covered-call & cash-secured-put candidates) from the design.
