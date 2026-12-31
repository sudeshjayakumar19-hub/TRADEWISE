from __future__ import annotations

from collections.abc import Mapping

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.markets import MarketCode
from app.providers.base import ProviderUnavailableError
from app.providers.engine import MarketDataEngine
from app.providers.fundamentals.base import FundamentalsProvider, FundamentalsProviderHealth
from app.providers.fundamentals.sample_provider import SampleFundamentalsProvider
from app.providers.fundamentals.sec_edgar_provider import SecEdgarFundamentalsProvider
from app.providers.fundamentals.upstox_provider import (
    UPSTOX_FUNDAMENTALS_PROVIDER_KEY,
    UpstoxPersonalFundamentalsProvider,
)
from app.services.provider_mapping_service import SEC_EDGAR_PROVIDER_KEY

PERSONAL_FUNDAMENTALS_KEYS: frozenset[str] = frozenset({UPSTOX_FUNDAMENTALS_PROVIDER_KEY})
COMMERCIAL_FUNDAMENTALS_KEYS: frozenset[str] = frozenset(
    {"commercial_in_fundamentals", "commercial_us_fundamentals"}
)


class FundamentalsProviderRegistry:
    """Independent registry routing IN and US fundamentals with fail-closed licensing."""

    def __init__(
        self,
        db: AsyncSession,
        app_settings: Settings,
        *,
        engine: MarketDataEngine | None = None,
        adapters: Mapping[str, FundamentalsProvider] | None = None,
    ) -> None:
        self._db = db
        self._settings = app_settings
        self._sample_provider = SampleFundamentalsProvider()
        self._adapters: dict[str, FundamentalsProvider] = {
            "sample": self._sample_provider,
        }
        if adapters:
            for key, adapter in adapters.items():
                self._adapters[key] = adapter

        if SEC_EDGAR_PROVIDER_KEY not in self._adapters and (
            app_settings.US_FUNDAMENTALS_PROVIDER == SEC_EDGAR_PROVIDER_KEY
            or app_settings.SEC_EDGAR_USER_AGENT
        ):
            self._adapters[SEC_EDGAR_PROVIDER_KEY] = SecEdgarFundamentalsProvider(
                db,
                app_settings,
                engine=engine,
            )

        if (
            UPSTOX_FUNDAMENTALS_PROVIDER_KEY not in self._adapters
            and app_settings.DATA_LICENSE_MODE == "personal_single_user"
            and app_settings.UPSTOX_API_KEY
        ):
            self._adapters[UPSTOX_FUNDAMENTALS_PROVIDER_KEY] = UpstoxPersonalFundamentalsProvider(
                db,
                app_settings,
                engine=engine,
            )

    def configured_provider_key(self, market: MarketCode) -> str:
        return (
            self._settings.IN_FUNDAMENTALS_PROVIDER
            if market == MarketCode.IN
            else self._settings.US_FUNDAMENTALS_PROVIDER
        )

    def is_personal_owner(self, acting_user_email: str | None) -> bool:
        if self._settings.DATA_LICENSE_MODE != "personal_single_user":
            return False
        owner = self._settings.PERSONAL_DATA_OWNER_EMAIL
        if not owner or not acting_user_email:
            return False
        return acting_user_email.strip().lower() == owner.strip().lower()

    def get_provider(
        self,
        market: MarketCode,
        *,
        acting_user_email: str | None = None,
    ) -> FundamentalsProvider:
        """Resolve authorized fundamentals provider for (market, acting_user_email).

        Guarantees:
        - DATA_LICENSE_MODE='sample' strictly returns SampleFundamentalsProvider.
        - PERSONAL_ONLY providers (Upstox) are ONLY returned to the authenticated owner;
          all non-owners and anonymous visitors receive SampleFundamentalsProvider.
        - SEC EDGAR is PUBLIC_DOMAIN for US equities when configured outside sample mode.
        - Commercial adapters require DATA_LICENSE_MODE='commercial_licensed' and confirmed rights.
        """
        if self._settings.DATA_LICENSE_MODE == "sample":
            return self._sample_provider

        provider_key = self.configured_provider_key(market)
        if provider_key == "sample":
            return self._sample_provider

        if provider_key in PERSONAL_FUNDAMENTALS_KEYS:
            if not self.is_personal_owner(acting_user_email):
                return self._sample_provider
            adapter = self._adapters.get(provider_key)
            if adapter is None:
                raise ProviderUnavailableError(
                    provider_key,
                    "Upstox personal fundamentals adapter requires UPSTOX_API_KEY configuration.",
                )
            if market not in adapter.supported_markets:
                raise ProviderUnavailableError(
                    provider_key,
                    f"Provider '{provider_key}' does not support market '{market.value}'.",
                )
            return adapter

        if provider_key == SEC_EDGAR_PROVIDER_KEY:
            adapter = self._adapters.get(SEC_EDGAR_PROVIDER_KEY)
            if adapter is None:
                raise ProviderUnavailableError(
                    SEC_EDGAR_PROVIDER_KEY,
                    "SEC EDGAR fundamentals provider is not initialized.",
                )
            if market not in adapter.supported_markets:
                raise ProviderUnavailableError(
                    SEC_EDGAR_PROVIDER_KEY,
                    "SEC EDGAR supports US issuers only.",
                )
            return adapter

        if provider_key in COMMERCIAL_FUNDAMENTALS_KEYS:
            if self._settings.DATA_LICENSE_MODE != "commercial_licensed":
                raise ProviderUnavailableError(
                    provider_key,
                    "Commercial fundamentals require DATA_LICENSE_MODE='commercial_licensed'.",
                )
            adapter = self._adapters.get(provider_key)
            if adapter is None:
                raise ProviderUnavailableError(
                    provider_key,
                    "No verified commercial fundamentals adapter is configured yet.",
                )
            if adapter.redistribution_scope != "COMMERCIAL_DISPLAY":
                raise ProviderUnavailableError(
                    provider_key,
                    "Adapter does not declare COMMERCIAL_DISPLAY redistribution rights.",
                )
            return adapter

        raise ProviderUnavailableError(
            provider_key,
            f"Unknown fundamentals provider '{provider_key}'.",
        )

    async def get_health_reports(
        self,
        *,
        acting_user_email: str | None = None,
    ) -> list[FundamentalsProviderHealth]:
        reports: list[FundamentalsProviderHealth] = []
        for market in (MarketCode.IN, MarketCode.US):
            configured = self.configured_provider_key(market)
            try:
                provider = self.get_provider(market, acting_user_email=acting_user_email)
                reports.append(await provider.health_check(market=market))
            except ProviderUnavailableError as exc:
                reports.append(
                    FundamentalsProviderHealth(
                        provider_key=configured,
                        provider_name=configured,
                        market=market,
                        status="UNCONFIGURED",
                        data_mode="UNAVAILABLE",
                        redistribution_scope=(
                            "PERSONAL_ONLY"
                            if configured in PERSONAL_FUNDAMENTALS_KEYS
                            else "PUBLIC_DOMAIN"
                            if configured == SEC_EDGAR_PROVIDER_KEY
                            else "SAMPLE_ONLY"
                        ),
                        last_error_message=exc.reason,
                    )
                )
        return reports
