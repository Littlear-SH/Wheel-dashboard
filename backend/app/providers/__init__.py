"""Provider factory — resolves the active data source from config."""
from __future__ import annotations

from ..config import settings
from .base import PortfolioProvider
from .mock import MockProvider


def get_provider() -> PortfolioProvider:
    if settings.provider == "ibkr":
        from .ibkr import IBKRProvider  # imported lazily so mock needs no httpx
        return IBKRProvider()
    return MockProvider()
