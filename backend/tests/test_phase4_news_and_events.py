from __future__ import annotations

import httpx
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.api.deps import get_app_settings, get_db
from app.core.config import Settings
from app.main import create_app
from app.providers.news.catalog_and_providers import parse_rss_xml_feed
from app.services.news_service import NewsAndEventsService
from scripts.seed_sample_data import seed_sample_market_data
from tests.conftest import csrf_headers

SAMPLE_RSS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Test Financial Wire</title>
    <item>
      <guid>rss-item-rel-001</guid>
      <title>RELIANCE reports quarterly earnings expansion across retail</title>
      <link>https://example.org/news/rel-001</link>
      <description>Quarterly update highlighting retail growth.</description>
      <pubDate>Mon, 29 Dec 2025 10:00:00 GMT</pubDate>
    </item>
    <item>
      <guid>rss-item-fomc-002</guid>
      <title>Federal Reserve FOMC inflation commentary moves US yields</title>
      <link>https://example.org/news/fomc-002</link>
      <description>Macro policy outlook.</description>
      <pubDate>Mon, 29 Dec 2025 11:00:00 GMT</pubDate>
    </item>
  </channel>
</rss>"""


async def _make_client(
    test_engine: AsyncEngine,
    *,
    owner_email: str | None = None,
    license_mode: str = "sample",
) -> AsyncClient:
    session_factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    app = create_app()
    custom_settings = Settings(
        DATA_LICENSE_MODE=license_mode,  # type: ignore[arg-type]
        PERSONAL_DATA_OWNER_EMAIL=owner_email,
    )

    async def _override_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_app_settings] = lambda: custom_settings
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver")


async def _auth_user(client: AsyncClient, email: str, name: str) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword!123", "full_name": name},
    )
    assert reg.status_code == 201, reg.text
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPassword!123"},
    )
    assert login.status_code == 200, login.text


def test_rss_xml_parser_extracts_symbols_and_categories() -> None:
    records = parse_rss_xml_feed(
        SAMPLE_RSS_XML,
        feed_url="https://example.org/feed.xml",
        market="IN",
        known_symbols={"RELIANCE", "TCS", "AAPL"},
    )
    assert len(records) == 2
    assert records[0].related_symbols == ("RELIANCE",)
    assert records[0].category == "EARNINGS"
    assert records[0].is_sample is False
    assert records[1].category == "MACRO"


@pytest.mark.asyncio
async def test_news_and_events_api_filtering_and_watchlist_auth(
    test_engine: AsyncEngine,
    db_session: AsyncSession,
) -> None:
    await seed_sample_market_data(db_session)
    async with await _make_client(test_engine, owner_email="owner@example.com") as client:
        # Public sample feed
        res = await client.get("/api/v1/news?market=IN")
        assert res.status_code == 200
        body = res.json()
        assert body["data_mode"] == "SAMPLE"
        assert body["is_sample"] is True
        assert len(body["articles"]) >= 3
        assert all(a["market"] == "IN" for a in body["articles"])

        # Symbol filter
        rel_res = await client.get("/api/v1/news?symbol=RELIANCE")
        assert rel_res.status_code == 200
        assert len(rel_res.json()["articles"]) >= 1
        assert all("RELIANCE" in a["related_symbols"] for a in rel_res.json()["articles"])

        # Official filings filter
        off_res = await client.get("/api/v1/news?official_only=true")
        assert off_res.status_code == 200
        assert all(a["is_official_filing"] is True for a in off_res.json()["articles"])

        # Unauthenticated watchlist filter rejected with 401
        unauth_wl = await client.get("/api/v1/news?watchlist_only=true")
        assert unauth_wl.status_code == 401

        # Corporate and macro events calendars
        corp = await client.get("/api/v1/events/corporate?market=US")
        assert corp.status_code == 200
        assert len(corp.json()) >= 2
        assert all(e["market"] == "US" for e in corp.json())

        macro = await client.get("/api/v1/events/macro?region=IN")
        assert macro.status_code == 200
        assert len(macro.json()) >= 1
        assert all(e["region"] == "IN" for e in macro.json())

        # Non-owner cannot trigger manual refresh
        await _auth_user(client, "viewer@example.com", "Viewer")
        deny = await client.post("/api/v1/news/refresh", headers=csrf_headers(client))
        assert deny.status_code == 403


@pytest.mark.asyncio
async def test_news_rss_refresh_deduplication_via_mock_transport(
    db_session: AsyncSession,
) -> None:
    await seed_sample_market_data(db_session)
    mock_transport = httpx.MockTransport(
        lambda _req: httpx.Response(200, text=SAMPLE_RSS_XML)
    )
    settings = Settings(
        DATA_LICENSE_MODE="personal_single_user",
        PERSONAL_DATA_OWNER_EMAIL="owner@example.com",
    )
    svc = NewsAndEventsService(db=db_session, app_settings=settings)

    first = await svc.refresh_feeds(
        rss_feeds=[("IN", "https://example.org/feed.xml")],
        transport=mock_transport,
    )
    assert first.last_status == "COMPLETED"
    assert first.articles_count >= 10

    # Second refresh must be idempotent (zero duplicate rows added)
    second = await svc.refresh_feeds(
        rss_feeds=[("IN", "https://example.org/feed.xml")],
        transport=mock_transport,
    )
    assert second.articles_count == first.articles_count
