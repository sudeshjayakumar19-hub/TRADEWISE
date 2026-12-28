from __future__ import annotations

from collections.abc import Mapping

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.markets import MarketCode
from app.providers.alpaca_provider import AlpacaMarketDataProvider
from app.providers.base import (
    MarketDataProvider,
    ProviderHealthReport,
    ProviderUnavailableError,
)
from app.providers.sample_provider import SampleDatasetProvider
from app.providers.upstox_provider import UpstoxMarketDataProvider

PERSONAL_PROVIDER_KEYS: frozenset[str] = frozenset({"upstox_personal", "alpaca_personal"})
COMMERCIAL_PROVIDER_KEYS: frozenset[str] = frozenset({"commercial_in", "commercial_us"})


class MarketDataProviderRegistry:
    """Routes IN and US market requests to configured adapters with strict license enforcement."""

    def __init__(
        self,
        db: AsyncSession,
        app_settings: Settings,
        *,
        adapters: Mapping[str, MarketDataProvider] | None = None,
    ) -> None:
        self._db = db
        self._settings = app_settings
        self._sample_provider = SampleDatasetProvider(db)
        self._adapters: dict[str, MarketDataProvider] = {
            "sample": self._sample_provider,
        }
        if adapters:
            for key, adapter in adapters.items():
                self._adapters[key] = adapter

        # Auto-register real personal-mode adapters only when credentials are configured
        # in backend settings and not overridden by explicit dependency injection.
        if (
            "upstox_personal" not in self._adapters
            and app_settings.DATA_LICENSE_MODE == "personal_single_user"
            and app_settings.UPSTOX_API_KEY
        ):
            self._adapters["upstox_personal"] = UpstoxMarketDataProvider(db, app_settings)

        if (
            "alpaca_personal" not in self._adapters
            and app_settings.DATA_LICENSE_MODE == "personal_single_user"
            and (
                (app_settings.ALPACA_API_KEY_ID and app_settings.ALPACA_API_SECRET_KEY)
                or (
                    app_settings.ALPACA_OAUTH_CLIENT_ID
                    and app_settings.ALPACA_OAUTH_CLIENT_SECRET
                )
            )
        ):
            self._adapters["alpaca_personal"] = AlpacaMarketDataProvider(db, app_settings)

    def configured_provider_key(self, market: MarketCode) -> str:
        return (
            self._settings.IN_MARKET_PROVIDER
            if market == MarketCode.IN
            else self._settings.US_MARKET_PROVIDER
        )

    def is_personal_owner(self, acting_user_email: str | None) -> bool:
        """Return True ONLY for the authenticated owner in personal_single_user mode."""
        if self._settings.DATA_LICENSE_MODE != "personal_single_user":
            return False
        owner_email = self._settings.PERSONAL_DATA_OWNER_EMAIL
        if not owner_email or not acting_user_email:
            return False
        return acting_user_email.strip().lower() == owner_email.strip().lower()

    def get_provider(
        self,
        market: MarketCode,
        *,
        acting_user_email: str | None = None,
    ) -> MarketDataProvider:
        """Resolve the authorized provider for the target market and acting user.

        Security & compliance guarantees:
        - IN and US resolve independently.
        - Under DATA_LICENSE_MODE='sample', always returns SampleDatasetProvider.
        - Under DATA_LICENSE_MODE='personal_single_user', personal adapters are ONLY
          returned to the authenticated owner account; all other users and anonymous
          callers receive SampleDatasetProvider so personal API data is never exposed.
        - If an authorized external provider is configured but not registered/ready,
          raises ProviderUnavailableError rather than silently faking live prices.
        """
        provider_key = self.configured_provider_key(market)
        if provider_key == "sample" or self._settings.DATA_LICENSE_MODE == "sample":
            return self._sample_provider

        if provider_key in PERSONAL_PROVIDER_KEYS:
            if not self.is_personal_owner(acting_user_email):
                return self._sample_provider

            adapter = self._adapters.get(provider_key)
            if adapter is None:
                raise ProviderUnavailableError(
                    provider_key,
                    "Personal-mode provider adapter is not initialized yet (planned for M1.3).",
                )
            if market not in adapter.supported_markets:
                raise ProviderUnavailableError(
                    provider_key,
                    f"Provider does not support market '{market.value}'.",
                )
            return adapter

        if provider_key in COMMERCIAL_PROVIDER_KEYS:
            if self._settings.DATA_LICENSE_MODE != "commercial_licensed":
                raise ProviderUnavailableError(
                    provider_key,
                    "Commercial provider requires DATA_LICENSE_MODE='commercial_licensed'.",
                )
            adapter = self._adapters.get(provider_key)
            if adapter is None:
                raise ProviderUnavailableError(
                    provider_key,
                    "Commercial provider adapter is not configured.",
                )
            if adapter.redistribution_scope != "COMMERCIAL_DISPLAY":
                raise ProviderUnavailableError(
                    provider_key,
                    "Provider does not declare COMMERCIAL_DISPLAY redistribution rights.",
                )
            if market not in adapter.supported_markets:
                raise ProviderUnavailableError(
                    provider_key,
                    f"Provider does not support market '{market.value}'.",
                )
            return adapter

        raise ProviderUnavailableError(provider_key, "Unknown provider key.")

    async def get_health_reports(
        self,
        *,
        acting_user_email: str | None = None,
    ) -> list[ProviderHealthReport]:
        """Collect secret-free health reports for both India (IN) and US markets."""
        reports: list[ProviderHealthReport] = []
        for market in (MarketCode.IN, MarketCode.US):
            configured_key = self.configured_provider_key(market)
            try:
                provider = self.get_provider(market, acting_user_email=acting_user_email)
                reports.append(await provider.health_check(market=market))
            except ProviderUnavailableError as exc:
                scope = (
                    "PERSONAL_ONLY"
                    if configured_key in PERSONAL_PROVIDER_KEYS
                    else "COMMERCIAL_DISPLAY"
                    if configured_key in COMMERCIAL_PROVIDER_KEYS
                    else "SAMPLE_ONLY"
                )
                reports.append(
                    ProviderHealthReport(
                        provider_key=configured_key,
                        provider_name=configured_key,
                        market=market,
                        status="UNCONFIGURED",
                        data_mode="UNAVAILABLE",
                        redistribution_scope=scope,
                        supports_intraday=False,
                        supports_streaming=False,
                        ws_state="DISCONNECTED",
                        last_error_message=exc.reason,
                    )
                )
        return reports
