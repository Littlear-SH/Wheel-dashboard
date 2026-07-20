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

- **Take-profit logic** lives in `metrics._signal`. Two primary exits:
  **50% profit target** (`TP_TARGET`) and the **21-DTE management rule**
  (`MANAGE_DTE`) — at ≤21 days to expiration, close/roll regardless of P&L, as
  gamma risk rises into expiry. Plus an **efficiency-based early exit**: premium
  that came in fast should be banked before the target.
  - Known holding period (demo / once the trade blotter is wired): velocity =
    captured% ÷ time-elapsed ≥ 2× ⇒ 提前止盈 ★ (e.g. 40% in 2 days).
  - Unknown holding period (live snapshot has no open date): proxy — ≥40%
    captured while still ≥25 DTE from expiry means it came in fast.
  The positions table surfaces the **效率 · 单位时间** column for reference:
  today's P&L (the best per-unit-time datum a snapshot gives), an efficiency
  rating, and — when days-held is known — 日均已收 / velocity× / annualized.
- **Three providers**, selected by `WHEELDECK_PROVIDER`:
  - `snapshot` (default) — your **real IBKR positions** from a JSON dump on disk
    (`backend/data/ibkr_snapshot.json`). Parsed by the shared classifier.
  - `mock` — the demo portfolio, no broker needed.
  - `ibkr` — live positions/balances from an IBKR Client Portal gateway.
  If the snapshot file is missing, the API softly falls back to `mock` and says
  so in `meta.warning`, so the UI never goes blank.

### How the real book is classified

`providers/ibkr_parse.py` groups every position by underlying and sorts the legs
into: cash-secured PUTs, covered CALLs, PMCC (LEAP + short call), pure long
LEAPs, stock lots, and an **其他 / 对冲** bucket for everything that isn't a
plain wheel trade (vertical spreads, SPX/index hedges, boxes, speculative
longs). It's deliberately conservative — genuine multi-leg structures go to
*others* rather than being mislabeled as wheel trades.

### What a positions snapshot can and can't tell us

Exact from the snapshot (drives the core view): entry credit, current mark,
**captured-%**, take-profit signal, unrealized P&L, break-even, cost basis.

With the **trade blotter** overlaid (`data/ibkr_trades.json`, see below):
realized-premium **ledger**, **本月 / 窗口 已实现权利金** (option-only), and an
**approximate days-held** per position → annualized / efficiency× (flagged `~`,
matched by symbol from the most recent opening fill).

With a **market snapshot** overlaid (`data/ibkr_market.json`, per-underlying spot
+ IV): portfolio **Greeks** (net Δ / Θ / Vega / Γ, beta-weighted Δ) and each
leg's **delta**, computed via Black-Scholes (IBKR exposes IV/spot but not
greeks). Greeks cover the Wheel/PMCC + stock book; **SPX index hedges are
excluded** (their greeks need real index data).

The equity curve accumulates going forward (see below).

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

## Your real IBKR data (snapshot mode — default)

The dashboard reads `backend/data/ibkr_snapshot.json`: a dump of your open
positions plus account summary/balances. Generate it two ways:

- **From a Claude session with the IBKR MCP connected** — have it call
  `get_account_positions` / `get_account_summary` / `get_account_balances` and
  write the result, then normalize with:
  ```bash
  python -m app.refresh_snapshot raw.json --account U1234567
  ```
- **From the live gateway** — use `WHEELDECK_PROVIDER=ibkr` instead (below); no
  file needed.

### Trade blotter (realized premium + days-held)

Overlay `backend/data/ibkr_trades.json` (a `get_account_trades` dump) to light
up realized-premium flows:

```bash
python -m app.refresh_trades raw_trades.json --period DAYS_30
```

It adds: the **realized-premium ledger** (real closed-trade P&L, aggregated by
date × symbol, option-only), **本月 / 窗口 已实现权利金** KPIs, and an
**approximate days-held** per position (matched by symbol from the most recent
opening fill — flagged `~`, since the blotter carries no strike/expiry). Realized
figures count option premium only; stock/ETF P&L is excluded.

### Greeks (Black-Scholes)

Overlay `backend/data/ibkr_market.json` (per-underlying spot + implied vol) to
compute the portfolio **Greeks strip** and each leg's **delta**:

```bash
python -m app.refresh_market market_raw.json
```

IBKR's market data gives IV and spot but not delta/gamma/theta/vega, so the
backend computes them (`app/greeks.py`). The strip covers the Wheel/PMCC + stock
book; **SPX index hedges are excluded** (their greeks need real index spot/IV).

**For a fully-automated close-of-day refresh** (no gateway / MCP), pull spot+IV
from **Yahoo Finance** — it works anywhere with internet, so it cron's alongside
Flex:

```bash
pip install yfinance
python -m app.refresh_market --yahoo   # reads the snapshot, writes ibkr_market.json
```

It reads `data/ibkr_snapshot.json`, and for each option underlying fetches spot +
the ATM implied vol of the nearest position expiry.

### One command: `./refresh.sh`

`./refresh.sh` (repo root) runs all three steps — Flex, Yahoo, and records the
day's equity point (so the equity curve grows on its own) — reading your Flex
creds from `backend/.env` (`FLEX_TOKEN`, `FLEX_QUERY_ID`). So the whole daily
update is one line, and the daily cron is just:

```cron
6 13 * * 1-5   cd ~/Wheel-dashboard && ./refresh.sh >> ~/wheel-refresh.log 2>&1
```

Keep `./dev.sh` running (or as a service) and the panel stays current on its own.

> **Privacy:** `ibkr_snapshot.json` and `ibkr_trades.json` hold your live
> brokerage data and are **git-ignored** — never committed. Only
> `ibkr_snapshot.example.json` (sanitized) is in the repo. The container is
> ephemeral, so regenerate per session, or run the live gateway.

## Daily automated refresh via IBKR Flex (recommended)

For a hands-off daily update, use the **IBKR Flex Web Service** — token-based,
**no gateway and no daily 2FA**, and its trades carry full contract detail
(conid / strike / expiry / open-close) so **days-held is exact** (not the
symbol-based `~` approximation).

Set up once in IBKR Account Management:
1. **Reporting → Flex Queries → Activity Flex Query** — include **Open
   Positions** and **Trades** (optionally Cash Report / NAV). Format: **XML**.
   Save and note the **Query ID**.
2. **Settings → Flex Web Service** — enable and generate a **token**.

Then refresh (regenerates `ibkr_snapshot.json` + `ibkr_trades.json`):

```bash
export FLEX_TOKEN=xxxxxxxx FLEX_QUERY_ID=123456
python -m app.refresh_flex
```

Cron it for weekday mornings and the panel stays current on its own:

```cron
0 13 * * 1-5  cd /path/to/Wheel-dashboard/backend && ./.venv/bin/python -m app.refresh_flex
```

Flex is end-of-day and doesn't carry IV/spot, so the Greeks strip is filled
separately — the easiest hands-off option is `python -m app.refresh_market
--yahoo` (spot + IV from Yahoo Finance, see the Greeks section). Everything else
— positions, cost basis, realized-premium ledger, exact days-held / annualized —
comes straight from Flex.

## Connecting your real IBKR account (live gateway)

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

## Snapshot history (equity curve, going forward)

Every dashboard build records one point per day — `{date, NLV, in-place option
premium}` — to `backend/data/history.jsonl` (git-ignored). The equity curve and
the premium sparkline are drawn from this series, so they **grow as days pass**:
one point shows a placeholder, and the curve fills in from the second day on.
This is the "track current positions and future flows" mechanism — no deep
history is reconstructed. "In-place option premium" is the mark-to-market
premium on your open short legs (unrealized); realized premium arrives with the
trade blotter below.

## Roadmap

- **Exact trade attribution** — done via Flex (conid + open-close ⇒ exact
  days-held). The MCP/gateway snapshot path still matches by symbol (`~`); use
  Flex for exact figures.
- **Index-hedge greeks** — include SPX spreads in the Greeks strip (needs SPX
  spot/IV; currently excluded).
- One-click roll / take-profit order tickets via the IBKR order API.
- The watchlist screen (covered-call & cash-secured-put candidates) from the design.
