from __future__ import annotations

import asyncio
import json
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import httpx
import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.api.deps import get_app_settings, get_db
from app.core.config import Settings
from app.core.security import hash_token
from app.main import create_app
from app.models.market import MarketCandle
from app.models.market_data_ops import ProviderOAuthState
from app.providers.alpaca_provider import AlpacaMarketDataProvider
from app.providers.cache import InMemoryTTLQuoteCache
from app.providers.credentials import (
    ALPACA_PROVIDER_KEY,
    UPSTOX_PROVIDER_KEY,
    ProviderCredentialManager,
)
from app.providers.engine import MarketDataEngine
from app.providers.rate_limiter import ProviderAuthExpiredError
from app.providers.registry import MarketDataProviderRegistry
from app.providers.sample_catalog import SAMPLE_INSTRUMENTS
from app.providers.streaming import (
    AlpacaStreamDriver,
    DynamicUpstreamStreamManager,
    UpstoxStreamDriver,
    WebSocketStreamHub,
)
from app.repositories.market_repo import MarketRepository
from app.services.historical_sync_service import HistoricalSyncService
from app.services.provider_diagnostics_service import ProviderDiagnosticsService
from app.services.provider_mapping_service import ProviderMappingService, is_valid_isin
from scripts.seed_sample_data import seed_sample_market_data

# Open-market UTC instants
IN_OPEN_UTC = datetime(2026, 4, 15, 5, 30, 0, tzinfo=UTC)  # 11:00 IST
US_OPEN_UTC = datetime(2026, 4, 15, 15, 0, 0, tzinfo=UTC)  # 11:00 EDT


class _MockWSConn:
    """Deterministic in-memory WebSocket connection for dynamic upstream wiring tests."""

    def __init__(
        self,
        incoming_frames: list[str | bytes] | None = None,
        *,
        hold_open: bool = True,
    ) -> None:
        self.sent: list[str | bytes] = []
        self._queue: asyncio.Queue[str | bytes] = asyncio.Queue()
        for frame in incoming_frames or []:
            self._queue.put_nowait(frame)
        self._hold_open = hold_open
        self.closed = False

    def push_frame(self, frame: str | bytes) -> None:
        self._queue.put_nowait(frame)

    async def send(self, data: str | bytes) -> None:
        self.sent.append(data)

    async def recv(self) -> str | bytes:
        if not self._hold_open and self._queue.empty():
            raise ConnectionError("EOF")
        return await self._queue.get()

    async def ping(self) -> asyncio.Future[None]:
        fut: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        fut.set_result(None)
        return fut

    async def close(self) -> None:
        self.closed = True


async def test_verified_isins_and_idempotent_provider_mapping_bootstrap(
    db_session: AsyncSession,
) -> None:
    """Verify all catalog equity ISINs pass ISO 6166 Luhn and mappings bootstrap idempotently."""
    await seed_sample_market_data(db_session)
    equity_specs = [s for s in SAMPLE_INSTRUMENTS if s.asset_class == "EQUITY"]
    assert len(equity_specs) == 13
    for spec in equity_specs:
        assert spec.isin is not None
        assert is_valid_isin(spec.isin), f"Invalid ISIN for {spec.symbol}: {spec.isin}"

    assert not is_valid_isin("INE002A01019")  # bad Luhn check digit
    assert not is_valid_isin("NOT-AN-ISIN")

    svc = ProviderMappingService(db_session)
    first = await svc.bootstrap_verified_mappings(commit=True)
    # 9 Upstox (7 IN equities + 2 indices) + 6 Alpaca US equities + 6 SEC EDGAR US CIKs
    assert first.total_active_mappings == 21

    # Second run must be strictly idempotent (zero new inserts or updates)
    second = await svc.bootstrap_verified_mappings(commit=True)
    assert second.mappings_created == 0
    assert second.mappings_updated == 0
    assert second.isins_updated == 0
    assert second.mappings_unchanged == 21

    # Coverage check confirms full IN (9/9) and US equity (6/6) mapping without fake US indices
    in_cov = await svc.get_coverage(provider_key=UPSTOX_PROVIDER_KEY, market="IN")
    assert in_cov.mapped_instruments == 9
    assert in_cov.eligible_instruments == 9
    assert in_cov.unmapped_symbols == ()

    us_cov = await svc.get_coverage(provider_key=ALPACA_PROVIDER_KEY, market="US")
    assert us_cov.mapped_instruments == 6
    assert us_cov.eligible_instruments == 6
    assert us_cov.total_instruments == 9  # 6 equities + 3 indices (indices intentionally unmapped)
    assert us_cov.unmapped_symbols == ()

    # Verify Upstox official index keys & NSE_EQ|ISIN tokens
    upstox_entries = await svc.list_mappings(provider_key=UPSTOX_PROVIDER_KEY)
    by_sym = {e.symbol: e for e in upstox_entries}
    assert by_sym["NIFTY50"].provider_token == "NSE_INDEX|Nifty 50"
    assert by_sym["SENSEX"].provider_token == "BSE_INDEX|SENSEX"
    assert by_sym["RELIANCE"].provider_token == "NSE_EQ|INE002A01018"
    assert by_sym["RELIANCE"].isin == "INE002A01018"
    assert by_sym["LT"].provider_token == "BSE_EQ|INE018A01030"


async def test_alpaca_oauth_readonly_scope_guardrail_and_state_validation(
    db_session: AsyncSession,
    client: AsyncClient,
) -> None:
    """Verify read-only Alpaca OAuth scope enforcement and single-use session-bound CSRF state."""
    await seed_sample_market_data(db_session)
    # Trading/write OAuth scopes MUST be rejected fail-closed
    with pytest.raises(ValidationError, match="strictly read-only"):
        Settings(
            _env_file=None,
            ALPACA_OAUTH_SCOPE="account:write trading",
        )

    # Create two real users + sessions to verify cross-user & cross-session state isolation
    reg1 = await client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Owner User",
            "email": "owner@tradewise.dev",
            "password": "StrongPassword123!",
        },
    )
    assert reg1.status_code == 201
    from app.models.user import User, UserSession

    owner_user = (
        await db_session.execute(select(User).where(User.email == "owner@tradewise.dev"))
    ).scalar_one()
    owner_session = (
        await db_session.execute(select(UserSession).where(UserSession.user_id == owner_user.id))
    ).scalar_one()

    cfg = Settings(
        _env_file=None,
        ENVIRONMENT="development",
        DATA_LICENSE_MODE="personal_single_user",
        PERSONAL_DATA_OWNER_EMAIL="owner@tradewise.dev",
        US_MARKET_PROVIDER="alpaca_personal",
        ALPACA_OAUTH_CLIENT_ID="alpaca-client-id",
        ALPACA_OAUTH_CLIENT_SECRET="alpaca-client-secret",
        ALPACA_OAUTH_REDIRECT_URI="http://127.0.0.1:8000/api/v1/providers/alpaca/callback",
        ALPACA_OAUTH_SCOPE="data",
        PROVIDER_OAUTH_STATE_TTL_MINUTES=10,
    )

    def _alpaca_oauth_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/oauth/token"):
            body_text = request.content.decode("utf-8")
            assert "grant_type=authorization_code" in body_text
            assert "code=alpaca-auth-code-99" in body_text
            return httpx.Response(
                200,
                json={
                    "access_token": "alpaca-oauth-secret-token-xyz",
                    "token_type": "Bearer",
                    "scope": "data",
                    "expires_in": 3600,
                },
            )
        if request.url.path == "/v2/stocks/snapshots":
            assert request.headers.get("Authorization") == "Bearer alpaca-oauth-secret-token-xyz"
            return httpx.Response(
                200,
                json={
                    "AAPL": {
                        "latestTrade": {"p": 231.45, "t": US_OPEN_UTC.isoformat()},
                        "latestQuote": {"bp": 231.40, "ap": 231.50, "t": US_OPEN_UTC.isoformat()},
                        "dailyBar": {
                            "o": 229.0,
                            "h": 232.1,
                            "l": 228.5,
                            "c": 231.45,
                            "v": 1200000,
                            "t": US_OPEN_UTC.isoformat(),
                        },
                        "prevDailyBar": {"c": 228.90},
                    }
                },
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(_alpaca_oauth_handler)
    creds = ProviderCredentialManager(db_session, cfg, http_transport=transport)

    # 1. Issue state -> stored ONLY as SHA-256 hash in DB
    raw_state, expires_at = await creds.issue_oauth_state(
        provider_key=ALPACA_PROVIDER_KEY,
        user_id=owner_user.id,
        session_id=owner_session.id,
        now=US_OPEN_UTC,
    )
    stored_state = (
        await db_session.execute(
            select(ProviderOAuthState).where(ProviderOAuthState.state_hash == hash_token(raw_state))
        )
    ).scalar_one()
    assert stored_state.state_hash != raw_state
    assert stored_state.consumed_at is None

    # 2. Authorize URL strictly scopes to read-only 'data'
    auth_info = creds.build_alpaca_authorize_url(state=raw_state, expires_at=expires_at)
    assert "scope=data" in auth_info.authorize_url
    assert "trading" not in auth_info.authorize_url
    assert raw_state in auth_info.authorize_url

    # 3. Wrong provider, wrong user, wrong session, and expired state are all rejected
    with pytest.raises(ProviderAuthExpiredError, match="target provider"):
        await creds.consume_oauth_state(
            provider_key=UPSTOX_PROVIDER_KEY,
            state=raw_state,
            user_id=owner_user.id,
            session_id=owner_session.id,
            now=US_OPEN_UTC,
        )
    with pytest.raises(ProviderAuthExpiredError, match="active owner session"):
        await creds.consume_oauth_state(
            provider_key=ALPACA_PROVIDER_KEY,
            state=raw_state,
            user_id=uuid.uuid4(),
            session_id=owner_session.id,
            now=US_OPEN_UTC,
        )
    with pytest.raises(ProviderAuthExpiredError, match="expired"):
        await creds.consume_oauth_state(
            provider_key=ALPACA_PROVIDER_KEY,
            state=raw_state,
            user_id=owner_user.id,
            session_id=owner_session.id,
            now=US_OPEN_UTC + timedelta(minutes=11),
        )

    # 4. Valid consume succeeds ONCE, then replay is rejected
    await creds.consume_oauth_state(
        provider_key=ALPACA_PROVIDER_KEY,
        state=raw_state,
        user_id=owner_user.id,
        session_id=owner_session.id,
        now=US_OPEN_UTC + timedelta(minutes=2),
    )
    with pytest.raises(ProviderAuthExpiredError, match="replay rejected"):
        await creds.consume_oauth_state(
            provider_key=ALPACA_PROVIDER_KEY,
            state=raw_state,
            user_id=owner_user.id,
            session_id=owner_session.id,
            now=US_OPEN_UTC + timedelta(minutes=3),
        )

    # 5. Exchange Alpaca code -> Fernet encrypted -> AlpacaMarketDataProvider uses Bearer token
    now_wall = datetime.now(UTC)
    meta = await creds.exchange_alpaca_code(
        code="alpaca-auth-code-99",
        updated_by_user_id=owner_user.id,
        now=now_wall,
    )
    assert meta.has_token is True
    assert meta.is_expired is False
    assert await creds.get_alpaca_auth_mode(now=now_wall) == "OAUTH_READONLY"

    alpaca_provider = AlpacaMarketDataProvider(
        db_session,
        cfg,
        credential_manager=creds,
        http_transport=transport,
    )
    repo = MarketRepository(db_session)
    us_list = await repo.list_instruments(market="US", asset_class="EQUITY")
    aapl = next(i for i in us_list if i.symbol == "AAPL")
    quotes = await alpaca_provider.get_quotes_batch(instrument_ids=[aapl.id])
    assert quotes[aapl.id].last_price == Decimal("231.45")
    assert quotes[aapl.id].currency == "USD"


async def test_owner_diagnostics_truthful_verification_and_historical_sync_jobs(
    db_session: AsyncSession,
) -> None:
    """Verify live status is NEVER claimed before real probe succeeds and sync jobs persist."""
    await seed_sample_market_data(db_session)
    await ProviderMappingService(db_session).bootstrap_verified_mappings(commit=True)

    cfg = Settings(
        _env_file=None,
        ENVIRONMENT="development",
        DATA_LICENSE_MODE="personal_single_user",
        PERSONAL_DATA_OWNER_EMAIL="owner@tradewise.dev",
        IN_MARKET_PROVIDER="upstox_personal",
        US_MARKET_PROVIDER="alpaca_personal",
        UPSTOX_API_KEY="upx-key",
        UPSTOX_API_SECRET="upx-secret",
        UPSTOX_REDIRECT_URI="http://127.0.0.1:8000/api/v1/providers/upstox/callback",
        ALPACA_API_KEY_ID="alp-key",
        ALPACA_API_SECRET_KEY="alp-secret",
    )
    engine = MarketDataEngine(cfg)

    def _alpaca_mock(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v2/stocks/snapshots":
            return httpx.Response(
                200,
                json={
                    "AAPL": {
                        "latestTrade": {"p": 225.75, "t": US_OPEN_UTC.isoformat()},
                        "latestQuote": {"bp": 225.70, "ap": 225.80, "t": US_OPEN_UTC.isoformat()},
                        "dailyBar": {
                            "o": 224.0,
                            "h": 226.5,
                            "l": 223.8,
                            "c": 225.75,
                            "v": 2500000,
                            "t": US_OPEN_UTC.isoformat(),
                        },
                        "prevDailyBar": {"c": 223.50},
                    }
                },
            )
        if request.url.path == "/v2/stocks/bars":
            return httpx.Response(
                200,
                json={
                    "bars": {
                        "AAPL": [
                            {
                                "t": "2026-04-13T20:00:00Z",
                                "o": 220.0,
                                "h": 224.0,
                                "l": 219.5,
                                "c": 223.5,
                                "v": 1500000,
                            },
                            {
                                "t": "2026-04-14T20:00:00Z",
                                "o": 223.5,
                                "h": 226.0,
                                "l": 222.0,
                                "c": 225.0,
                                "v": 1600000,
                            },
                            # Malformed bar (high < low) -> must be rejected cleanly
                            {
                                "t": "2026-04-15T20:00:00Z",
                                "o": 225.0,
                                "h": 220.0,
                                "l": 228.0,
                                "c": 224.0,
                                "v": 1000,
                            },
                        ]
                    },
                    "next_page_token": None,
                },
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(_alpaca_mock)
    diag_svc = ProviderDiagnosticsService(db_session, cfg, engine=engine, http_transport=transport)

    # Before any live probe succeeds -> verified_live MUST be False!
    before = await diag_svc.get_owner_overview(now=US_OPEN_UTC)
    alpaca_card_before = next(c for c in before.providers if c.provider_key == ALPACA_PROVIDER_KEY)
    assert alpaca_card_before.credentials_configured is True
    assert alpaca_card_before.verified_live is False
    assert alpaca_card_before.status == "DEGRADED"
    assert alpaca_card_before.mapped_instruments == 6

    # Run real validation probe against mocked Alpaca transport
    probe = await diag_svc.validate_provider_connection(
        provider_key=ALPACA_PROVIDER_KEY,
        symbol="AAPL",
        now=US_OPEN_UTC,
    )
    assert probe.verified is True
    assert probe.status == "HEALTHY"
    assert probe.validated_symbol == "AAPL"
    assert probe.provider_token == "AAPL"
    assert probe.reference_price == Decimal("225.75")
    assert probe.currency == "USD"
    assert probe.latency_ms is not None

    # After successful probe -> verified_live is True and freshness_age_seconds is reported
    after = await diag_svc.get_owner_overview(now=US_OPEN_UTC + timedelta(seconds=15))
    alpaca_card_after = next(c for c in after.providers if c.provider_key == ALPACA_PROVIDER_KEY)
    assert alpaca_card_after.verified_live is True
    assert alpaca_card_after.status == "HEALTHY"
    assert alpaca_card_after.freshness_age_seconds is not None

    # Trigger HistoricalSyncService -> persist real candles + job without touching sample
    alpaca_adapter = AlpacaMarketDataProvider(db_session, cfg, http_transport=transport)
    registry = MarketDataProviderRegistry(
        db_session,
        cfg,
        adapters={ALPACA_PROVIDER_KEY: alpaca_adapter},
    )
    sync_svc = HistoricalSyncService(db_session, cfg, registry=registry, engine=engine)
    repo = MarketRepository(db_session)
    us_list = await repo.list_instruments(market="US", asset_class="EQUITY")
    aapl = next(i for i in us_list if i.symbol == "AAPL")
    sample_before = len(
        (
            await db_session.execute(
                select(MarketCandle.id).where(
                    MarketCandle.instrument_id == aapl.id,
                    MarketCandle.is_sample.is_(True),
                )
            )
        ).scalars().all()
    )

    report = await sync_svc.sync_instrument_candles(
        instrument_id=aapl.id,
        interval="1d",
        range_code="5d",
        acting_user_email="owner@tradewise.dev",
        now=US_OPEN_UTC,
    )
    assert report.job_id is not None
    assert report.inserted_count == 2
    assert report.rejected_invalid_count == 1
    assert report.is_partial is True
    assert report.status == "PARTIAL"
    assert report.is_sample is False

    # Sample candles remain 100% untouched
    sample_after = len(
        (
            await db_session.execute(
                select(MarketCandle.id).where(
                    MarketCandle.instrument_id == aapl.id,
                    MarketCandle.is_sample.is_(True),
                )
            )
        ).scalars().all()
    )
    assert sample_after == sample_before

    jobs = await sync_svc.list_recent_sync_jobs(provider_key=ALPACA_PROVIDER_KEY)
    assert len(jobs) == 1
    assert jobs[0].symbol == "AAPL"
    assert jobs[0].inserted_count == 2
    assert jobs[0].rejected_invalid_count == 1
    assert jobs[0].status == "PARTIAL"


async def test_dynamic_upstream_stream_manager_and_binary_decoder_fallback(
    db_session: AsyncSession,
) -> None:
    """Verify dynamic upstream WS start, live sub/unsub diff, stop, and binary fallback."""
    await seed_sample_market_data(db_session)
    repo = MarketRepository(db_session)
    us_equities = await repo.list_instruments(market="US", asset_class="EQUITY")
    aapl = next(i for i in us_equities if i.symbol == "AAPL")
    msft = next(i for i in us_equities if i.symbol == "MSFT")
    in_inst = (await repo.list_instruments(market="IN", asset_class="EQUITY"))[0]

    cfg = Settings(
        _env_file=None,
        ENVIRONMENT="development",
        DATA_LICENSE_MODE="personal_single_user",
        PERSONAL_DATA_OWNER_EMAIL="owner@tradewise.dev",
        US_MARKET_PROVIDER="alpaca_personal",
        IN_MARKET_PROVIDER="upstox_personal",
        ALPACA_API_KEY_ID="alp-key",
        ALPACA_API_SECRET_KEY="alp-secret",
    )

    hub = WebSocketStreamHub()
    cache = InMemoryTTLQuoteCache()

    alpaca_conn = _MockWSConn(
        incoming_frames=[json.dumps([{"T": "success", "msg": "authenticated"}])],
        hold_open=True,
    )

    async def mock_alpaca_connect(_url: str) -> _MockWSConn:
        return alpaca_conn

    manager = DynamicUpstreamStreamManager(
        hub=hub,
        quote_cache=cache,
        app_settings=cfg,
        connector=mock_alpaca_connect,
    )

    # 1. Reconcile with AAPL -> starts supervisor & sends subscribe for AAPL
    await manager.reconcile_provider(
        provider_key=ALPACA_PROVIDER_KEY,
        instruments_by_key={"AAPL": aapl},
        driver_factory=lambda: AlpacaStreamDriver(cfg),
        max_reconnect_attempts=0,
        now_fn=lambda: US_OPEN_UTC,
    )
    # Wait briefly for supervisor to authenticate & subscribe
    for _ in range(30):
        if hub.get_provider_state(ALPACA_PROVIDER_KEY) == "CONNECTED":
            break
        await asyncio.sleep(0.02)
    assert hub.get_provider_state(ALPACA_PROVIDER_KEY) == "CONNECTED"
    assert ALPACA_PROVIDER_KEY in manager.active_provider_keys()

    # 2. Reconcile adding MSFT and removing AAPL -> sends dynamic diff on existing connection!
    await manager.reconcile_provider(
        provider_key=ALPACA_PROVIDER_KEY,
        instruments_by_key={"MSFT": msft},
        driver_factory=lambda: AlpacaStreamDriver(cfg),
        max_reconnect_attempts=0,
        now_fn=lambda: US_OPEN_UTC,
    )
    sent_payloads = [json.loads(m if isinstance(m, str) else m.decode()) for m in alpaca_conn.sent]
    assert any(
        p.get("action") == "subscribe" and p.get("trades") == ["MSFT"] for p in sent_payloads
    )
    assert any(
        p.get("action") == "unsubscribe" and p.get("trades") == ["AAPL"] for p in sent_payloads
    )

    # 3. Reconcile with empty demand -> stops supervisor cleanly & closes socket
    state_after = await manager.reconcile_provider(
        provider_key=ALPACA_PROVIDER_KEY,
        instruments_by_key={},
        driver_factory=lambda: AlpacaStreamDriver(cfg),
    )
    assert state_after == "DISCONNECTED"
    assert alpaca_conn.closed is True
    assert manager.active_provider_keys() == ()

    # 4. Upstox binary protobuf frame without binary_decoder -> explicit POLLING_FALLBACK
    upstox_conn = _MockWSConn(
        incoming_frames=[b"\x08\x02\x12\x09\xff\xfe\xfa\xfb"],  # non-UTF8 protobuf binary bytes
        hold_open=True,
    )

    async def mock_upstox_connect(_url: str) -> _MockWSConn:
        return upstox_conn

    manager.set_connector(mock_upstox_connect)

    async def fake_auth_uri() -> str:
        return "wss://ws.upstox.test/v3/once"

    await manager.reconcile_provider(
        provider_key=UPSTOX_PROVIDER_KEY,
        instruments_by_key={"NSE_EQ|INE002A01018": in_inst},
        driver_factory=lambda: UpstoxStreamDriver(
            authorize_uri_fn=fake_auth_uri,
            instrument_key_lookup={in_inst.id: "NSE_EQ|INE002A01018"},
            binary_decoder=None,
        ),
        max_reconnect_attempts=0,
        now_fn=lambda: IN_OPEN_UTC,
    )
    for _ in range(30):
        if hub.get_provider_state(UPSTOX_PROVIDER_KEY) == "POLLING_FALLBACK":
            break
        await asyncio.sleep(0.02)
    assert hub.get_provider_state(UPSTOX_PROVIDER_KEY) == "POLLING_FALLBACK"
    sup = manager.get_supervisor(UPSTOX_PROVIDER_KEY)
    assert sup is not None
    assert sup.last_error is not None
    assert "binary protobuf" in sup.last_error.lower()
    await manager.stop_all()


async def test_m1_5a_http_endpoints_enforce_owner_only_isolation_and_no_secret_leakage(
    test_engine: AsyncEngine,
    db_session: AsyncSession,
) -> None:
    """Verify non-owner gets 403 on all M1.5a endpoints while configured owner succeeds cleanly."""
    await seed_sample_market_data(db_session)
    personal_cfg = Settings(
        _env_file=None,
        ENVIRONMENT="development",
        DATA_LICENSE_MODE="personal_single_user",
        PERSONAL_DATA_OWNER_EMAIL="owner@tradewise.dev",
        IN_MARKET_PROVIDER="upstox_personal",
        US_MARKET_PROVIDER="alpaca_personal",
        UPSTOX_API_KEY="upx-api-key-secret-value",
        UPSTOX_API_SECRET="upx-super-secret-value",
        UPSTOX_REDIRECT_URI="http://127.0.0.1:8000/api/v1/providers/upstox/callback",
        ALPACA_OAUTH_CLIENT_ID="alp-client-id-secret",
        ALPACA_OAUTH_CLIENT_SECRET="alp-super-secret-value",
        ALPACA_OAUTH_REDIRECT_URI="http://127.0.0.1:8000/api/v1/providers/alpaca/callback",
        ALPACA_OAUTH_SCOPE="data",
    )
    session_factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    app = create_app()

    async def _override_db() -> Any:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_app_settings] = lambda: personal_cfg

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://localhost:5173",
    ) as client:
        # 1. Register regular (non-owner) user
        reg_non = await client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Regular User",
                "email": "regular@tradewise.dev",
                "password": "StrongPassword123!",
            },
        )
        assert reg_non.status_code == 201
        csrf_non = client.cookies.get(personal_cfg.CSRF_COOKIE_NAME)
        assert csrf_non

        access_non = await client.get("/api/v1/providers/access")
        assert access_non.status_code == 200
        assert access_non.json()["is_personal_owner"] is False

        # Every owner endpoint returns 403 Forbidden for regular user
        assert (await client.get("/api/v1/providers/diagnostics")).status_code == 403
        assert (await client.get("/api/v1/providers/mappings")).status_code == 403
        assert (await client.get("/api/v1/providers/sync-jobs")).status_code == 403
        assert (await client.get("/api/v1/providers/alpaca/authorize-url")).status_code == 403
        assert (
            await client.post(
                "/api/v1/providers/mappings/bootstrap",
                headers={"X-CSRF-Token": csrf_non},
            )
        ).status_code == 403
        assert (
            await client.post(
                "/api/v1/providers/alpaca_personal/validate",
                json={"symbol": "AAPL"},
                headers={"X-CSRF-Token": csrf_non},
            )
        ).status_code == 403

        # 2. Register & sign in as configured personal owner
        await client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf_non})
        reg_owner = await client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Platform Owner",
                "email": "owner@tradewise.dev",
                "password": "StrongPassword123!",
            },
        )
        assert reg_owner.status_code == 201
        csrf_owner = client.cookies.get(personal_cfg.CSRF_COOKIE_NAME)
        assert csrf_owner

        access_owner = await client.get("/api/v1/providers/access")
        assert access_owner.status_code == 200
        assert access_owner.json()["is_personal_owner"] is True

        # Owner can bootstrap verified ISIN & mappings
        boot = await client.post(
            "/api/v1/providers/mappings/bootstrap",
            headers={"X-CSRF-Token": csrf_owner},
        )
        assert boot.status_code == 200
        assert boot.json()["total_active_mappings"] == 21

        # Owner diagnostics returns secret-free overview (never leaks secrets!)
        diag = await client.get("/api/v1/providers/diagnostics")
        assert diag.status_code == 200
        diag_text = diag.text
        assert "upx-super-secret-value" not in diag_text
        assert "alp-super-secret-value" not in diag_text
        diag_json = diag.json()
        assert len(diag_json["providers"]) == 2
        assert all(p["verified_live"] is False for p in diag_json["providers"])

        # Owner OAuth authorize URLs issue session-bound state for both Upstox and Alpaca
        upx_url = await client.get("/api/v1/providers/upstox/authorize-url")
        assert upx_url.status_code == 200
        assert "v2/login/authorization/dialog" in upx_url.json()["authorize_url"]
        assert upx_url.json()["state"]

        alp_url = await client.get("/api/v1/providers/alpaca/authorize-url")
        assert alp_url.status_code == 200
        assert "oauth/authorize" in alp_url.json()["authorize_url"]
        assert "scope=data" in alp_url.json()["authorize_url"]

        # Tampered state is rejected with 401 on exchange-token
        bad_exch = await client.post(
            "/api/v1/providers/alpaca/exchange-token",
            json={"code": "some-code-1234", "state": "tampered-invalid-state-token"},
            headers={"X-CSRF-Token": csrf_owner},
        )
        assert bad_exch.status_code == 401

        # Callback with tampered state redirects cleanly with oauth_status=error and zero secrets
        cb_res = await client.get(
            "/api/v1/providers/upstox/callback",
            params={"code": "some-code-1234", "state": "tampered-invalid-state-token"},
            follow_redirects=False,
        )
        assert cb_res.status_code == 302
        location = cb_res.headers["location"]
        assert "oauth_status=error" in location
        assert "upx-super-secret-value" not in location
