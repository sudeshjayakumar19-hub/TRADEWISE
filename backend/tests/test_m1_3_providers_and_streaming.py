from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.api.deps import get_app_settings, get_db
from app.core.config import Settings
from app.core.encryption import SecretDecryptionError, decrypt_secret, encrypt_secret
from app.core.markets import MarketCode
from app.main import create_app
from app.models.market_data_ops import InstrumentProviderMapping, ProviderOAuthToken
from app.providers.alpaca_provider import AlpacaMarketDataProvider
from app.providers.cache import InMemoryTTLQuoteCache
from app.providers.credentials import (
    UPSTOX_PROVIDER_KEY,
    ProviderCredentialManager,
    next_upstox_daily_expiry,
)
from app.providers.engine import get_market_data_engine
from app.providers.rate_limiter import (
    ProviderAuthExpiredError,
    ProviderRateLimitError,
    ProviderTransientError,
)
from app.providers.registry import MarketDataProviderRegistry
from app.providers.streaming import (
    AlpacaStreamDriver,
    UpstoxStreamDriver,
    UpstreamStreamSupervisor,
    WebSocketStreamHub,
)
from app.providers.upstox_provider import UpstoxMarketDataProvider
from app.providers.validator import MarketDataValidationError
from app.repositories.market_repo import MarketRepository
from scripts.seed_sample_data import seed_sample_market_data

IN_OPEN_UTC = datetime(2026, 4, 15, 5, 0, tzinfo=UTC)  # 10:30 IST
US_OPEN_UTC = datetime(2026, 4, 15, 15, 0, tzinfo=UTC)  # 11:00 EDT


class _MockWebSocketConn:
    """In-memory async WebSocket transport double for deterministic streaming tests."""

    def __init__(
        self,
        incoming_frames: list[str | bytes | Exception],
        *,
        hang_ping: bool = False,
        block_after_frames: bool = False,
    ) -> None:
        self._incoming: asyncio.Queue[str | bytes | Exception] = asyncio.Queue()
        for frame in incoming_frames:
            self._incoming.put_nowait(frame)
        self.sent: list[str | bytes] = []
        self.closed = False
        self._hang_ping = hang_ping
        self._block_after_frames = block_after_frames
        self.ping_count = 0

    async def send(self, data: str | bytes) -> None:
        self.sent.append(data)

    async def recv(self) -> str | bytes:
        if self._incoming.empty() and not self._block_after_frames:
            raise ConnectionError("Mock WebSocket EOF")
        item = await self._incoming.get()
        if isinstance(item, Exception):
            raise item
        return item

    async def ping(self) -> asyncio.Future[None]:
        self.ping_count += 1
        loop = asyncio.get_running_loop()
        fut: asyncio.Future[None] = loop.create_future()
        if not self._hang_ping:
            fut.set_result(None)
        return fut

    async def close(self) -> None:
        self.closed = True


def test_fernet_encryption_roundtrip_and_tamper_rejection() -> None:
    """Encrypted OAuth tokens round-trip cleanly and reject wrong keys or tampering."""
    secret_key = "test-strong-secret-key-at-least-32-chars"
    raw_token = "upstox-live-secret-access-token-12345"

    ciphertext = encrypt_secret(raw_token, app_secret=secret_key)
    assert raw_token not in ciphertext
    assert decrypt_secret(ciphertext, app_secret=secret_key) == raw_token

    # Wrong key rejected
    with pytest.raises(SecretDecryptionError):
        decrypt_secret(ciphertext, app_secret="different-wrong-key-at-least-32-chars")

    # Tampered ciphertext rejected
    tampered = ciphertext[:-4] + "AAAA"
    with pytest.raises(SecretDecryptionError):
        decrypt_secret(tampered, app_secret=secret_key)


def test_upstox_daily_expiry_ist_cutoff() -> None:
    """Upstox access tokens expire daily at 03:30 AM IST."""
    # 02:00 IST on Apr 15 (20:30 UTC Apr 14) -> expires same morning 03:30 IST (22:00 UTC Apr 14)
    before_cutoff = datetime(2026, 4, 14, 20, 30, tzinfo=UTC)
    assert next_upstox_daily_expiry(before_cutoff) == datetime(2026, 4, 14, 22, 0, tzinfo=UTC)

    # 10:00 IST on 2026-04-15 (04:30 UTC Apr 15) -> expires next day 03:30 IST (22:00 UTC Apr 15)
    after_cutoff = datetime(2026, 4, 15, 4, 30, tzinfo=UTC)
    assert next_upstox_daily_expiry(after_cutoff) == datetime(2026, 4, 15, 22, 0, tzinfo=UTC)


async def test_upstox_oauth_exchange_encrypted_storage_and_expiry(
    db_session: AsyncSession,
) -> None:
    """Verify official Upstox OAuth2 code exchange, encrypted DB storage, and expiry check."""
    cfg = Settings(
        _env_file=None,
        ENVIRONMENT="development",
        DATA_LICENSE_MODE="personal_single_user",
        PERSONAL_DATA_OWNER_EMAIL="owner@tradewise.dev",
        IN_MARKET_PROVIDER="upstox_personal",
        UPSTOX_API_KEY="upstox-key-id",
        UPSTOX_API_SECRET="upstox-super-secret",
        UPSTOX_REDIRECT_URI="http://127.0.0.1:8000/api/v1/providers/upstox/callback",
    )

    seen_requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_requests.append(request)
        assert request.method == "POST"
        assert request.url.path == "/v2/login/authorization/token"
        body_params = parse_qs(request.content.decode("utf-8"))
        assert body_params["grant_type"] == ["authorization_code"]
        assert body_params["client_id"] == ["upstox-key-id"]
        assert body_params["client_secret"] == ["upstox-super-secret"]
        assert body_params["code"] == ["auth-code-999"]
        return httpx.Response(200, json={"access_token": "plain-upstox-jwt-token-xyz"})

    creds = ProviderCredentialManager(
        db_session,
        cfg,
        http_transport=httpx.MockTransport(handler),
    )

    # 1. Authorize URL matches official Upstox v2 dialog endpoint
    auth_info = creds.build_upstox_authorize_url(state="fixed-state")
    parsed_url = urlparse(auth_info.authorize_url)
    qs = parse_qs(parsed_url.query)
    assert parsed_url.path == "/v2/login/authorization/dialog"
    assert qs["response_type"] == ["code"]
    assert qs["client_id"] == ["upstox-key-id"]
    assert qs["state"] == ["fixed-state"]

    # 2. Exchange authorization code & verify ciphertext stored (never plaintext!)
    meta = await creds.exchange_upstox_code(code="auth-code-999", now=IN_OPEN_UTC)
    assert meta.has_token is True
    assert meta.is_expired is False
    assert len(seen_requests) == 1

    db_row = (
        await db_session.execute(
            select(ProviderOAuthToken).where(ProviderOAuthToken.provider_key == UPSTOX_PROVIDER_KEY)
        )
    ).scalar_one()
    assert "plain-upstox-jwt-token-xyz" not in db_row.encrypted_access_token

    # 3. Valid token decrypts cleanly before expiry
    decrypted = await creds.get_valid_oauth_token(UPSTOX_PROVIDER_KEY, now=IN_OPEN_UTC)
    assert decrypted.access_token == "plain-upstox-jwt-token-xyz"

    # 4. Expired token fails closed with ProviderAuthExpiredError
    past_expiry = IN_OPEN_UTC + timedelta(days=2)
    with pytest.raises(ProviderAuthExpiredError, match="expired"):
        await creds.get_valid_oauth_token(UPSTOX_PROVIDER_KEY, now=past_expiry)

    # 5. Revoke deletes stored token cleanly
    assert await creds.revoke_oauth_token(UPSTOX_PROVIDER_KEY) is True
    with pytest.raises(ProviderAuthExpiredError, match="No active OAuth"):
        await creds.get_valid_oauth_token(UPSTOX_PROVIDER_KEY, now=IN_OPEN_UTC)


async def test_upstox_provider_quotes_candles_ws_auth_and_error_handling(
    db_session: AsyncSession,
) -> None:
    """Verify Upstox v2 quotes, v3 candles, v3 WS authorize, 401/429/503, and malformed JSON."""
    await seed_sample_market_data(db_session)
    repo = MarketRepository(db_session)
    in_inst = (await repo.list_instruments(market="IN", asset_class="EQUITY"))[0]
    in_inst.isin = "INE002A01018"
    mapping = InstrumentProviderMapping(
        instrument_id=in_inst.id,
        provider_key=UPSTOX_PROVIDER_KEY,
        provider_symbol=in_inst.symbol,
        provider_token="NSE_EQ|INE002A01018",
        exchange_segment="NSE_EQ",
    )
    db_session.add(mapping)
    await db_session.commit()

    cfg = Settings(
        _env_file=None,
        ENVIRONMENT="development",
        DATA_LICENSE_MODE="personal_single_user",
        PERSONAL_DATA_OWNER_EMAIL="owner@tradewise.dev",
        IN_MARKET_PROVIDER="upstox_personal",
        UPSTOX_API_KEY="upstox-key",
    )
    creds = ProviderCredentialManager(db_session, cfg)
    await creds.store_oauth_token(
        provider_key=UPSTOX_PROVIDER_KEY,
        access_token="valid-upstox-token",
        expires_at=datetime.now(UTC) + timedelta(hours=8),
    )

    mode = {"behavior": "ok"}

    def transport_handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer valid-upstox-token"
        if mode["behavior"] == "401":
            return httpx.Response(401, json={"status": "error"})
        if mode["behavior"] == "429":
            return httpx.Response(429, headers={"Retry-After": "2.5"}, json={"status": "error"})
        if mode["behavior"] == "503":
            return httpx.Response(503, text="Service Unavailable")
        if mode["behavior"] == "malformed":
            return httpx.Response(200, json={"status": "success", "data": "not-a-dict"})

        if request.url.path == "/v2/market-quote/quotes":
            return httpx.Response(
                200,
                json={
                    "status": "success",
                    "data": {
                        f"NSE_EQ:{in_inst.symbol}": {
                            "instrument_token": "NSE_EQ|INE002A01018",
                            "symbol": in_inst.symbol,
                            "last_price": 1352.45,
                            "volume": 2450100,
                            "net_change": 12.45,
                            "timestamp": "2026-04-15T10:30:00+05:30",
                            "ohlc": {
                                "open": 1341.0,
                                "high": 1358.2,
                                "low": 1338.5,
                                "close": 1340.0,
                            },
                            "depth": {
                                "buy": [{"price": 1352.40, "quantity": 200, "orders": 3}],
                                "sell": [{"price": 1352.50, "quantity": 150, "orders": 2}],
                            },
                        }
                    },
                },
            )
        if request.url.path.startswith("/v3/historical-candle/"):
            # Official Upstox V3 returns reverse-chronological bars
            return httpx.Response(
                200,
                json={
                    "status": "success",
                    "data": {
                        "candles": [
                            [
                                "2026-04-15T00:00:00+05:30",
                                1341.0,
                                1358.2,
                                1338.5,
                                1352.45,
                                2450100,
                                0,
                            ],
                            [
                                "2026-04-14T00:00:00+05:30",
                                1325.0,
                                1345.0,
                                1320.0,
                                1340.0,
                                1980000,
                                0,
                            ],
                        ]
                    },
                },
            )
        if request.url.path == "/v3/feed/market-data-feed/authorize":
            return httpx.Response(
                200,
                json={
                    "status": "success",
                    "data": {
                        "authorized_redirect_uri": "wss://ws.upstox.test/v3/feed?code=one-time"
                    },
                },
            )
        return httpx.Response(404)

    provider = UpstoxMarketDataProvider(
        db_session,
        cfg,
        credential_manager=creds,
        http_transport=httpx.MockTransport(transport_handler),
    )

    # 1. Quote normalization
    quote = await provider.get_quote(instrument_id=in_inst.id)
    assert quote is not None
    assert quote.currency == "INR"
    assert quote.exchange == in_inst.exchange
    assert quote.last_price == Decimal("1352.45")
    assert quote.previous_close == Decimal("1340.0")
    assert quote.bid_price == Decimal("1352.4")
    assert quote.ask_price == Decimal("1352.5")
    assert quote.provenance.is_sample is False
    assert quote.provenance.redistribution_scope == "PERSONAL_ONLY"

    # 2. V3 historical candles normalized to ascending UTC order
    series = await provider.get_candles(instrument_id=in_inst.id, interval="1d", range_code="1m")
    assert series is not None
    assert len(series.candles) == 2
    assert series.candles[0].timestamp < series.candles[1].timestamp
    assert series.candles[1].close == Decimal("1352.45")

    # 3. V3 WebSocket authorize URI
    ws_uri = await provider.authorize_websocket_feed()
    assert ws_uri == "wss://ws.upstox.test/v3/feed?code=one-time"

    # 4. Error mapping: 401 -> AuthExpired, 429 -> RateLimit, 503 -> Transient, malformed -> Val
    mode["behavior"] = "401"
    with pytest.raises(ProviderAuthExpiredError):
        await provider.get_quote(instrument_id=in_inst.id)

    mode["behavior"] = "429"
    with pytest.raises(ProviderRateLimitError) as rl_exc:
        await provider.get_quote(instrument_id=in_inst.id)
    assert rl_exc.value.retry_after_seconds == pytest.approx(2.5)

    mode["behavior"] = "503"
    with pytest.raises(ProviderTransientError):
        await provider.get_quote(instrument_id=in_inst.id)

    mode["behavior"] = "malformed"
    with pytest.raises(MarketDataValidationError):
        await provider.get_quote(instrument_id=in_inst.id)


async def test_alpaca_provider_snapshots_paginated_bars_and_error_handling(
    db_session: AsyncSession,
) -> None:
    """Verify Alpaca v2 snapshots, paginated bars, IEX vs delayed_sip modes, and HTTP errors."""
    await seed_sample_market_data(db_session)
    repo = MarketRepository(db_session)
    us_inst = (await repo.list_instruments(market="US", asset_class="EQUITY"))[0]

    cfg = Settings(
        _env_file=None,
        ENVIRONMENT="development",
        DATA_LICENSE_MODE="personal_single_user",
        PERSONAL_DATA_OWNER_EMAIL="owner@tradewise.dev",
        US_MARKET_PROVIDER="alpaca_personal",
        ALPACA_API_KEY_ID="PK_TEST_KEY",
        ALPACA_API_SECRET_KEY="SK_TEST_SECRET",
        ALPACA_DATA_FEED="delayed_sip",
    )

    mode = {"behavior": "ok"}

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["APCA-API-KEY-ID"] == "PK_TEST_KEY"
        assert request.headers["APCA-API-SECRET-KEY"] == "SK_TEST_SECRET"
        if mode["behavior"] == "401":
            return httpx.Response(401, json={"message": "unauthorized"})
        if mode["behavior"] == "429":
            return httpx.Response(429, headers={"Retry-After": "1.5"}, json={"message": "too many"})
        if mode["behavior"] == "500":
            return httpx.Response(500, json={"message": "internal error"})
        if mode["behavior"] == "malformed":
            return httpx.Response(200, json={"bars": "not-an-object"})

        if request.url.path == f"/v2/stocks/{us_inst.symbol}/snapshot":
            assert request.url.params["feed"] == "delayed_sip"
            return httpx.Response(
                200,
                json={
                    "latestTrade": {
                        "t": "2026-04-15T14:45:00.123456789Z",
                        "p": 195.42,
                        "s": 100,
                    },
                    "latestQuote": {
                        "t": "2026-04-15T14:45:00.200000000Z",
                        "bp": 195.40,
                        "ap": 195.44,
                    },
                    "dailyBar": {
                        "t": "2026-04-15T04:00:00Z",
                        "o": 193.00,
                        "h": 196.10,
                        "l": 192.50,
                        "c": 195.42,
                        "v": 41200000,
                    },
                    "prevDailyBar": {
                        "t": "2026-04-14T04:00:00Z",
                        "c": 192.00,
                    },
                },
            )
        if request.url.path == "/v2/stocks/bars":
            token = request.url.params.get("page_token")
            if token is None:
                return httpx.Response(
                    200,
                    json={
                        "bars": {
                            us_inst.symbol: [
                                {
                                    "t": "2026-04-13T04:00:00Z",
                                    "o": 190.0,
                                    "h": 192.0,
                                    "l": 189.0,
                                    "c": 191.5,
                                    "v": 30000000,
                                }
                            ]
                        },
                        "next_page_token": "PAGE_2",
                    },
                )
            return httpx.Response(
                200,
                json={
                    "bars": {
                        us_inst.symbol: [
                            {
                                "t": "2026-04-14T04:00:00Z",
                                "o": 191.5,
                                "h": 193.0,
                                "l": 190.5,
                                "c": 192.0,
                                "v": 32000000,
                            }
                        ]
                    },
                    "next_page_token": None,
                },
            )
        return httpx.Response(404)

    provider = AlpacaMarketDataProvider(
        db_session,
        cfg,
        http_transport=httpx.MockTransport(handler),
    )

    # 1. Snapshot with delayed_sip properly labels DELAYED (15m)
    quote = await provider.get_quote(instrument_id=us_inst.id)
    assert quote is not None
    assert quote.currency == "USD"
    assert quote.last_price == Decimal("195.42")
    assert quote.bid_price == Decimal("195.4")
    assert quote.ask_price == Decimal("195.44")
    assert quote.provenance.data_mode == "DELAYED"
    assert quote.provenance.delay_minutes == 15
    assert quote.provenance.is_sample is False
    assert quote.provenance.redistribution_scope == "PERSONAL_ONLY"

    # 2. Paginated historical bars across 2 pages
    series = await provider.get_candles(instrument_id=us_inst.id, interval="1d", range_code="1m")
    assert series is not None
    assert len(series.candles) == 2
    assert series.candles[0].close == Decimal("191.5")
    assert series.candles[1].close == Decimal("192.0")

    # 3. Error mapping
    mode["behavior"] = "401"
    with pytest.raises(ProviderAuthExpiredError):
        await provider.get_quote(instrument_id=us_inst.id)

    mode["behavior"] = "429"
    with pytest.raises(ProviderRateLimitError) as rl_exc:
        await provider.get_quote(instrument_id=us_inst.id)
    assert rl_exc.value.retry_after_seconds == pytest.approx(1.5)

    mode["behavior"] = "500"
    with pytest.raises(ProviderTransientError):
        await provider.get_quote(instrument_id=us_inst.id)

    mode["behavior"] = "malformed"
    with pytest.raises(MarketDataValidationError):
        await provider.get_candles(instrument_id=us_inst.id, interval="1d", range_code="1m")


async def test_websocket_supervisor_reconnect_heartbeat_and_owner_fanout(
    db_session: AsyncSession,
) -> None:
    """Verify Alpaca WS auth, heartbeat timeout reconnect, malformed drop, and owner-only fanout."""
    await seed_sample_market_data(db_session)
    repo = MarketRepository(db_session)
    us_inst = (await repo.list_instruments(market="US", asset_class="EQUITY"))[0]

    cfg = Settings(
        _env_file=None,
        ENVIRONMENT="development",
        DATA_LICENSE_MODE="personal_single_user",
        PERSONAL_DATA_OWNER_EMAIL="owner@tradewise.dev",
        US_MARKET_PROVIDER="alpaca_personal",
        ALPACA_API_KEY_ID="PK_WS",
        ALPACA_API_SECRET_KEY="SK_WS",
        ALPACA_DATA_FEED="iex",
    )

    # Connection 1: authenticates, then hangs on ping -> heartbeat watchdog must force reconnect!
    conn1 = _MockWebSocketConn(
        incoming_frames=[json.dumps([{"T": "success", "msg": "authenticated"}])],
        hang_ping=True,
        block_after_frames=True,
    )
    # Connection 2: authenticates, receives 1 malformed frame + 1 valid trade tick, then EOF
    conn2 = _MockWebSocketConn(
        incoming_frames=[
            json.dumps([{"T": "success", "msg": "authenticated"}]),
            "not-valid-json{{{",
            json.dumps(
                [
                    {
                        "T": "t",
                        "S": us_inst.symbol,
                        "p": 212.75,
                        "t": US_OPEN_UTC.isoformat().replace("+00:00", "Z"),
                    }
                ]
            ),
        ],
        hang_ping=False,
        block_after_frames=False,
    )
    conns = [conn1, conn2]
    connected_urls: list[str] = []

    async def mock_connect(url: str) -> _MockWebSocketConn:
        connected_urls.append(url)
        return conns.pop(0)

    hub = WebSocketStreamHub()
    cache = InMemoryTTLQuoteCache()

    # Owner subscriber authorized for alpaca_personal; non-owner strictly sample-only!
    _owner_id, owner_queue = hub.register_subscriber(
        allowed_provider_keys=frozenset({"sample", "alpaca_personal"}),
        instrument_ids=[us_inst.id],
    )
    _other_id, other_queue = hub.register_subscriber(
        allowed_provider_keys=frozenset({"sample"}),
        instrument_ids=[us_inst.id],
    )

    supervisor = UpstreamStreamSupervisor(
        driver=AlpacaStreamDriver(cfg),
        connector=mock_connect,
        hub=hub,
        quote_cache=cache,
        app_settings=cfg,
        instruments_by_key={us_inst.symbol: us_inst},
        heartbeat_interval_seconds=0.02,
        heartbeat_timeout_seconds=0.02,
        reconnect_base_delay=0.01,
        reconnect_max_delay=0.05,
        max_reconnect_attempts=1,
        now_fn=lambda: US_OPEN_UTC,
    )

    task = supervisor.start()
    await asyncio.wait_for(task, timeout=5.0)

    assert len(connected_urls) >= 2
    assert connected_urls[0].endswith("/v2/iex")
    assert supervisor.heartbeat_timeouts >= 1
    assert supervisor.reconnect_count >= 1
    assert supervisor.malformed_frames_dropped == 1
    assert supervisor.ticks_processed == 1
    assert conn1.closed is True

    # Owner received the live tick; non-owner queue remained completely empty!
    received = owner_queue.get_nowait()
    assert received.symbol == us_inst.symbol
    assert received.last_price == Decimal("212.75")
    assert other_queue.empty() is True

    # Cache was populated with the validated live tick
    cached = cache.get(
        market="US",
        instrument_id=us_inst.id,
        provider_key="alpaca_personal",
        now=US_OPEN_UTC + timedelta(seconds=2),
    )
    assert cached is not None
    assert cached.last_price == Decimal("212.75")


async def test_upstox_ws_driver_authorize_subscribe_and_parse(
    db_session: AsyncSession,
) -> None:
    """Verify Upstox V3 WebSocket driver authorize URI, binary subscribe, and LTPC parsing."""
    await seed_sample_market_data(db_session)
    repo = MarketRepository(db_session)
    in_inst = (await repo.list_instruments(market="IN", asset_class="EQUITY"))[0]
    upstox_key = "NSE_EQ|INE002A01018"

    cfg = Settings(
        _env_file=None,
        ENVIRONMENT="development",
        DATA_LICENSE_MODE="personal_single_user",
        PERSONAL_DATA_OWNER_EMAIL="owner@tradewise.dev",
        IN_MARKET_PROVIDER="upstox_personal",
    )

    async def fake_authorize() -> str:
        return "wss://ws.upstox.test/v3/authorized?token=once"

    conn = _MockWebSocketConn(
        incoming_frames=[
            json.dumps(
                {
                    "type": "live_feed",
                    "feeds": {
                        upstox_key: {
                            "ltpc": {
                                "ltp": 1360.50,
                                "cp": 1345.00,
                                "ltt": int(IN_OPEN_UTC.timestamp() * 1000),
                            }
                        }
                    },
                }
            ).encode("utf-8")
        ],
        block_after_frames=False,
    )

    async def mock_connect(url: str) -> _MockWebSocketConn:
        assert url == "wss://ws.upstox.test/v3/authorized?token=once"
        return conn

    hub = WebSocketStreamHub()
    cache = InMemoryTTLQuoteCache()
    _sub_id, queue = hub.register_subscriber(
        allowed_provider_keys=frozenset({"sample", "upstox_personal"}),
        instrument_ids=[in_inst.id],
    )

    driver = UpstoxStreamDriver(
        authorize_uri_fn=fake_authorize,
        instrument_key_lookup={in_inst.id: upstox_key},
    )
    supervisor = UpstreamStreamSupervisor(
        driver=driver,
        connector=mock_connect,
        hub=hub,
        quote_cache=cache,
        app_settings=cfg,
        instruments_by_key={upstox_key: in_inst},
        heartbeat_interval_seconds=5.0,
        max_reconnect_attempts=0,
        now_fn=lambda: IN_OPEN_UTC,
    )
    await asyncio.wait_for(supervisor.start(), timeout=5.0)

    # Verify V3 subscribe was sent as binary UTF-8 bytes
    assert len(conn.sent) == 1
    assert isinstance(conn.sent[0], bytes)
    sub_msg = json.loads(conn.sent[0].decode("utf-8"))
    assert sub_msg["method"] == "sub"
    assert sub_msg["data"]["instrumentKeys"] == [upstox_key]

    tick = queue.get_nowait()
    assert tick.currency == "INR"
    assert tick.last_price == Decimal("1360.5")
    assert tick.provenance.provider_key == "upstox_personal"


async def test_provider_oauth_routes_and_ws_endpoint_enforce_owner_isolation(
    client: AsyncClient,
    db_session: AsyncSession,
    test_engine: Any,
) -> None:
    """Verify non-owners receive 403 on provider OAuth routes and WS rejects bad Origin/unauth."""
    # Register a regular (non-owner) user under default sample mode
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Regular Trader",
            "email": "regular@tradewise.dev",
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201

    # Non-owner / sample mode MUST get 403 on Upstox authorize-url
    auth_url_res = await client.get("/api/v1/providers/upstox/authorize-url")
    assert auth_url_res.status_code == 403

    # Verify registry auto-wires Upstox (IN) and Alpaca (US) ONLY for configured owner
    personal_cfg = Settings(
        _env_file=None,
        ENVIRONMENT="development",
        DATA_LICENSE_MODE="personal_single_user",
        PERSONAL_DATA_OWNER_EMAIL="owner@tradewise.dev",
        IN_MARKET_PROVIDER="upstox_personal",
        US_MARKET_PROVIDER="alpaca_personal",
        UPSTOX_API_KEY="key-in",
        ALPACA_API_KEY_ID="key-us",
        ALPACA_API_SECRET_KEY="secret-us",
    )
    reg_svc = MarketDataProviderRegistry(db_session, personal_cfg)
    assert isinstance(
        reg_svc.get_provider(MarketCode.IN, acting_user_email="owner@tradewise.dev"),
        UpstoxMarketDataProvider,
    )
    assert isinstance(
        reg_svc.get_provider(MarketCode.US, acting_user_email="owner@tradewise.dev"),
        AlpacaMarketDataProvider,
    )
    # Non-owner gets SampleDatasetProvider for both IN and US
    assert (
        reg_svc.get_provider(MarketCode.IN, acting_user_email="regular@tradewise.dev").provider_key
        == "sample"
    )
    assert (
        reg_svc.get_provider(MarketCode.US, acting_user_email="regular@tradewise.dev").provider_key
        == "sample"
    )

    # Test WebSocket security: unauthenticated & bad Origin rejected; authenticated user accepted
    from sqlalchemy.ext.asyncio import async_sessionmaker

    session_factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    app = create_app()

    async def _override_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_app_settings] = lambda: personal_cfg

    with TestClient(app) as sync_client:
        # 1. Unauthenticated WebSocket rejected with 1008
        with pytest.raises(WebSocketDisconnect) as unauth_exc:
            with sync_client.websocket_connect("/api/v1/ws/markets"):
                pass
        assert unauth_exc.value.code == 1008

        # 2. Disallowed Origin rejected even with session cookie
        session_cookie = client.cookies.get(personal_cfg.SESSION_COOKIE_NAME)
        assert session_cookie
        with pytest.raises(WebSocketDisconnect) as origin_exc:
            with sync_client.websocket_connect(
                "/api/v1/ws/markets",
                headers={
                    "origin": "https://evil.example.com",
                    "cookie": f"{personal_cfg.SESSION_COOKIE_NAME}={session_cookie}",
                },
            ):
                pass
        assert origin_exc.value.code == 1008

        # 3. Authenticated regular user connects with valid Origin -> strictly sample-only channel!
        with sync_client.websocket_connect(
            "/api/v1/ws/markets",
            headers={
                "origin": "http://localhost:5173",
                "cookie": f"{personal_cfg.SESSION_COOKIE_NAME}={session_cookie}",
            },
        ) as ws:
            welcome = ws.receive_json()
            assert welcome["type"] == "connected"
            assert welcome["allowed_providers"] == ["sample"]
            ws.send_json({"action": "ping"})
            assert ws.receive_json() == {"type": "pong"}

    # Clean up shared hub state
    get_market_data_engine().stream_hub.clear()
