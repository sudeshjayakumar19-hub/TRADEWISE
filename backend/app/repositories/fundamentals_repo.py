from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.fundamentals import (
    CompanyProfile,
    FinancialReportingPeriod,
    FinancialStatementLine,
    FundamentalMetricSnapshot,
)
from app.providers.fundamentals.base import (
    CompanyProfileData,
    FundamentalSnapshotData,
    ReportingPeriodData,
)


class FundamentalsRepository:
    """Idempotent repository for company profiles, reporting periods, and metric snapshots."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_profile(
        self,
        *,
        instrument_id: uuid.UUID,
        provider_key: str,
        is_sample: bool,
    ) -> CompanyProfile | None:
        stmt = select(CompanyProfile).where(
            CompanyProfile.instrument_id == instrument_id,
            CompanyProfile.provider_key == provider_key,
            CompanyProfile.is_sample.is_(is_sample),
        )
        return (await self._db.execute(stmt)).scalar_one_or_none()

    async def upsert_profile(
        self,
        *,
        instrument_id: uuid.UUID,
        data: CompanyProfileData,
    ) -> CompanyProfile:
        prov = data.provenance
        existing = await self.get_profile(
            instrument_id=instrument_id,
            provider_key=prov.provider_key,
            is_sample=prov.is_sample,
        )
        if existing is None:
            existing = CompanyProfile(
                instrument_id=instrument_id,
                provider_key=prov.provider_key,
                data_source=prov.data_source,
                data_mode=prov.data_mode,
                is_sample=prov.is_sample,
                redistribution_scope=prov.redistribution_scope,
                description=data.description,
                industry=data.industry,
                sub_industry=data.sub_industry,
                headquarters=data.headquarters,
                website_url=data.website_url,
                founded_year=data.founded_year,
                employees=data.employees,
                fiscal_year_end_month=data.fiscal_year_end_month,
                accounting_standard=data.accounting_standard,
                cik=data.cik,
                reporting_currency=data.reporting_currency,
                shares_outstanding=data.shares_outstanding,
                market_cap=data.market_cap,
                as_of=prov.as_of,
                fetched_at=prov.fetched_at,
                is_stale=prov.is_stale,
                stale_reason=prov.stale_reason,
                disclaimer=prov.disclaimer,
            )
            self._db.add(existing)
        else:
            existing.data_source = prov.data_source
            existing.data_mode = prov.data_mode
            existing.redistribution_scope = prov.redistribution_scope
            existing.description = data.description
            existing.industry = data.industry
            existing.sub_industry = data.sub_industry
            existing.headquarters = data.headquarters
            existing.website_url = data.website_url
            existing.founded_year = data.founded_year
            existing.employees = data.employees
            existing.fiscal_year_end_month = data.fiscal_year_end_month
            existing.accounting_standard = data.accounting_standard
            existing.cik = data.cik
            existing.reporting_currency = data.reporting_currency
            existing.shares_outstanding = data.shares_outstanding
            existing.market_cap = data.market_cap
            existing.as_of = prov.as_of
            existing.fetched_at = prov.fetched_at
            existing.is_stale = prov.is_stale
            existing.stale_reason = prov.stale_reason
            existing.disclaimer = prov.disclaimer

        await self._db.flush()
        return existing

    async def upsert_period_with_lines(
        self,
        *,
        instrument_id: uuid.UUID,
        provider_key: str,
        data_source: str,
        is_sample: bool,
        data: ReportingPeriodData,
        fetched_at: datetime,
    ) -> FinancialReportingPeriod:
        stmt = (
            select(FinancialReportingPeriod)
            .where(
                FinancialReportingPeriod.instrument_id == instrument_id,
                FinancialReportingPeriod.provider_key == provider_key,
                FinancialReportingPeriod.is_sample.is_(is_sample),
                FinancialReportingPeriod.period_type == data.period_type,
                FinancialReportingPeriod.consolidation_type == data.consolidation_type,
                FinancialReportingPeriod.fiscal_year == data.fiscal_year,
                FinancialReportingPeriod.fiscal_quarter == data.fiscal_quarter,
            )
            .options(selectinload(FinancialReportingPeriod.lines))
        )
        period = (await self._db.execute(stmt)).scalar_one_or_none()
        if period is None:
            period = FinancialReportingPeriod(
                instrument_id=instrument_id,
                provider_key=provider_key,
                data_source=data_source,
                is_sample=is_sample,
                period_type=data.period_type,
                consolidation_type=data.consolidation_type,
                fiscal_year=data.fiscal_year,
                fiscal_quarter=data.fiscal_quarter,
                period_label=data.period_label,
                period_start_date=data.period_start_date,
                period_end_date=data.period_end_date,
                filing_date=data.filing_date,
                form_type=data.form_type,
                reporting_currency=data.reporting_currency,
                native_unit_scale=data.native_unit_scale,
                accounting_standard=data.accounting_standard,
                source_accession_id=data.source_accession_id,
                as_of=data.as_of,
                fetched_at=fetched_at,
            )
            self._db.add(period)
            await self._db.flush()
            existing_lines: dict[tuple[str, str], FinancialStatementLine] = {}
        else:
            period.data_source = data_source
            period.period_label = data.period_label
            period.period_start_date = data.period_start_date
            period.period_end_date = data.period_end_date
            period.filing_date = data.filing_date
            period.form_type = data.form_type
            period.reporting_currency = data.reporting_currency
            period.native_unit_scale = data.native_unit_scale
            period.accounting_standard = data.accounting_standard
            period.source_accession_id = data.source_accession_id
            period.as_of = data.as_of
            period.fetched_at = fetched_at
            existing_lines = {
                (line.statement_type, line.line_key): line for line in period.lines
            }

        for item in data.lines:
            key = (item.statement_type, item.line_key)
            existing_line = existing_lines.get(key)
            if existing_line is None:
                self._db.add(
                    FinancialStatementLine(
                        period_id=period.id,
                        statement_type=item.statement_type,
                        line_key=item.line_key,
                        label=item.label,
                        value=item.value,
                        unit_type=item.unit_type,
                        display_order=item.display_order,
                        source_tag=item.source_tag,
                    )
                )
            else:
                existing_line.label = item.label
                existing_line.value = item.value
                existing_line.unit_type = item.unit_type
                existing_line.display_order = item.display_order
                existing_line.source_tag = item.source_tag

        await self._db.flush()
        return period

    async def upsert_snapshot(
        self,
        *,
        instrument_id: uuid.UUID,
        provider_key: str,
        data_source: str,
        is_sample: bool,
        data: FundamentalSnapshotData,
    ) -> FundamentalMetricSnapshot:
        stmt = select(FundamentalMetricSnapshot).where(
            FundamentalMetricSnapshot.instrument_id == instrument_id,
            FundamentalMetricSnapshot.provider_key == provider_key,
            FundamentalMetricSnapshot.is_sample.is_(is_sample),
            FundamentalMetricSnapshot.as_of_date == data.as_of_date,
            FundamentalMetricSnapshot.period_basis == data.period_basis,
        )
        snap = (await self._db.execute(stmt)).scalar_one_or_none()
        reported_json = json.dumps(list(data.reported_fields))
        notes_json = json.dumps(data.metric_notes)
        fetched_at = data.fetched_at or datetime.now(UTC)

        if snap is None:
            snap = FundamentalMetricSnapshot(
                instrument_id=instrument_id,
                provider_key=provider_key,
                data_source=data_source,
                is_sample=is_sample,
                currency=data.currency,
                as_of_date=data.as_of_date,
                period_basis=data.period_basis,
                market_cap=data.market_cap,
                revenue_ttm=data.revenue_ttm,
                revenue_growth_yoy_pct=data.revenue_growth_yoy_pct,
                gross_profit_ttm=data.gross_profit_ttm,
                operating_income_ttm=data.operating_income_ttm,
                net_income_ttm=data.net_income_ttm,
                gross_margin_pct=data.gross_margin_pct,
                operating_margin_pct=data.operating_margin_pct,
                net_margin_pct=data.net_margin_pct,
                eps_basic_ttm=data.eps_basic_ttm,
                eps_diluted_ttm=data.eps_diluted_ttm,
                pe_ratio=data.pe_ratio,
                pb_ratio=data.pb_ratio,
                roe_pct=data.roe_pct,
                roce_pct=data.roce_pct,
                debt_to_equity=data.debt_to_equity,
                operating_cash_flow_ttm=data.operating_cash_flow_ttm,
                free_cash_flow_ttm=data.free_cash_flow_ttm,
                dividend_yield_pct=data.dividend_yield_pct,
                price_used=data.price_used,
                price_as_of=data.price_as_of,
                is_derived=data.is_derived,
                reported_fields_json=reported_json,
                metric_notes_json=notes_json,
                is_stale=data.is_stale,
                stale_reason=data.stale_reason,
                fetched_at=fetched_at,
            )
            self._db.add(snap)
        else:
            snap.data_source = data_source
            snap.currency = data.currency
            snap.market_cap = data.market_cap
            snap.revenue_ttm = data.revenue_ttm
            snap.revenue_growth_yoy_pct = data.revenue_growth_yoy_pct
            snap.gross_profit_ttm = data.gross_profit_ttm
            snap.operating_income_ttm = data.operating_income_ttm
            snap.net_income_ttm = data.net_income_ttm
            snap.gross_margin_pct = data.gross_margin_pct
            snap.operating_margin_pct = data.operating_margin_pct
            snap.net_margin_pct = data.net_margin_pct
            snap.eps_basic_ttm = data.eps_basic_ttm
            snap.eps_diluted_ttm = data.eps_diluted_ttm
            snap.pe_ratio = data.pe_ratio
            snap.pb_ratio = data.pb_ratio
            snap.roe_pct = data.roe_pct
            snap.roce_pct = data.roce_pct
            snap.debt_to_equity = data.debt_to_equity
            snap.operating_cash_flow_ttm = data.operating_cash_flow_ttm
            snap.free_cash_flow_ttm = data.free_cash_flow_ttm
            snap.dividend_yield_pct = data.dividend_yield_pct
            snap.price_used = data.price_used
            snap.price_as_of = data.price_as_of
            snap.is_derived = data.is_derived
            snap.reported_fields_json = reported_json
            snap.metric_notes_json = notes_json
            snap.is_stale = data.is_stale
            snap.stale_reason = data.stale_reason
            snap.fetched_at = fetched_at

        await self._db.flush()
        return snap

    async def list_snapshots(
        self,
        *,
        instrument_id: uuid.UUID,
        provider_key: str,
        is_sample: bool,
        limit: int = 10,
    ) -> list[FundamentalMetricSnapshot]:
        stmt = (
            select(FundamentalMetricSnapshot)
            .where(
                FundamentalMetricSnapshot.instrument_id == instrument_id,
                FundamentalMetricSnapshot.provider_key == provider_key,
                FundamentalMetricSnapshot.is_sample.is_(is_sample),
            )
            .order_by(FundamentalMetricSnapshot.as_of_date.desc())
            .limit(limit)
        )
        return list((await self._db.execute(stmt)).scalars().all())

    async def list_periods(
        self,
        *,
        instrument_id: uuid.UUID,
        provider_key: str,
        is_sample: bool,
        period_type: str = "ANNUAL",
        consolidation_type: str | None = None,
        limit: int = 10,
        include_lines: bool = False,
    ) -> list[FinancialReportingPeriod]:
        stmt = select(FinancialReportingPeriod).where(
            FinancialReportingPeriod.instrument_id == instrument_id,
            FinancialReportingPeriod.provider_key == provider_key,
            FinancialReportingPeriod.is_sample.is_(is_sample),
            FinancialReportingPeriod.period_type == period_type,
        )
        if consolidation_type is not None:
            stmt = stmt.where(FinancialReportingPeriod.consolidation_type == consolidation_type)
        if include_lines:
            stmt = stmt.options(selectinload(FinancialReportingPeriod.lines))
        stmt = stmt.order_by(
            FinancialReportingPeriod.period_end_date.desc(),
            FinancialReportingPeriod.fiscal_year.desc(),
            FinancialReportingPeriod.fiscal_quarter.desc(),
        ).limit(limit)
        return list((await self._db.execute(stmt)).scalars().all())

    async def get_available_period_facets(
        self,
        *,
        instrument_id: uuid.UUID,
        provider_key: str,
        is_sample: bool,
    ) -> tuple[list[str], list[str]]:
        stmt = (
            select(
                FinancialReportingPeriod.period_type,
                FinancialReportingPeriod.consolidation_type,
            )
            .where(
                FinancialReportingPeriod.instrument_id == instrument_id,
                FinancialReportingPeriod.provider_key == provider_key,
                FinancialReportingPeriod.is_sample.is_(is_sample),
            )
            .distinct()
        )
        rows = (await self._db.execute(stmt)).all()
        period_types = sorted({r[0] for r in rows})
        consolidations = sorted({r[1] for r in rows})
        return period_types, consolidations
