from __future__ import annotations

import json
import logging
from datetime import UTC, date, datetime
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.markets import MarketCode
from app.models.fundamentals import (
    CompanyProfile,
    FinancialReportingPeriod,
    FundamentalMetricSnapshot,
)
from app.models.market import Instrument
from app.providers.base import ProviderUnavailableError
from app.providers.engine import MarketDataEngine, get_market_data_engine
from app.providers.fundamentals.base import FundamentalsProvider
from app.providers.fundamentals.ratios import validate_periods, validate_profile_data
from app.providers.fundamentals.registry import FundamentalsProviderRegistry
from app.providers.fundamentals.sample_catalog import (
    SAMPLE_FUNDAMENTALS_DISCLAIMER,
    SAMPLE_FUNDAMENTALS_SOURCE,
)
from app.providers.fundamentals.sample_provider import SampleFundamentalsProvider
from app.providers.rate_limiter import ProviderAuthExpiredError, ProviderCircuitOpenError
from app.providers.registry import MarketDataProviderRegistry
from app.providers.sample_provider import SampleDatasetProvider
from app.repositories.fundamentals_repo import FundamentalsRepository
from app.schemas.stocks import (
    CompanyProfileResponse,
    FinancialAnalysisSummaryResponse,
    FinancialChartPointResponse,
    FinancialPeriodCellResponse,
    FinancialStatementPeriodColumn,
    FinancialStatementRowResponse,
    FundamentalMetricSnapshotResponse,
    FundamentalsProvenanceResponse,
    FundamentalsProviderHealthResponse,
    FundamentalsSyncResponse,
    StockFinancialStatementsResponse,
    StockFundamentalsResponse,
)
from app.services.quote_service import QuoteService

logger = logging.getLogger(__name__)

_METHODOLOGY_NOTES: dict[str, str] = {
    "revenue_growth_yoy_pct": (
        "Derived: ((Current FY Revenue - Prior FY Revenue) / Prior FY Revenue) × 100 "
        "using matching currency & consecutive annual periods."
    ),
    "gross_margin_pct": "Derived: (Gross Profit / Revenue) × 100. Omitted for banking entities.",
    "operating_margin_pct": "Derived: (Operating Income / Revenue) × 100.",
    "net_margin_pct": "Derived: (Net Income / Revenue) × 100.",
    "pe_ratio": (
        "Derived: Reference Price / Diluted EPS (or Basic EPS). Requires fresh, currency-matched "
        "reference price and positive EPS."
    ),
    "pb_ratio": (
        "Derived: Market Cap / Total Shareholders' Equity. Requires positive book value and "
        "currency-matched price."
    ),
    "roe_pct": "Derived: (Net Income / Total Shareholders' Equity) × 100 (requires equity > 0).",
    "roce_pct": (
        "Derived: (Operating Income / (Total Assets - Current Liabilities)) × 100. "
        "Marked N/A for banking/financial institutions."
    ),
    "debt_to_equity": "Derived: Total Debt / Total Shareholders' Equity (requires equity > 0).",
    "free_cash_flow_ttm": (
        "Derived: Operating Cash Flow - |Capital Expenditures| when not directly reported."
    ),
    "dividend_yield_pct": (
        "Derived: (|Cash Dividends Paid| / Market Cap) × 100 when dividend payout & market cap "
        "are available."
    ),
}


def _safe_json_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return [str(x) for x in parsed] if isinstance(parsed, list) else []
    except ValueError:
        return []


def _safe_json_dict(raw: str | None) -> dict[str, str]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return {str(k): str(v) for k, v in parsed.items()} if isinstance(parsed, dict) else {}
    except ValueError:
        return {}


def _to_profile_response(
    *,
    instrument: Instrument,
    profile: CompanyProfile,
    is_cached: bool,
    cache_age_seconds: int | None,
) -> CompanyProfileResponse:
    prov = FundamentalsProvenanceResponse(
        provider_key=profile.provider_key,
        data_source=profile.data_source,
        data_mode=profile.data_mode,  # type: ignore[arg-type]
        is_sample=profile.is_sample,
        redistribution_scope=profile.redistribution_scope,  # type: ignore[arg-type]
        reporting_currency=profile.reporting_currency,  # type: ignore[arg-type]
        accounting_standard=profile.accounting_standard,  # type: ignore[arg-type]
        as_of=profile.as_of,
        fetched_at=profile.fetched_at,
        is_stale=profile.is_stale,
        stale_reason=profile.stale_reason,
        is_cached=is_cached,
        cache_age_seconds=cache_age_seconds,
        disclaimer=profile.disclaimer,
    )
    return CompanyProfileResponse(
        instrument_id=instrument.id,
        symbol=instrument.symbol,
        exchange=instrument.exchange,
        market=instrument.market,  # type: ignore[arg-type]
        currency=instrument.currency,  # type: ignore[arg-type]
        name=instrument.name,
        sector=instrument.sector,
        industry=profile.industry,
        sub_industry=profile.sub_industry,
        description=profile.description,
        headquarters=profile.headquarters,
        website_url=profile.website_url,
        founded_year=profile.founded_year,
        employees=profile.employees,
        fiscal_year_end_month=profile.fiscal_year_end_month,
        accounting_standard=profile.accounting_standard,  # type: ignore[arg-type]
        cik=profile.cik,
        reporting_currency=profile.reporting_currency,  # type: ignore[arg-type]
        shares_outstanding=profile.shares_outstanding,
        market_cap=profile.market_cap,
        provenance=prov,
    )


def _to_snapshot_response(snap: FundamentalMetricSnapshot) -> FundamentalMetricSnapshotResponse:
    return FundamentalMetricSnapshotResponse(
        as_of_date=snap.as_of_date,
        period_basis=snap.period_basis,  # type: ignore[arg-type]
        currency=snap.currency,  # type: ignore[arg-type]
        market_cap=snap.market_cap,
        revenue_ttm=snap.revenue_ttm,
        revenue_growth_yoy_pct=snap.revenue_growth_yoy_pct,
        gross_profit_ttm=snap.gross_profit_ttm,
        operating_income_ttm=snap.operating_income_ttm,
        net_income_ttm=snap.net_income_ttm,
        gross_margin_pct=snap.gross_margin_pct,
        operating_margin_pct=snap.operating_margin_pct,
        net_margin_pct=snap.net_margin_pct,
        eps_basic_ttm=snap.eps_basic_ttm,
        eps_diluted_ttm=snap.eps_diluted_ttm,
        pe_ratio=snap.pe_ratio,
        pb_ratio=snap.pb_ratio,
        roe_pct=snap.roe_pct,
        roce_pct=snap.roce_pct,
        debt_to_equity=snap.debt_to_equity,
        operating_cash_flow_ttm=snap.operating_cash_flow_ttm,
        free_cash_flow_ttm=snap.free_cash_flow_ttm,
        dividend_yield_pct=snap.dividend_yield_pct,
        price_used=snap.price_used,
        price_as_of=snap.price_as_of,
        is_derived=snap.is_derived,
        reported_fields=_safe_json_list(snap.reported_fields_json),
        metric_notes=_safe_json_dict(snap.metric_notes_json),
        is_stale=snap.is_stale,
        stale_reason=snap.stale_reason,
        fetched_at=snap.fetched_at,
    )


class FundamentalsService:
    """Orchestrates cached reads, idempotent sync, validation, and provenance for fundamentals."""

    def __init__(
        self,
        db: AsyncSession,
        app_settings: Settings,
        *,
        fundamentals_registry: FundamentalsProviderRegistry | None = None,
        market_registry: MarketDataProviderRegistry | None = None,
        engine: MarketDataEngine | None = None,
    ) -> None:
        self._db = db
        self._settings = app_settings
        self._repo = FundamentalsRepository(db)
        self._engine = engine or get_market_data_engine(app_settings)
        self._market_registry = market_registry or MarketDataProviderRegistry(db, app_settings)
        self._quote_service = QuoteService(
            db,
            app_settings,
            registry=self._market_registry,
            engine=self._engine,
        )
        self._registry = fundamentals_registry or FundamentalsProviderRegistry(
            db,
            app_settings,
            engine=self._engine,
        )

    async def _resolve_reference_price(
        self,
        instrument: Instrument,
        *,
        acting_user_email: str | None = None,
    ) -> tuple[Decimal | None, datetime | None, str | None, bool]:
        try:
            quote = await self._quote_service.get_quote_for_instrument(
                instrument=instrument,
                acting_user_email=acting_user_email,
            )
            if quote is None:
                return None, None, None, False
            return (
                quote.last_price,
                quote.provenance.last_updated_at or quote.provenance.as_of,
                quote.currency,
                bool(quote.provenance.is_stale),
            )
        except (ProviderUnavailableError, ProviderCircuitOpenError, ProviderAuthExpiredError):
            return None, None, None, True

    async def sync_instrument(
        self,
        *,
        instrument: Instrument,
        provider: FundamentalsProvider,
        acting_user_email: str | None = None,
        commit: bool = True,
        skip_quote_cache: bool = False,
    ) -> FundamentalsSyncResponse:
        if skip_quote_cache and provider.is_sample:
            sample_quote = await SampleDatasetProvider(self._db).get_quote(
                instrument_id=instrument.id
            )
            if sample_quote is not None:
                ref_price = sample_quote.last_price
                ref_as_of = sample_quote.provenance.last_updated_at or sample_quote.provenance.as_of
                ref_currency = sample_quote.currency
                ref_stale = bool(sample_quote.provenance.is_stale)
            else:
                ref_price, ref_as_of, ref_currency, ref_stale = None, None, None, False
        else:
            ref_price, ref_as_of, ref_currency, ref_stale = await self._resolve_reference_price(
                instrument,
                acting_user_email=acting_user_email,
            )

        bundle = await provider.fetch_fundamentals(
            instrument=instrument,
            reference_price=ref_price,
            reference_price_as_of=ref_as_of,
            reference_price_currency=ref_currency,
            reference_price_is_stale=ref_stale,
        )

        # Strict validation before persistence
        if bundle.profile is not None:
            validate_profile_data(bundle.profile, expected_currency=instrument.currency)
            await self._repo.upsert_profile(instrument_id=instrument.id, data=bundle.profile)

        if bundle.periods:
            validate_periods(bundle.periods, expected_currency=instrument.currency)
            for period in bundle.periods:
                await self._repo.upsert_period_with_lines(
                    instrument_id=instrument.id,
                    provider_key=bundle.provenance.provider_key,
                    data_source=bundle.provenance.data_source,
                    is_sample=bundle.provenance.is_sample,
                    data=period,
                    fetched_at=bundle.provenance.fetched_at,
                )

        for snap in bundle.snapshots:
            await self._repo.upsert_snapshot(
                instrument_id=instrument.id,
                provider_key=bundle.provenance.provider_key,
                data_source=bundle.provenance.data_source,
                is_sample=bundle.provenance.is_sample,
                data=snap,
            )

        if commit:
            await self._db.commit()

        return FundamentalsSyncResponse(
            instrument_id=instrument.id,
            symbol=instrument.symbol,
            exchange=instrument.exchange,
            market=instrument.market,  # type: ignore[arg-type]
            provider_key=bundle.provenance.provider_key,
            data_mode=bundle.provenance.data_mode,
            is_sample=bundle.provenance.is_sample,
            profile_synced=bundle.profile is not None,
            periods_synced=len(bundle.periods),
            snapshots_synced=len(bundle.snapshots),
            synced_at=bundle.provenance.fetched_at,
        )

    async def get_profile_summary(
        self,
        *,
        instrument: Instrument,
        acting_user_email: str | None = None,
    ) -> CompanyProfileResponse | None:
        if instrument.asset_class != "EQUITY":
            return None
        market_code = MarketCode(instrument.market)
        try:
            provider = self._registry.get_provider(
                market_code,
                acting_user_email=acting_user_email,
            )
        except ProviderUnavailableError:
            return None

        profile = await self._repo.get_profile(
            instrument_id=instrument.id,
            provider_key=provider.provider_key,
            is_sample=provider.is_sample,
        )
        now = datetime.now(UTC)
        ttl = self._settings.FUNDAMENTALS_CACHE_TTL_SECONDS
        if profile is None or (now - profile.fetched_at).total_seconds() > ttl:
            try:
                await self.sync_instrument(
                    instrument=instrument,
                    provider=provider,
                    acting_user_email=acting_user_email,
                )
                profile = await self._repo.get_profile(
                    instrument_id=instrument.id,
                    provider_key=provider.provider_key,
                    is_sample=provider.is_sample,
                )
            except (
                ProviderUnavailableError,
                ProviderCircuitOpenError,
                ProviderAuthExpiredError,
            ):
                if profile is None:
                    return None

        if profile is None:
            return None
        age_sec = max(0, int((now - profile.fetched_at).total_seconds()))
        return _to_profile_response(
            instrument=instrument,
            profile=profile,
            is_cached=age_sec > 0,
            cache_age_seconds=age_sec,
        )

    async def get_fundamentals_for_instrument(
        self,
        *,
        instrument: Instrument,
        acting_user_email: str | None = None,
    ) -> StockFundamentalsResponse:
        now = datetime.now(UTC)
        market_code = MarketCode(instrument.market)
        default_std = "IND_AS" if instrument.market == "IN" else "US_GAAP"

        # Indices do not have company financial statements or equity ratios
        if instrument.asset_class != "EQUITY":
            prov = FundamentalsProvenanceResponse(
                provider_key="sample",
                data_source=SAMPLE_FUNDAMENTALS_SOURCE,
                data_mode="UNAVAILABLE",
                is_sample=True,
                redistribution_scope="SAMPLE_ONLY",
                reporting_currency=instrument.currency,  # type: ignore[arg-type]
                accounting_standard=default_std,
                as_of=now,
                fetched_at=now,
                is_stale=False,
                stale_reason=(
                    "Company profile and fundamental ratios are not applicable to indices."
                ),
                disclaimer=SAMPLE_FUNDAMENTALS_DISCLAIMER,
            )
            return StockFundamentalsResponse(
                instrument_id=instrument.id,
                symbol=instrument.symbol,
                exchange=instrument.exchange,
                market=instrument.market,  # type: ignore[arg-type]
                currency=instrument.currency,  # type: ignore[arg-type]
                name=instrument.name,
                asset_class=instrument.asset_class,  # type: ignore[arg-type]
                is_applicable=False,
                inapplicable_reason=(
                    f"{instrument.name} is a market index ({instrument.asset_class}). "
                    "Company profiles and equity fundamental ratios apply to individual equities."
                ),
                methodology_notes=_METHODOLOGY_NOTES,
                provenance=prov,
            )

        try:
            provider = self._registry.get_provider(
                market_code,
                acting_user_email=acting_user_email,
            )
        except ProviderUnavailableError as exc:
            prov = FundamentalsProvenanceResponse(
                provider_key=exc.provider_key,
                data_source=exc.provider_key,
                data_mode="UNAVAILABLE",
                is_sample=False,
                redistribution_scope="SAMPLE_ONLY",
                reporting_currency=instrument.currency,  # type: ignore[arg-type]
                accounting_standard=default_std,
                as_of=now,
                fetched_at=now,
                is_stale=True,
                stale_reason=exc.reason,
                disclaimer="Fundamentals provider is currently unavailable.",
            )
            return StockFundamentalsResponse(
                instrument_id=instrument.id,
                symbol=instrument.symbol,
                exchange=instrument.exchange,
                market=instrument.market,  # type: ignore[arg-type]
                currency=instrument.currency,  # type: ignore[arg-type]
                name=instrument.name,
                asset_class=instrument.asset_class,  # type: ignore[arg-type]
                is_applicable=True,
                inapplicable_reason=exc.reason,
                methodology_notes=_METHODOLOGY_NOTES,
                provenance=prov,
            )

        profile = await self._repo.get_profile(
            instrument_id=instrument.id,
            provider_key=provider.provider_key,
            is_sample=provider.is_sample,
        )
        snapshots = await self._repo.list_snapshots(
            instrument_id=instrument.id,
            provider_key=provider.provider_key,
            is_sample=provider.is_sample,
            limit=10,
        )
        ttl = self._settings.FUNDAMENTALS_CACHE_TTL_SECONDS
        cache_hit = (
            profile is not None
            and len(snapshots) > 0
            and (now - profile.fetched_at).total_seconds() <= ttl
        )

        sync_error: str | None = None
        if not cache_hit:
            try:
                await self.sync_instrument(
                    instrument=instrument,
                    provider=provider,
                    acting_user_email=acting_user_email,
                )
                profile = await self._repo.get_profile(
                    instrument_id=instrument.id,
                    provider_key=provider.provider_key,
                    is_sample=provider.is_sample,
                )
                snapshots = await self._repo.list_snapshots(
                    instrument_id=instrument.id,
                    provider_key=provider.provider_key,
                    is_sample=provider.is_sample,
                    limit=10,
                )
            except (
                ProviderUnavailableError,
                ProviderCircuitOpenError,
                ProviderAuthExpiredError,
            ) as exc:
                sync_error = str(exc)
                logger.warning(
                    "Fundamentals refresh failed for %s (%s): %s",
                    instrument.symbol,
                    provider.provider_key,
                    sync_error,
                )

        periods = await self._repo.list_periods(
            instrument_id=instrument.id,
            provider_key=provider.provider_key,
            is_sample=provider.is_sample,
            period_type="ANNUAL",
            limit=1,
        )
        latest_period = periods[0] if periods else None

        if profile is None and not snapshots:
            prov = FundamentalsProvenanceResponse(
                provider_key=provider.provider_key,
                data_source=provider.provider_name,
                data_mode="UNAVAILABLE",
                is_sample=provider.is_sample,
                redistribution_scope=provider.redistribution_scope,
                reporting_currency=instrument.currency,  # type: ignore[arg-type]
                accounting_standard=default_std,
                as_of=now,
                fetched_at=now,
                is_stale=True,
                stale_reason=(
                    sync_error
                    or f"No verified fundamentals available for '{instrument.symbol}'."
                ),
                disclaimer=(
                    SAMPLE_FUNDAMENTALS_DISCLAIMER
                    if provider.is_sample
                    else "Fundamental filings currently unavailable from configured provider."
                ),
            )
            return StockFundamentalsResponse(
                instrument_id=instrument.id,
                symbol=instrument.symbol,
                exchange=instrument.exchange,
                market=instrument.market,  # type: ignore[arg-type]
                currency=instrument.currency,  # type: ignore[arg-type]
                name=instrument.name,
                asset_class=instrument.asset_class,  # type: ignore[arg-type]
                is_applicable=True,
                inapplicable_reason=prov.stale_reason,
                methodology_notes=_METHODOLOGY_NOTES,
                provenance=prov,
            )

        age_seconds = (
            max(0, int((now - profile.fetched_at).total_seconds())) if profile is not None else 0
        )
        # Check filing staleness for non-sample feeds
        is_stale = bool(profile.is_stale) if profile is not None else False
        stale_reason = profile.stale_reason if profile is not None else None
        if sync_error is not None:
            is_stale = True
            stale_reason = f"Showing cached fundamentals after refresh error: {sync_error}"
        elif (
            profile is not None
            and not profile.is_sample
            and latest_period is not None
            and (date.today() - latest_period.period_end_date).days
            > self._settings.FUNDAMENTALS_STALE_DAYS
        ):
            is_stale = True
            stale_reason = (
                f"Latest annual filing period ended {latest_period.period_end_date.isoformat()}."
            )

        profile_resp = (
            _to_profile_response(
                instrument=instrument,
                profile=profile,
                is_cached=cache_hit,
                cache_age_seconds=age_seconds,
            )
            if profile is not None
            else None
        )
        if profile_resp is not None and (is_stale or stale_reason):
            profile_resp.provenance.is_stale = is_stale
            profile_resp.provenance.stale_reason = stale_reason

        snapshot_responses = [_to_snapshot_response(s) for s in snapshots]
        latest_snap = snapshot_responses[0] if snapshot_responses else None
        chronological_history = list(reversed(snapshot_responses))

        provenance = (
            profile_resp.provenance
            if profile_resp is not None
            else FundamentalsProvenanceResponse(
                provider_key=provider.provider_key,
                data_source=provider.provider_name,
                data_mode="SAMPLE" if provider.is_sample else "OFFICIAL_FILING",
                is_sample=provider.is_sample,
                redistribution_scope=provider.redistribution_scope,
                reporting_currency=instrument.currency,  # type: ignore[arg-type]
                accounting_standard=default_std,
                as_of=now,
                fetched_at=now,
                is_stale=is_stale,
                stale_reason=stale_reason,
                is_cached=cache_hit,
                cache_age_seconds=age_seconds,
                disclaimer=SAMPLE_FUNDAMENTALS_DISCLAIMER,
            )
        )

        return StockFundamentalsResponse(
            instrument_id=instrument.id,
            symbol=instrument.symbol,
            exchange=instrument.exchange,
            market=instrument.market,  # type: ignore[arg-type]
            currency=instrument.currency,  # type: ignore[arg-type]
            name=instrument.name,
            asset_class=instrument.asset_class,  # type: ignore[arg-type]
            is_applicable=True,
            inapplicable_reason=None,
            reporting_period_label=latest_period.period_label if latest_period else None,
            filing_date=latest_period.filing_date if latest_period else None,
            form_type=latest_period.form_type if latest_period else None,
            native_unit_scale=latest_period.native_unit_scale if latest_period else None,
            profile=profile_resp,
            latest_snapshot=latest_snap,
            historical_snapshots=chronological_history,
            methodology_notes=_METHODOLOGY_NOTES,
            provenance=provenance,
        )

    async def get_financial_statements_for_instrument(
        self,
        *,
        instrument: Instrument,
        statement: str = "all",
        period_type: str = "annual",
        consolidation: str = "consolidated",
        limit: int = 8,
        acting_user_email: str | None = None,
    ) -> StockFinancialStatementsResponse:
        now = datetime.now(UTC)
        market_code = MarketCode(instrument.market)
        default_std = "IND_AS" if instrument.market == "IN" else "US_GAAP"
        unit_label = (
            "INR in Crores (₹ Cr)" if instrument.currency == "INR" else "USD in Millions ($M)"
        )
        norm_period = "QUARTERLY" if period_type.strip().lower() == "quarterly" else "ANNUAL"
        norm_consol = (
            "STANDALONE" if consolidation.strip().lower() == "standalone" else "CONSOLIDATED"
        )
        norm_stmt = statement.strip().lower()

        if instrument.asset_class != "EQUITY":
            prov = FundamentalsProvenanceResponse(
                provider_key="sample",
                data_source=SAMPLE_FUNDAMENTALS_SOURCE,
                data_mode="UNAVAILABLE",
                is_sample=True,
                redistribution_scope="SAMPLE_ONLY",
                reporting_currency=instrument.currency,  # type: ignore[arg-type]
                accounting_standard=default_std,
                as_of=now,
                fetched_at=now,
                is_stale=False,
                stale_reason=(
                    "Financial statements are not applicable to market indices."
                ),
                disclaimer=SAMPLE_FUNDAMENTALS_DISCLAIMER,
            )
            return StockFinancialStatementsResponse(
                instrument_id=instrument.id,
                symbol=instrument.symbol,
                exchange=instrument.exchange,
                market=instrument.market,  # type: ignore[arg-type]
                currency=instrument.currency,  # type: ignore[arg-type]
                name=instrument.name,
                asset_class=instrument.asset_class,  # type: ignore[arg-type]
                is_applicable=False,
                inapplicable_reason=(
                    f"{instrument.name} is a market index ({instrument.asset_class}). "
                    "Income, Balance Sheet, and Cash Flow statements apply to individual equities."
                ),
                period_type=norm_period,  # type: ignore[arg-type]
                consolidation_type=norm_consol,  # type: ignore[arg-type]
                reporting_currency=instrument.currency,  # type: ignore[arg-type]
                display_unit_label=unit_label,
                accounting_standard=default_std,
                provenance=prov,
            )

        try:
            provider = self._registry.get_provider(
                market_code,
                acting_user_email=acting_user_email,
            )
        except ProviderUnavailableError as exc:
            prov = FundamentalsProvenanceResponse(
                provider_key=exc.provider_key,
                data_source=exc.provider_key,
                data_mode="UNAVAILABLE",
                is_sample=False,
                redistribution_scope="SAMPLE_ONLY",
                reporting_currency=instrument.currency,  # type: ignore[arg-type]
                accounting_standard=default_std,
                as_of=now,
                fetched_at=now,
                is_stale=True,
                stale_reason=exc.reason,
                disclaimer="Fundamentals provider is currently unavailable.",
            )
            return StockFinancialStatementsResponse(
                instrument_id=instrument.id,
                symbol=instrument.symbol,
                exchange=instrument.exchange,
                market=instrument.market,  # type: ignore[arg-type]
                currency=instrument.currency,  # type: ignore[arg-type]
                name=instrument.name,
                asset_class=instrument.asset_class,  # type: ignore[arg-type]
                is_applicable=True,
                inapplicable_reason=exc.reason,
                period_type=norm_period,  # type: ignore[arg-type]
                consolidation_type=norm_consol,  # type: ignore[arg-type]
                reporting_currency=instrument.currency,  # type: ignore[arg-type]
                display_unit_label=unit_label,
                accounting_standard=default_std,
                provenance=prov,
            )

        profile = await self._repo.get_profile(
            instrument_id=instrument.id,
            provider_key=provider.provider_key,
            is_sample=provider.is_sample,
        )
        avail_types, avail_consols = await self._repo.get_available_period_facets(
            instrument_id=instrument.id,
            provider_key=provider.provider_key,
            is_sample=provider.is_sample,
        )
        ttl = self._settings.FUNDAMENTALS_CACHE_TTL_SECONDS
        needs_sync = (
            profile is None
            or not avail_types
            or (provider.is_sample and "QUARTERLY" not in avail_types)
            or (now - profile.fetched_at).total_seconds() > ttl
        )
        sync_error: str | None = None
        if needs_sync:
            try:
                await self.sync_instrument(
                    instrument=instrument,
                    provider=provider,
                    acting_user_email=acting_user_email,
                )
                profile = await self._repo.get_profile(
                    instrument_id=instrument.id,
                    provider_key=provider.provider_key,
                    is_sample=provider.is_sample,
                )
                avail_types, avail_consols = await self._repo.get_available_period_facets(
                    instrument_id=instrument.id,
                    provider_key=provider.provider_key,
                    is_sample=provider.is_sample,
                )
            except (
                ProviderUnavailableError,
                ProviderCircuitOpenError,
                ProviderAuthExpiredError,
            ) as exc:
                sync_error = str(exc)

        # Fetch up to limit + 4 periods so YoY comparison works cleanly for quarterly views
        fetch_limit = min(20, max(limit, 1) + (4 if norm_period == "QUARTERLY" else 1))
        desc_periods = await self._repo.list_periods(
            instrument_id=instrument.id,
            provider_key=provider.provider_key,
            is_sample=provider.is_sample,
            period_type=norm_period,
            consolidation_type=norm_consol,
            limit=fetch_limit,
            include_lines=True,
        )
        # Chronological order (oldest -> newest)
        all_chrono = list(reversed(desc_periods))
        display_periods = all_chrono[-max(1, min(limit, 12)) :]

        age_seconds = (
            max(0, int((now - profile.fetched_at).total_seconds())) if profile is not None else 0
        )
        is_stale = bool(profile.is_stale) if profile is not None else False
        stale_reason = profile.stale_reason if profile is not None else None
        if sync_error is not None:
            is_stale = True
            stale_reason = f"Showing cached financial statements after refresh error: {sync_error}"

        prov = FundamentalsProvenanceResponse(
            provider_key=profile.provider_key if profile else provider.provider_key,
            data_source=profile.data_source if profile else provider.provider_name,
            data_mode=(
                profile.data_mode  # type: ignore[arg-type]
                if profile
                else ("SAMPLE" if provider.is_sample else "UNAVAILABLE")
            ),
            is_sample=profile.is_sample if profile else provider.is_sample,
            redistribution_scope=(
                profile.redistribution_scope  # type: ignore[arg-type]
                if profile
                else provider.redistribution_scope
            ),
            reporting_currency=instrument.currency,  # type: ignore[arg-type]
            accounting_standard=(
                profile.accounting_standard  # type: ignore[arg-type]
                if profile
                else default_std
            ),
            as_of=profile.as_of if profile else now,
            fetched_at=profile.fetched_at if profile else now,
            is_stale=is_stale,
            stale_reason=stale_reason,
            is_cached=not needs_sync,
            cache_age_seconds=age_seconds,
            disclaimer=(
                profile.disclaimer
                if profile
                else SAMPLE_FUNDAMENTALS_DISCLAIMER
            ),
        )

        if not display_periods:
            reason = (
                f"No {norm_period.lower()} {norm_consol.lower()} financial statements "
                f"are available for {instrument.symbol} from '{prov.provider_key}'."
            )
            return StockFinancialStatementsResponse(
                instrument_id=instrument.id,
                symbol=instrument.symbol,
                exchange=instrument.exchange,
                market=instrument.market,  # type: ignore[arg-type]
                currency=instrument.currency,  # type: ignore[arg-type]
                name=instrument.name,
                asset_class=instrument.asset_class,  # type: ignore[arg-type]
                is_applicable=True,
                inapplicable_reason=reason,
                period_type=norm_period,  # type: ignore[arg-type]
                consolidation_type=norm_consol,  # type: ignore[arg-type]
                available_period_types=avail_types,
                available_consolidations=avail_consols,
                reporting_currency=instrument.currency,  # type: ignore[arg-type]
                display_unit_label=unit_label,
                accounting_standard=prov.accounting_standard,
                provenance=prov,
            )

        period_cols = [
            FinancialStatementPeriodColumn(
                period_label=p.period_label,
                period_type=p.period_type,  # type: ignore[arg-type]
                consolidation_type=p.consolidation_type,  # type: ignore[arg-type]
                fiscal_year=p.fiscal_year,
                fiscal_quarter=p.fiscal_quarter,
                period_start_date=p.period_start_date,
                period_end_date=p.period_end_date,
                filing_date=p.filing_date,
                form_type=p.form_type,
                is_restated=bool(p.form_type and p.form_type.upper().endswith("/A")),
                source_accession_id=p.source_accession_id,
            )
            for p in display_periods
        ]

        # Build fast lookup maps across all_chrono for accurate YoY and QoQ calculations
        period_line_maps: dict[tuple[int, int], dict[str, tuple[Decimal | None, str | None]]] = {}
        for p in all_chrono:
            period_line_maps[(p.fiscal_year, p.fiscal_quarter)] = {
                ln.line_key: (ln.value, ln.source_tag) for ln in p.lines
            }

        def _pct_delta(curr: Decimal | None, prev: Decimal | None) -> Decimal | None:
            if curr is None or prev is None or prev <= Decimal("0"):
                return None
            return (((curr - prev) / prev) * Decimal("100")).quantize(Decimal("0.01"))

        def _build_rows(stmt_type: str) -> list[FinancialStatementRowResponse]:
            line_meta: dict[str, tuple[str, str, int, bool]] = {}
            for p in display_periods:
                for ln in p.lines:
                    if ln.statement_type != stmt_type:
                        continue
                    is_der = bool(ln.source_tag and ln.source_tag.startswith("derived:"))
                    if ln.line_key not in line_meta:
                        line_meta[ln.line_key] = (
                            ln.label,
                            ln.unit_type,
                            ln.display_order,
                            is_der,
                        )
            ordered_keys = sorted(line_meta.keys(), key=lambda k: (line_meta[k][2], k))
            rows: list[FinancialStatementRowResponse] = []
            for key in ordered_keys:
                label, unit_type, _order, is_der = line_meta[key]
                cells: list[FinancialPeriodCellResponse] = []
                for idx_in_all, p in enumerate(all_chrono):
                    if p not in display_periods:
                        continue
                    curr_val, curr_tag = period_line_maps[(p.fiscal_year, p.fiscal_quarter)].get(
                        key, (None, None)
                    )
                    # YoY: same quarter in previous fiscal year (quarter=0 for ANNUAL)
                    prior_yr_map = period_line_maps.get((p.fiscal_year - 1, p.fiscal_quarter))
                    prior_yr_val = prior_yr_map.get(key, (None, None))[0] if prior_yr_map else None
                    yoy = _pct_delta(curr_val, prior_yr_val)

                    qoq: Decimal | None = None
                    if norm_period == "QUARTERLY" and idx_in_all > 0:
                        prev_p = all_chrono[idx_in_all - 1]
                        prev_val = period_line_maps[
                            (prev_p.fiscal_year, prev_p.fiscal_quarter)
                        ].get(key, (None, None))[0]
                        qoq = _pct_delta(curr_val, prev_val)

                    cells.append(
                        FinancialPeriodCellResponse(
                            period_label=p.period_label,
                            value=curr_val,
                            yoy_change_pct=yoy,
                            qoq_change_pct=qoq,
                            source_tag=curr_tag,
                        )
                    )
                rows.append(
                    FinancialStatementRowResponse(
                        statement_type=stmt_type,  # type: ignore[arg-type]
                        line_key=key,
                        label=label,
                        unit_type=unit_type,  # type: ignore[arg-type]
                        is_derived=is_der,
                        values=cells,
                    )
                )
            return rows

        income_rows = _build_rows("INCOME") if norm_stmt in {"all", "income"} else []
        balance_rows = _build_rows("BALANCE_SHEET") if norm_stmt in {"all", "balance_sheet"} else []
        cashflow_rows = _build_rows("CASH_FLOW") if norm_stmt in {"all", "cash_flow"} else []

        analysis = self._compute_financial_analysis(
            display_periods=display_periods,
            all_chrono=all_chrono,
            period_line_maps=period_line_maps,
            norm_period=norm_period,
        )

        return StockFinancialStatementsResponse(
            instrument_id=instrument.id,
            symbol=instrument.symbol,
            exchange=instrument.exchange,
            market=instrument.market,  # type: ignore[arg-type]
            currency=instrument.currency,  # type: ignore[arg-type]
            name=instrument.name,
            asset_class=instrument.asset_class,  # type: ignore[arg-type]
            is_applicable=True,
            inapplicable_reason=None,
            period_type=norm_period,  # type: ignore[arg-type]
            consolidation_type=norm_consol,  # type: ignore[arg-type]
            available_period_types=avail_types,
            available_consolidations=avail_consols,
            reporting_currency=instrument.currency,  # type: ignore[arg-type]
            display_unit_label=unit_label,
            accounting_standard=prov.accounting_standard,
            periods=period_cols,
            income_statement=income_rows,
            balance_sheet=balance_rows,
            cash_flow=cashflow_rows,
            analysis=analysis,
            provenance=prov,
        )

    def _compute_financial_analysis(
        self,
        *,
        display_periods: list[FinancialReportingPeriod],
        all_chrono: list[FinancialReportingPeriod],
        period_line_maps: dict[tuple[int, int], dict[str, tuple[Decimal | None, str | None]]],
        norm_period: str,
    ) -> FinancialAnalysisSummaryResponse:
        q2 = Decimal("0.01")
        hundred = Decimal("100")
        zero = Decimal("0")
        notes: dict[str, str] = {}
        chart_series: list[FinancialChartPointResponse] = []

        profitable_count = 0
        pos_rev_growth = 0

        for idx, p in enumerate(display_periods):
            lmap = period_line_maps[(p.fiscal_year, p.fiscal_quarter)]

            def _get_val(
                key: str,
                _m: dict[str, tuple[Decimal | None, str | None]] = lmap,
            ) -> Decimal | None:
                return _m.get(key, (None, None))[0]

            rev = _get_val("revenue")
            gp = _get_val("gross_profit")
            op_inc = _get_val("operating_income")
            net_inc = _get_val("net_income")
            eps_d = _get_val("eps_diluted") or _get_val("eps_basic")
            assets = _get_val("total_assets")
            liab = _get_val("total_liabilities")
            equity = _get_val("total_equity")
            cash = _get_val("cash_and_equivalents")
            debt = _get_val("total_debt")
            ocf = _get_val("operating_cash_flow")
            fcf = _get_val("free_cash_flow")
            capex = _get_val("capital_expenditures")
            if fcf is None and ocf is not None and capex is not None:
                fcf = (ocf - abs(capex)).quantize(Decimal("0.0001"))

            if net_inc is not None and net_inc > zero:
                profitable_count += 1
            if idx > 0:
                prev_p = display_periods[idx - 1]
                prev_rev = period_line_maps[(prev_p.fiscal_year, prev_p.fiscal_quarter)].get(
                    "revenue", (None, None)
                )[0]
                if rev is not None and prev_rev is not None and rev > prev_rev:
                    pos_rev_growth += 1

            gm = (
                ((gp / rev) * hundred).quantize(q2)
                if gp is not None and rev is not None and rev > zero
                else None
            )
            om = (
                ((op_inc / rev) * hundred).quantize(q2)
                if op_inc is not None and rev is not None and rev > zero
                else None
            )
            nm = (
                ((net_inc / rev) * hundred).quantize(q2)
                if net_inc is not None and rev is not None and rev > zero
                else None
            )
            chart_series.append(
                FinancialChartPointResponse(
                    period_label=p.period_label,
                    period_end_date=p.period_end_date,
                    revenue=rev,
                    gross_profit=gp,
                    operating_income=op_inc,
                    net_income=net_inc,
                    eps_diluted=eps_d,
                    total_assets=assets,
                    total_liabilities=liab,
                    total_equity=equity,
                    cash_and_equivalents=cash,
                    total_debt=debt,
                    operating_cash_flow=ocf,
                    free_cash_flow=fcf,
                    gross_margin_pct=gm,
                    operating_margin_pct=om,
                    net_margin_pct=nm,
                )
            )

        latest = display_periods[-1]
        latest_map = period_line_maps[(latest.fiscal_year, latest.fiscal_quarter)]
        lval = lambda k: latest_map.get(k, (None, None))[0]  # noqa: E731
        latest_pt = chart_series[-1]

        # Annual revenue CAGR across available annual periods
        rev_cagr: Decimal | None = None
        if norm_period == "ANNUAL" and len(display_periods) >= 2:
            first_rev = chart_series[0].revenue
            last_rev = latest_pt.revenue
            years = display_periods[-1].fiscal_year - display_periods[0].fiscal_year
            if (
                first_rev is not None
                and last_rev is not None
                and first_rev > zero
                and last_rev > zero
                and years > 0
            ):
                ratio_float = float(last_rev / first_rev)
                rev_cagr = Decimal(str((ratio_float ** (1.0 / years) - 1.0) * 100.0)).quantize(q2)
        else:
            notes["revenue_cagr_pct"] = (
                "CAGR applies to multi-year annual views (2+ fiscal years)."
            )

        prior_yr_map = period_line_maps.get((latest.fiscal_year - 1, latest.fiscal_quarter))
        latest_rev_yoy: Decimal | None = None
        latest_ni_yoy: Decimal | None = None
        if prior_yr_map:
            pr = prior_yr_map.get("revenue", (None, None))[0]
            pni = prior_yr_map.get("net_income", (None, None))[0]
            if latest_pt.revenue is not None and pr is not None and pr > zero:
                latest_rev_yoy = (((latest_pt.revenue - pr) / pr) * hundred).quantize(q2)
            if latest_pt.net_income is not None and pni is not None and pni > zero:
                latest_ni_yoy = (((latest_pt.net_income - pni) / pni) * hundred).quantize(q2)

        latest_rev_qoq: Decimal | None = None
        if norm_period == "QUARTERLY" and len(all_chrono) >= 2:
            prev_q = all_chrono[-2]
            prev_q_rev = period_line_maps[(prev_q.fiscal_year, prev_q.fiscal_quarter)].get(
                "revenue", (None, None)
            )[0]
            if latest_pt.revenue is not None and prev_q_rev is not None and prev_q_rev > zero:
                latest_rev_qoq = (
                    ((latest_pt.revenue - prev_q_rev) / prev_q_rev) * hundred
                ).quantize(q2)

        ca = lval("current_assets")
        cl = lval("current_liabilities")
        curr_ratio = (
            (ca / cl).quantize(q2) if ca is not None and cl is not None and cl > zero else None
        )
        if curr_ratio is None:
            notes["current_ratio"] = "N/A: Current assets or current liabilities not reported."

        debt = lval("total_debt")
        equity = lval("total_equity")
        cash = lval("cash_and_equivalents")
        dte = (
            (debt / equity).quantize(q2)
            if debt is not None and equity is not None and equity > zero
            else None
        )
        net_debt = (
            (debt - cash).quantize(Decimal("0.0001"))
            if debt is not None and cash is not None
            else None
        )
        cash_to_debt = (
            (cash / debt).quantize(q2)
            if cash is not None and debt is not None and debt > zero
            else None
        )

        fcf_margin = (
            ((latest_pt.free_cash_flow / latest_pt.revenue) * hundred).quantize(q2)
            if latest_pt.free_cash_flow is not None
            and latest_pt.revenue is not None
            and latest_pt.revenue > zero
            else None
        )
        ocf_to_ni = (
            (latest_pt.operating_cash_flow / latest_pt.net_income).quantize(q2)
            if latest_pt.operating_cash_flow is not None
            and latest_pt.net_income is not None
            and latest_pt.net_income > zero
            else None
        )

        return FinancialAnalysisSummaryResponse(
            revenue_cagr_pct=rev_cagr,
            latest_revenue_yoy_pct=latest_rev_yoy,
            latest_revenue_qoq_pct=latest_rev_qoq,
            latest_net_income_yoy_pct=latest_ni_yoy,
            latest_gross_margin_pct=latest_pt.gross_margin_pct,
            latest_operating_margin_pct=latest_pt.operating_margin_pct,
            latest_net_margin_pct=latest_pt.net_margin_pct,
            latest_current_ratio=curr_ratio,
            latest_debt_to_equity=dte,
            latest_net_debt=net_debt,
            latest_cash_to_debt=cash_to_debt,
            latest_fcf_margin_pct=fcf_margin,
            latest_ocf_to_net_income=ocf_to_ni,
            profitable_periods_count=profitable_count,
            total_periods_evaluated=len(display_periods),
            positive_revenue_growth_periods=pos_rev_growth,
            analysis_notes=notes,
            chart_series=chart_series,
        )

    async def get_providers_health(
        self,
        *,
        acting_user_email: str | None = None,
    ) -> list[FundamentalsProviderHealthResponse]:
        reports = await self._registry.get_health_reports(acting_user_email=acting_user_email)
        return [
            FundamentalsProviderHealthResponse(
                provider_key=r.provider_key,
                provider_name=r.provider_name,
                market=r.market.value,  # type: ignore[arg-type]
                status=r.status,
                data_mode=r.data_mode,
                redistribution_scope=r.redistribution_scope,
                last_success_at=r.last_success_at,
                last_error_message=r.last_error_message,
            )
            for r in reports
        ]

    async def trigger_owner_sync(
        self,
        *,
        provider_key: str,
        instrument: Instrument,
        acting_user_email: str,
    ) -> FundamentalsSyncResponse:
        if not self._registry.is_personal_owner(acting_user_email):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Fundamentals provider sync is restricted to the configured owner.",
            )
        market_code = MarketCode(instrument.market)
        provider = self._registry.get_provider(market_code, acting_user_email=acting_user_email)
        if provider.provider_key != provider_key:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Requested provider '{provider_key}' is not active for market "
                    f"'{instrument.market}' (active: '{provider.provider_key}')."
                ),
            )
        return await self.sync_instrument(
            instrument=instrument,
            provider=provider,
            acting_user_email=acting_user_email,
        )


async def seed_sample_fundamentals(db: AsyncSession, app_settings: Settings) -> int:
    """Idempotently seed sample company profiles, annual periods, and snapshots for equities."""
    equities = (
        await db.execute(
            select(Instrument).where(
                Instrument.is_active.is_(True),
                Instrument.asset_class == "EQUITY",
            )
        )
    ).scalars().all()

    # Use an isolated local MarketDataEngine so DB seeding never warms global quote caches.
    isolated_engine = MarketDataEngine(app_settings)
    service = FundamentalsService(db, app_settings, engine=isolated_engine)
    sample_provider = SampleFundamentalsProvider()
    seeded_count = 0
    for inst in equities:
        existing = await FundamentalsRepository(db).get_profile(
            instrument_id=inst.id,
            provider_key="sample",
            is_sample=True,
        )
        avail_types, _ = await FundamentalsRepository(db).get_available_period_facets(
            instrument_id=inst.id,
            provider_key="sample",
            is_sample=True,
        )
        if existing is not None and "QUARTERLY" in avail_types:
            continue
        res = await service.sync_instrument(
            instrument=inst,
            provider=sample_provider,
            commit=False,
            skip_quote_cache=True,
        )
        if res.profile_synced:
            seeded_count += 1
    return seeded_count
