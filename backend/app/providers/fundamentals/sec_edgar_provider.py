from __future__ import annotations

import logging
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.markets import MarketCode
from app.models.market import Instrument
from app.models.market_data_ops import InstrumentProviderMapping
from app.providers.base import ProviderUnavailableError
from app.providers.engine import MarketDataEngine, get_market_data_engine
from app.providers.fundamentals.base import (
    CompanyProfileData,
    FundamentalsBundle,
    FundamentalSnapshotData,
    FundamentalsProvenance,
    FundamentalsProviderHealth,
    LineUnitType,
    ReportingPeriodData,
    StatementLineData,
    StatementType,
)
from app.providers.fundamentals.ratios import (
    compute_fundamental_snapshot,
    to_finite_decimal,
    validate_periods,
    validate_profile_data,
)
from app.providers.rate_limiter import ProviderRateLimitError, execute_with_resilience
from app.services.provider_mapping_service import SEC_EDGAR_PROVIDER_KEY

logger = logging.getLogger(__name__)

SEC_EDGAR_DATA_SOURCE = "sec_edgar_xbrl_api"
SEC_EDGAR_DISCLAIMER = (
    "U.S. SEC EDGAR official XBRL filing data (public domain). Derived ratios combine reported "
    "filings with verified reference prices; missing XBRL concepts are shown as N/A."
)

# Ordered US-GAAP concept fallbacks per canonical statement line.
# Missing concepts remain None (never coerced to 0).
_XBRL_LINE_MAPPINGS: tuple[
    tuple[StatementType, str, str, LineUnitType, int, str, tuple[str, ...]], ...
] = (
    (
        "INCOME",
        "revenue",
        "Revenue",
        "CURRENCY",
        10,
        "USD",
        (
            "RevenueFromContractWithCustomerExcludingAssessedTax",
            "RevenueFromContractWithCustomerIncludingAssessedTax",
            "Revenues",
            "SalesRevenueNet",
        ),
    ),
    (
        "INCOME",
        "cost_of_revenue",
        "Cost of Revenue",
        "CURRENCY",
        15,
        "USD",
        ("CostOfGoodsAndServicesSold", "CostOfRevenue", "CostOfGoodsSold"),
    ),
    ("INCOME", "gross_profit", "Gross Profit", "CURRENCY", 20, "USD", ("GrossProfit",)),
    (
        "INCOME",
        "operating_expenses",
        "Operating Expenses",
        "CURRENCY",
        25,
        "USD",
        ("OperatingExpenses", "CostsAndExpenses"),
    ),
    (
        "INCOME",
        "operating_income",
        "Operating Income (EBIT)",
        "CURRENCY",
        30,
        "USD",
        ("OperatingIncomeLoss",),
    ),
    (
        "INCOME",
        "net_income",
        "Net Income",
        "CURRENCY",
        40,
        "USD",
        ("NetIncomeLoss", "ProfitLoss"),
    ),
    (
        "INCOME",
        "eps_basic",
        "Basic EPS",
        "PER_SHARE",
        50,
        "USD/shares",
        ("EarningsPerShareBasic",),
    ),
    (
        "INCOME",
        "eps_diluted",
        "Diluted EPS",
        "PER_SHARE",
        60,
        "USD/shares",
        ("EarningsPerShareDiluted",),
    ),
    ("BALANCE_SHEET", "total_assets", "Total Assets", "CURRENCY", 10, "USD", ("Assets",)),
    (
        "BALANCE_SHEET",
        "current_assets",
        "Current Assets",
        "CURRENCY",
        20,
        "USD",
        ("AssetsCurrent",),
    ),
    (
        "BALANCE_SHEET",
        "non_current_assets",
        "Non-Current Assets",
        "CURRENCY",
        25,
        "USD",
        ("AssetsNoncurrent",),
    ),
    (
        "BALANCE_SHEET",
        "cash_and_equivalents",
        "Cash & Equivalents",
        "CURRENCY",
        30,
        "USD",
        ("CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsAndShortTermInvestments"),
    ),
    (
        "BALANCE_SHEET",
        "total_liabilities",
        "Total Liabilities",
        "CURRENCY",
        40,
        "USD",
        ("Liabilities",),
    ),
    (
        "BALANCE_SHEET",
        "current_liabilities",
        "Current Liabilities",
        "CURRENCY",
        50,
        "USD",
        ("LiabilitiesCurrent",),
    ),
    (
        "BALANCE_SHEET",
        "non_current_liabilities",
        "Non-Current Liabilities",
        "CURRENCY",
        55,
        "USD",
        ("LiabilitiesNoncurrent",),
    ),
    (
        "BALANCE_SHEET",
        "total_debt",
        "Total Debt",
        "CURRENCY",
        60,
        "USD",
        (
            "LongTermDebtAndCapitalLeaseObligations",
            "LongTermDebtNoncurrent",
            "LongTermDebt",
        ),
    ),
    (
        "BALANCE_SHEET",
        "total_equity",
        "Total Shareholders' Equity",
        "CURRENCY",
        70,
        "USD",
        (
            "StockholdersEquity",
            "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
        ),
    ),
    (
        "CASH_FLOW",
        "operating_cash_flow",
        "Operating Cash Flow",
        "CURRENCY",
        10,
        "USD",
        ("NetCashProvidedByUsedInOperatingActivities",),
    ),
    (
        "CASH_FLOW",
        "investing_cash_flow",
        "Investing Cash Flow",
        "CURRENCY",
        15,
        "USD",
        ("NetCashProvidedByUsedInInvestingActivities",),
    ),
    (
        "CASH_FLOW",
        "financing_cash_flow",
        "Financing Cash Flow",
        "CURRENCY",
        18,
        "USD",
        ("NetCashProvidedByUsedInFinancingActivities",),
    ),
    (
        "CASH_FLOW",
        "capital_expenditures",
        "Capital Expenditures",
        "CURRENCY",
        20,
        "USD",
        ("PaymentsToAcquirePropertyPlantAndEquipment",),
    ),
    (
        "CASH_FLOW",
        "dividends_paid",
        "Cash Dividends Paid",
        "CURRENCY",
        30,
        "USD",
        ("PaymentsOfDividendsCommonStock", "PaymentsOfDividends"),
    ),
)

_DURATION_LINE_KEYS = frozenset(
    {
        "revenue",
        "cost_of_revenue",
        "gross_profit",
        "operating_expenses",
        "operating_income",
        "net_income",
        "eps_basic",
        "eps_diluted",
        "operating_cash_flow",
        "investing_cash_flow",
        "financing_cash_flow",
        "capital_expenditures",
        "dividends_paid",
    }
)


def _parse_iso_date(raw: Any) -> date | None:
    if not raw or not isinstance(raw, str):
        return None
    try:
        return date.fromisoformat(raw[:10])
    except ValueError:
        return None


def _is_valid_sec_user_agent(ua: str | None) -> bool:
    if not ua:
        return False
    cleaned = ua.strip()
    # SEC Fair Access Policy requires an app/org identifier AND a contact email address.
    return len(cleaned) >= 8 and "@" in cleaned and " " in cleaned


class SecEdgarFundamentalsProvider:
    """Official U.S. SEC EDGAR Submissions + XBRL Company Facts adapter (Public Domain)."""

    provider_key = SEC_EDGAR_PROVIDER_KEY
    provider_name = "U.S. SEC EDGAR (XBRL Company Facts)"
    supported_markets = frozenset({MarketCode.US})
    redistribution_scope = "PUBLIC_DOMAIN"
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
        self._transport = transport

    def _require_headers(self) -> dict[str, str]:
        ua = self._settings.SEC_EDGAR_USER_AGENT
        if not _is_valid_sec_user_agent(ua):
            raise ProviderUnavailableError(
                self.provider_key,
                "SEC_EDGAR_USER_AGENT must be configured with an application name and contact "
                "email (e.g. 'TRADEWISE/1.0 (contact@example.com)') per SEC Fair Access Policy.",
            )
        return {
            "User-Agent": ua.strip(),  # type: ignore[union-attr]
            "Accept": "application/json",
            "Accept-Encoding": "gzip, deflate",
        }

    async def _get_json(self, url: str) -> dict[str, Any]:
        headers = self._require_headers()

        async def _call() -> dict[str, Any]:
            async with httpx.AsyncClient(
                transport=self._transport,
                timeout=httpx.Timeout(20.0),
                headers=headers,
            ) as client:
                resp = await client.get(url)
            if resp.status_code == 429:
                raise ProviderRateLimitError(self.provider_key, "SEC EDGAR HTTP 429 rate limited.")
            if resp.status_code == 403:
                raise ProviderUnavailableError(
                    self.provider_key,
                    "SEC EDGAR returned HTTP 403 (verify SEC_EDGAR_USER_AGENT and <=10 req/s).",
                )
            if resp.status_code == 404:
                raise ProviderUnavailableError(
                    self.provider_key,
                    f"SEC EDGAR resource not found: {url}",
                )
            if resp.status_code >= 400:
                raise ProviderUnavailableError(
                    self.provider_key,
                    f"SEC EDGAR HTTP {resp.status_code} error.",
                )
            payload = resp.json()
            if not isinstance(payload, dict):
                raise ProviderUnavailableError(self.provider_key, "Malformed SEC EDGAR JSON.")
            return payload

        return await execute_with_resilience(
            provider_key=self.provider_key,
            operation=_call,
            rate_limiter=self._engine.get_rate_limiter(self.provider_key),
            circuit_breaker=self._engine.get_circuit_breaker(self.provider_key),
            retry_policy=self._engine.retry_policy,
        )

    async def resolve_cik(self, instrument: Instrument) -> str | None:
        """Resolve 10-digit SEC CIK from DB mapping first, falling back to SEC company_tickers."""
        stmt = select(InstrumentProviderMapping).where(
            InstrumentProviderMapping.instrument_id == instrument.id,
            InstrumentProviderMapping.provider_key == self.provider_key,
            InstrumentProviderMapping.is_active.is_(True),
        )
        mapping = (await self._db.execute(stmt)).scalar_one_or_none()
        if mapping and mapping.provider_token:
            digits = "".join(ch for ch in mapping.provider_token if ch.isdigit())
            if digits:
                return digits.zfill(10)

        # Official fallback lookup against SEC company_tickers.json
        tickers_payload = await self._get_json(self._settings.SEC_EDGAR_TICKERS_URL)
        target = instrument.symbol.strip().upper()
        for entry in tickers_payload.values():
            if not isinstance(entry, dict):
                continue
            if str(entry.get("ticker", "")).strip().upper() == target:
                raw_cik = str(entry.get("cik_str", "")).strip()
                digits = "".join(ch for ch in raw_cik if ch.isdigit())
                if digits:
                    return digits.zfill(10)
        return None

    async def fetch_fundamentals(
        self,
        *,
        instrument: Instrument,
        reference_price: Decimal | None = None,
        reference_price_as_of: datetime | None = None,
        reference_price_currency: str | None = None,
        reference_price_is_stale: bool = False,
    ) -> FundamentalsBundle:
        if instrument.market != "US" or instrument.currency != "USD":
            raise ProviderUnavailableError(
                self.provider_key,
                f"SEC EDGAR supports US/USD issuers only "
                f"(got {instrument.market}/{instrument.currency}).",
            )

        now = datetime.now(UTC)
        if instrument.asset_class != "EQUITY":
            prov = FundamentalsProvenance(
                provider_key=self.provider_key,
                data_source=SEC_EDGAR_DATA_SOURCE,
                data_mode="UNAVAILABLE",
                is_sample=False,
                redistribution_scope="PUBLIC_DOMAIN",
                reporting_currency="USD",
                accounting_standard="US_GAAP",
                as_of=now,
                fetched_at=now,
                stale_reason="SEC EDGAR fundamentals are not applicable to market indices.",
                disclaimer=SEC_EDGAR_DISCLAIMER,
            )
            return FundamentalsBundle(profile=None, periods=(), snapshots=(), provenance=prov)

        cik10 = await self.resolve_cik(instrument)
        if not cik10:
            raise ProviderUnavailableError(
                self.provider_key,
                f"Could not resolve SEC CIK for US symbol '{instrument.symbol}'.",
            )

        base = self._settings.SEC_EDGAR_BASE_URL.rstrip("/")
        submissions = await self._get_json(f"{base}/submissions/CIK{cik10}.json")
        companyfacts = await self._get_json(f"{base}/api/xbrl/companyfacts/CIK{cik10}.json")

        return self._parse_sec_payloads(
            instrument=instrument,
            cik10=cik10,
            submissions=submissions,
            companyfacts=companyfacts,
            reference_price=reference_price,
            reference_price_as_of=reference_price_as_of,
            reference_price_currency=reference_price_currency,
            reference_price_is_stale=reference_price_is_stale,
            now=now,
        )

    def _parse_sec_payloads(
        self,
        *,
        instrument: Instrument,
        cik10: str,
        submissions: dict[str, Any],
        companyfacts: dict[str, Any],
        reference_price: Decimal | None,
        reference_price_as_of: datetime | None,
        reference_price_currency: str | None,
        reference_price_is_stale: bool,
        now: datetime,
    ) -> FundamentalsBundle:
        facts_root = companyfacts.get("facts") or {}
        us_gaap = facts_root.get("us-gaap") or {}
        dei = facts_root.get("dei") or {}

        # Extract company profile metadata from SEC submissions
        sic_desc = submissions.get("sicDescription")
        fy_end_mmdd = str(submissions.get("fiscalYearEnd") or "")
        fy_end_month: int | None = None
        if len(fy_end_mmdd) == 4 and fy_end_mmdd[:2].isdigit():
            m = int(fy_end_mmdd[:2])
            if 1 <= m <= 12:
                fy_end_month = m

        business_addr = ((submissions.get("addresses") or {}).get("business") or {})
        city = str(business_addr.get("city") or "").strip()
        state = str(business_addr.get("stateOrCountry") or "").strip()
        headquarters = f"{city}, {state}" if (city and state) else (city or state or None)
        website = str(submissions.get("website") or "").strip() or None
        entity_name = str(submissions.get("name") or instrument.name).strip()
        description = (
            f"{entity_name} (SEC CIK {cik10}) — {sic_desc}."
            if sic_desc
            else None
        )

        shares_outstanding = self._extract_latest_shares(dei, us_gaap)

        # Extract Annual (10-K / 10-K/A) and Quarterly (10-Q / 10-Q/A) facts.
        # Amendments (/A) with newer filing dates automatically supersede prior filings.
        fact_tuple_type = tuple[
            Decimal, str, date, date | None, date | None, str | None, str
        ]
        by_fy: dict[int, dict[str, fact_tuple_type]] = {}
        by_fq: dict[tuple[int, int], dict[str, fact_tuple_type]] = {}

        for _stmt_type, line_key, _label, _unit_type, _order, xbrl_unit, tags in (
            _XBRL_LINE_MAPPINGS
        ):
            is_duration = line_key in _DURATION_LINE_KEYS
            for tag in tags:
                concept = us_gaap.get(tag)
                if not isinstance(concept, dict):
                    continue
                unit_entries = (concept.get("units") or {}).get(xbrl_unit)
                if not isinstance(unit_entries, list):
                    continue
                for item in unit_entries:
                    if not isinstance(item, dict):
                        continue
                    form = str(item.get("form") or "").upper()
                    is_annual_form = form in {"10-K", "10-K/A"}
                    is_quarterly_form = form in {"10-Q", "10-Q/A"}
                    if not (is_annual_form or is_quarterly_form):
                        continue
                    end_dt = _parse_iso_date(item.get("end"))
                    if end_dt is None:
                        continue
                    start_dt = _parse_iso_date(item.get("start"))
                    if is_duration:
                        if start_dt is None:
                            continue
                        days = (end_dt - start_dt).days
                        if is_annual_form and not (320 <= days <= 400):
                            continue
                        if is_quarterly_form and not (70 <= days <= 110):
                            continue
                    fy_raw = item.get("fy")
                    fy = int(fy_raw) if isinstance(fy_raw, int) else end_dt.year
                    if not (1950 <= fy <= 2100):
                        continue
                    val = to_finite_decimal(item.get("val"), field_name=f"us-gaap:{tag}")
                    if val is None:
                        continue
                    filed_dt = _parse_iso_date(item.get("filed"))
                    accn = str(item.get("accn") or "").strip() or None

                    if is_annual_form:
                        bucket = by_fy.setdefault(fy, {})
                    else:
                        fp_raw = str(item.get("fp") or "").upper()
                        q_map = {"Q1": 1, "Q2": 2, "Q3": 3, "Q4": 4}
                        q_num = q_map.get(fp_raw)
                        if q_num is None:
                            continue
                        bucket = by_fq.setdefault((fy, q_num), {})

                    existing = bucket.get(line_key)
                    # Keep highest-priority tag; within same tag, keep latest filing / amendment
                    if existing is None or (
                        existing[1] == f"us-gaap:{tag}"
                        and filed_dt is not None
                        and (
                            existing[4] is None
                            or filed_dt > existing[4]
                            or (filed_dt == existing[4] and form.endswith("/A"))
                        )
                    ):
                        bucket[line_key] = (
                            val,
                            f"us-gaap:{tag}",
                            end_dt,
                            start_dt,
                            filed_dt,
                            accn,
                            form,
                        )

        def _build_period_from_bucket(
            *,
            period_type: str,
            fy: int,
            fq: int,
            label_str: str,
            default_form: str,
            bucket: dict[str, Any],
        ) -> ReportingPeriodData:
            period_end = max(v[2] for v in bucket.values())
            starts = [v[3] for v in bucket.values() if v[3] is not None]
            period_start = min(starts) if starts else None
            filings = [v[4] for v in bucket.values() if v[4] is not None]
            filing_date = max(filings) if filings else None
            accns = [v[5] for v in bucket.values() if v[5]]
            accession = accns[0] if accns else None
            forms = [v[6] for v in bucket.values() if v[6]]
            resolved_form = (
                next((f for f in forms if f.endswith("/A")), None)
                or (forms[0] if forms else default_form)
            )

            lines: list[StatementLineData] = []
            for stmt_type, line_key, label, unit_type, order, _u, _tags in _XBRL_LINE_MAPPINGS:
                matched = bucket.get(line_key)
                lines.append(
                    StatementLineData(
                        statement_type=stmt_type,
                        line_key=line_key,
                        label=label,
                        value=matched[0] if matched is not None else None,
                        unit_type=unit_type,
                        display_order=order,
                        source_tag=matched[1] if matched is not None else None,
                    )
                )
            # Derive Free Cash Flow only if both OCF and CapEx are genuinely reported
            ocf_m = bucket.get("operating_cash_flow")
            capex_m = bucket.get("capital_expenditures")
            fcf_val = (
                (ocf_m[0] - abs(capex_m[0])).quantize(Decimal("0.0001"))
                if (ocf_m is not None and capex_m is not None)
                else None
            )
            lines.append(
                StatementLineData(
                    statement_type="CASH_FLOW",
                    line_key="free_cash_flow",
                    label="Free Cash Flow",
                    value=fcf_val,
                    unit_type="CURRENCY",
                    display_order=25,
                    source_tag="derived:ocf_minus_capex" if fcf_val is not None else None,
                )
            )

            as_of_dt = datetime(
                period_end.year, period_end.month, period_end.day, 21, 0, tzinfo=UTC
            )
            return ReportingPeriodData(
                period_type=period_type,  # type: ignore[arg-type]
                consolidation_type="CONSOLIDATED",
                fiscal_year=fy,
                fiscal_quarter=fq,
                period_label=label_str,
                period_start_date=period_start,
                period_end_date=period_end,
                filing_date=filing_date,
                form_type=resolved_form,
                reporting_currency="USD",
                native_unit_scale="UNITS",
                accounting_standard="US_GAAP",
                source_accession_id=accession,
                as_of=as_of_dt,
                lines=tuple(lines),
            )

        sorted_fys = sorted(by_fy.keys())[-5:]
        annual_periods_list: list[ReportingPeriodData] = []
        periods_list: list[ReportingPeriodData] = []
        latest_filing_dt: date | None = None

        for fy in sorted_fys:
            fy_bucket = by_fy[fy]
            if not fy_bucket:
                continue
            period_obj = _build_period_from_bucket(
                period_type="ANNUAL",
                fy=fy,
                fq=0,
                label_str=f"FY{fy}",
                default_form="10-K",
                bucket=fy_bucket,
            )
            if period_obj.filing_date and (
                latest_filing_dt is None or period_obj.filing_date > latest_filing_dt
            ):
                latest_filing_dt = period_obj.filing_date
            annual_periods_list.append(period_obj)
            periods_list.append(period_obj)

        for fy, q_num in sorted(by_fq.keys())[-12:]:
            fq_bucket = by_fq[(fy, q_num)]
            if not fq_bucket:
                continue
            period_obj = _build_period_from_bucket(
                period_type="QUARTERLY",
                fy=fy,
                fq=q_num,
                label_str=f"Q{q_num} FY{fy}",
                default_form="10-Q",
                bucket=fq_bucket,
            )
            if period_obj.filing_date and (
                latest_filing_dt is None or period_obj.filing_date > latest_filing_dt
            ):
                latest_filing_dt = period_obj.filing_date
            periods_list.append(period_obj)

        periods = tuple(periods_list)
        validate_periods(periods, expected_currency="USD")

        snapshots_list: list[FundamentalSnapshotData] = []
        for idx, period in enumerate(annual_periods_list):
            prior_period = annual_periods_list[idx - 1] if idx > 0 else None
            is_latest = idx == len(annual_periods_list) - 1
            snap = compute_fundamental_snapshot(
                latest_period=period,
                prior_year_period=prior_period,
                shares_outstanding=shares_outstanding,
                sector=instrument.sector,
                industry=str(sic_desc) if sic_desc else None,
                reference_price=reference_price if is_latest else None,
                reference_price_as_of=reference_price_as_of if is_latest else None,
                reference_price_currency=reference_price_currency if is_latest else None,
                reference_price_is_stale=reference_price_is_stale if is_latest else False,
                as_of_date=period.period_end_date,
                period_basis="FY",
            )
            snapshots_list.append(snap)

        as_of_dt = (
            datetime(
                latest_filing_dt.year,
                latest_filing_dt.month,
                latest_filing_dt.day,
                21,
                0,
                tzinfo=UTC,
            )
            if latest_filing_dt
            else now
        )
        provenance = FundamentalsProvenance(
            provider_key=self.provider_key,
            data_source=SEC_EDGAR_DATA_SOURCE,
            data_mode="OFFICIAL_FILING",
            is_sample=False,
            redistribution_scope="PUBLIC_DOMAIN",
            reporting_currency="USD",
            accounting_standard="US_GAAP",
            as_of=as_of_dt,
            fetched_at=now,
            is_stale=False,
            stale_reason=None,
            disclaimer=SEC_EDGAR_DISCLAIMER,
        )

        latest_mcap = snapshots_list[-1].market_cap if snapshots_list else None
        profile = CompanyProfileData(
            description=description,
            industry=str(sic_desc) if sic_desc else None,
            sub_industry=None,
            headquarters=headquarters,
            website_url=website,
            founded_year=None,
            employees=None,
            fiscal_year_end_month=fy_end_month,
            accounting_standard="US_GAAP",
            cik=cik10,
            reporting_currency="USD",
            shares_outstanding=shares_outstanding,
            market_cap=latest_mcap,
            provenance=provenance,
        )
        validate_profile_data(profile, expected_currency="USD")

        return FundamentalsBundle(
            profile=profile,
            periods=periods,
            snapshots=tuple(snapshots_list),
            provenance=provenance,
        )

    def _extract_latest_shares(
        self,
        dei: dict[str, Any],
        us_gaap: dict[str, Any],
    ) -> int | None:
        candidates = [
            (dei, "EntityCommonStockSharesOutstanding"),
            (us_gaap, "CommonStockSharesOutstanding"),
            (us_gaap, "WeightedAverageNumberOfDilutedSharesOutstanding"),
        ]
        for taxonomy, tag in candidates:
            concept = taxonomy.get(tag)
            if not isinstance(concept, dict):
                continue
            entries = (concept.get("units") or {}).get("shares")
            if not isinstance(entries, list) or not entries:
                continue
            valid = [
                e
                for e in entries
                if isinstance(e, dict) and e.get("val") is not None and e.get("end")
            ]
            if not valid:
                continue
            valid.sort(key=lambda e: (str(e.get("end", "")), str(e.get("filed", ""))))
            latest = valid[-1]
            val = to_finite_decimal(latest.get("val"), field_name=tag)
            if val is not None and val > Decimal("0"):
                return int(val)
        return None

    async def health_check(self, *, market: MarketCode) -> FundamentalsProviderHealth:
        if market != MarketCode.US:
            return FundamentalsProviderHealth(
                provider_key=self.provider_key,
                provider_name=self.provider_name,
                market=market,
                status="UNCONFIGURED",
                data_mode="UNAVAILABLE",
                redistribution_scope="PUBLIC_DOMAIN",
                last_error_message="SEC EDGAR covers US issuers only.",
            )
        if not _is_valid_sec_user_agent(self._settings.SEC_EDGAR_USER_AGENT):
            return FundamentalsProviderHealth(
                provider_key=self.provider_key,
                provider_name=self.provider_name,
                market=market,
                status="UNCONFIGURED",
                data_mode="UNAVAILABLE",
                redistribution_scope="PUBLIC_DOMAIN",
                last_error_message="SEC_EDGAR_USER_AGENT is not configured.",
            )
        return FundamentalsProviderHealth(
            provider_key=self.provider_key,
            provider_name=self.provider_name,
            market=market,
            status="HEALTHY",
            data_mode="OFFICIAL_FILING",
            redistribution_scope="PUBLIC_DOMAIN",
        )
