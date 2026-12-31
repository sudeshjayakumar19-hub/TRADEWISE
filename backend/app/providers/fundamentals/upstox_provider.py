from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.markets import MarketCode
from app.models.market import Instrument
from app.providers.base import ProviderUnavailableError
from app.providers.credentials import UPSTOX_PROVIDER_KEY, ProviderCredentialManager
from app.providers.engine import MarketDataEngine, get_market_data_engine
from app.providers.fundamentals.base import (
    CompanyProfileData,
    FundamentalsBundle,
    FundamentalSnapshotData,
    FundamentalsProvenance,
    FundamentalsProviderHealth,
    ReportingPeriodData,
    StatementLineData,
)
from app.providers.fundamentals.ratios import (
    compute_fundamental_snapshot,
    to_finite_decimal,
    validate_periods,
    validate_profile_data,
)
from app.providers.rate_limiter import (
    ProviderAuthExpiredError,
    ProviderRateLimitError,
    execute_with_resilience,
)

UPSTOX_FUNDAMENTALS_PROVIDER_KEY = "upstox_personal_fundamentals"
UPSTOX_FUNDAMENTALS_SOURCE = "upstox_v2_fundamentals_personal"
UPSTOX_FUNDAMENTALS_DISCLAIMER = (
    "Upstox API v2 personal-account India fundamentals (owner-only testing; INR Crores scaled "
    "to exact base INR). Strictly non-redistributable; never exposed to other users."
)

_CRORE = Decimal("10000000")


def _extract_fy_from_period(label: str) -> int | None:
    digits = "".join(ch for ch in label if ch.isdigit())
    if len(digits) >= 4:
        year = int(digits[-4:])
        if 1950 <= year <= 2100:
            return year
    if len(digits) == 2:
        return 2000 + int(digits)
    return None


class UpstoxPersonalFundamentalsProvider:
    """Owner-only India fundamentals adapter using documented Upstox API v2 endpoints."""

    provider_key = UPSTOX_FUNDAMENTALS_PROVIDER_KEY
    provider_name = "Upstox India Fundamentals (Personal Owner Only)"
    supported_markets = frozenset({MarketCode.IN})
    redistribution_scope = "PERSONAL_ONLY"
    is_sample = False

    def __init__(
        self,
        db: AsyncSession,
        app_settings: Settings,
        *,
        engine: MarketDataEngine | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._db = db
        self._settings = app_settings
        self._engine = engine or get_market_data_engine(app_settings)
        self._credentials = ProviderCredentialManager(db, app_settings)
        self._transport = transport

    async def _get_upstox_json(
        self,
        path: str,
        *,
        params: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        decrypted = await self._credentials.get_valid_oauth_token(UPSTOX_PROVIDER_KEY)
        token = decrypted.access_token
        base = self._settings.UPSTOX_BASE_URL.rstrip("/")
        url = f"{base}{path}"
        headers = {
            "Accept": "application/json",
            "Authorization": f"Bearer {token}",
        }

        async def _call() -> dict[str, Any]:
            async with httpx.AsyncClient(
                transport=self._transport,
                timeout=httpx.Timeout(15.0),
                headers=headers,
            ) as client:
                resp = await client.get(url, params=params)
            if resp.status_code == 401:
                raise ProviderAuthExpiredError(
                    self.provider_key,
                    "Upstox rejected the OAuth token (HTTP 401).",
                )
            if resp.status_code == 429:
                raise ProviderRateLimitError(self.provider_key, "Upstox HTTP 429 rate limited.")
            if resp.status_code >= 400:
                raise ProviderUnavailableError(
                    self.provider_key,
                    f"Upstox fundamentals HTTP {resp.status_code} for {path}.",
                )
            payload = resp.json()
            if not isinstance(payload, dict):
                raise ProviderUnavailableError(self.provider_key, "Malformed Upstox JSON payload.")
            return payload

        return await execute_with_resilience(
            provider_key=UPSTOX_PROVIDER_KEY,
            operation=_call,
            rate_limiter=self._engine.get_rate_limiter(UPSTOX_PROVIDER_KEY),
            circuit_breaker=self._engine.get_circuit_breaker(UPSTOX_PROVIDER_KEY),
            retry_policy=self._engine.retry_policy,
        )

    async def fetch_fundamentals(
        self,
        *,
        instrument: Instrument,
        reference_price: Decimal | None = None,
        reference_price_as_of: datetime | None = None,
        reference_price_currency: str | None = None,
        reference_price_is_stale: bool = False,
    ) -> FundamentalsBundle:
        if instrument.market != "IN" or instrument.currency != "INR":
            raise ProviderUnavailableError(
                self.provider_key,
                f"Upstox fundamentals supports IN/INR only "
                f"(got {instrument.market}/{instrument.currency}).",
            )
        now = datetime.now(UTC)
        if instrument.asset_class != "EQUITY" or not instrument.isin:
            prov = FundamentalsProvenance(
                provider_key=self.provider_key,
                data_source=UPSTOX_FUNDAMENTALS_SOURCE,
                data_mode="UNAVAILABLE",
                is_sample=False,
                redistribution_scope="PERSONAL_ONLY",
                reporting_currency="INR",
                accounting_standard="IND_AS",
                as_of=now,
                fetched_at=now,
                stale_reason=(
                    "Company fundamentals are not applicable to market indices."
                    if instrument.asset_class == "INDEX"
                    else f"Verified ISIN required for Upstox fundamentals on '{instrument.symbol}'."
                ),
                disclaimer=UPSTOX_FUNDAMENTALS_DISCLAIMER,
            )
            return FundamentalsBundle(profile=None, periods=(), snapshots=(), provenance=prov)

        isin = instrument.isin.strip().upper()
        profile_payload = await self._get_upstox_json(f"/v2/fundamentals/{isin}/profile")
        income_payload = await self._get_upstox_json(
            f"/v2/fundamentals/{isin}/income-statement",
            params={"type": "consolidated", "time_period": "yearly", "fs": "true"},
        )

        # Optional balance-sheet / cash-flow endpoints: degrade gracefully if unavailable for issuer
        balance_payload: dict[str, Any] = {}
        cashflow_payload: dict[str, Any] = {}
        try:
            balance_payload = await self._get_upstox_json(
                f"/v2/fundamentals/{isin}/balance-sheet",
                params={"type": "consolidated", "time_period": "yearly", "fs": "true"},
            )
        except ProviderUnavailableError:
            balance_payload = {}
        try:
            cashflow_payload = await self._get_upstox_json(
                f"/v2/fundamentals/{isin}/cash-flow",
                params={"type": "consolidated", "time_period": "yearly", "fs": "true"},
            )
        except ProviderUnavailableError:
            cashflow_payload = {}

        profile_data = profile_payload.get("data") or profile_payload
        description = str(profile_data.get("company_profile") or "").strip() or None
        sector_label = str(profile_data.get("sector") or "").strip() or None

        by_fy: dict[int, dict[str, Decimal | None]] = {}

        def _ingest_series(
            payload: dict[str, Any],
            mapping: dict[str, str],
            *,
            scale: Decimal = _CRORE,
        ) -> None:
            data = payload.get("data") or payload
            if not isinstance(data, dict):
                return
            for source_key, canonical_key in mapping.items():
                entries = data.get(source_key)
                if not isinstance(entries, list):
                    continue
                for row in entries:
                    if not isinstance(row, dict):
                        continue
                    fy = _extract_fy_from_period(str(row.get("period") or row.get("year") or ""))
                    if fy is None:
                        continue
                    raw_val = row.get("value")
                    if raw_val is None:
                        continue
                    dec = to_finite_decimal(raw_val, field_name=source_key)
                    if dec is not None:
                        by_fy.setdefault(fy, {})[canonical_key] = dec * scale

        _ingest_series(
            income_payload,
            {
                "revenue": "revenue",
                "operating_profit": "operating_income",
                "net_profit": "net_income",
            },
            scale=_CRORE,
        )
        _ingest_series(income_payload, {"eps": "eps_basic"}, scale=Decimal("1"))
        _ingest_series(
            balance_payload,
            {
                "total_assets": "total_assets",
                "total_liabilities": "total_liabilities",
                "current_liabilities": "current_liabilities",
                "total_debt": "total_debt",
                "total_equity": "total_equity",
            },
            scale=_CRORE,
        )
        _ingest_series(
            cashflow_payload,
            {
                "operating_cash_flow": "operating_cash_flow",
                "capital_expenditure": "capital_expenditures",
                "dividends_paid": "dividends_paid",
            },
            scale=_CRORE,
        )

        periods_list: list[ReportingPeriodData] = []
        for fy in sorted(by_fy.keys())[-5:]:
            vals = by_fy[fy]
            lines = (
                StatementLineData(
                    "INCOME",
                    "revenue",
                    "Revenue",
                    vals.get("revenue"),
                    "CURRENCY",
                    10,
                    "upstox:revenue",
                ),
                StatementLineData(
                    "INCOME",
                    "operating_income",
                    "Operating Profit",
                    vals.get("operating_income"),
                    "CURRENCY",
                    30,
                    "upstox:operating_profit",
                ),
                StatementLineData(
                    "INCOME",
                    "net_income",
                    "Net Profit",
                    vals.get("net_income"),
                    "CURRENCY",
                    40,
                    "upstox:net_profit",
                ),
                StatementLineData(
                    "INCOME",
                    "eps_basic",
                    "Basic EPS",
                    vals.get("eps_basic"),
                    "PER_SHARE",
                    50,
                    "upstox:eps",
                ),
                StatementLineData(
                    "BALANCE_SHEET",
                    "total_assets",
                    "Total Assets",
                    vals.get("total_assets"),
                    "CURRENCY",
                    10,
                    "upstox:total_assets",
                ),
                StatementLineData(
                    "BALANCE_SHEET",
                    "total_liabilities",
                    "Total Liabilities",
                    vals.get("total_liabilities"),
                    "CURRENCY",
                    40,
                    "upstox:total_liabilities",
                ),
                StatementLineData(
                    "BALANCE_SHEET",
                    "current_liabilities",
                    "Current Liabilities",
                    vals.get("current_liabilities"),
                    "CURRENCY",
                    50,
                    "upstox:current_liabilities",
                ),
                StatementLineData(
                    "BALANCE_SHEET",
                    "total_debt",
                    "Total Debt",
                    vals.get("total_debt"),
                    "CURRENCY",
                    60,
                    "upstox:total_debt",
                ),
                StatementLineData(
                    "BALANCE_SHEET",
                    "total_equity",
                    "Total Equity",
                    vals.get("total_equity"),
                    "CURRENCY",
                    70,
                    "upstox:total_equity",
                ),
                StatementLineData(
                    "CASH_FLOW",
                    "operating_cash_flow",
                    "Operating Cash Flow",
                    vals.get("operating_cash_flow"),
                    "CURRENCY",
                    10,
                    "upstox:operating_cash_flow",
                ),
                StatementLineData(
                    "CASH_FLOW",
                    "capital_expenditures",
                    "Capital Expenditures",
                    vals.get("capital_expenditures"),
                    "CURRENCY",
                    20,
                    "upstox:capital_expenditure",
                ),
                StatementLineData(
                    "CASH_FLOW",
                    "dividends_paid",
                    "Dividends Paid",
                    vals.get("dividends_paid"),
                    "CURRENCY",
                    30,
                    "upstox:dividends_paid",
                ),
            )
            end_dt = date(fy, 3, 31)
            periods_list.append(
                ReportingPeriodData(
                    period_type="ANNUAL",
                    consolidation_type="CONSOLIDATED",
                    fiscal_year=fy,
                    fiscal_quarter=0,
                    period_label=f"FY{fy}",
                    period_start_date=date(fy - 1, 4, 1),
                    period_end_date=end_dt,
                    filing_date=None,
                    form_type="IND_AS_FY",
                    reporting_currency="INR",
                    native_unit_scale="CRORES",
                    accounting_standard="IND_AS",
                    source_accession_id=None,
                    as_of=datetime(fy, 3, 31, 10, 0, tzinfo=UTC),
                    lines=lines,
                )
            )

        periods = tuple(periods_list)
        validate_periods(periods, expected_currency="INR")

        snapshots_list: list[FundamentalSnapshotData] = []
        for idx, period in enumerate(periods):
            prior_period = periods[idx - 1] if idx > 0 else None
            is_latest = idx == len(periods) - 1
            snapshots_list.append(
                compute_fundamental_snapshot(
                    latest_period=period,
                    prior_year_period=prior_period,
                    shares_outstanding=None,
                    sector=instrument.sector,
                    industry=sector_label,
                    reference_price=reference_price if is_latest else None,
                    reference_price_as_of=reference_price_as_of if is_latest else None,
                    reference_price_currency=reference_price_currency if is_latest else None,
                    reference_price_is_stale=reference_price_is_stale if is_latest else False,
                    as_of_date=period.period_end_date,
                    period_basis="FY",
                )
            )

        provenance = FundamentalsProvenance(
            provider_key=self.provider_key,
            data_source=UPSTOX_FUNDAMENTALS_SOURCE,
            data_mode="EOD",
            is_sample=False,
            redistribution_scope="PERSONAL_ONLY",
            reporting_currency="INR",
            accounting_standard="IND_AS",
            as_of=now,
            fetched_at=now,
            is_stale=False,
            stale_reason=None,
            disclaimer=UPSTOX_FUNDAMENTALS_DISCLAIMER,
        )

        # Upstox profile API does not guarantee HQ/website/shares; missing fields remain None.
        profile = CompanyProfileData(
            description=description,
            industry=sector_label or instrument.sector,
            sub_industry=None,
            headquarters=None,
            website_url=None,
            founded_year=None,
            employees=None,
            fiscal_year_end_month=3,
            accounting_standard="IND_AS",
            cik=None,
            reporting_currency="INR",
            shares_outstanding=None,
            market_cap=None,
            provenance=provenance,
        )
        validate_profile_data(profile, expected_currency="INR")

        return FundamentalsBundle(
            profile=profile,
            periods=periods,
            snapshots=tuple(snapshots_list),
            provenance=provenance,
        )

    async def health_check(self, *, market: MarketCode) -> FundamentalsProviderHealth:
        if market != MarketCode.IN:
            return FundamentalsProviderHealth(
                provider_key=self.provider_key,
                provider_name=self.provider_name,
                market=market,
                status="UNCONFIGURED",
                data_mode="UNAVAILABLE",
                redistribution_scope="PERSONAL_ONLY",
                last_error_message="Upstox fundamentals covers India (IN) only.",
            )
        try:
            await self._credentials.get_valid_oauth_token(UPSTOX_PROVIDER_KEY)
        except ProviderAuthExpiredError:
            return FundamentalsProviderHealth(
                provider_key=self.provider_key,
                provider_name=self.provider_name,
                market=market,
                status="TOKEN_EXPIRED",
                data_mode="UNAVAILABLE",
                redistribution_scope="PERSONAL_ONLY",
                last_error_message="Upstox OAuth token missing or expired.",
            )
        return FundamentalsProviderHealth(
            provider_key=self.provider_key,
            provider_name=self.provider_name,
            market=market,
            status="HEALTHY",
            data_mode="EOD",
            redistribution_scope="PERSONAL_ONLY",
        )
