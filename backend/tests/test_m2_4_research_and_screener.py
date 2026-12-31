from __future__ import annotations

from decimal import Decimal

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from scripts.seed_sample_data import seed_sample_market_data
from tests.conftest import csrf_headers


async def test_stock_research_citations_technical_context_and_non_advisory(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await seed_sample_market_data(db_session)

    resp = await client.get("/api/v1/stocks/RELIANCE/research")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["symbol"] == "RELIANCE"
    assert data["market"] == "IN"
    assert data["currency"] == "INR"
    assert data["business_overview"]
    assert data["ai_context_ready"] is True
    assert data["citations_count"] == len(data["strengths"]) + len(data["risk_watchpoints"])
    assert data["citations_count"] >= 1
    assert len(data["filing_references"]) >= 1

    # Every insight must carry a verifiable citation and zero buy/sell directives
    forbidden = ("buy now", "strong buy", "guaranteed return", "price target")
    for item in [*data["strengths"], *data["risk_watchpoints"]]:
        assert item["citation"]["source_label"]
        assert item["citation"]["metric_key"]
        assert item["citation"]["metric_value"]
        combined = f"{item['title']} {item['detail']}".lower()
        for phrase in forbidden:
            assert phrase not in combined

    tech = data["technical_context"]
    assert Decimal(tech["latest_close"]) > Decimal("0")
    assert tech["sma_20"] is not None
    assert tech["rsi_14"] is not None
    assert tech["atr_14"] is not None
    assert len(tech["summary_notes"]) >= 2


async def test_stock_comparison_same_market_and_cross_market_rejection(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await seed_sample_market_data(db_session)

    ok_resp = await client.get("/api/v1/stocks/compare?symbols=RELIANCE,TCS,INFY&market=IN")
    assert ok_resp.status_code == 200, ok_resp.text
    payload = ok_resp.json()
    assert payload["market"] == "IN"
    assert payload["currency"] == "INR"
    assert [item["symbol"] for item in payload["items"]] == ["RELIANCE", "TCS", "INFY"]

    # Rejects cross-market symbol inside IN market (404 for US ticker under IN)
    cross = await client.get("/api/v1/stocks/compare?symbols=RELIANCE,AAPL&market=IN")
    assert cross.status_code == 404

    # Rejects <2 symbols
    single = await client.get("/api/v1/stocks/compare?symbols=RELIANCE&market=IN")
    assert single.status_code == 422


async def test_market_screener_and_sector_breadth_separation(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await seed_sample_market_data(db_session)

    in_resp = await client.get("/api/v1/markets/IN/screener?sort_by=market_cap&sort_dir=desc")
    assert in_resp.status_code == 200, in_resp.text
    in_data = in_resp.json()
    assert in_data["market"] == "IN"
    assert in_data["currency"] == "INR"
    assert in_data["total_matched"] >= 5
    assert all(item["currency"] == "INR" for item in in_data["items"])
    assert len(in_data["sector_breadth"]) >= 1

    # Filter by ROE & check US market isolation
    us_resp = await client.get("/api/v1/markets/US/screener?min_roe=15&sort_by=roe_pct")
    assert us_resp.status_code == 200, us_resp.text
    us_data = us_resp.json()
    assert us_data["market"] == "US"
    assert us_data["currency"] == "USD"
    assert all(item["currency"] == "USD" for item in us_data["items"])
    assert all(Decimal(item["roe_pct"]) >= Decimal("15") for item in us_data["items"])


async def test_workspace_preferences_density_and_dashboard_persistence(
    client: AsyncClient,
) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "prefs-m24@example.com",
            "full_name": "Preferences Tester",
            "password": "StrongPassword123",
        },
    )
    assert reg.status_code == 201
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "prefs-m24@example.com", "password": "StrongPassword123"},
    )
    assert login.status_code == 200

    patch_resp = await client.patch(
        "/api/v1/users/me/preferences",
        headers=csrf_headers(client),
        json={
            "density_mode": "compact",
            "dashboard_config_json": '{"order":["pulse","workspaces"],"hidden":["health"]}',
        },
    )
    assert patch_resp.status_code == 200, patch_resp.text
    updated = patch_resp.json()
    assert updated["density_mode"] == "compact"
    assert '"hidden":["health"]' in updated["dashboard_config_json"]
