"""Provider factory — resolves the active data source from config.

  mock     — built-in demo portfolio
  snapshot — your real IBKR positions from a saved JSON dump (data/ibkr_snapshot.json)
  ibkr     — live IBKR Client Portal gateway
"""
from __future__ import annotations

from ..config import settings
from .base import PortfolioProvider
from .mock import MockProvider


def get_provider() -> PortfolioProvider:
    if settings.provider == "ibkr":
        from .ibkr import IBKRProvider  # imported lazily so mock needs no httpx
        return IBKRProvider()
    if settings.provider == "snapshot":
        from .snapshot import SnapshotProvider
        return SnapshotProvider()
    return MockProvider()
