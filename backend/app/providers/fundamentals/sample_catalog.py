from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal

from app.providers.fundamentals.base import AccountingStandard, UnitScale

SAMPLE_FUNDAMENTALS_SOURCE = "tradewise_sample_fundamentals_v1"
SAMPLE_FUNDAMENTALS_DISCLAIMER = (
    "Simulated historical sample company profile & fundamentals for educational demonstration "
    "only. Not live, audited, or licensed exchange/regulatory financial filings."
)
SAMPLE_FUNDAMENTALS_AS_OF = datetime(2025, 12, 19, 10, 0, tzinfo=UTC)

_CRORE = Decimal("10000000")
_MILLION = Decimal("1000000")


@dataclass(frozen=True, slots=True)
class SampleAnnualFinancials:
    fiscal_year: int
    period_end_date: date
    filing_date: date
    revenue: Decimal
    gross_profit: Decimal | None
    operating_income: Decimal
    net_income: Decimal
    eps_basic: Decimal
    eps_diluted: Decimal
    total_assets: Decimal
    current_assets: Decimal | None
    cash_and_equivalents: Decimal
    total_liabilities: Decimal
    current_liabilities: Decimal | None
    total_debt: Decimal
    total_equity: Decimal
    operating_cash_flow: Decimal
    capital_expenditures: Decimal | None
    dividends_paid: Decimal | None


@dataclass(frozen=True, slots=True)
class SampleCompanyFundamentalSpec:
    symbol: str
    market: str
    currency: str
    accounting_standard: AccountingStandard
    native_unit_scale: UnitScale
    fiscal_year_end_month: int
    industry: str
    sub_industry: str
    headquarters: str
    website_url: str
    founded_year: int
    employees: int
    shares_outstanding: int
    cik: str | None
    description: str
    annual_periods: tuple[SampleAnnualFinancials, ...]


def _inr_cr(val: str) -> Decimal:
    return Decimal(val) * _CRORE


def _usd_m(val: str) -> Decimal:
    return Decimal(val) * _MILLION


def _build_in_periods(
    *,
    base_rev_cr: Decimal,
    growth: Decimal,
    gross_margin: Decimal | None,
    op_margin: Decimal,
    net_margin: Decimal,
    shares: int,
    equity_ratio: Decimal,
    debt_to_eq: Decimal,
    asset_mult: Decimal,
    curr_liab_ratio: Decimal | None,
    ocf_to_ni: Decimal,
    capex_to_rev: Decimal | None,
    div_payout: Decimal | None,
) -> tuple[SampleAnnualFinancials, ...]:
    """Generate 4 deterministic historical sample Ind-AS annual periods (FY2022..FY2025)."""
    periods: list[SampleAnnualFinancials] = []
    shares_dec = Decimal(shares)
    for idx, fy in enumerate((2022, 2023, 2024, 2025)):
        factor = (Decimal("1") + growth) ** idx
        rev = (base_rev_cr * factor).quantize(Decimal("0.01")) * _CRORE
        gp = (rev * gross_margin).quantize(Decimal("0.0001")) if gross_margin is not None else None
        op_inc = (rev * op_margin).quantize(Decimal("0.0001"))
        net_inc = (rev * net_margin).quantize(Decimal("0.0001"))
        eps_b = (net_inc / shares_dec).quantize(Decimal("0.01"))
        eps_d = (eps_b * Decimal("0.995")).quantize(Decimal("0.01"))
        equity = (rev * equity_ratio).quantize(Decimal("0.0001"))
        debt = (equity * debt_to_eq).quantize(Decimal("0.0001"))
        assets = (equity * asset_mult).quantize(Decimal("0.0001"))
        liabilities = (assets - equity).quantize(Decimal("0.0001"))
        curr_liab = (
            (liabilities * curr_liab_ratio).quantize(Decimal("0.0001"))
            if curr_liab_ratio is not None
            else None
        )
        curr_assets = (
            (assets * Decimal("0.34")).quantize(Decimal("0.0001"))
            if curr_liab_ratio is not None
            else None
        )
        cash = (assets * Decimal("0.11")).quantize(Decimal("0.0001"))
        ocf = (net_inc * ocf_to_ni).quantize(Decimal("0.0001"))
        capex = (
            (rev * capex_to_rev).quantize(Decimal("0.0001")) if capex_to_rev is not None else None
        )
        divs = (
            (net_inc * div_payout).quantize(Decimal("0.0001")) if div_payout is not None else None
        )
        periods.append(
            SampleAnnualFinancials(
                fiscal_year=fy,
                period_end_date=date(fy, 3, 31),
                filing_date=date(fy, 5, 18),
                revenue=rev,
                gross_profit=gp,
                operating_income=op_inc,
                net_income=net_inc,
                eps_basic=eps_b,
                eps_diluted=eps_d,
                total_assets=assets,
                current_assets=curr_assets,
                cash_and_equivalents=cash,
                total_liabilities=liabilities,
                current_liabilities=curr_liab,
                total_debt=debt,
                total_equity=equity,
                operating_cash_flow=ocf,
                capital_expenditures=capex,
                dividends_paid=divs,
            )
        )
    return tuple(periods)


def _build_us_periods(
    *,
    fy_end_month: int,
    fy_end_day: int,
    base_rev_m: Decimal,
    growth: Decimal,
    gross_margin: Decimal | None,
    op_margin: Decimal,
    net_margin: Decimal,
    shares: int,
    equity_ratio: Decimal,
    debt_to_eq: Decimal,
    asset_mult: Decimal,
    curr_liab_ratio: Decimal | None,
    ocf_to_ni: Decimal,
    capex_to_rev: Decimal | None,
    div_payout: Decimal | None,
) -> tuple[SampleAnnualFinancials, ...]:
    """Generate 4 deterministic historical sample US-GAAP annual periods (FY2022..FY2025)."""
    periods: list[SampleAnnualFinancials] = []
    shares_dec = Decimal(shares)
    for idx, fy in enumerate((2022, 2023, 2024, 2025)):
        factor = (Decimal("1") + growth) ** idx
        rev = (base_rev_m * factor).quantize(Decimal("0.01")) * _MILLION
        gp = (rev * gross_margin).quantize(Decimal("0.0001")) if gross_margin is not None else None
        op_inc = (rev * op_margin).quantize(Decimal("0.0001"))
        net_inc = (rev * net_margin).quantize(Decimal("0.0001"))
        eps_b = (net_inc / shares_dec).quantize(Decimal("0.01"))
        eps_d = (eps_b * Decimal("0.99")).quantize(Decimal("0.01"))
        equity = (rev * equity_ratio).quantize(Decimal("0.0001"))
        debt = (equity * debt_to_eq).quantize(Decimal("0.0001"))
        assets = (equity * asset_mult).quantize(Decimal("0.0001"))
        liabilities = (assets - equity).quantize(Decimal("0.0001"))
        curr_liab = (
            (liabilities * curr_liab_ratio).quantize(Decimal("0.0001"))
            if curr_liab_ratio is not None
            else None
        )
        curr_assets = (
            (assets * Decimal("0.42")).quantize(Decimal("0.0001"))
            if curr_liab_ratio is not None
            else None
        )
        cash = (assets * Decimal("0.18")).quantize(Decimal("0.0001"))
        ocf = (net_inc * ocf_to_ni).quantize(Decimal("0.0001"))
        capex = (
            (rev * capex_to_rev).quantize(Decimal("0.0001")) if capex_to_rev is not None else None
        )
        divs = (
            (net_inc * div_payout).quantize(Decimal("0.0001")) if div_payout is not None else None
        )
        filing_month = fy_end_month + 1 if fy_end_month < 12 else 2
        filing_year = fy if fy_end_month < 12 else fy + 1
        if fy == 2025 and filing_year > 2025:
            filing_year = 2025
            filing_month = 11
        periods.append(
            SampleAnnualFinancials(
                fiscal_year=fy,
                period_end_date=date(fy, fy_end_month, fy_end_day),
                filing_date=date(filing_year, filing_month, 15),
                revenue=rev,
                gross_profit=gp,
                operating_income=op_inc,
                net_income=net_inc,
                eps_basic=eps_b,
                eps_diluted=eps_d,
                total_assets=assets,
                current_assets=curr_assets,
                cash_and_equivalents=cash,
                total_liabilities=liabilities,
                current_liabilities=curr_liab,
                total_debt=debt,
                total_equity=equity,
                operating_cash_flow=ocf,
                capital_expenditures=capex,
                dividends_paid=divs,
            )
        )
    return tuple(periods)


SAMPLE_COMPANY_FUNDAMENTALS: dict[str, SampleCompanyFundamentalSpec] = {
    # --- Indian Equities (INR · Ind-AS · FY Ends March) ---
    "RELIANCE": SampleCompanyFundamentalSpec(
        symbol="RELIANCE",
        market="IN",
        currency="INR",
        accounting_standard="IND_AS",
        native_unit_scale="CRORES",
        fiscal_year_end_month=3,
        industry="Energy & Conglomerate",
        sub_industry="Integrated Refining, Telecom & Retail",
        headquarters="Mumbai, Maharashtra, India",
        website_url="https://www.ril.com",
        founded_year=1958,
        employees=347000,
        shares_outstanding=13_532_000_000,
        cik=None,
        description=(
            "Reliance Industries Limited operates diversified businesses spanning "
            "oil-to-chemicals, digital connectivity and broadband services, organized retail, "
            "and new-energy manufacturing across India. (Educational sample profile.)"
        ),
        annual_periods=_build_in_periods(
            base_rev_cr=Decimal("740000"),
            growth=Decimal("0.092"),
            gross_margin=Decimal("0.34"),
            op_margin=Decimal("0.145"),
            net_margin=Decimal("0.082"),
            shares=13_532_000_000,
            equity_ratio=Decimal("0.88"),
            debt_to_eq=Decimal("0.42"),
            asset_mult=Decimal("2.10"),
            curr_liab_ratio=Decimal("0.38"),
            ocf_to_ni=Decimal("1.95"),
            capex_to_rev=Decimal("0.115"),
            div_payout=Decimal("0.10"),
        ),
    ),
    "TCS": SampleCompanyFundamentalSpec(
        symbol="TCS",
        market="IN",
        currency="INR",
        accounting_standard="IND_AS",
        native_unit_scale="CRORES",
        fiscal_year_end_month=3,
        industry="Information Technology",
        sub_industry="IT Consulting & Enterprise Services",
        headquarters="Mumbai, Maharashtra, India",
        website_url="https://www.tcs.com",
        founded_year=1968,
        employees=601000,
        shares_outstanding=3_618_000_000,
        cik=None,
        description=(
            "Tata Consultancy Services provides enterprise IT services, cloud transformation, "
            "engineering, and business-process consulting to global clients across banking, "
            "retail, manufacturing, and healthcare. (Educational sample profile.)"
        ),
        annual_periods=_build_in_periods(
            base_rev_cr=Decimal("196000"),
            growth=Decimal("0.088"),
            gross_margin=Decimal("0.41"),
            op_margin=Decimal("0.248"),
            net_margin=Decimal("0.192"),
            shares=3_618_000_000,
            equity_ratio=Decimal("0.39"),
            debt_to_eq=Decimal("0.08"),
            asset_mult=Decimal("1.55"),
            curr_liab_ratio=Decimal("0.68"),
            ocf_to_ni=Decimal("1.08"),
            capex_to_rev=Decimal("0.016"),
            div_payout=Decimal("0.55"),
        ),
    ),
    "HDFCBANK": SampleCompanyFundamentalSpec(
        symbol="HDFCBANK",
        market="IN",
        currency="INR",
        accounting_standard="IND_AS",
        native_unit_scale="CRORES",
        fiscal_year_end_month=3,
        industry="Financial Services",
        sub_industry="Private Sector Banking",
        headquarters="Mumbai, Maharashtra, India",
        website_url="https://www.hdfcbank.com",
        founded_year=1994,
        employees=213000,
        shares_outstanding=7_620_000_000,
        cik=None,
        description=(
            "HDFC Bank Limited is a full-service Indian private-sector bank providing retail "
            "banking, wholesale lending, treasury operations, mortgages, and digital payment "
            "services. (Educational sample profile.)"
        ),
        annual_periods=_build_in_periods(
            base_rev_cr=Decimal("192000"),
            growth=Decimal("0.145"),
            gross_margin=None,  # Banks do not report industrial gross profit
            op_margin=Decimal("0.31"),
            net_margin=Decimal("0.225"),
            shares=7_620_000_000,
            equity_ratio=Decimal("1.48"),
            debt_to_eq=Decimal("1.35"),
            asset_mult=Decimal("7.90"),
            curr_liab_ratio=None,
            ocf_to_ni=Decimal("1.15"),
            capex_to_rev=Decimal("0.015"),
            div_payout=Decimal("0.22"),
        ),
    ),
    "INFY": SampleCompanyFundamentalSpec(
        symbol="INFY",
        market="IN",
        currency="INR",
        accounting_standard="IND_AS",
        native_unit_scale="CRORES",
        fiscal_year_end_month=3,
        industry="Information Technology",
        sub_industry="Digital Transformation & IT Services",
        headquarters="Bengaluru, Karnataka, India",
        website_url="https://www.infosys.com",
        founded_year=1981,
        employees=317000,
        shares_outstanding=4_152_000_000,
        cik=None,
        description=(
            "Infosys Limited delivers next-generation digital services, enterprise cloud "
            "modernization, AI platforms, and application management to global enterprises. "
            "(Educational sample profile.)"
        ),
        annual_periods=_build_in_periods(
            base_rev_cr=Decimal("124000"),
            growth=Decimal("0.085"),
            gross_margin=Decimal("0.32"),
            op_margin=Decimal("0.212"),
            net_margin=Decimal("0.168"),
            shares=4_152_000_000,
            equity_ratio=Decimal("0.56"),
            debt_to_eq=Decimal("0.09"),
            asset_mult=Decimal("1.52"),
            curr_liab_ratio=Decimal("0.72"),
            ocf_to_ni=Decimal("1.04"),
            capex_to_rev=Decimal("0.018"),
            div_payout=Decimal("0.62"),
        ),
    ),
    "ICICIBANK": SampleCompanyFundamentalSpec(
        symbol="ICICIBANK",
        market="IN",
        currency="INR",
        accounting_standard="IND_AS",
        native_unit_scale="CRORES",
        fiscal_year_end_month=3,
        industry="Financial Services",
        sub_industry="Private Sector Banking",
        headquarters="Mumbai, Maharashtra, India",
        website_url="https://www.icicibank.com",
        founded_year=1994,
        employees=141000,
        shares_outstanding=7_040_000_000,
        cik=None,
        description=(
            "ICICI Bank Limited offers retail and corporate banking, treasury, asset management, "
            "and insurance subsidiaries across domestic and international markets. "
            "(Educational sample profile.)"
        ),
        annual_periods=_build_in_periods(
            base_rev_cr=Decimal("138000"),
            growth=Decimal("0.148"),
            gross_margin=None,
            op_margin=Decimal("0.32"),
            net_margin=Decimal("0.232"),
            shares=7_040_000_000,
            equity_ratio=Decimal("1.26"),
            debt_to_eq=Decimal("0.92"),
            asset_mult=Decimal("7.40"),
            curr_liab_ratio=None,
            ocf_to_ni=Decimal("1.18"),
            capex_to_rev=Decimal("0.014"),
            div_payout=Decimal("0.16"),
        ),
    ),
    "LT": SampleCompanyFundamentalSpec(
        symbol="LT",
        market="IN",
        currency="INR",
        accounting_standard="IND_AS",
        native_unit_scale="CRORES",
        fiscal_year_end_month=3,
        industry="Infrastructure & Engineering",
        sub_industry="EPC Projects & Heavy Manufacturing",
        headquarters="Mumbai, Maharashtra, India",
        website_url="https://www.larsentoubro.com",
        founded_year=1938,
        employees=62000,
        shares_outstanding=1_375_000_000,
        cik=None,
        description=(
            "Larsen & Toubro Limited is an Indian engineering, procurement, construction (EPC), "
            "hi-tech manufacturing, and technology services conglomerate. "
            "(Educational sample profile.)"
        ),
        annual_periods=_build_in_periods(
            base_rev_cr=Decimal("162000"),
            growth=Decimal("0.135"),
            gross_margin=Decimal("0.28"),
            op_margin=Decimal("0.108"),
            net_margin=Decimal("0.062"),
            shares=1_375_000_000,
            equity_ratio=Decimal("0.42"),
            debt_to_eq=Decimal("1.18"),
            asset_mult=Decimal("3.45"),
            curr_liab_ratio=Decimal("0.55"),
            ocf_to_ni=Decimal("1.28"),
            capex_to_rev=Decimal("0.025"),
            div_payout=Decimal("0.28"),
        ),
    ),
    "SBIN": SampleCompanyFundamentalSpec(
        symbol="SBIN",
        market="IN",
        currency="INR",
        accounting_standard="IND_AS",
        native_unit_scale="CRORES",
        fiscal_year_end_month=3,
        industry="Financial Services",
        sub_industry="Public Sector Banking",
        headquarters="Mumbai, Maharashtra, India",
        website_url="https://sbi.co.in",
        founded_year=1955,
        employees=232000,
        shares_outstanding=8_925_000_000,
        cik=None,
        description=(
            "State Bank of India is India's largest public-sector bank by assets and branch "
            "network, offering retail, SME, agricultural, corporate, and international banking. "
            "(Educational sample profile.)"
        ),
        annual_periods=_build_in_periods(
            base_rev_cr=Decimal("318000"),
            growth=Decimal("0.122"),
            gross_margin=None,
            op_margin=Decimal("0.22"),
            net_margin=Decimal("0.148"),
            shares=8_925_000_000,
            equity_ratio=Decimal("0.92"),
            debt_to_eq=Decimal("1.45"),
            asset_mult=Decimal("13.20"),
            curr_liab_ratio=None,
            ocf_to_ni=Decimal("1.12"),
            capex_to_rev=Decimal("0.011"),
            div_payout=Decimal("0.19"),
        ),
    ),
    # --- US Equities (USD · US-GAAP) ---
    "AAPL": SampleCompanyFundamentalSpec(
        symbol="AAPL",
        market="US",
        currency="USD",
        accounting_standard="US_GAAP",
        native_unit_scale="MILLIONS",
        fiscal_year_end_month=9,
        industry="Consumer Technology",
        sub_industry="Consumer Hardware & Digital Services",
        headquarters="Cupertino, California, United States",
        website_url="https://www.apple.com",
        founded_year=1976,
        employees=164000,
        shares_outstanding=15_115_000_000,
        cik="0000320193",
        description=(
            "Apple Inc. designs, manufactures, and markets smartphones, personal computers, "
            "tablets, wearables, and subscription digital services globally. "
            "(Educational sample profile.)"
        ),
        annual_periods=_build_us_periods(
            fy_end_month=9,
            fy_end_day=28,
            base_rev_m=Decimal("368000"),
            growth=Decimal("0.042"),
            gross_margin=Decimal("0.456"),
            op_margin=Decimal("0.312"),
            net_margin=Decimal("0.258"),
            shares=15_115_000_000,
            equity_ratio=Decimal("0.165"),
            debt_to_eq=Decimal("1.52"),
            asset_mult=Decimal("5.40"),
            curr_liab_ratio=Decimal("0.56"),
            ocf_to_ni=Decimal("1.15"),
            capex_to_rev=Decimal("0.028"),
            div_payout=Decimal("0.15"),
        ),
    ),
    "MSFT": SampleCompanyFundamentalSpec(
        symbol="MSFT",
        market="US",
        currency="USD",
        accounting_standard="US_GAAP",
        native_unit_scale="MILLIONS",
        fiscal_year_end_month=6,
        industry="Enterprise Software",
        sub_industry="Cloud Infrastructure & Productivity Software",
        headquarters="Redmond, Washington, United States",
        website_url="https://www.microsoft.com",
        founded_year=1975,
        employees=228000,
        shares_outstanding=7_435_000_000,
        cik="0000789019",
        description=(
            "Microsoft Corporation develops cloud computing platforms, enterprise productivity "
            "software, operating systems, developer tools, and AI infrastructure worldwide. "
            "(Educational sample profile.)"
        ),
        annual_periods=_build_us_periods(
            fy_end_month=6,
            fy_end_day=30,
            base_rev_m=Decimal("198000"),
            growth=Decimal("0.128"),
            gross_margin=Decimal("0.695"),
            op_margin=Decimal("0.442"),
            net_margin=Decimal("0.358"),
            shares=7_435_000_000,
            equity_ratio=Decimal("1.08"),
            debt_to_eq=Decimal("0.28"),
            asset_mult=Decimal("1.92"),
            curr_liab_ratio=Decimal("0.48"),
            ocf_to_ni=Decimal("1.30"),
            capex_to_rev=Decimal("0.185"),
            div_payout=Decimal("0.24"),
        ),
    ),
    "NVDA": SampleCompanyFundamentalSpec(
        symbol="NVDA",
        market="US",
        currency="USD",
        accounting_standard="US_GAAP",
        native_unit_scale="MILLIONS",
        fiscal_year_end_month=1,
        industry="Semiconductors",
        sub_industry="Accelerated Computing & AI GPUs",
        headquarters="Santa Clara, California, United States",
        website_url="https://www.nvidia.com",
        founded_year=1993,
        employees=32000,
        shares_outstanding=24_530_000_000,
        cik="0001045810",
        description=(
            "NVIDIA Corporation designs graphics processing units, data-center accelerated "
            "computing platforms, networking fabrics, and AI software ecosystems. "
            "(Educational sample profile.)"
        ),
        annual_periods=_build_us_periods(
            fy_end_month=1,
            fy_end_day=28,
            base_rev_m=Decimal("32000"),
            growth=Decimal("0.55"),
            gross_margin=Decimal("0.735"),
            op_margin=Decimal("0.585"),
            net_margin=Decimal("0.515"),
            shares=24_530_000_000,
            equity_ratio=Decimal("0.66"),
            debt_to_eq=Decimal("0.16"),
            asset_mult=Decimal("1.48"),
            curr_liab_ratio=Decimal("0.52"),
            ocf_to_ni=Decimal("1.08"),
            capex_to_rev=Decimal("0.025"),
            div_payout=Decimal("0.015"),
        ),
    ),
    "AMZN": SampleCompanyFundamentalSpec(
        symbol="AMZN",
        market="US",
        currency="USD",
        accounting_standard="US_GAAP",
        native_unit_scale="MILLIONS",
        fiscal_year_end_month=12,
        industry="Cloud & E-Commerce",
        sub_industry="Online Retail & Hyperscale Cloud (AWS)",
        headquarters="Seattle, Washington, United States",
        website_url="https://www.aboutamazon.com",
        founded_year=1994,
        employees=1550000,
        shares_outstanding=10_510_000_000,
        cik="0001018724",
        description=(
            "Amazon.com, Inc. operates global online marketplaces, fulfillment logistics, "
            "digital advertising, and Amazon Web Services (AWS) cloud infrastructure. "
            "(Educational sample profile.)"
        ),
        annual_periods=_build_us_periods(
            fy_end_month=12,
            fy_end_day=31,
            base_rev_m=Decimal("490000"),
            growth=Decimal("0.105"),
            gross_margin=Decimal("0.482"),
            op_margin=Decimal("0.098"),
            net_margin=Decimal("0.078"),
            shares=10_510_000_000,
            equity_ratio=Decimal("0.43"),
            debt_to_eq=Decimal("0.54"),
            asset_mult=Decimal("2.35"),
            curr_liab_ratio=Decimal("0.54"),
            ocf_to_ni=Decimal("2.10"),
            capex_to_rev=Decimal("0.112"),
            div_payout=None,  # Amazon does not pay a common cash dividend
        ),
    ),
    "JPM": SampleCompanyFundamentalSpec(
        symbol="JPM",
        market="US",
        currency="USD",
        accounting_standard="US_GAAP",
        native_unit_scale="MILLIONS",
        fiscal_year_end_month=12,
        industry="Financial Services",
        sub_industry="Diversified Global Banking",
        headquarters="New York, New York, United States",
        website_url="https://www.jpmorganchase.com",
        founded_year=1799,
        employees=316000,
        shares_outstanding=2_845_000_000,
        cik="0000019617",
        description=(
            "JPMorgan Chase & Co. is a global financial services firm operating consumer banking, "
            "corporate and investment banking, commercial banking, and asset & wealth management. "
            "(Educational sample profile.)"
        ),
        annual_periods=_build_us_periods(
            fy_end_month=12,
            fy_end_day=31,
            base_rev_m=Decimal("134000"),
            growth=Decimal("0.095"),
            gross_margin=None,  # Banking entity
            op_margin=Decimal("0.39"),
            net_margin=Decimal("0.312"),
            shares=2_845_000_000,
            equity_ratio=Decimal("1.98"),
            debt_to_eq=Decimal("1.24"),
            asset_mult=Decimal("11.80"),
            curr_liab_ratio=None,
            ocf_to_ni=Decimal("1.10"),
            capex_to_rev=Decimal("0.015"),
            div_payout=Decimal("0.28"),
        ),
    ),
    "V": SampleCompanyFundamentalSpec(
        symbol="V",
        market="US",
        currency="USD",
        accounting_standard="US_GAAP",
        native_unit_scale="MILLIONS",
        fiscal_year_end_month=9,
        industry="Payments & Fintech",
        sub_industry="Global Electronic Payment Networks",
        headquarters="San Francisco, California, United States",
        website_url="https://usa.visa.com",
        founded_year=1958,
        employees=31600,
        shares_outstanding=1_985_000_000,
        cik="0001403161",
        description=(
            "Visa Inc. operates a global digital payments network connecting consumers, merchants, "
            "financial institutions, and governments across more than 200 countries. "
            "(Educational sample profile.)"
        ),
        annual_periods=_build_us_periods(
            fy_end_month=9,
            fy_end_day=30,
            base_rev_m=Decimal("29500"),
            growth=Decimal("0.102"),
            gross_margin=Decimal("0.805"),
            op_margin=Decimal("0.665"),
            net_margin=Decimal("0.535"),
            shares=1_985_000_000,
            equity_ratio=Decimal("1.06"),
            debt_to_eq=Decimal("0.52"),
            asset_mult=Decimal("2.35"),
            curr_liab_ratio=Decimal("0.42"),
            ocf_to_ni=Decimal("1.06"),
            capex_to_rev=Decimal("0.032"),
            div_payout=Decimal("0.22"),
        ),
    ),
}
