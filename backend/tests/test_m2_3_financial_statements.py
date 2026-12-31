from __future__ import annotations

from decimal import Decimal

import httpx
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models.market import Instrument
from app.providers.engine import MarketDataEngine
from app.providers.fundamentals.sec_edgar_provider import SecEdgarFundamentalsProvider
from scripts.seed_sample_data import seed_sample_market_data


async def test_financial_statements_annual_quarterly_and_consolidation(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await seed_sample_market_data(db_session)

    # 1. India Annual Consolidated (RELIANCE -> IND_AS, INR in Crores)
    in_ann = await client.get(
        "/api/v1/stocks/RELIANCE/financials?period_type=annual&consolidation=consolidated"
    )
    assert in_ann.status_code == 200, in_ann.text
    data = in_ann.json()
    assert data["symbol"] == "RELIANCE"
    assert data["market"] == "IN"
    assert data["currency"] == "INR"
    assert data["accounting_standard"] == "IND_AS"
    assert "Crores" in data["display_unit_label"]
    assert data["is_applicable"] is True
    assert data["provenance"]["is_sample"] is True
    assert "ANNUAL" in data["available_period_types"]
    assert "QUARTERLY" in data["available_period_types"]
    assert "CONSOLIDATED" in data["available_consolidations"]
    assert "STANDALONE" in data["available_consolidations"]
    assert len(data["periods"]) == 4

    inc_keys = {r["line_key"]: r for r in data["income_statement"]}
    bs_keys = {r["line_key"]: r for r in data["balance_sheet"]}
    cf_keys = {r["line_key"]: r for r in data["cash_flow"]}
    assert {
        "revenue",
        "cost_of_revenue",
        "gross_profit",
        "operating_expenses",
        "operating_income",
        "net_income",
        "eps_diluted",
    }.issubset(inc_keys)
    assert {
        "total_assets",
        "current_assets",
        "non_current_assets",
        "total_liabilities",
        "current_liabilities",
        "non_current_liabilities",
        "total_equity",
        "cash_and_equivalents",
        "total_debt",
    }.issubset(bs_keys)
    assert {
        "operating_cash_flow",
        "investing_cash_flow",
        "financing_cash_flow",
        "capital_expenditures",
        "free_cash_flow",
    }.issubset(cf_keys)

    # Verify exact YoY calculation on latest FY revenue (FY2025 vs FY2024)
    rev_cells = inc_keys["revenue"]["values"]
    rev_2024 = Decimal(rev_cells[-2]["value"])
    rev_2025 = Decimal(rev_cells[-1]["value"])
    expected_yoy = (((rev_2025 - rev_2024) / rev_2024) * Decimal("100")).quantize(Decimal("0.01"))
    assert Decimal(rev_cells[-1]["yoy_change_pct"]) == expected_yoy
    assert rev_cells[-1]["qoq_change_pct"] is None  # QoQ only applies to quarterly

    # Verify financial analysis summary populated
    analysis = data["analysis"]
    assert analysis is not None
    assert Decimal(analysis["revenue_cagr_pct"]) > Decimal("0")
    assert analysis["profitable_periods_count"] == 4
    assert len(analysis["chart_series"]) == 4

    # 2. India Quarterly Consolidated (8 quarters with both YoY & QoQ on recent quarters)
    in_q = await client.get(
        "/api/v1/stocks/RELIANCE/financials?period_type=quarterly&consolidation=consolidated&limit=8"
    )
    assert in_q.status_code == 200, in_q.text
    q_data = in_q.json()
    assert q_data["period_type"] == "QUARTERLY"
    assert len(q_data["periods"]) == 8
    q_rev = next(r for r in q_data["income_statement"] if r["line_key"] == "revenue")["values"]
    assert q_rev[-1]["yoy_change_pct"] is not None
    assert q_rev[-1]["qoq_change_pct"] is not None

    # 3. India Standalone works and differs honestly from Consolidated
    in_sa = await client.get(
        "/api/v1/stocks/RELIANCE/financials?period_type=annual&consolidation=standalone"
    )
    assert in_sa.status_code == 200
    sa_data = in_sa.json()
    assert sa_data["consolidation_type"] == "STANDALONE"
    assert len(sa_data["periods"]) == 4
    sa_rev_row = next(r for r in sa_data["income_statement"] if r["line_key"] == "revenue")
    sa_rev = Decimal(sa_rev_row["values"][-1]["value"])
    assert sa_rev < rev_2025

    # 4. US Annual Consolidated (AAPL -> US_GAAP, USD in Millions) & Standalone honestly unavailable
    us_ann = await client.get("/api/v1/stocks/AAPL/financials?market=US&period_type=annual")
    assert us_ann.status_code == 200
    us_data = us_ann.json()
    assert us_data["currency"] == "USD"
    assert us_data["accounting_standard"] == "US_GAAP"
    assert "Millions" in us_data["display_unit_label"]
    assert len(us_data["periods"]) == 4

    us_sa = await client.get(
        "/api/v1/stocks/AAPL/financials?market=US&period_type=annual&consolidation=standalone"
    )
    assert us_sa.status_code == 200
    assert us_sa.json()["periods"] == []
    assert "No annual standalone" in us_sa.json()["inapplicable_reason"]


async def test_financial_statements_banking_missing_lines_and_index_inapplicability(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await seed_sample_market_data(db_session)

    # Banking entity: Gross Profit, Current Assets/Liabilities remain None (never coerced to 0)
    bank_resp = await client.get("/api/v1/stocks/HDFCBANK/financials?period_type=annual")
    assert bank_resp.status_code == 200
    bank_data = bank_resp.json()
    gp_row = next(r for r in bank_data["income_statement"] if r["line_key"] == "gross_profit")
    assert all(cell["value"] is None for cell in gp_row["values"])
    ca_row = next(r for r in bank_data["balance_sheet"] if r["line_key"] == "current_assets")
    assert all(cell["value"] is None for cell in ca_row["values"])
    assert bank_data["analysis"]["latest_current_ratio"] is None

    # Market index returns honest inapplicable state
    idx_resp = await client.get("/api/v1/stocks/NIFTY50/financials")
    assert idx_resp.status_code == 200
    idx_data = idx_resp.json()
    assert idx_data["is_applicable"] is False
    assert idx_data["periods"] == []
    assert "market index" in idx_data["inapplicable_reason"].lower()


async def test_sec_edgar_quarterly_10q_and_restatement_amendment_handling(
    db_session: AsyncSession,
) -> None:
    await seed_sample_market_data(db_session)
    aapl = (
        await db_session.execute(
            select(Instrument).where(Instrument.symbol == "AAPL", Instrument.market == "US")
        )
    ).scalar_one()

    submissions = {
        "name": "Apple Inc.",
        "sicDescription": "Electronic Computers",
        "fiscalYearEnd": "0930",
        "addresses": {"business": {"city": "Cupertino", "stateOrCountry": "CA"}},
        "website": "https://www.apple.com",
    }
    companyfacts = {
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
                            # Original 10-K superseded by later 10-K/A restatement
                            {
                                "form": "10-K",
                                "fy": 2024,
                                "start": "2023-10-01",
                                "end": "2024-09-28",
                                "filed": "2024-11-01",
                                "accn": "0000320193-24-000100",
                                "val": 390000000000,
                            },
                            {
                                "form": "10-K/A",
                                "fy": 2024,
                                "start": "2023-10-01",
                                "end": "2024-09-28",
                                "filed": "2024-12-15",
                                "accn": "0000320193-24-000199",
                                "val": 391500000000,
                            },
                            # Quarterly 10-Q Q1 FY2025 (~90 days)
                            {
                                "form": "10-Q",
                                "fy": 2025,
                                "fp": "Q1",
                                "start": "2024-09-29",
                                "end": "2024-12-28",
                                "filed": "2025-01-31",
                                "accn": "0000320193-25-000010",
                                "val": 124300000000,
                            },
                        ]
                    }
                },
                "NetIncomeLoss": {
                    "units": {
                        "USD": [
                            {
                                "form": "10-K/A",
                                "fy": 2024,
                                "start": "2023-10-01",
                                "end": "2024-09-28",
                                "filed": "2024-12-15",
                                "accn": "0000320193-24-000199",
                                "val": 94000000000,
                            },
                            {
                                "form": "10-Q",
                                "fy": 2025,
                                "fp": "Q1",
                                "start": "2024-09-29",
                                "end": "2024-12-28",
                                "filed": "2025-01-31",
                                "accn": "0000320193-25-000010",
                                "val": 36330000000,
                            },
                        ]
                    }
                },
                "NetCashProvidedByUsedInOperatingActivities": {
                    "units": {
                        "USD": [
                            {
                                "form": "10-K/A",
                                "fy": 2024,
                                "start": "2023-10-01",
                                "end": "2024-09-28",
                                "filed": "2024-12-15",
                                "accn": "0000320193-24-000199",
                                "val": 118000000000,
                            }
                        ]
                    }
                },
                "PaymentsToAcquirePropertyPlantAndEquipment": {
                    "units": {
                        "USD": [
                            {
                                "form": "10-K/A",
                                "fy": 2024,
                                "start": "2023-10-01",
                                "end": "2024-09-28",
                                "filed": "2024-12-15",
                                "accn": "0000320193-24-000199",
                                "val": 9500000000,
                            }
                        ]
                    }
                },
            },
        }
    }

    def _handler(request: httpx.Request) -> httpx.Response:
        if "submissions" in str(request.url):
            return httpx.Response(200, json=submissions)
        if "companyfacts" in str(request.url):
            return httpx.Response(200, json=companyfacts)
        return httpx.Response(404)

    custom_settings = Settings(
        DATA_LICENSE_MODE="personal_single_user",
        US_FUNDAMENTALS_PROVIDER="sec_edgar",
        SEC_EDGAR_USER_AGENT="TRADEWISE-Test/1.0 (qa@tradewise.local)",
    )
    provider = SecEdgarFundamentalsProvider(
        db_session,
        custom_settings,
        engine=MarketDataEngine(custom_settings),
        transport=httpx.MockTransport(_handler),
    )
    bundle = await provider.fetch_fundamentals(instrument=aapl)

    annuals = [p for p in bundle.periods if p.period_type == "ANNUAL"]
    quarterlies = [p for p in bundle.periods if p.period_type == "QUARTERLY"]
    assert len(annuals) == 1
    assert len(quarterlies) == 1
    # Amended 10-K/A value superseded original 10-K cleanly and preserved form_type="10-K/A"
    assert annuals[0].form_type == "10-K/A"
    ann_lines = {ln.line_key: ln.value for ln in annuals[0].lines}
    assert ann_lines["revenue"] == Decimal("391500000000")
    assert ann_lines["free_cash_flow"] == Decimal("108500000000.0000")
    # Missing lines remain None (never coerced to 0)
    assert ann_lines["investing_cash_flow"] is None
    assert quarterlies[0].period_label == "Q1 FY2025"
    q_lines = {ln.line_key: ln.value for ln in quarterlies[0].lines}
    assert q_lines["revenue"] == Decimal("124300000000")
