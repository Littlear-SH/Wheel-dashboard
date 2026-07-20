"""Mock provider — the demo portfolio from the original design.

Lets the whole dashboard run with zero broker setup, and doubles as the
reference fixture the IBKR adapter is expected to reproduce field-for-field.
"""
from __future__ import annotations

from ..domain import (
    Balances,
    CorporateEvent,
    LeapPosition,
    LedgerEntry,
    OptionPosition,
    Portfolio,
    ShareLot,
)
from .base import PortfolioProvider


class MockProvider(PortfolioProvider):
    def get_portfolio(self) -> Portfolio:
        def sp(t, kind, strike, entry, mark, total_dte, held, collat, delta, strat="Wheel"):
            return OptionPosition(
                ticker=t, kind=kind, strike=strike, entry=entry, mark=mark,
                collateral=collat, total_dte=total_dte, held=held,
                dte_left=total_dte - held, delta=delta, strategy=strat)

        positions = [
            sp("F", "PUT", 11, 40, 23, 35, 2, 1100, 0.18),
            sp("PLTR", "PUT", 24, 128, 58, 40, 12, 2400, 0.20),
            sp("NVDA", "CALL", 130, 610, 180, 45, 20, 13000, 0.31),
            sp("MARA", "PUT", 18, 110, 52, 35, 8, 1800, 0.29),
            sp("AMD", "CALL", 150, 520, 270, 40, 19, 15000, 0.28),
            sp("HOOD", "PUT", 20, 95, 62, 45, 22, 2000, 0.22),
            sp("SOFI", "PUT", 8, 52, 43, 30, 5, 800, 0.19),
            sp("INTC", "PUT", 30, 70, 92, 35, 9, 3000, 0.30),
            sp("GOOGL", "CALL", 210, 185, 95, 30, 6, 3665, 0.27, "PMCC"),
            sp("META", "CALL", 580, 240, 60, 30, 20, 8960, 0.18, "PMCC"),
            sp("AMZN", "CALL", 205, 150, 88, 30, 12, 3250, 0.30, "PMCC"),
        ]

        def leap(t, strike, dte, delta, cost, now, extrinsic, theta, covered,
                 short_strike=None, short_dte=None, short_delta=None,
                 short_entry=None, short_mark=None):
            return LeapPosition(
                ticker=t, strike=strike, dte=dte, cost=cost, now=now, delta=delta,
                extrinsic=extrinsic, theta=theta, covered=covered,
                short_strike=short_strike, short_dte=short_dte, short_delta=short_delta,
                short_entry=short_entry, short_mark=short_mark)

        leaps = [
            # PMCC (covered) — carry short-leg details
            leap("GOOGL", 150, 520, 0.82, 3850, 4420, 180, -2, True,
                 short_strike=210, short_dte=24, short_delta=0.27, short_entry=185, short_mark=95),
            leap("META", 450, 610, 0.85, 9200, 8650, 420, -4, True,
                 short_strike=580, short_dte=10, short_delta=0.18, short_entry=240, short_mark=60),
            leap("AMZN", 180, 480, 0.80, 3400, 3120, 150, -2, True,
                 short_strike=205, short_dte=18, short_delta=0.30, short_entry=150, short_mark=88),
            # pure long LEAPs (uncovered)
            leap("NVDA", 100, 380, 0.78, 4200, 5980, 620, -4, False),
            leap("AMD", 120, 300, 0.72, 2800, 2540, 540, -3, False),
            leap("MSFT", 380, 95, 0.68, 6200, 7100, 210, -6, False),
        ]

        lots = [
            ShareLot("SOFI", 300, 8.10, 186, 7.65),
            ShareLot("INTC", 400, 33.20, 312, 30.10),
            ShareLot("PLTR", 200, 23.50, 290, 25.80),
        ]

        ledger = [
            LedgerEntry("07-15", "TSLA", "PUT $210", "50% 止盈平仓", "止盈", "9d", 142, "63%"),
            LedgerEntry("07-11", "AMD", "CALL $155", "到期作废", "到期", "31d", 305, "24%"),
            LedgerEntry("07-08", "PLTR", "PUT $22 → $23", "滚仓", "滚仓", "14d", 56, "—"),
            LedgerEntry("07-02", "SOFI", "PUT $7.5", "21天 平仓", "21天", "22d", 58, "19%"),
            LedgerEntry("06-27", "F", "PUT $10", "50% 止盈平仓", "止盈", "6d", 33, "55%"),
            LedgerEntry("06-20", "BAC", "PUT $38", "到期作废", "到期", "28d", 47, "16%"),
        ]

        events = {
            "NVDA": CorporateEvent(earnings_in=12),
            "AMD": CorporateEvent(earnings_in=3),
            "MARA": CorporateEvent(earnings_in=4),
            "INTC": CorporateEvent(earnings_in=8),
            "F": CorporateEvent(exdiv_in=6, dividend=0.15),
            "GOOGL": CorporateEvent(exdiv_in=9, dividend=0.20),
            "META": CorporateEvent(exdiv_in=5, dividend=0.50),
        }

        equity_history = [
            ("1月", 131200, 0),
            ("2月", 134800, 1180),
            ("3月", 133100, 2560),
            ("4月", 139500, 3990),
            ("5月", 142000, 5210),
            ("6月", 145600, 7704),
            ("7月", 148230, 8940),
        ]

        balances = Balances(
            portfolio_value=148230, unrealized_pnl=3420, unrealized_pnl_pct=2.36,
            cash=6140, boxx=16000, premium_month=1236, premium_ytd=8940,
        )

        return Portfolio(
            account_id="DEMO", source="mock", status="OPEN",
            balances=balances, positions=positions, leaps=leaps, lots=lots,
            ledger=ledger, events=events, equity_history=equity_history,
            premium_target=1500,
        )
