"""Domain objects — the *raw* portfolio facts a data provider must supply.

These are deliberately close to what a broker actually reports (an open option
position, a share lot, a fill in the trade blotter) and carry no presentation
concerns. metrics.py consumes them and produces the view model the dashboard
renders, so mock and IBKR providers only need to populate these.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Optional

OptionKind = Literal["PUT", "CALL"]
Strategy = Literal["Wheel", "PMCC"]


@dataclass
class OptionPosition:
    """A short option leg (cash-secured PUT or covered/PMCC CALL).

    entry/mark/collateral are TOTAL dollars for the whole position (all
    contracts), so ratios like captured-% are contract-count independent.
    Fields that a positions snapshot can't supply (delta, days held, entry DTE)
    are Optional and render as "—" until a trade-history source fills them.
    """
    ticker: str
    kind: OptionKind
    strike: float
    entry: float                    # total credit received at open, dollars
    mark: float                     # total current buy-back cost, dollars
    collateral: float               # cash secured / notional tied up, dollars
    contracts: int = 1
    delta: Optional[float] = None
    theta: Optional[float] = None   # position theta, $/day (short legs positive)
    dte_left: Optional[int] = None  # days to expiry (from the contract)
    total_dte: Optional[int] = None # tenor at entry (needs open date)
    held: Optional[int] = None      # days held (needs open date)
    strategy: Strategy = "Wheel"
    covered: bool = True            # short CALL backed by shares / a LEAP
    unrealized_pnl: float = 0.0
    daily_pnl: float = 0.0          # today's P&L on this leg (≈ today's decay)
    held_approx: bool = False       # days-held came from trade-blotter matching


@dataclass
class LeapPosition:
    """A long-dated call. Covered => PMCC; uncovered => pure long.

    cost/now are TOTAL dollars for the whole position (all contracts).
    """
    ticker: str
    strike: float
    dte: int
    cost: float           # total premium paid, dollars
    now: float            # total current mark, dollars
    contracts: int = 1
    delta: Optional[float] = None
    extrinsic: Optional[float] = None
    theta: Optional[float] = None
    covered: bool = False
    # Short leg details, only meaningful when covered (PMCC).
    short_strike: Optional[float] = None
    short_dte: Optional[int] = None
    short_delta: Optional[float] = None
    short_entry: Optional[float] = None
    short_mark: Optional[float] = None


@dataclass
class ShareLot:
    """Assigned shares whose cost basis is being lowered by CC premium."""
    ticker: str
    shares: int
    orig_cost: float      # original per-share cost
    collected: float      # cumulative premium collected on this name, dollars
    last: float           # current share price


@dataclass
class LedgerEntry:
    date: str
    ticker: str
    contract: str
    action: str
    action_type: str      # 止盈 / 到期 / 滚仓 / 21天
    held: str
    premium: float        # realized premium, dollars (can be negative)
    annualized: str


@dataclass
class CorporateEvent:
    """Upcoming earnings or ex-dividend for a held name."""
    earnings_in: Optional[int] = None      # days to earnings
    exdiv_in: Optional[int] = None         # days to ex-dividend
    dividend: Optional[float] = None       # per-share dividend amount


@dataclass
class TechSnapshot:
    """Technicals for a name (used by the watchlist; kept for completeness)."""
    ivr: int
    sma200: float
    rsi14: int
    week52: int
    iv_hv: float
    earnings_in: int


@dataclass
class OtherPosition:
    """A leg that isn't a plain Wheel/PMCC position — a vertical spread, an
    index hedge, a box, a speculative long. Shown in a simplified list so the
    account view is complete without pretending these are wheel trades."""
    ticker: str
    label: str            # e.g. "PUT 价差", "指数/对冲", "投机多头 CALL"
    detail: str           # human-readable leg description
    market_value: float
    unrealized_pnl: float


@dataclass
class IntradayLeg:
    """An open position on an intraday / hedge instrument (SPX, SPY, QQQ,
    ES/MES futures, …). Kept out of the wheel classification and surfaced on
    the Intraday deck, where option legs are grouped into spreads by expiry.
    """
    ticker: str
    detail: str            # human leg description
    qty: float
    mark: float            # total current market value, dollars
    unrealized_pnl: float
    is_option: bool = True
    kind: str = "OPT"      # OPT | STK | FUT
    right: str = ""        # PUT | CALL (options)
    strike: float = 0.0
    dte: int = 0           # days to expiry (options/futures)


@dataclass
class Balances:
    portfolio_value: float
    unrealized_pnl: float
    unrealized_pnl_pct: float
    cash: float
    boxx: float
    premium_month: float
    premium_ytd: float
    buying_power: float = 0.0
    maintenance_margin: float = 0.0   # broker maintenance margin actually tied up
    initial_margin: float = 0.0


@dataclass
class Portfolio:
    """Everything a provider returns for one account, as raw facts."""
    account_id: str
    source: str                                   # "mock" | "ibkr"
    status: str                                   # market/session status label
    balances: Balances
    captured_at: str = ""                         # snapshot date (freshness)
    positions: list[OptionPosition] = field(default_factory=list)
    leaps: list[LeapPosition] = field(default_factory=list)
    lots: list[ShareLot] = field(default_factory=list)
    others: list[OtherPosition] = field(default_factory=list)
    # open positions on intraday / hedge instruments (SPX/SPY/QQQ) — Intraday deck
    intraday: list[IntradayLeg] = field(default_factory=list)
    # True when this Portfolio is the DEDICATED intraday sub-account (loaded from
    # intraday_snapshot.json / intraday_trades.json): every position/trade in it
    # counts as intraday regardless of symbol — no whitelist filtering needed,
    # since the account itself (not the ticker) is what defines "intraday" here.
    all_intraday: bool = False
    # raw parsed trade blotter (all symbols) — consumed by the Intraday deck
    trades: list[dict] = field(default_factory=list)
    ledger: list[LedgerEntry] = field(default_factory=list)
    events: dict[str, CorporateEvent] = field(default_factory=dict)
    # history for the equity curve: (label, equity, cumulative premium).
    # Empty for a fresh live account — it fills in as snapshots accumulate.
    equity_history: list[tuple[str, float, float]] = field(default_factory=list)
    premium_target: float = 1500.0
    # portfolio Greeks, when a market-data source provides them (else None)
    greeks_available: bool = True
    # per-underlying market data for greeks: {sym: {"spot": .., "iv": ..}}
    market: dict = field(default_factory=dict)
    # realized-premium summary from the trade blotter (0 / empty when absent)
    has_trades: bool = False
    realized_month: float = 0.0                    # current-calendar-month realized P&L
    realized_window: float = 0.0                   # realized P&L over the blotter window
    realized_period: str = ""                      # e.g. "近 30 天"
    realized_bars: list[tuple[str, float]] = field(default_factory=list)  # (date, daily realized)
