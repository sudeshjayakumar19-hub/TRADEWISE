from __future__ import annotations

import asyncio
import json
import logging
import random
import uuid
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Protocol

from app.core.config import Settings
from app.core.market_hours import get_market_session_info
from app.core.markets import MarketCode
from app.models.market import Instrument
from app.providers.base import (
    DataMode,
    DataProvenance,
    QuoteSnapshot,
    StreamConnectionState,
)
from app.providers.cache import InMemoryTTLQuoteCache, resolve_ttl_seconds
from app.providers.rate_limiter import ProviderAuthExpiredError
from app.providers.validator import MarketDataValidationError, validate_quote

logger = logging.getLogger(__name__)


class BinaryDecoderUnavailableError(RuntimeError):
    """Raised when an upstream feed sends binary frames without a configured decoder."""


class WebSocketConnection(Protocol):
    """Minimal async WebSocket transport contract (supports websockets lib & mock transports)."""

    async def send(self, data: str | bytes) -> None: ...

    async def recv(self) -> str | bytes: ...

    async def ping(self) -> Awaitable[Any]: ...

    async def close(self) -> None: ...


WebSocketConnector = Callable[[str], Awaitable[WebSocketConnection]]


class UpstreamStreamDriver(Protocol):
    """Provider-specific protocol adapter plugged into UpstreamStreamSupervisor."""

    provider_key: str
    market: MarketCode

    async def get_connect_url(self) -> str: ...

    async def authenticate(self, conn: WebSocketConnection) -> None: ...

    async def send_subscribe(
        self,
        conn: WebSocketConnection,
        instruments: Sequence[Instrument],
    ) -> None: ...

    async def send_unsubscribe(
        self,
        conn: WebSocketConnection,
        instruments: Sequence[Instrument],
    ) -> None: ...

    def parse_frame(
        self,
        raw_frame: str | bytes,
        instruments_by_key: dict[str, Instrument],
    ) -> list[QuoteSnapshot]: ...


def _to_dec(raw: object) -> Decimal | None:
    if raw is None:
        return None
    try:
        dec = Decimal(str(raw))
        return dec if dec.is_finite() and dec > Decimal("0") else None
    except (InvalidOperation, ValueError, TypeError):
        return None


def _parse_iso_utc(raw: object) -> datetime:
    if isinstance(raw, (int, float)):
        sec = float(raw) / 1000.0 if float(raw) > 1e11 else float(raw)
        return datetime.fromtimestamp(sec, tz=UTC)
    if isinstance(raw, str) and raw.strip():
        text = raw.strip().replace("Z", "+00:00")
        if "." in text:
            dot = text.index(".")
            tz = max(text.find("+", dot), text.find("-", dot))
            if tz != -1 and tz - dot - 1 > 6:
                text = f"{text[: dot + 1]}{text[dot + 1 : dot + 7]}{text[tz:]}"
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is not None:
            return dt.astimezone(UTC)
    raise MarketDataValidationError("INVALID_TIMESTAMP", f"Invalid stream timestamp: {raw!r}")


class AlpacaStreamDriver:
    """Official Alpaca Market Data v2 WebSocket driver (wss://stream.data.alpaca.markets/v2/{feed})."""

    provider_key: str = "alpaca_personal"
    market: MarketCode = MarketCode.US

    def __init__(self, app_settings: Settings) -> None:
        self._settings = app_settings
        self._feed = app_settings.ALPACA_DATA_FEED
        self._provider_name = f"Alpaca Market Data ({self._feed.upper()} · Personal)"

    async def get_connect_url(self) -> str:
        return f"{self._settings.ALPACA_STREAM_BASE_URL.rstrip('/')}/v2/{self._feed}"

    async def authenticate(self, conn: WebSocketConnection) -> None:
        if not self._settings.ALPACA_API_KEY_ID or not self._settings.ALPACA_API_SECRET_KEY:
            raise ProviderAuthExpiredError(
                self.provider_key,
                "Alpaca API credentials missing for WebSocket auth.",
            )
        await conn.send(
            json.dumps(
                {
                    "action": "auth",
                    "key": self._settings.ALPACA_API_KEY_ID,
                    "secret": self._settings.ALPACA_API_SECRET_KEY,
                }
            )
        )
        raw = await conn.recv()
        try:
            messages = json.loads(raw if isinstance(raw, str) else raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise ProviderAuthExpiredError(
                self.provider_key,
                "Malformed Alpaca WebSocket auth response.",
            ) from exc

        if isinstance(messages, dict):
            messages = [messages]
        if not isinstance(messages, list):
            raise ProviderAuthExpiredError(
                self.provider_key,
                "Unexpected Alpaca WebSocket auth payload.",
            )

        for msg in messages:
            if not isinstance(msg, dict):
                continue
            if msg.get("T") == "error":
                raise ProviderAuthExpiredError(
                    self.provider_key,
                    f"Alpaca WebSocket auth rejected: {msg.get('msg', 'unauthorized')}",
                )
            if msg.get("T") == "success" and msg.get("msg") == "authenticated":
                return

        raise ProviderAuthExpiredError(
            self.provider_key,
            "Alpaca WebSocket did not confirm authentication.",
        )

    async def send_subscribe(
        self,
        conn: WebSocketConnection,
        instruments: Sequence[Instrument],
    ) -> None:
        symbols = [inst.symbol for inst in instruments if inst.market == "US"]
        if not symbols:
            return
        await conn.send(
            json.dumps({"action": "subscribe", "trades": symbols, "quotes": symbols})
        )

    async def send_unsubscribe(
        self,
        conn: WebSocketConnection,
        instruments: Sequence[Instrument],
    ) -> None:
        symbols = [inst.symbol for inst in instruments if inst.market == "US"]
        if not symbols:
            return
        await conn.send(
            json.dumps({"action": "unsubscribe", "trades": symbols, "quotes": symbols})
        )

    def parse_frame(
        self,
        raw_frame: str | bytes,
        instruments_by_key: dict[str, Instrument],
    ) -> list[QuoteSnapshot]:
        text = raw_frame if isinstance(raw_frame, str) else raw_frame.decode("utf-8")
        payload = json.loads(text)
        messages = payload if isinstance(payload, list) else [payload]
        now = datetime.now(UTC)
        session = get_market_session_info(MarketCode.US, now=now)
        mode: DataMode = "DELAYED" if self._feed == "delayed_sip" else "REALTIME"
        delay = 15 if mode == "DELAYED" else 0

        quotes: list[QuoteSnapshot] = []
        for msg in messages:
            if not isinstance(msg, dict):
                continue
            msg_type = msg.get("T")
            symbol = msg.get("S")
            if msg_type not in {"t", "q"} or not isinstance(symbol, str):
                continue
            inst = instruments_by_key.get(symbol)
            if inst is None:
                continue

            as_of = _parse_iso_utc(msg.get("t"))
            bid_p: Decimal | None = None
            ask_p: Decimal | None = None
            last_p: Decimal | None = None
            if msg_type == "t":
                last_p = _to_dec(msg.get("p"))
            else:
                bid_p = _to_dec(msg.get("bp"))
                ask_p = _to_dec(msg.get("ap"))
                if bid_p is not None and ask_p is not None:
                    last_p = ((bid_p + ask_p) / Decimal("2")).quantize(Decimal("0.0001"))
                else:
                    last_p = bid_p or ask_p

            if last_p is None:
                continue

            quotes.append(
                QuoteSnapshot(
                    instrument_id=inst.id,
                    symbol=inst.symbol,
                    exchange=inst.exchange,
                    market=inst.market,
                    currency=inst.currency,
                    last_price=last_p,
                    previous_close=None,
                    open_price=None,
                    high_price=None,
                    low_price=None,
                    bid_price=bid_p,
                    ask_price=ask_p,
                    change=None,
                    change_percent=None,
                    volume=None,
                    provenance=DataProvenance(
                        provider=self._provider_name,
                        provider_key=self.provider_key,
                        data_mode=mode,
                        is_sample=False,
                        as_of=as_of,
                        last_updated_at=as_of,
                        fetched_at=now,
                        exchange=inst.exchange,
                        currency=inst.currency,
                        market_status=session.status,
                        delay_minutes=delay,
                        redistribution_scope="PERSONAL_ONLY",
                        dataset_version=f"alpaca-ws-v2-{self._feed}",
                        disclaimer="Personal-use Alpaca streaming tick; non-redistributable.",
                    ),
                )
            )
        return quotes


class UpstoxStreamDriver:
    """Official Upstox Market Data Feed V3 WebSocket driver with authorize-URI handshake."""

    provider_key: str = "upstox_personal"
    market: MarketCode = MarketCode.IN

    def __init__(
        self,
        *,
        authorize_uri_fn: Callable[[], Awaitable[str]],
        instrument_key_lookup: dict[uuid.UUID, str],
        binary_decoder: Callable[[bytes], dict[str, Any]] | None = None,
    ) -> None:
        self._authorize_uri_fn = authorize_uri_fn
        self._instrument_key_lookup = instrument_key_lookup
        self._binary_decoder = binary_decoder

    async def get_connect_url(self) -> str:
        return await self._authorize_uri_fn()

    async def authenticate(self, conn: WebSocketConnection) -> None:
        # Upstox V3 authorizes via one-time signed URI from /v3/feed/market-data-feed/authorize.
        return None

    async def send_subscribe(
        self,
        conn: WebSocketConnection,
        instruments: Sequence[Instrument],
    ) -> None:
        keys = [
            self._instrument_key_lookup[inst.id]
            for inst in instruments
            if inst.id in self._instrument_key_lookup
        ]
        if not keys:
            return
        payload = {
            "guid": uuid.uuid4().hex,
            "method": "sub",
            "data": {"mode": "ltpc", "instrumentKeys": keys},
        }
        # Upstox V3 expects subscription frames sent as binary UTF-8 bytes
        await conn.send(json.dumps(payload).encode("utf-8"))

    async def send_unsubscribe(
        self,
        conn: WebSocketConnection,
        instruments: Sequence[Instrument],
    ) -> None:
        keys = [
            self._instrument_key_lookup[inst.id]
            for inst in instruments
            if inst.id in self._instrument_key_lookup
        ]
        if not keys:
            return
        payload = {
            "guid": uuid.uuid4().hex,
            "method": "unsub",
            "data": {"mode": "ltpc", "instrumentKeys": keys},
        }
        await conn.send(json.dumps(payload).encode("utf-8"))

    def parse_frame(
        self,
        raw_frame: str | bytes,
        instruments_by_key: dict[str, Instrument],
    ) -> list[QuoteSnapshot]:
        if isinstance(raw_frame, bytes):
            if self._binary_decoder is not None:
                payload = self._binary_decoder(raw_frame)
            else:
                try:
                    payload = json.loads(raw_frame.decode("utf-8"))
                except (UnicodeDecodeError, ValueError) as exc:
                    raise BinaryDecoderUnavailableError(
                        "Upstox V3 binary protobuf frame received without a configured "
                        "binary_decoder; falling back to REST polling."
                    ) from exc
        else:
            payload = json.loads(raw_frame)

        if not isinstance(payload, dict):
            return []
        feeds = payload.get("feeds")
        if not isinstance(feeds, dict):
            return []

        now = datetime.now(UTC)
        session = get_market_session_info(MarketCode.IN, now=now)
        quotes: list[QuoteSnapshot] = []

        for key, feed_obj in feeds.items():
            inst = instruments_by_key.get(str(key))
            if inst is None or not isinstance(feed_obj, dict):
                continue
            ltpc = feed_obj.get("ltpc")
            if not isinstance(ltpc, dict):
                full_feed = feed_obj.get("fullFeed")
                if isinstance(full_feed, dict):
                    market_ff = full_feed.get("marketFF")
                    if isinstance(market_ff, dict) and isinstance(market_ff.get("ltpc"), dict):
                        ltpc = market_ff["ltpc"]
            if not isinstance(ltpc, dict):
                continue

            ltp = _to_dec(ltpc.get("ltp"))
            if ltp is None:
                continue
            prev_close = _to_dec(ltpc.get("cp"))
            as_of = _parse_iso_utc(ltpc.get("ltt")) if ltpc.get("ltt") is not None else now

            quotes.append(
                QuoteSnapshot(
                    instrument_id=inst.id,
                    symbol=inst.symbol,
                    exchange=inst.exchange,
                    market=inst.market,
                    currency=inst.currency,
                    last_price=ltp,
                    previous_close=prev_close,
                    open_price=None,
                    high_price=None,
                    low_price=None,
                    bid_price=None,
                    ask_price=None,
                    change=None,
                    change_percent=None,
                    volume=None,
                    provenance=DataProvenance(
                        provider="Upstox Developer API (Personal)",
                        provider_key=self.provider_key,
                        data_mode="REALTIME",
                        is_sample=False,
                        as_of=as_of,
                        last_updated_at=as_of,
                        fetched_at=now,
                        exchange=inst.exchange,
                        currency=inst.currency,
                        market_status=session.status,
                        delay_minutes=0,
                        redistribution_scope="PERSONAL_ONLY",
                        dataset_version="upstox-ws-v3-personal",
                        disclaimer="Personal-use Upstox streaming tick; non-redistributable.",
                    ),
                )
            )
        return quotes


@dataclass(slots=True)
class _SubscriberChannel:
    subscriber_id: str
    allowed_provider_keys: frozenset[str]
    instrument_ids: set[uuid.UUID]
    queue: asyncio.Queue[QuoteSnapshot]


class WebSocketStreamHub:
    """In-process pub/sub fan-out hub enforcing strict per-user provider isolation."""

    def __init__(self, *, max_queue_size: int = 100) -> None:
        self._max_queue_size = max_queue_size
        self._subscribers: dict[str, _SubscriberChannel] = {}
        self._ws_states: dict[str, StreamConnectionState] = {}

    def set_provider_state(self, provider_key: str, state: StreamConnectionState) -> None:
        self._ws_states[provider_key] = state

    def get_provider_state(self, provider_key: str) -> StreamConnectionState:
        return self._ws_states.get(provider_key, "DISCONNECTED")

    def register_subscriber(
        self,
        *,
        allowed_provider_keys: frozenset[str],
        instrument_ids: Sequence[uuid.UUID] = (),
    ) -> tuple[str, asyncio.Queue[QuoteSnapshot]]:
        sub_id = uuid.uuid4().hex
        queue: asyncio.Queue[QuoteSnapshot] = asyncio.Queue(maxsize=self._max_queue_size)
        self._subscribers[sub_id] = _SubscriberChannel(
            subscriber_id=sub_id,
            allowed_provider_keys=allowed_provider_keys,
            instrument_ids=set(instrument_ids),
            queue=queue,
        )
        return sub_id, queue

    def update_subscriptions(
        self,
        subscriber_id: str,
        *,
        add: Sequence[uuid.UUID] = (),
        remove: Sequence[uuid.UUID] = (),
    ) -> None:
        channel = self._subscribers.get(subscriber_id)
        if channel is None:
            return
        channel.instrument_ids.update(add)
        for iid in remove:
            channel.instrument_ids.discard(iid)

    def unregister_subscriber(self, subscriber_id: str) -> None:
        self._subscribers.pop(subscriber_id, None)

    def get_active_instrument_ids(self, provider_key: str) -> set[uuid.UUID]:
        """Return union of instrument IDs actively watched by subscribers allowed this provider."""
        active: set[uuid.UUID] = set()
        for channel in self._subscribers.values():
            if provider_key in channel.allowed_provider_keys:
                active.update(channel.instrument_ids)
        return active

    def get_subscriber_count(self, provider_key: str) -> int:
        return sum(
            1
            for channel in self._subscribers.values()
            if provider_key in channel.allowed_provider_keys
        )

    def publish_tick(self, quote: QuoteSnapshot) -> int:
        """Fan out a validated tick ONLY to subscribers authorized for its provider_key."""
        delivered = 0
        provider_key = quote.provenance.provider_key
        for channel in list(self._subscribers.values()):
            if provider_key not in channel.allowed_provider_keys:
                continue
            if quote.instrument_id not in channel.instrument_ids:
                continue
            if channel.queue.full():
                try:
                    channel.queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                channel.queue.put_nowait(quote)
                delivered += 1
            except asyncio.QueueFull:
                pass
        return delivered

    def clear(self) -> None:
        self._subscribers.clear()
        self._ws_states.clear()


class UpstreamStreamSupervisor:
    """Supervises one upstream WebSocket connection with heartbeat watchdog & reconnect backoff."""

    def __init__(
        self,
        *,
        driver: UpstreamStreamDriver,
        connector: WebSocketConnector,
        hub: WebSocketStreamHub,
        quote_cache: InMemoryTTLQuoteCache,
        app_settings: Settings,
        instruments_by_key: dict[str, Instrument],
        heartbeat_interval_seconds: float = 20.0,
        heartbeat_timeout_seconds: float = 10.0,
        reconnect_base_delay: float = 0.5,
        reconnect_max_delay: float = 30.0,
        max_reconnect_attempts: int | None = None,
        sleep_fn: Callable[[float], Awaitable[None]] = asyncio.sleep,
        rand_fn: Callable[[float, float], float] = random.uniform,
        now_fn: Callable[[], datetime] | None = None,
    ) -> None:
        self._driver = driver
        self._connector = connector
        self._hub = hub
        self._quote_cache = quote_cache
        self._settings = app_settings
        self._instruments_by_key = dict(instruments_by_key)
        self._heartbeat_interval = heartbeat_interval_seconds
        self._heartbeat_timeout = heartbeat_timeout_seconds
        self._reconnect_base = reconnect_base_delay
        self._reconnect_max = reconnect_max_delay
        self._max_reconnects = max_reconnect_attempts
        self._sleep = sleep_fn
        self._rand = rand_fn
        self._now_fn = now_fn

        self._stop_event = asyncio.Event()
        self._task: asyncio.Task[None] | None = None
        self._active_conn: WebSocketConnection | None = None
        self.state: StreamConnectionState = "DISCONNECTED"
        self.reconnect_count = 0
        self.heartbeat_timeouts = 0
        self.ticks_processed = 0
        self.malformed_frames_dropped = 0
        self.last_error: str | None = None

    @property
    def current_keys(self) -> frozenset[str]:
        return frozenset(self._instruments_by_key.keys())

    async def update_instruments(self, instruments_by_key: dict[str, Instrument]) -> None:
        """Dynamically reconcile subscribed instruments on an active upstream connection."""
        previous = self._instruments_by_key
        added = [inst for key, inst in instruments_by_key.items() if key not in previous]
        removed = [inst for key, inst in previous.items() if key not in instruments_by_key]
        self._instruments_by_key = dict(instruments_by_key)

        conn = self._active_conn
        if conn is not None and self.state == "CONNECTED":
            if added:
                await self._driver.send_subscribe(conn, added)
            if removed:
                await self._driver.send_unsubscribe(conn, removed)

    def _set_state(self, new_state: StreamConnectionState) -> None:
        self.state = new_state
        self._hub.set_provider_state(self._driver.provider_key, new_state)

    def start(self) -> asyncio.Task[None]:
        if self._task is None or self._task.done():
            self._stop_event.clear()
            self._task = asyncio.create_task(self._run_loop())
        return self._task

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task is not None and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        self._set_state("DISCONNECTED")

    async def _heartbeat_loop(
        self,
        conn: WebSocketConnection,
        failure_event: asyncio.Event,
    ) -> None:
        while not self._stop_event.is_set() and not failure_event.is_set():
            await self._sleep(self._heartbeat_interval)
            if self._stop_event.is_set() or failure_event.is_set():
                return
            try:
                pong_waiter = await conn.ping()
                await asyncio.wait_for(pong_waiter, timeout=self._heartbeat_timeout)
            except (TimeoutError, Exception) as exc:
                self.heartbeat_timeouts += 1
                self.last_error = f"Heartbeat timeout/failure: {exc}"
                failure_event.set()
                try:
                    await conn.close()
                except Exception:
                    pass
                return

    async def _run_loop(self) -> None:
        attempt = 0
        while not self._stop_event.is_set():
            self._set_state("CONNECTING")
            conn: WebSocketConnection | None = None
            heartbeat_task: asyncio.Task[None] | None = None
            try:
                url = await self._driver.get_connect_url()
                conn = await self._connector(url)
                await self._driver.authenticate(conn)
                await self._driver.send_subscribe(
                    conn,
                    list(self._instruments_by_key.values()),
                )
                self._active_conn = conn
                self._set_state("CONNECTED")
                attempt = 0

                hb_failed = asyncio.Event()
                heartbeat_task = asyncio.create_task(self._heartbeat_loop(conn, hb_failed))

                while not self._stop_event.is_set() and not hb_failed.is_set():
                    recv_task = asyncio.create_task(conn.recv())
                    hb_wait = asyncio.create_task(hb_failed.wait())
                    stop_wait = asyncio.create_task(self._stop_event.wait())
                    wait_tasks = (recv_task, hb_wait, stop_wait)
                    try:
                        done, pending = await asyncio.wait(
                            wait_tasks,
                            return_when=asyncio.FIRST_COMPLETED,
                        )
                    except asyncio.CancelledError:
                        for task in wait_tasks:
                            if not task.done():
                                task.cancel()
                        await asyncio.gather(*wait_tasks, return_exceptions=True)
                        raise
                    for task in pending:
                        task.cancel()
                        try:
                            await task
                        except asyncio.CancelledError:
                            pass

                    if self._stop_event.is_set() or hb_failed.is_set():
                        break

                    raw_frame = recv_task.result()
                    self._handle_frame(raw_frame)

                if hb_failed.is_set():
                    raise ConnectionError(self.last_error or "WebSocket heartbeat timeout.")

            except BinaryDecoderUnavailableError as exc:
                self.last_error = str(exc)
                self._set_state("POLLING_FALLBACK")
                return
            except ProviderAuthExpiredError as exc:
                # Auth failure MUST NOT loop infinitely -> stop and surface TOKEN_EXPIRED state
                self.last_error = str(exc)
                self._set_state("DISCONNECTED")
                return
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self.last_error = str(exc)
                self._set_state("POLLING_FALLBACK")
            finally:
                self._active_conn = None
                if heartbeat_task is not None and not heartbeat_task.done():
                    heartbeat_task.cancel()
                    try:
                        await heartbeat_task
                    except asyncio.CancelledError:
                        pass
                if conn is not None:
                    try:
                        await conn.close()
                    except Exception:
                        pass

            if self._stop_event.is_set():
                break

            if self._max_reconnects is not None and attempt >= self._max_reconnects:
                self._set_state("POLLING_FALLBACK")
                return

            self.reconnect_count += 1
            raw_delay = min(self._reconnect_max, self._reconnect_base * (2**attempt))
            delay = max(0.0, raw_delay * self._rand(0.5, 1.0))
            attempt += 1
            await self._sleep(delay)

    def _handle_frame(self, raw_frame: str | bytes) -> None:
        try:
            decoded_quotes = self._driver.parse_frame(raw_frame, self._instruments_by_key)
        except BinaryDecoderUnavailableError:
            raise
        except Exception as exc:
            self.malformed_frames_dropped += 1
            logger.warning("Dropped malformed WS frame from %s: %s", self._driver.provider_key, exc)
            return

        now = self._now_fn() if self._now_fn is not None else datetime.now(UTC)
        instruments_by_id = {inst.id: inst for inst in self._instruments_by_key.values()}

        for raw_quote in decoded_quotes:
            inst = instruments_by_id.get(raw_quote.instrument_id)
            if inst is None:
                continue
            try:
                validated = validate_quote(
                    raw_quote,
                    expected_instrument=inst,
                    app_settings=self._settings,
                    now=now,
                )
            except MarketDataValidationError as exc:
                self.malformed_frames_dropped += 1
                logger.warning(
                    "Dropped invalid WS quote for %s (%s): %s",
                    inst.symbol,
                    self._driver.provider_key,
                    exc,
                )
                continue

            if not validated.provenance.is_stale:
                ttl = resolve_ttl_seconds(
                    validated.provenance.data_mode,
                    realtime_ttl=self._settings.QUOTE_CACHE_TTL_REALTIME_SECONDS,
                    delayed_ttl=self._settings.QUOTE_CACHE_TTL_DELAYED_SECONDS,
                    eod_ttl=self._settings.QUOTE_CACHE_TTL_EOD_SECONDS,
                    sample_ttl=self._settings.QUOTE_CACHE_TTL_SAMPLE_SECONDS,
                )
                self._quote_cache.set(
                    market=inst.market,
                    instrument_id=inst.id,
                    provider_key=self._driver.provider_key,
                    quote=validated,
                    ttl_seconds=ttl,
                    now=now,
                )

            self._hub.publish_tick(validated)
            self.ticks_processed += 1


async def _default_websocket_connector(url: str) -> WebSocketConnection:
    """Lazy-import connector using websockets when an actual live upstream socket is opened."""
    try:
        import websockets  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "The 'websockets' library is not installed; falling back to REST polling."
        ) from exc
    return await websockets.connect(url)  # type: ignore[no-any-return]


class DynamicUpstreamStreamManager:
    """Dynamically starts, reconciles, and stops upstream provider WS supervisors on demand."""

    def __init__(
        self,
        *,
        hub: WebSocketStreamHub,
        quote_cache: InMemoryTTLQuoteCache,
        app_settings: Settings,
        connector: WebSocketConnector | None = None,
    ) -> None:
        self._hub = hub
        self._quote_cache = quote_cache
        self._settings = app_settings
        self._connector = connector or _default_websocket_connector
        self._supervisors: dict[str, UpstreamStreamSupervisor] = {}
        self._lock = asyncio.Lock()

    def set_connector(self, connector: WebSocketConnector) -> None:
        """Override WS connector (primarily for deterministic mocked transport tests)."""
        self._connector = connector

    def get_supervisor(self, provider_key: str) -> UpstreamStreamSupervisor | None:
        return self._supervisors.get(provider_key)

    def active_provider_keys(self) -> tuple[str, ...]:
        return tuple(sorted(self._supervisors.keys()))

    async def reconcile_provider(
        self,
        *,
        provider_key: str,
        instruments_by_key: dict[str, Instrument],
        driver_factory: Callable[[], UpstreamStreamDriver],
        max_reconnect_attempts: int | None = None,
        now_fn: Callable[[], datetime] | None = None,
    ) -> StreamConnectionState:
        """Start, update, or stop the upstream supervisor for provider_key based on demand."""
        async with self._lock:
            existing = self._supervisors.get(provider_key)

            # No active subscribers need this provider -> stop cleanly to avoid idle connections
            if not instruments_by_key:
                if existing is not None:
                    await existing.stop()
                    self._supervisors.pop(provider_key, None)
                self._hub.set_provider_state(provider_key, "DISCONNECTED")
                return "DISCONNECTED"

            # Running supervisor exists -> reconcile dynamic subscribe/unsubscribe diff in place
            if existing is not None and existing._task is not None and not existing._task.done():
                await existing.update_instruments(instruments_by_key)
                return existing.state

            # Otherwise create and launch a fresh supervisor for the demanded symbols
            driver = driver_factory()
            supervisor = UpstreamStreamSupervisor(
                driver=driver,
                connector=self._connector,
                hub=self._hub,
                quote_cache=self._quote_cache,
                app_settings=self._settings,
                instruments_by_key=instruments_by_key,
                max_reconnect_attempts=max_reconnect_attempts,
                now_fn=now_fn,
            )
            self._supervisors[provider_key] = supervisor
            supervisor.start()
            return supervisor.state

    async def stop_provider(self, provider_key: str) -> None:
        async with self._lock:
            supervisor = self._supervisors.pop(provider_key, None)
            if supervisor is not None:
                await supervisor.stop()

    async def stop_all(self) -> None:
        async with self._lock:
            supervisors = list(self._supervisors.values())
            self._supervisors.clear()
        for supervisor in supervisors:
            await supervisor.stop()
