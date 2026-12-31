from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from app.providers.fundamentals.base import (
    CompanyProfileData,
    FundamentalSnapshotData,
    FundamentalsValidationError,
    ReportingPeriodData,
)

_QUANT_4 = Decimal("0.0001")
_HUNDRED = Decimal("100")
_ZERO = Decimal("0")

_FINANCIAL_SECTOR_KEYWORDS = ("bank", "financial", "insurance", "nbfc", "lending")


def _q4(value: Decimal) -> Decimal:
    return value.quantize(_QUANT_4, rounding=ROUND_HALF_UP)


def to_finite_decimal(raw: object, *, field_name: str) -> Decimal | None:
    """Convert raw numeric input into a finite Decimal, rejecting NaN/Inf/malformed strings."""
    if raw is None:
        return None
    if isinstance(raw, bool):
        raise FundamentalsValidationError(
            f"Invalid boolean value for numeric field '{field_name}'."
        )
    try:
        dec = Decimal(str(raw).strip())
    except (InvalidOperation, ValueError) as exc:
        raise FundamentalsValidationError(
            f"Malformed numeric value '{raw}' for field '{field_name}'."
        ) from exc
    if not dec.is_finite():
        raise FundamentalsValidationError(f"Non-finite numeric value for field '{field_name}'.")
    return dec


def is_financial_institution(sector: str | None, industry: str | None = None) -> bool:
    """Identify banks/financial institutions where industrial ratios like ROCE are non-standard."""
    combined = f"{sector or ''} {industry or ''}".lower()
    if "payment" in combined or "fintech" in combined:
        return False
    return any(keyword in combined for keyword in _FINANCIAL_SECTOR_KEYWORDS)


def validate_profile_data(
    profile: CompanyProfileData,
    *,
    expected_currency: str,
) -> None:
    """Validate normalized company profile fields against currency and sanity constraints."""
    if profile.reporting_currency != expected_currency:
        raise FundamentalsValidationError(
            f"Profile currency mismatch: expected '{expected_currency}', "
            f"received '{profile.reporting_currency}'."
        )
    if profile.fiscal_year_end_month is not None and not (1 <= profile.fiscal_year_end_month <= 12):
        raise FundamentalsValidationError(
            f"Invalid fiscal_year_end_month: {profile.fiscal_year_end_month}."
        )
    if profile.shares_outstanding is not None and profile.shares_outstanding < 0:
        raise FundamentalsValidationError("shares_outstanding cannot be negative.")
    if profile.market_cap is not None:
        if not profile.market_cap.is_finite() or profile.market_cap <= _ZERO:
            raise FundamentalsValidationError("market_cap must be strictly positive when present.")
    if profile.employees is not None and profile.employees < 0:
        raise FundamentalsValidationError("employees cannot be negative.")
    if profile.founded_year is not None and not (1600 <= profile.founded_year <= 2100):
        raise FundamentalsValidationError(f"Invalid founded_year: {profile.founded_year}.")


def validate_periods(
    periods: tuple[ReportingPeriodData, ...],
    *,
    expected_currency: str,
) -> None:
    """Validate reporting periods for currency alignment, valid dates, and zero duplicates."""
    seen_keys: set[tuple[str, str, int, int]] = set()
    for period in periods:
        if period.reporting_currency != expected_currency:
            raise FundamentalsValidationError(
                f"Reporting period '{period.period_label}' currency mismatch: "
                f"expected '{expected_currency}', received '{period.reporting_currency}'."
            )
        if not (1950 <= period.fiscal_year <= 2100):
            raise FundamentalsValidationError(f"Invalid fiscal_year: {period.fiscal_year}.")
        if not (0 <= period.fiscal_quarter <= 4):
            raise FundamentalsValidationError(f"Invalid fiscal_quarter: {period.fiscal_quarter}.")
        if period.period_start_date and period.period_start_date > period.period_end_date:
            raise FundamentalsValidationError(
                f"Period '{period.period_label}' start date is after end date."
            )
        dedup_key = (
            period.period_type,
            period.consolidation_type,
            period.fiscal_year,
            period.fiscal_quarter,
        )
        if dedup_key in seen_keys:
            raise FundamentalsValidationError(
                f"Duplicate reporting period detected: {dedup_key}."
            )
        seen_keys.add(dedup_key)

        seen_lines: set[tuple[str, str]] = set()
        for line in period.lines:
            line_id = (line.statement_type, line.line_key)
            if line_id in seen_lines:
                raise FundamentalsValidationError(
                    f"Duplicate line '{line.statement_type}.{line.line_key}' "
                    f"in period '{period.period_label}'."
                )
            seen_lines.add(line_id)
            if line.value is not None and not line.value.is_finite():
                raise FundamentalsValidationError(
                    f"Non-finite value for '{line.line_key}' in '{period.period_label}'."
                )


def _line_map(period: ReportingPeriodData) -> dict[str, Decimal | None]:
    return {line.line_key: line.value for line in period.lines}


def compute_fundamental_snapshot(
    *,
    latest_period: ReportingPeriodData,
    prior_year_period: ReportingPeriodData | None,
    shares_outstanding: int | None,
    sector: str | None = None,
    industry: str | None = None,
    reference_price: Decimal | None = None,
    reference_price_as_of: datetime | None = None,
    reference_price_currency: str | None = None,
    reference_price_is_stale: bool = False,
    reported_market_cap: Decimal | None = None,
    reported_dividend_yield_pct: Decimal | None = None,
    as_of_date: date | None = None,
    period_basis: str = "FY",
) -> FundamentalSnapshotData:
    """Compute Decimal-exact fundamental metrics while distinguishing reported vs derived values.

    Strict financial integrity rules:
    - Never silently mix currencies, units, or incompatible periods.
    - Never coerce missing (None) statement values into 0.
    - Never compute valuation multiples (P/E, P/B, Dividend Yield) from stale or mismatched prices.
    - Explicitly record honest N/A explanations in metric_notes whenever a ratio is inapplicable.
    """
    lines = _line_map(latest_period)
    currency = latest_period.reporting_currency
    is_bank = is_financial_institution(sector, industry)

    reported_fields: list[str] = []
    notes: dict[str, str] = {}

    def _reported(key: str, metric_name: str) -> Decimal | None:
        val = lines.get(key)
        if val is not None:
            reported_fields.append(metric_name)
            return _q4(val)
        return None

    revenue = _reported("revenue", "revenue_ttm")
    gross_profit = _reported("gross_profit", "gross_profit_ttm")
    operating_income = _reported("operating_income", "operating_income_ttm")
    net_income = _reported("net_income", "net_income_ttm")
    eps_basic = _reported("eps_basic", "eps_basic_ttm")
    eps_diluted = _reported("eps_diluted", "eps_diluted_ttm")
    operating_cash_flow = _reported("operating_cash_flow", "operating_cash_flow_ttm")

    total_assets = lines.get("total_assets")
    current_liabilities = lines.get("current_liabilities")
    total_debt = lines.get("total_debt")
    total_equity = lines.get("total_equity")
    capex = lines.get("capital_expenditures")
    dividends_paid = lines.get("dividends_paid")
    reported_fcf = lines.get("free_cash_flow")

    # 1. Revenue YoY growth (strict period & currency compatibility)
    revenue_growth_yoy_pct: Decimal | None = None
    if revenue is None:
        notes["revenue_growth_yoy_pct"] = "N/A: Current period revenue not reported."
    elif prior_year_period is None:
        notes["revenue_growth_yoy_pct"] = "N/A: Prior-year comparative period unavailable."
    elif prior_year_period.reporting_currency != currency:
        notes["revenue_growth_yoy_pct"] = "N/A: Prior-year reporting currency differs."
    elif prior_year_period.fiscal_year != latest_period.fiscal_year - 1:
        notes["revenue_growth_yoy_pct"] = (
            "N/A: Comparative period is not the immediately preceding fiscal year."
        )
    else:
        prior_rev = _line_map(prior_year_period).get("revenue")
        if prior_rev is None or prior_rev <= _ZERO:
            notes["revenue_growth_yoy_pct"] = (
                "N/A: Prior-year revenue is missing or non-positive."
            )
        else:
            revenue_growth_yoy_pct = _q4(((revenue - prior_rev) / prior_rev) * _HUNDRED)

    # 2. Profitability margins (derived strictly from same-period currency lines)
    gross_margin_pct: Decimal | None = None
    if is_bank and gross_profit is None:
        notes["gross_profit_ttm"] = "N/A: Banking/financial entities do not report gross profit."
        notes["gross_margin_pct"] = "N/A: Gross margin is not standard for banking entities."
    elif gross_profit is not None and revenue is not None and revenue > _ZERO:
        gross_margin_pct = _q4((gross_profit / revenue) * _HUNDRED)
    else:
        notes["gross_margin_pct"] = "N/A: Requires positive revenue and reported gross profit."

    operating_margin_pct: Decimal | None = None
    if operating_income is not None and revenue is not None and revenue > _ZERO:
        operating_margin_pct = _q4((operating_income / revenue) * _HUNDRED)
    else:
        notes["operating_margin_pct"] = (
            "N/A: Requires positive revenue and reported operating income."
        )

    net_margin_pct: Decimal | None = None
    if net_income is not None and revenue is not None and revenue > _ZERO:
        net_margin_pct = _q4((net_income / revenue) * _HUNDRED)
    else:
        notes["net_margin_pct"] = "N/A: Requires positive revenue and reported net income."

    # 3. Free Cash Flow (prefer reported FCF if directly supplied, else OCF - |CapEx|)
    free_cash_flow: Decimal | None = None
    if reported_fcf is not None:
        free_cash_flow = _q4(reported_fcf)
        reported_fields.append("free_cash_flow_ttm")
    elif operating_cash_flow is not None and capex is not None:
        free_cash_flow = _q4(operating_cash_flow - abs(capex))
    else:
        notes["free_cash_flow_ttm"] = (
            "N/A: Requires operating cash flow and capital expenditure line items."
        )

    # 4. ROE (Net Income / Total Shareholders' Equity)
    roe_pct: Decimal | None = None
    if net_income is None or total_equity is None:
        notes["roe_pct"] = "N/A: Requires net income and total shareholders' equity."
    elif total_equity <= _ZERO:
        notes["roe_pct"] = "N/A: Shareholders' equity is zero or negative."
    else:
        roe_pct = _q4((net_income / total_equity) * _HUNDRED)

    # 5. ROCE (EBIT / (Total Assets - Current Liabilities)) — inapplicable to banks
    roce_pct: Decimal | None = None
    if is_bank:
        notes["roce_pct"] = "N/A: ROCE is not applicable to banking/financial institutions."
    elif operating_income is None or total_assets is None or current_liabilities is None:
        notes["roce_pct"] = (
            "N/A: Requires operating income (EBIT), total assets, and current liabilities."
        )
    else:
        capital_employed = total_assets - current_liabilities
        if capital_employed <= _ZERO:
            notes["roce_pct"] = "N/A: Capital employed (Total Assets - Current Liabilities) <= 0."
        else:
            roce_pct = _q4((operating_income / capital_employed) * _HUNDRED)

    # 6. Debt-to-Equity (Total Debt / Total Shareholders' Equity)
    debt_to_equity: Decimal | None = None
    if total_debt is None or total_equity is None:
        notes["debt_to_equity"] = "N/A: Requires reported total debt and shareholders' equity."
    elif total_debt < _ZERO:
        notes["debt_to_equity"] = "N/A: Reported debt value is invalid (negative)."
    elif total_equity <= _ZERO:
        notes["debt_to_equity"] = "N/A: Shareholders' equity is zero or negative."
    else:
        debt_to_equity = _q4(total_debt / total_equity)

    # 7. Price-compatible valuation metrics (strictly reject stale or currency-mismatched prices)
    price_valid = (
        reference_price is not None
        and reference_price.is_finite()
        and reference_price > _ZERO
        and not reference_price_is_stale
        and (reference_price_currency is None or reference_price_currency == currency)
    )
    price_block_reason: str | None = None
    if reference_price is None:
        price_block_reason = "Reference price unavailable."
    elif reference_price_is_stale:
        price_block_reason = "Reference price is stale; valuation multiples suppressed."
    elif reference_price_currency is not None and reference_price_currency != currency:
        price_block_reason = (
            f"Currency mismatch between price ({reference_price_currency}) "
            f"and filings ({currency})."
        )
    elif reference_price <= _ZERO:
        price_block_reason = "Reference price must be strictly positive."

    market_cap: Decimal | None = None
    if reported_market_cap is not None and reported_market_cap > _ZERO:
        market_cap = _q4(reported_market_cap)
        reported_fields.append("market_cap")
    elif (
        price_valid
        and reference_price is not None
        and shares_outstanding
        and shares_outstanding > 0
    ):
        market_cap = _q4(reference_price * Decimal(shares_outstanding))
    else:
        notes["market_cap"] = (
            f"N/A: {price_block_reason}"
            if not price_valid
            else "N/A: Shares outstanding not available."
        )

    pe_ratio: Decimal | None = None
    eps_for_pe = eps_diluted if eps_diluted is not None else eps_basic
    if not price_valid or reference_price is None:
        notes["pe_ratio"] = f"N/A: {price_block_reason}"
    elif eps_for_pe is None:
        notes["pe_ratio"] = "N/A: EPS not reported for this period."
    elif eps_for_pe <= _ZERO:
        notes["pe_ratio"] = "N/A: P/E is not meaningful for zero or negative EPS."
    else:
        pe_ratio = _q4(reference_price / eps_for_pe)

    pb_ratio: Decimal | None = None
    if market_cap is None:
        notes["pb_ratio"] = notes.get("market_cap", "N/A: Market capitalization unavailable.")
    elif total_equity is None:
        notes["pb_ratio"] = "N/A: Total shareholders' equity (book value) not reported."
    elif total_equity <= _ZERO:
        notes["pb_ratio"] = "N/A: Book value (shareholders' equity) is zero or negative."
    else:
        pb_ratio = _q4(market_cap / total_equity)

    dividend_yield_pct: Decimal | None = None
    if reported_dividend_yield_pct is not None and reported_dividend_yield_pct >= _ZERO:
        dividend_yield_pct = _q4(reported_dividend_yield_pct)
        reported_fields.append("dividend_yield_pct")
    elif dividends_paid is not None and market_cap is not None and market_cap > _ZERO:
        dividend_yield_pct = _q4((abs(dividends_paid) / market_cap) * _HUNDRED)
    else:
        notes["dividend_yield_pct"] = (
            "N/A: Reliable cash dividend payout or compatible market cap unavailable."
        )

    return FundamentalSnapshotData(
        as_of_date=as_of_date or latest_period.period_end_date,
        period_basis="TTM" if period_basis == "TTM" else "FY",
        currency=currency,
        market_cap=market_cap,
        revenue_ttm=revenue,
        revenue_growth_yoy_pct=revenue_growth_yoy_pct,
        gross_profit_ttm=gross_profit,
        operating_income_ttm=operating_income,
        net_income_ttm=net_income,
        gross_margin_pct=gross_margin_pct,
        operating_margin_pct=operating_margin_pct,
        net_margin_pct=net_margin_pct,
        eps_basic_ttm=eps_basic,
        eps_diluted_ttm=eps_diluted,
        pe_ratio=pe_ratio,
        pb_ratio=pb_ratio,
        roe_pct=roe_pct,
        roce_pct=roce_pct,
        debt_to_equity=debt_to_equity,
        operating_cash_flow_ttm=operating_cash_flow,
        free_cash_flow_ttm=free_cash_flow,
        dividend_yield_pct=dividend_yield_pct,
        price_used=_q4(reference_price) if (price_valid and reference_price is not None) else None,
        price_as_of=reference_price_as_of if price_valid else None,
        is_derived=True,
        reported_fields=tuple(sorted(set(reported_fields))),
        metric_notes=notes,
        is_stale=False,
        stale_reason=None,
        fetched_at=datetime.now(UTC),
    )
