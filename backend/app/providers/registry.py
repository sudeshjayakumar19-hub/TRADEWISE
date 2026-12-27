from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.markets import MarketCode
from app.providers.base import MarketDataProvider
from app.providers.sample_provider import SampleDatasetProvider


class MarketDataProviderRegistry:
    """Routes market requests to the configured provider adapter per market."""

    def __init__(self, db: AsyncSession, app_settings: Settings) -> None:
        self._db = db
        self._settings = app_settings
        self._sample_provider = SampleDatasetProvider(db)

    def get_provider(self, market: MarketCode) -> MarketDataProvider:
        # Phase 1 enforces explicitly labelled sample datasets only.
        # Future verified IN/US adapters plug in here after pricing & licensing review.
        provider_key = (
            self._settings.IN_MARKET_PROVIDER
            if market == MarketCode.IN
            else self._settings.US_MARKET_PROVIDER
        )
        if provider_key == "sample":
            return self._sample_provider
        return self._sample_provider
