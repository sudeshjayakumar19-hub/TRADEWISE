from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

import httpx
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.api.deps import get_db
from app.core.config import Settings
from app.core.markets import MarketCode
from app.main import create_app
from app.models.market import Instrument
from app.providers.base import ProviderUnavailableError
from app.providers.credentials import UPSTOX_PROVIDER_KEY, ProviderCredentialManager
from app.providers.fundamentals.base import (
    CompanyProfileData,
    FundamentalsProvenance,
    FundamentalsValidationError,
    ReportingPeriodData,
    StatementLineData,
)
from app.providers.fundamentals.ratios import (
    compute_fundamental_snapshot,
    to_finite_decimal,
    validate_periods,
    validate_profile_data,
)
from app.providers.fundamentals.registry import FundamentalsProviderRegistry
from app.providers.fundamentals.sec_edgar_provider import SecEdgarFundamentalsProvider
from app.providers.fundamentals.upstox_provider import (
    UPSTOX_FUNDAMENTALS_PROVIDER_KEY,
    UpstoxPersonalFundamentalsProvider,
)
from app.providers.rate_limiter import ProviderAuthExpiredError
from scripts.seed_sample_data import seed_sample_market_data
from tests.conftest import csrf_headers


def _make_period(
    *,
    fy: int,
    currency: str = "USD",
    revenue: Decimal | None = Decimal("1000.0000"),
    gross_profit: Decimal | None = Decimal("600.0000"),
    operating_income: Decimal | None = Decimal("300.0000"),
    net_income: Decimal | None = Decimal("200.0000"),
    eps_basic: Decimal | None = Decimal("2.0000"),
    eps_diluted: Decimal | None = Decimal("2.0000"),
    total_assets: Decimal | None = Decimal("2000.0000"),
    current_liabilities: Decimal | None = Decimal("500.0000"),
    total_debt: Decimal | None = Decimal("400.0000"),
    total_equity: Decimal | None = Decimal("1000.0000"),
    ocf: Decimal | None = Decimal("260.0000"),
    capex: Decimal | None = Decimal("60.0000"),
    dividends: Decimal | None = Decimal("50.0000"),
) -> ReportingPeriodData:
    return ReportingPeriodData(
        period_type="ANNUAL",
        consolidation_type="CONSOLIDATED",
        fiscal_year=fy,
        fiscal_quarter=0,
        period_label=f"FY{fy}",
        period_start_date=date(fy, 1, 1),
        period_end_date=date(fy, 12, 31),
        filing_date=date(fy + 1, 2, 1),
        form_type="10-K",
        reporting_currency=currency,  # type: ignore[arg-type]
        native_unit_scale="UNITS",
        accounting_standard="US_GAAP" if currency == "USD" else "IND_AS",
        source_accession_id=f"ACC-{fy}",
        as_of=datetime(fy, 12, 31, 21, 0, tzinfo=UTC),
        lines=(
            StatementLineData("INCOME", "revenue", "Revenue", revenue),
            StatementLineData("INCOME", "gross_profit", "Gross Profit", gross_profit),
            StatementLineData("INCOME", "operating_income", "Operating Income", operating_income),
            StatementLineData("INCOME", "net_income", "Net Income", net_income),
            StatementLineData("INCOME", "eps_basic", "Basic EPS", eps_basic, "PER_SHARE"),
            StatementLineData("INCOME", "eps_diluted", "Diluted EPS", eps_diluted, "PER_SHARE"),
            StatementLineData("BALANCE_SHEET", "total_assets", "Total Assets", total_assets),
            StatementLineData(
                "BALANCE_SHEET",
                "current_liabilities",
                "Current Liabilities",
                current_liabilities,
            ),
            StatementLineData("BALANCE_SHEET", "total_debt", "Total Debt", total_debt),
            StatementLineData("BALANCE_SHEET", "total_equity", "Total Equity", total_equity),
            StatementLineData("CASH_FLOW", "operating_cash_flow", "OCF", ocf),
            StatementLineData("CASH_FLOW", "capital_expenditures", "CapEx", capex),
            StatementLineData("CASH_FLOW", "dividends_paid", "Dividends", dividends),
        ),
    )


def test_decimal_ratio_engine_precision_validation_and_edge_cases() -> None:
    fy24 = _make_period(fy=2024, revenue=Decimal("800.0000"))
    fy25 = _make_period(fy=2025, revenue=Decimal("1000.0000"))

    # 1. Standard industrial company with fresh currency-matched price
    snap = compute_fundamental_snapshot(
        latest_period=fy25,
        prior_year_period=fy24,
        shares_outstanding=100,
        sector="Technology",
        reference_price=Decimal("40.0000"),
        reference_price_as_of=datetime(2025, 12, 19, 21, 0, tzinfo=UTC),
        reference_price_currency="USD",
        reference_price_is_stale=False,
    )
    assert snap.revenue_growth_yoy_pct == Decimal("25.0000")  # (1000-800)/800 * 100
    assert snap.gross_margin_pct == Decimal("60.0000")
    assert snap.operating_margin_pct == Decimal("30.0000")
    assert snap.net_margin_pct == Decimal("20.0000")
    assert snap.free_cash_flow_ttm == Decimal("200.0000")  # 260 - 60
    assert snap.roe_pct == Decimal("20.0000")  # 200 / 1000 * 100
    assert snap.roce_pct == Decimal("20.0000")  # 300 / (2000 - 500) * 100
    assert snap.debt_to_equity == Decimal("0.4000")  # 400 / 1000
    assert snap.market_cap == Decimal("4000.0000")  # 40 * 100
    assert snap.pe_ratio == Decimal("20.0000")  # 40 / 2
    assert snap.pb_ratio == Decimal("4.0000")  # 4000 / 1000
    assert snap.dividend_yield_pct == Decimal("1.2500")  # 50 / 4000 * 100
    assert "revenue_ttm" in snap.reported_fields
    assert "pe_ratio" not in snap.reported_fields  # derived, not reported

    # 2. Negative EPS & negative equity -> N/A with honest reasons (never misleading negative P/E)
    loss_period = _make_period(
        fy=2025,
        net_income=Decimal("-50.0000"),
        eps_basic=Decimal("-0.5000"),
        eps_diluted=Decimal("-0.5000"),
        total_equity=Decimal("-100.0000"),
    )
    loss_snap = compute_fundamental_snapshot(
        latest_period=loss_period,
        prior_year_period=None,
        shares_outstanding=100,
        sector="Technology",
        reference_price=Decimal("40.0000"),
        reference_price_currency="USD",
    )
    assert loss_snap.pe_ratio is None
    assert "negative EPS" in loss_snap.metric_notes["pe_ratio"]
    assert loss_snap.roe_pct is None
    assert loss_snap.pb_ratio is None
    assert loss_snap.debt_to_equity is None

    # 3. Banking entity -> ROCE and Gross Margin honestly N/A
    bank_period = _make_period(fy=2025, gross_profit=None, current_liabilities=None)
    bank_snap = compute_fundamental_snapshot(
        latest_period=bank_period,
        prior_year_period=fy24,
        shares_outstanding=100,
        sector="Financial Services",
        industry="Private Sector Banking",
        reference_price=Decimal("40.0000"),
        reference_price_currency="USD",
    )
    assert bank_snap.roce_pct is None
    assert "banking" in bank_snap.metric_notes["roce_pct"].lower()
    assert bank_snap.gross_margin_pct is None

    # 4. Stale price or currency mismatch MUST suppress valuation multiples
    stale_snap = compute_fundamental_snapshot(
        latest_period=fy25,
        prior_year_period=fy24,
        shares_outstanding=100,
        reference_price=Decimal("40.0000"),
        reference_price_currency="USD",
        reference_price_is_stale=True,
    )
    assert stale_snap.market_cap is None
    assert stale_snap.pe_ratio is None
    assert stale_snap.pb_ratio is None
    assert "stale" in stale_snap.metric_notes["pe_ratio"].lower()

    mismatch_snap = compute_fundamental_snapshot(
        latest_period=fy25,
        prior_year_period=fy24,
        shares_outstanding=100,
        reference_price=Decimal("3200.0000"),
        reference_price_currency="INR",
    )
    assert mismatch_snap.pe_ratio is None
    assert "mismatch" in mismatch_snap.metric_notes["pe_ratio"].lower()

    # 5. Strict validation rejects malformed decimals, NaN/Inf, duplicate periods & bad profiles
    with pytest.raises(FundamentalsValidationError):
        to_finite_decimal("not-a-number", field_name="revenue")
    with pytest.raises(FundamentalsValidationError):
        to_finite_decimal("NaN", field_name="revenue")
    with pytest.raises(FundamentalsValidationError):
        validate_periods((fy25, fy25), expected_currency="USD")
    with pytest.raises(FundamentalsValidationError):
        validate_periods((fy25,), expected_currency="INR")

    bad_prov = FundamentalsProvenance(
        provider_key="sample",
        data_source="test",
        data_mode="SAMPLE",
        is_sample=True,
        redistribution_scope="SAMPLE_ONLY",
        reporting_currency="USD",
        accounting_standard="US_GAAP",
        as_of=datetime.now(UTC),
        fetched_at=datetime.now(UTC),
    )
    bad_profile = CompanyProfileData(
        description=None,
        industry=None,
        sub_industry=None,
        headquarters=None,
        website_url=None,
        founded_year=None,
        employees=None,
        fiscal_year_end_month=13,  # invalid month
        accounting_standard="US_GAAP",
        cik=None,
        reporting_currency="USD",
        shares_outstanding=-10,
        market_cap=None,
        provenance=bad_prov,
    )
    with pytest.raises(FundamentalsValidationError):
        validate_profile_data(bad_profile, expected_currency="USD")


async def test_sec_edgar_adapter_mocked_xbrl_and_policy_enforcement(
    db_session: AsyncSession,
) -> None:
    await seed_sample_market_data(db_session)
    aapl = (
        await db_session.execute(select(Instrument).where(Instrument.symbol == "AAPL"))
    ).scalar_one()

    # 1. Fail-closed when SEC_EDGAR_USER_AGENT is missing
    settings_no_ua = Settings(
        DATA_LICENSE_MODE="personal_single_user",
        PERSONAL_DATA_OWNER_EMAIL="owner@example.com",
        US_FUNDAMENTALS_PROVIDER="sec_edgar",
        SEC_EDGAR_USER_AGENT=None,
    )
    provider_no_ua = SecEdgarFundamentalsProvider(db_session, settings_no_ua)
    with pytest.raises(ProviderUnavailableError, match="SEC_EDGAR_USER_AGENT"):
        await provider_no_ua.fetch_fundamentals(instrument=aapl)

    # 2. Mocked official SEC submissions + XBRL companyfacts responses
    seen_user_agents: list[str] = []

    def _handler(request: httpx.Request) -> httpx.Response:
        seen_user_agents.append(request.headers.get("user-agent", ""))
        if request.url.path.endswith("/submissions/CIK0000320193.json"):
            return httpx.Response(
                200,
                json={
                    "name": "Apple Inc.",
                    "sicDescription": "ELECTRONIC COMPUTERS",
                    "fiscalYearEnd": "0928",
                    "website": "https://www.apple.com",
                    "addresses": {
                        "business": {"city": "CUPERTINO", "stateOrCountry": "CA"},
                    },
                },
            )
        if request.url.path.endswith("/api/xbrl/companyfacts/CIK0000320193.json"):
            return httpx.Response(
                200,
                json={
                    "facts": {
                        "dei": {
                            "EntityCommonStockSharesOutstanding": {
                                "units": {
                                    "shares": [
                                        {
                                            "end": "2025-09-27",
                                            "filed": "2025-11-01",
                                            "val": 15000000000,
                                        }
                                    ]
                                }
                            }
                        },
                        "us-gaap": {
                            "RevenueFromContractWithCustomerExcludingAssessedTax": {
                                "units": {
                                    "USD": [
                                        {
                                            "start": "2023-10-01",
                                            "end": "2024-09-28",
                                            "filed": "2024-11-01",
                                            "fy": 2024,
                                            "form": "10-K",
                                            "accn": "0000320193-24-000123",
                                            "val": 390000000000,
                                        },
                                        {
                                            "start": "2024-09-29",
                                            "end": "2025-09-27",
                                            "filed": "2025-11-01",
                                            "fy": 2025,
                                            "form": "10-K",
                                            "accn": "0000320193-25-000123",
                                            "val": 429000000000,
                                        },
                                    ]
                                }
                            },
                            "NetIncomeLoss": {
                                "units": {
                                    "USD": [
                                        {
                                            "start": "2024-09-29",
                                            "end": "2025-09-27",
                                            "filed": "2025-11-01",
                                            "fy": 2025,
                                            "form": "10-K",
                                            "accn": "0000320193-25-000123",
                                            "val": 100000000000,
                                        }
                                    ]
                                }
                            },
                            "EarningsPerShareDiluted": {
                                "units": {
                                    "USD/shares": [
                                        {
                                            "start": "2024-09-29",
                                            "end": "2025-09-27",
                                            "filed": "2025-11-01",
                                            "fy": 2025,
                                            "form": "10-K",
                                            "accn": "0000320193-25-000123",
                                            "val": 6.50,
                                        }
                                    ]
                                }
                            },
                            "StockholdersEquity": {
                                "units": {
                                    "USD": [
                                        {
                                            "end": "2025-09-27",
                                            "filed": "2025-11-01",
                                            "fy": 2025,
                                            "form": "10-K",
                                            "accn": "0000320193-25-000123",
                                            "val": 60000000000,
                                        }
                                    ]
                                }
                            },
                            # Deliberately omit GrossProfit & Dividends to verify missing != 0
                        },
                    }
                },
            )
        return httpx.Response(404)

    settings_sec = Settings(
        DATA_LICENSE_MODE="personal_single_user",
        PERSONAL_DATA_OWNER_EMAIL="owner@example.com",
        US_FUNDAMENTALS_PROVIDER="sec_edgar",
        SEC_EDGAR_USER_AGENT="TRADEWISE/1.0 (compliance@example.com)",
    )
    provider = SecEdgarFundamentalsProvider(
        db_session,
        settings_sec,
        transport=httpx.MockTransport(_handler),
    )
    bundle = await provider.fetch_fundamentals(
        instrument=aapl,
        reference_price=Decimal("227.5000"),
        reference_price_as_of=datetime(2025, 12, 19, 21, 0, tzinfo=UTC),
        reference_price_currency="USD",
    )

    assert len(seen_user_agents) == 2
    assert all(ua == "TRADEWISE/1.0 (compliance@example.com)" for ua in seen_user_agents)
    assert bundle.provenance.data_mode == "OFFICIAL_FILING"
    assert bundle.provenance.redistribution_scope == "PUBLIC_DOMAIN"
    assert bundle.provenance.is_sample is False
    assert bundle.profile is not None
    assert bundle.profile.cik == "0000320193"
    assert bundle.profile.headquarters == "CUPERTINO, CA"
    assert bundle.profile.fiscal_year_end_month == 9
    assert bundle.profile.shares_outstanding == 15_000_000_000

    latest = bundle.snapshots[-1]
    assert latest.revenue_ttm == Decimal("429000000000.0000")
    assert latest.revenue_growth_yoy_pct == Decimal("10.0000")
    assert latest.eps_diluted_ttm == Decimal("6.5000")
    assert latest.pe_ratio == Decimal("35.0000")  # 227.50 / 6.50
    # Missing XBRL tags must remain None (NEVER coerced to 0)
    assert latest.gross_profit_ttm is None
    assert latest.dividend_yield_pct is None


async def test_upstox_personal_fundamentals_and_strict_licensing_isolation(
    db_session: AsyncSession,
) -> None:
    await seed_sample_market_data(db_session)
    rel = (
        await db_session.execute(select(Instrument).where(Instrument.symbol == "RELIANCE"))
    ).scalar_one()

    # 1. Fail-closed config validation: sample mode forbids external fundamentals providers
    with pytest.raises(ValueError, match="IN_FUNDAMENTALS_PROVIDER"):
        Settings(
            DATA_LICENSE_MODE="sample",
            IN_FUNDAMENTALS_PROVIDER="upstox_personal_fundamentals",
        )
    with pytest.raises(ValueError, match="US_FUNDAMENTALS_PROVIDER"):
        Settings(
            DATA_LICENSE_MODE="sample",
            US_FUNDAMENTALS_PROVIDER="sec_edgar",
        )
    with pytest.raises(ValueError, match="personal-use only"):
        Settings(
            DATA_LICENSE_MODE="commercial_licensed",
            IN_FUNDAMENTALS_PROVIDER="upstox_personal_fundamentals",
        )

    # 2. Personal owner isolation in FundamentalsProviderRegistry
    personal_settings = Settings(
        DATA_LICENSE_MODE="personal_single_user",
        PERSONAL_DATA_OWNER_EMAIL="owner@example.com",
        IN_FUNDAMENTALS_PROVIDER="upstox_personal_fundamentals",
        UPSTOX_API_KEY="dummy-key",
    )

    def _upstox_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/v2/fundamentals/INE002A01018/profile"):
            return httpx.Response(
                200,
                json={
                    "status": "success",
                    "data": {
                        "company_profile": "Integrated Indian energy, retail and telecom leader.",
                        "sector": "Energy & Conglomerate",
                    },
                },
            )
        if request.url.path.endswith("/v2/fundamentals/INE002A01018/income-statement"):
            return httpx.Response(
                200,
                json={
                    "status": "success",
                    "data": {
                        "revenue": [
                            {"period": "FY2024", "value": "900000"},
                            {"period": "FY2025", "value": "990000"},
                        ],
                        "operating_profit": [{"period": "FY2025", "value": "140000"}],
                        "net_profit": [{"period": "FY2025", "value": "75000"}],
                        "eps": [{"period": "FY2025", "value": "55.40"}],
                    },
                },
            )
        return httpx.Response(404)

    upstox_adapter = UpstoxPersonalFundamentalsProvider(
        db_session,
        personal_settings,
        transport=httpx.MockTransport(_upstox_handler),
    )

    # Missing token -> raises ProviderAuthExpiredError
    with pytest.raises(ProviderAuthExpiredError):
        await upstox_adapter.fetch_fundamentals(instrument=rel)

    # Store encrypted OAuth token and verify INR Crores -> exact base INR Decimal scaling
    creds = ProviderCredentialManager(db_session, personal_settings)
    await creds.store_oauth_token(
        provider_key=UPSTOX_PROVIDER_KEY,
        access_token="mock-upstox-access-token",
    )

    bundle = await upstox_adapter.fetch_fundamentals(
        instrument=rel,
        reference_price=Decimal("1280.0000"),
        reference_price_currency="INR",
    )
    assert bundle.provenance.redistribution_scope == "PERSONAL_ONLY"
    assert bundle.provenance.is_sample is False
    assert bundle.profile is not None
    assert bundle.profile.headquarters is None  # not fabricated when omitted by Upstox
    assert bundle.profile.website_url is None
    latest = bundle.snapshots[-1]
    assert latest.revenue_ttm == Decimal("9900000000000.0000")  # 990,000 Cr * 10,000,000
    assert latest.revenue_growth_yoy_pct == Decimal("10.0000")

    # Registry MUST isolate Upstox personal fundamentals strictly to owner@example.com
    registry = FundamentalsProviderRegistry(
        db_session,
        personal_settings,
        adapters={UPSTOX_FUNDAMENTALS_PROVIDER_KEY: upstox_adapter},
    )
    owner_provider = registry.get_provider(MarketCode.IN, acting_user_email="owner@example.com")
    other_user_provider = registry.get_provider(
        MarketCode.IN,
        acting_user_email="other@example.com",
    )
    anon_provider = registry.get_provider(MarketCode.IN, acting_user_email=None)

    assert owner_provider.provider_key == UPSTOX_FUNDAMENTALS_PROVIDER_KEY
    assert other_user_provider.provider_key == "sample"
    assert anon_provider.provider_key == "sample"


async def test_stock_fundamentals_endpoints_india_us_indices_and_auth(
    test_engine: AsyncEngine,
    db_session: AsyncSession,
) -> None:
    await seed_sample_market_data(db_session)

    session_factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    app = create_app()

    async def _override_get_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://localhost:5173",
    ) as client:
        # 1. India equity (RELIANCE -> INR, Ind-AS, 4 annual snapshots)
        rel_resp = await client.get("/api/v1/stocks/RELIANCE/fundamentals")
        assert rel_resp.status_code == 200, rel_resp.text
        rel_data = rel_resp.json()
        assert rel_data["is_applicable"] is True
        assert rel_data["currency"] == "INR"
        assert rel_data["provenance"]["is_sample"] is True
        assert rel_data["provenance"]["data_mode"] == "SAMPLE"
        assert rel_data["provenance"]["accounting_standard"] == "IND_AS"
        assert rel_data["profile"]["headquarters"] == "Mumbai, Maharashtra, India"
        assert len(rel_data["historical_snapshots"]) == 4
        assert rel_data["latest_snapshot"]["pe_ratio"] is not None
        assert "revenue_ttm" in rel_data["latest_snapshot"]["reported_fields"]

        # 2. India banking equity (HDFCBANK -> ROCE & Gross Profit honestly None)
        bank_resp = await client.get("/api/v1/stocks/HDFCBANK/fundamentals")
        assert bank_resp.status_code == 200
        bank_snap = bank_resp.json()["latest_snapshot"]
        assert bank_snap["roce_pct"] is None
        assert bank_snap["gross_profit_ttm"] is None
        assert "roce_pct" in bank_snap["metric_notes"]

        # 3. US equity (AAPL -> USD, US-GAAP, verified CIK)
        aapl_resp = await client.get("/api/v1/stocks/AAPL/fundamentals?market=US")
        assert aapl_resp.status_code == 200
        aapl_data = aapl_resp.json()
        assert aapl_data["currency"] == "USD"
        assert aapl_data["profile"]["cik"] == "0000320193"
        assert aapl_data["provenance"]["accounting_standard"] == "US_GAAP"

        # 4. US non-dividend equity (AMZN -> dividend_yield_pct is None with honest note)
        amzn_resp = await client.get("/api/v1/stocks/AMZN/fundamentals?market=US")
        assert amzn_resp.status_code == 200
        assert amzn_resp.json()["latest_snapshot"]["dividend_yield_pct"] is None

        # 5. Market index (NIFTY50 -> is_applicable=False, zero fabricated metrics)
        idx_resp = await client.get("/api/v1/stocks/NIFTY50/fundamentals")
        assert idx_resp.status_code == 200
        idx_data = idx_resp.json()
        assert idx_data["is_applicable"] is False
        assert idx_data["profile"] is None
        assert idx_data["latest_snapshot"] is None

        # 6. Unknown ticker -> 404
        assert (await client.get("/api/v1/stocks/NOPE999/fundamentals")).status_code == 404

        # 7. Fundamentals provider health endpoint (secret-free)
        health_resp = await client.get("/api/v1/providers/fundamentals/health")
        assert health_resp.status_code == 200
        health_list = health_resp.json()
        assert {h["market"] for h in health_list} == {"IN", "US"}
        assert all(h["status"] == "SAMPLE_ONLY" for h in health_list)

        # 8. Owner-only sync endpoint rejects unauthenticated (401) and non-owner (403)
        assert (
            await client.post(
                "/api/v1/providers/fundamentals/sample/sync",
                json={"symbol": "RELIANCE"},
            )
        ).status_code == 401

        await client.post(
            "/api/v1/auth/register",
            json={
                "email": "regular-user@example.com",
                "full_name": "Regular User",
                "password": "UserPass123",
            },
        )
        await client.post(
            "/api/v1/auth/login",
            json={"email": "regular-user@example.com", "password": "UserPass123"},
        )
        sync_forbidden = await client.post(
            "/api/v1/providers/fundamentals/sample/sync",
            json={"symbol": "RELIANCE"},
            headers=csrf_headers(client),
        )
        assert sync_forbidden.status_code == 403
