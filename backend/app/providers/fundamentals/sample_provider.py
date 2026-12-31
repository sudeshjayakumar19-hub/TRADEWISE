from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

from app.core.markets import MarketCode
from app.models.market import Instrument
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
    validate_periods,
    validate_profile_data,
)
from app.providers.fundamentals.sample_catalog import (
    SAMPLE_COMPANY_FUNDAMENTALS,
    SAMPLE_FUNDAMENTALS_AS_OF,
    SAMPLE_FUNDAMENTALS_DISCLAIMER,
    SAMPLE_FUNDAMENTALS_SOURCE,
)


class SampleFundamentalsProvider:
    """Explicitly labelled educational sample fundamentals provider (public default)."""

    provider_key = "sample"
    provider_name = "TRADEWISE Sample Fundamentals"
    supported_markets = frozenset({MarketCode.IN, MarketCode.US})
    redistribution_scope = "SAMPLE_ONLY"
    is_sample = True

    async def fetch_fundamentals(
        self,
        *,
        instrument: Instrument,
        reference_price: Decimal | None = None,
        reference_price_as_of: datetime | None = None,
        reference_price_currency: str | None = None,
        reference_price_is_stale: bool = False,
    ) -> FundamentalsBundle:
        now = datetime.now(UTC)
        currency = instrument.currency
        spec = SAMPLE_COMPANY_FUNDAMENTALS.get(instrument.symbol.upper())

        if (
            instrument.asset_class != "EQUITY"
            or spec is None
            or spec.market != instrument.market
            or spec.currency != currency
        ):
            provenance = FundamentalsProvenance(
                provider_key=self.provider_key,
                data_source=SAMPLE_FUNDAMENTALS_SOURCE,
                data_mode="UNAVAILABLE",
                is_sample=True,
                redistribution_scope="SAMPLE_ONLY",
                reporting_currency=currency,  # type: ignore[arg-type]
                accounting_standard="IND_AS" if instrument.market == "IN" else "US_GAAP",
                as_of=SAMPLE_FUNDAMENTALS_AS_OF,
                fetched_at=now,
                is_stale=False,
                stale_reason=(
                    "Company fundamentals are not applicable to market indices."
                    if instrument.asset_class == "INDEX"
                    else f"No sample fundamentals available for '{instrument.symbol}'."
                ),
                disclaimer=SAMPLE_FUNDAMENTALS_DISCLAIMER,
            )
            return FundamentalsBundle(
                profile=None,
                periods=(),
                snapshots=(),
                provenance=provenance,
            )

        provenance = FundamentalsProvenance(
            provider_key=self.provider_key,
            data_source=SAMPLE_FUNDAMENTALS_SOURCE,
            data_mode="SAMPLE",
            is_sample=True,
            redistribution_scope="SAMPLE_ONLY",
            reporting_currency=spec.currency,  # type: ignore[arg-type]
            accounting_standard=spec.accounting_standard,
            as_of=SAMPLE_FUNDAMENTALS_AS_OF,
            fetched_at=now,
            is_stale=False,
            stale_reason=None,
            disclaimer=SAMPLE_FUNDAMENTALS_DISCLAIMER,
        )

        # Build canonical normalized reporting periods:
        # - Annual Consolidated (FY2022..FY2025)
        # - Quarterly Consolidated (Q1..Q4 for latest 2 fiscal years -> 8 quarters)
        # - Annual Standalone (Ind-AS India equities only, demonstrating consolidation switching)
        periods_list: list[ReportingPeriodData] = []
        annual_consolidated: list[ReportingPeriodData] = []

        def _make_statement_lines(
            *,
            revenue: Decimal,
            gross_profit: Decimal | None,
            operating_income: Decimal,
            net_income: Decimal,
            eps_basic: Decimal,
            eps_diluted: Decimal,
            total_assets: Decimal,
            current_assets: Decimal | None,
            cash_and_equivalents: Decimal,
            total_liabilities: Decimal,
            current_liabilities: Decimal | None,
            total_debt: Decimal,
            total_equity: Decimal,
            operating_cash_flow: Decimal,
            capital_expenditures: Decimal | None,
            dividends_paid: Decimal | None,
        ) -> tuple[StatementLineData, ...]:
            q4 = Decimal("0.0001")
            cost_of_revenue = (
                (revenue - gross_profit).quantize(q4) if gross_profit is not None else None
            )
            operating_expenses = (
                (gross_profit - operating_income).quantize(q4)
                if gross_profit is not None
                else None
            )
            non_current_assets = (
                (total_assets - current_assets).quantize(q4)
                if current_assets is not None
                else None
            )
            non_current_liabilities = (
                (total_liabilities - current_liabilities).quantize(q4)
                if current_liabilities is not None
                else None
            )
            investing_cf = (
                (-abs(capital_expenditures) * Decimal("1.15")).quantize(q4)
                if capital_expenditures is not None
                else (-abs(operating_cash_flow) * Decimal("0.18")).quantize(q4)
            )
            financing_cf = (
                (-abs(dividends_paid) - abs(operating_cash_flow) * Decimal("0.08")).quantize(q4)
                if dividends_paid is not None
                else (-abs(operating_cash_flow) * Decimal("0.12")).quantize(q4)
            )
            free_cf = (
                (operating_cash_flow - abs(capital_expenditures)).quantize(q4)
                if capital_expenditures is not None
                else None
            )
            return (
                StatementLineData(
                    "INCOME", "revenue", "Revenue", revenue, "CURRENCY", 10, "sample:revenue"
                ),
                StatementLineData(
                    "INCOME",
                    "cost_of_revenue",
                    "Cost of Revenue",
                    cost_of_revenue,
                    "CURRENCY",
                    15,
                    "derived:revenue_minus_gross_profit" if cost_of_revenue is not None else None,
                ),
                StatementLineData(
                    "INCOME",
                    "gross_profit",
                    "Gross Profit",
                    gross_profit,
                    "CURRENCY",
                    20,
                    "sample:gross_profit" if gross_profit is not None else None,
                ),
                StatementLineData(
                    "INCOME",
                    "operating_expenses",
                    "Operating Expenses",
                    operating_expenses,
                    "CURRENCY",
                    25,
                    "derived:gross_profit_minus_ebit" if operating_expenses is not None else None,
                ),
                StatementLineData(
                    "INCOME",
                    "operating_income",
                    "Operating Income (EBIT)",
                    operating_income,
                    "CURRENCY",
                    30,
                    "sample:operating_income",
                ),
                StatementLineData(
                    "INCOME",
                    "net_income",
                    "Net Income",
                    net_income,
                    "CURRENCY",
                    40,
                    "sample:net_income",
                ),
                StatementLineData(
                    "INCOME",
                    "eps_basic",
                    "Basic EPS",
                    eps_basic,
                    "PER_SHARE",
                    50,
                    "sample:eps_basic",
                ),
                StatementLineData(
                    "INCOME",
                    "eps_diluted",
                    "Diluted EPS",
                    eps_diluted,
                    "PER_SHARE",
                    60,
                    "sample:eps_diluted",
                ),
                StatementLineData(
                    "BALANCE_SHEET",
                    "total_assets",
                    "Total Assets",
                    total_assets,
                    "CURRENCY",
                    10,
                    "sample:total_assets",
                ),
                StatementLineData(
                    "BALANCE_SHEET",
                    "current_assets",
                    "Current Assets",
                    current_assets,
                    "CURRENCY",
                    20,
                    "sample:current_assets" if current_assets is not None else None,
                ),
                StatementLineData(
                    "BALANCE_SHEET",
                    "non_current_assets",
                    "Non-Current Assets",
                    non_current_assets,
                    "CURRENCY",
                    25,
                    "derived:assets_minus_current" if non_current_assets is not None else None,
                ),
                StatementLineData(
                    "BALANCE_SHEET",
                    "cash_and_equivalents",
                    "Cash & Equivalents",
                    cash_and_equivalents,
                    "CURRENCY",
                    30,
                    "sample:cash",
                ),
                StatementLineData(
                    "BALANCE_SHEET",
                    "total_liabilities",
                    "Total Liabilities",
                    total_liabilities,
                    "CURRENCY",
                    40,
                    "sample:total_liabilities",
                ),
                StatementLineData(
                    "BALANCE_SHEET",
                    "current_liabilities",
                    "Current Liabilities",
                    current_liabilities,
                    "CURRENCY",
                    50,
                    "sample:current_liabilities" if current_liabilities is not None else None,
                ),
                StatementLineData(
                    "BALANCE_SHEET",
                    "non_current_liabilities",
                    "Non-Current Liabilities",
                    non_current_liabilities,
                    "CURRENCY",
                    55,
                    (
                        "derived:liabilities_minus_current"
                        if non_current_liabilities is not None
                        else None
                    ),
                ),
                StatementLineData(
                    "BALANCE_SHEET",
                    "total_debt",
                    "Total Debt",
                    total_debt,
                    "CURRENCY",
                    60,
                    "sample:total_debt",
                ),
                StatementLineData(
                    "BALANCE_SHEET",
                    "total_equity",
                    "Total Shareholders' Equity",
                    total_equity,
                    "CURRENCY",
                    70,
                    "sample:total_equity",
                ),
                StatementLineData(
                    "CASH_FLOW",
                    "operating_cash_flow",
                    "Operating Cash Flow",
                    operating_cash_flow,
                    "CURRENCY",
                    10,
                    "sample:operating_cash_flow",
                ),
                StatementLineData(
                    "CASH_FLOW",
                    "investing_cash_flow",
                    "Investing Cash Flow",
                    investing_cf,
                    "CURRENCY",
                    15,
                    "sample:investing_cash_flow",
                ),
                StatementLineData(
                    "CASH_FLOW",
                    "financing_cash_flow",
                    "Financing Cash Flow",
                    financing_cf,
                    "CURRENCY",
                    18,
                    "sample:financing_cash_flow",
                ),
                StatementLineData(
                    "CASH_FLOW",
                    "capital_expenditures",
                    "Capital Expenditures",
                    capital_expenditures,
                    "CURRENCY",
                    20,
                    "sample:capex" if capital_expenditures is not None else None,
                ),
                StatementLineData(
                    "CASH_FLOW",
                    "free_cash_flow",
                    "Free Cash Flow",
                    free_cf,
                    "CURRENCY",
                    25,
                    "derived:ocf_minus_capex" if free_cf is not None else None,
                ),
                StatementLineData(
                    "CASH_FLOW",
                    "dividends_paid",
                    "Cash Dividends Paid",
                    dividends_paid,
                    "CURRENCY",
                    30,
                    "sample:dividends_paid" if dividends_paid is not None else None,
                ),
            )

        for annual in spec.annual_periods:
            lines = _make_statement_lines(
                revenue=annual.revenue,
                gross_profit=annual.gross_profit,
                operating_income=annual.operating_income,
                net_income=annual.net_income,
                eps_basic=annual.eps_basic,
                eps_diluted=annual.eps_diluted,
                total_assets=annual.total_assets,
                current_assets=annual.current_assets,
                cash_and_equivalents=annual.cash_and_equivalents,
                total_liabilities=annual.total_liabilities,
                current_liabilities=annual.current_liabilities,
                total_debt=annual.total_debt,
                total_equity=annual.total_equity,
                operating_cash_flow=annual.operating_cash_flow,
                capital_expenditures=annual.capital_expenditures,
                dividends_paid=annual.dividends_paid,
            )
            start_year = (
                annual.fiscal_year - 1
                if spec.fiscal_year_end_month < 12
                else annual.fiscal_year
            )
            start_month = (spec.fiscal_year_end_month % 12) + 1
            ann_period = ReportingPeriodData(
                period_type="ANNUAL",
                consolidation_type="CONSOLIDATED",
                fiscal_year=annual.fiscal_year,
                fiscal_quarter=0,
                period_label=f"FY{annual.fiscal_year}",
                period_start_date=date(start_year, start_month, 1),
                period_end_date=annual.period_end_date,
                filing_date=annual.filing_date,
                form_type="SAMPLE_FY",
                reporting_currency=spec.currency,  # type: ignore[arg-type]
                native_unit_scale=spec.native_unit_scale,
                accounting_standard=spec.accounting_standard,
                source_accession_id=f"SAMPLE-{spec.symbol}-FY{annual.fiscal_year}",
                as_of=SAMPLE_FUNDAMENTALS_AS_OF,
                lines=lines,
            )
            annual_consolidated.append(ann_period)
            periods_list.append(ann_period)

            # Ind-AS Indian equities also report Standalone filings alongside Consolidated
            if spec.accounting_standard == "IND_AS":
                sa_factor = Decimal("0.84")
                q4 = Decimal("0.0001")
                sa_lines = _make_statement_lines(
                    revenue=(annual.revenue * sa_factor).quantize(q4),
                    gross_profit=(
                        (annual.gross_profit * sa_factor).quantize(q4)
                        if annual.gross_profit is not None
                        else None
                    ),
                    operating_income=(annual.operating_income * sa_factor).quantize(q4),
                    net_income=(annual.net_income * sa_factor).quantize(q4),
                    eps_basic=(annual.eps_basic * sa_factor).quantize(Decimal("0.01")),
                    eps_diluted=(annual.eps_diluted * sa_factor).quantize(Decimal("0.01")),
                    total_assets=(annual.total_assets * Decimal("0.86")).quantize(q4),
                    current_assets=(
                        (annual.current_assets * Decimal("0.86")).quantize(q4)
                        if annual.current_assets is not None
                        else None
                    ),
                    cash_and_equivalents=(
                        annual.cash_and_equivalents * Decimal("0.85")
                    ).quantize(q4),
                    total_liabilities=(annual.total_liabilities * Decimal("0.86")).quantize(q4),
                    current_liabilities=(
                        (annual.current_liabilities * Decimal("0.86")).quantize(q4)
                        if annual.current_liabilities is not None
                        else None
                    ),
                    total_debt=(annual.total_debt * Decimal("0.85")).quantize(q4),
                    total_equity=(annual.total_equity * Decimal("0.86")).quantize(q4),
                    operating_cash_flow=(annual.operating_cash_flow * sa_factor).quantize(q4),
                    capital_expenditures=(
                        (annual.capital_expenditures * sa_factor).quantize(q4)
                        if annual.capital_expenditures is not None
                        else None
                    ),
                    dividends_paid=annual.dividends_paid,
                )
                periods_list.append(
                    ReportingPeriodData(
                        period_type="ANNUAL",
                        consolidation_type="STANDALONE",
                        fiscal_year=annual.fiscal_year,
                        fiscal_quarter=0,
                        period_label=f"FY{annual.fiscal_year}",
                        period_start_date=date(start_year, start_month, 1),
                        period_end_date=annual.period_end_date,
                        filing_date=annual.filing_date,
                        form_type="SAMPLE_FY_SA",
                        reporting_currency=spec.currency,  # type: ignore[arg-type]
                        native_unit_scale=spec.native_unit_scale,
                        accounting_standard=spec.accounting_standard,
                        source_accession_id=f"SAMPLE-{spec.symbol}-FY{annual.fiscal_year}-SA",
                        as_of=SAMPLE_FUNDAMENTALS_AS_OF,
                        lines=sa_lines,
                    )
                )

        # Generate 8 deterministic Quarterly Consolidated periods (latest 2 fiscal years)
        q_weights = (Decimal("0.23"), Decimal("0.25"), Decimal("0.25"), Decimal("0.27"))
        bs_steps = (Decimal("0.94"), Decimal("0.96"), Decimal("0.98"), Decimal("1.00"))
        for annual in spec.annual_periods[-2:]:
            q4 = Decimal("0.0001")
            fy_start_year = (
                annual.fiscal_year - 1
                if spec.fiscal_year_end_month < 12
                else annual.fiscal_year
            )
            fy_start_month = (spec.fiscal_year_end_month % 12) + 1
            for q_idx in range(4):
                w = q_weights[q_idx]
                bs_w = bs_steps[q_idx]
                q_num = q_idx + 1
                m_offset = fy_start_month - 1 + q_idx * 3
                qs_year = fy_start_year + (m_offset // 12)
                qs_month = (m_offset % 12) + 1
                qe_offset = m_offset + 2
                qe_year = fy_start_year + (qe_offset // 12)
                qe_month = (qe_offset % 12) + 1
                # Safe month-end day
                if qe_month in {1, 3, 5, 7, 8, 10, 12}:
                    qe_day = 31
                elif qe_month in {4, 6, 9, 11}:
                    qe_day = 30
                else:
                    qe_day = 28
                q_end = annual.period_end_date if q_num == 4 else date(qe_year, qe_month, qe_day)
                q_filing_month = (qe_month % 12) + 1
                q_filing_year = qe_year + (1 if q_filing_month == 1 else 0)
                q_filing = (
                    annual.filing_date
                    if q_num == 4
                    else date(q_filing_year, q_filing_month, 20)
                )
                q_lines = _make_statement_lines(
                    revenue=(annual.revenue * w).quantize(q4),
                    gross_profit=(
                        (annual.gross_profit * w).quantize(q4)
                        if annual.gross_profit is not None
                        else None
                    ),
                    operating_income=(annual.operating_income * w).quantize(q4),
                    net_income=(annual.net_income * w).quantize(q4),
                    eps_basic=(annual.eps_basic * w).quantize(Decimal("0.01")),
                    eps_diluted=(annual.eps_diluted * w).quantize(Decimal("0.01")),
                    total_assets=(annual.total_assets * bs_w).quantize(q4),
                    current_assets=(
                        (annual.current_assets * bs_w).quantize(q4)
                        if annual.current_assets is not None
                        else None
                    ),
                    cash_and_equivalents=(annual.cash_and_equivalents * bs_w).quantize(q4),
                    total_liabilities=(annual.total_liabilities * bs_w).quantize(q4),
                    current_liabilities=(
                        (annual.current_liabilities * bs_w).quantize(q4)
                        if annual.current_liabilities is not None
                        else None
                    ),
                    total_debt=(annual.total_debt * bs_w).quantize(q4),
                    total_equity=(annual.total_equity * bs_w).quantize(q4),
                    operating_cash_flow=(annual.operating_cash_flow * w).quantize(q4),
                    capital_expenditures=(
                        (annual.capital_expenditures * w).quantize(q4)
                        if annual.capital_expenditures is not None
                        else None
                    ),
                    dividends_paid=(
                        (annual.dividends_paid * w).quantize(q4)
                        if annual.dividends_paid is not None
                        else None
                    ),
                )
                periods_list.append(
                    ReportingPeriodData(
                        period_type="QUARTERLY",
                        consolidation_type="CONSOLIDATED",
                        fiscal_year=annual.fiscal_year,
                        fiscal_quarter=q_num,
                        period_label=f"Q{q_num} FY{annual.fiscal_year}",
                        period_start_date=date(qs_year, qs_month, 1),
                        period_end_date=q_end,
                        filing_date=q_filing,
                        form_type="SAMPLE_Q",
                        reporting_currency=spec.currency,  # type: ignore[arg-type]
                        native_unit_scale=spec.native_unit_scale,
                        accounting_standard=spec.accounting_standard,
                        source_accession_id=f"SAMPLE-{spec.symbol}-FY{annual.fiscal_year}-Q{q_num}",
                        as_of=SAMPLE_FUNDAMENTALS_AS_OF,
                        lines=q_lines,
                    )
                )

        periods = tuple(periods_list)
        validate_periods(periods, expected_currency=currency)

        # Compute deterministic annual consolidated fundamental snapshots (FY2022..FY2025)
        snapshots_list: list[FundamentalSnapshotData] = []
        for idx, period in enumerate(annual_consolidated):
            prior_period = annual_consolidated[idx - 1] if idx > 0 else None
            is_latest = idx == len(annual_consolidated) - 1
            snap = compute_fundamental_snapshot(
                latest_period=period,
                prior_year_period=prior_period,
                shares_outstanding=spec.shares_outstanding,
                sector=instrument.sector,
                industry=spec.industry,
                reference_price=reference_price if is_latest else None,
                reference_price_as_of=reference_price_as_of if is_latest else None,
                reference_price_currency=reference_price_currency if is_latest else None,
                reference_price_is_stale=reference_price_is_stale if is_latest else False,
                as_of_date=period.period_end_date,
                period_basis="FY",
            )
            snapshots_list.append(snap)

        latest_mcap = snapshots_list[-1].market_cap if snapshots_list else None
        profile = CompanyProfileData(
            description=spec.description,
            industry=spec.industry,
            sub_industry=spec.sub_industry,
            headquarters=spec.headquarters,
            website_url=spec.website_url,
            founded_year=spec.founded_year,
            employees=spec.employees,
            fiscal_year_end_month=spec.fiscal_year_end_month,
            accounting_standard=spec.accounting_standard,
            cik=spec.cik,
            reporting_currency=spec.currency,  # type: ignore[arg-type]
            shares_outstanding=spec.shares_outstanding,
            market_cap=latest_mcap,
            provenance=provenance,
        )
        validate_profile_data(profile, expected_currency=currency)

        return FundamentalsBundle(
            profile=profile,
            periods=periods,
            snapshots=tuple(snapshots_list),
            provenance=provenance,
        )

    async def health_check(self, *, market: MarketCode) -> FundamentalsProviderHealth:
        return FundamentalsProviderHealth(
            provider_key=self.provider_key,
            provider_name=self.provider_name,
            market=market,
            status="SAMPLE_ONLY",
            data_mode="SAMPLE",
            redistribution_scope="SAMPLE_ONLY",
            last_success_at=SAMPLE_FUNDAMENTALS_AS_OF,
            last_error_message=None,
        )
