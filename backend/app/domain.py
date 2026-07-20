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
    """A short option leg (cash-secured PUT or covered/PMCC CALL)."""
    ticker: str
    kind: OptionKind
    strike: float
    entry: float          # credit received at open, in dollars per contract
    mark: float           # current buy-back cost, dollars per contract
    total_dte: int        # DTE at entry (contract tenor)
    held: int             # days held so far
    collateral: float     # cash secured / notional tied up, dollars
    delta: float
    strategy: Strategy = "Wheel"


@dataclass
class LeapPosition:
    """A long-dated call. Covered => PMCC; uncovered => pure long."""
    ticker: str
    strike: float
    dte: int
    delta: float
    cost: float           # premium paid, dollars per contract
    now: float            # current mark, dollars per contract
    extrinsic: float
    theta: float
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
class Balances:
    portfolio_value: float
    unrealized_pnl: float
    unrealized_pnl_pct: float
    cash: float
    boxx: float
    premium_month: float
    premium_ytd: float


@dataclass
class Portfolio:
    """Everything a provider returns for one account, as raw facts."""
    account_id: str
    source: str                                   # "mock" | "ibkr"
    status: str                                   # market/session status label
    balances: Balances
    positions: list[OptionPosition] = field(default_factory=list)
    leaps: list[LeapPosition] = field(default_factory=list)
    lots: list[ShareLot] = field(default_factory=list)
    ledger: list[LedgerEntry] = field(default_factory=list)
    events: dict[str, CorporateEvent] = field(default_factory=dict)
    # 7-month history for the equity curve: (label, equity, cumulative premium)
    equity_history: list[tuple[str, float, float]] = field(default_factory=list)
    premium_target: float = 1500.0
