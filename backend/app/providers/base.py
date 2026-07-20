"""Provider interface. A provider turns a broker (or a fixture) into a
domain.Portfolio. metrics.build_dashboard() does everything downstream, so a
new backend only has to implement get_portfolio()."""
from __future__ import annotations

from abc import ABC, abstractmethod

from ..domain import Portfolio


class PortfolioProvider(ABC):
    @abstractmethod
    def get_portfolio(self) -> Portfolio:
        """Return the current account's raw portfolio facts."""
        raise NotImplementedError
