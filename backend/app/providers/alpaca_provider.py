from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.market_hours import get_market_session_info
from app.core.markets import MarketCode
from app.models.market import Instrument
from app.providers.base import (
    CandleInterval,
    CandlePoint,
    CandleRange,
    CandleSeriesResult,
    DataMode,
    DataProvenance,
    InstrumentSnapshot,
    ProviderHealthReport,
    ProviderUnavailableError,
    QuoteSnapshot,
    RedistributionScope,
)
from app.providers.credentials import ALPACA_PROVIDER_KEY, ProviderCredentialManager
from app.providers.rate_limiter import (
    ProviderAuthExpiredError,
    ProviderRateLimitError,
    ProviderTransientError,
)
from app.providers.validator import MarketDataValidationError
from app.repositories.market_repo import MarketRepository

ALPACA_SUPPORTED_INTERVALS: frozenset[CandleInterval] = frozenset(
    {"1m", "5m", "15m", "1h", "1d", "1w", "1mo"}
)

_ALPACA_TIMEFRAME_MAP: dict[CandleInterval, str] = {
    "1m": "1Min",
    "5m": "5Min",
    "15m": "15Min",
    "1h": "1Hour",
    "1d": "1Day",
    "1w": "1Week",
    "1mo": "1Month",
}

_RANGE_LOOKBACK_DAYS: dict[CandleRange, int] = {
    "1d": 2,
    "5d": 7,
    "1m": 31,
    "3m": 92,
    "6m": 185,
    "1y": 366,
    "all": 1095,
}

MAX_BAR_PAGES = 10


def _parse_decimal(raw: object, field_name: str, *, allow_none: bool = True) -> Decimal | None:
    if raw is None:
        if allow_none:
            return None
        raise MarketDataValidationError("MISSING_PRICE", f"Alpaca field '{field_name}' is missing.")
    try:
        dec = Decimal(str(raw))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise MarketDataValidationError(
            "INVALID_DECIMAL",
            f"Alpaca field '{field_name}' invalid Decimal: {raw!r}",
        ) from exc
    if not dec.is_finite():
        raise MarketDataValidationError(
            "INVALID_DECIMAL",
            f"Alpaca field '{field_name}' is non-finite.",
        )
    return dec


def _parse_optional_positive_decimal(raw: object, field_name: str) -> Decimal | None:
    dec = _parse_decimal(raw, field_name, allow_none=True)
    if dec is None or dec <= Decimal("0"):
        return None
    return dec


def _parse_rfc3339(raw: object, *, field_name: str) -> datetime:
    if not isinstance(raw, str) or not raw.strip():
        raise MarketDataValidationError("MISSING_TIMESTAMP", f"Alpaca '{field_name}' missing.")
    text = raw.strip().replace("Z", "+00:00")
    # Truncate nanosecond fractional precision (>6 digits) safely for Python datetime.fromisoformat
    if "." in text:
        dot_idx = text.index(".")
        tz_pos = max(text.find("+", dot_idx), text.find("-", dot_idx))
        if tz_pos != -1:
            frac = text[dot_idx + 1 : tz_pos]
            if len(frac) > 6:
                text = f"{text[: dot_idx + 1]}{frac[:6]}{text[tz_pos:]}"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError as exc:
        raise MarketDataValidationError(
            "INVALID_TIMESTAMP",
            f"Malformed Alpaca RFC-3339 timestamp '{raw}'.",
        ) from exc
    if dt.tzinfo is None:
        raise MarketDataValidationError(
            "NAIVE_TIMESTAMP",
            f"Alpaca timestamp '{raw}' missing timezone.",
        )
    return dt.astimezone(UTC)


def _parse_retry_after(response: httpx.Response) -> float | None:
    raw = response.headers.get("Retry-After")
    if not raw:
        return None
    try:
        val = float(raw.strip())
        return val if val > 0 else None
    except ValueError:
        return None


class AlpacaMarketDataProvider:
    """Read-only Alpaca Market Data API v2 adapter for US (NYSE/NASDAQ) personal mode."""

    provider_key: str = ALPACA_PROVIDER_KEY
    supported_markets: frozenset[MarketCode] = frozenset({MarketCode.US})
    redistribution_scope: RedistributionScope = "PERSONAL_ONLY"
    supported_intervals: frozenset[CandleInterval] = ALPACA_SUPPORTED_INTERVALS
    supports_streaming: bool = True

    def __init__(
        self,
        db: AsyncSession,
        app_settings: Settings,
        *,
        credential_manager: ProviderCredentialManager | None = None,
        http_transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._db = db
        self._settings = app_settings
        self._market_repo = MarketRepository(db)
        self._creds = credential_manager or ProviderCredentialManager(
            db,
            app_settings,
            http_transport=http_transport,
        )
        self._http_transport = http_transport
        self._base_url = app_settings.ALPACA_DATA_BASE_URL.rstrip("/")
        self._feed = app_settings.ALPACA_DATA_FEED
        self.provider_name: str = f"Alpaca Market Data ({self._feed.upper()} · Personal)"

    @property
    def _quote_data_mode(self) -> DataMode:
        return "DELAYED" if self._feed == "delayed_sip" else "REALTIME"

    @property
    def _delay_minutes(self) -> int:
        return 15 if self._feed == "delayed_sip" else 0

    @property
    def _disclaimer(self) -> str:
        feed_note = (
            "15-minute delayed consolidated SIP feed"
            if self._feed == "delayed_sip"
            else "IEX real-time exchange feed (subset of US volume)"
            if self._feed == "iex"
            else "consolidated SIP real-time feed"
        )
        return (
            f"Personal-use US market data via Alpaca Market Data API v2 ({feed_note}). "
            "Strictly restricted to the authenticated owner account; non-redistributable and "
            "not investment advice or real-money execution."
        )

    def _build_client(self) -> httpx.AsyncClient:
        kwargs: dict[str, object] = {"timeout": httpx.Timeout(10.0, connect=5.0)}
        if self._http_transport is not None:
            kwargs["transport"] = self._http_transport
        return httpx.AsyncClient(**kwargs)  # type: ignore[arg-type]

    async def _get_json(
        self,
        path: str,
        *,
        params: dict[str, str] | None = None,
    ) -> dict[str, object]:
        headers = await self._creds.get_alpaca_auth_headers_async()
        url = f"{self._base_url}{path}"
        try:
            async with self._build_client() as client:
                response = await client.get(url, params=params, headers=headers)
        except httpx.TimeoutException as exc:
            raise ProviderTransientError(
                self.provider_key, f"Alpaca request timeout: {exc}"
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderTransientError(
                self.provider_key, f"Alpaca network error: {exc}"
            ) from exc

        if response.status_code in {401, 403}:
            raise ProviderAuthExpiredError(
                self.provider_key,
                f"Alpaca rejected API credentials/feed (HTTP {response.status_code}).",
            )
        if response.status_code == 429:
            raise ProviderRateLimitError(
                self.provider_key,
                "Alpaca market data rate limit exceeded (HTTP 429).",
                retry_after_seconds=_parse_retry_after(response),
            )
        if response.status_code >= 500:
            raise ProviderTransientError(
                self.provider_key,
                f"Alpaca server error (HTTP {response.status_code}).",
            )
        if response.status_code >= 400:
            raise ProviderUnavailableError(
                self.provider_key,
                f"Alpaca Market Data API returned HTTP {response.status_code}.",
            )

        try:
            body = response.json()
        except ValueError as exc:
            raise MarketDataValidationError(
                "MALFORMED_JSON",
                "Alpaca returned non-JSON response payload.",
            ) from exc

        if not isinstance(body, dict):
            raise MarketDataValidationError(
                "MALFORMED_PAYLOAD",
                "Alpaca response root must be a JSON object.",
            )
        return body

    def _build_provenance(
        self,
        *,
        instrument: Instrument,
        as_of: datetime,
        data_mode: DataMode | None = None,
    ) -> DataProvenance:
        now = datetime.now(UTC)
        session = get_market_session_info(MarketCode.US, now=now)
        mode = data_mode or self._quote_data_mode
        delay = (
            self._delay_minutes
            if mode in {"REALTIME", "DELAYED"}
            else None
        )
        return DataProvenance(
            provider=self.provider_name,
            provider_key=self.provider_key,
            data_mode=mode,
            is_sample=False,
            as_of=as_of,
            last_updated_at=as_of,
            fetched_at=now,
            exchange=instrument.exchange,
            currency=instrument.currency,
            market_status=session.status,
            delay_minutes=delay,
            is_stale=False,
            stale_reason=None,
            redistribution_scope="PERSONAL_ONLY",
            dataset_version=f"alpaca-v2-{self._feed}",
            disclaimer=self._disclaimer,
        )

    def _parse_snapshot(
        self,
        *,
        instrument: Instrument,
        snap: dict[str, object],
    ) -> QuoteSnapshot:
        latest_trade = snap.get("latestTrade") if isinstance(snap.get("latestTrade"), dict) else {}
        latest_quote = snap.get("latestQuote") if isinstance(snap.get("latestQuote"), dict) else {}
        daily_bar = snap.get("dailyBar") if isinstance(snap.get("dailyBar"), dict) else {}
        prev_bar = snap.get("prevDailyBar") if isinstance(snap.get("prevDailyBar"), dict) else {}

        last_price = _parse_decimal(
            latest_trade.get("p") if latest_trade.get("p") is not None else daily_bar.get("c"),
            "latestTrade.p",
            allow_none=False,
        )
        prev_close = _parse_optional_positive_decimal(prev_bar.get("c"), "prevDailyBar.c")
        open_p = _parse_optional_positive_decimal(daily_bar.get("o"), "dailyBar.o")
        high_p = _parse_optional_positive_decimal(daily_bar.get("h"), "dailyBar.h")
        low_p = _parse_optional_positive_decimal(daily_bar.get("l"), "dailyBar.l")
        bid_p = _parse_optional_positive_decimal(latest_quote.get("bp"), "latestQuote.bp")
        ask_p = _parse_optional_positive_decimal(latest_quote.get("ap"), "latestQuote.ap")

        raw_vol = daily_bar.get("v")
        volume: int | None = None
        if raw_vol is not None:
            if isinstance(raw_vol, bool) or not isinstance(raw_vol, int):
                raise MarketDataValidationError(
                    "INVALID_VOLUME",
                    f"Alpaca dailyBar.v must be integer (got {raw_vol!r}).",
                )
            volume = raw_vol

        raw_ts = latest_trade.get("t") or latest_quote.get("t") or daily_bar.get("t")
        as_of = _parse_rfc3339(raw_ts, field_name="latestTrade.t")

        change: Decimal | None = None
        change_pct: Decimal | None = None
        if last_price is not None and prev_close is not None and prev_close > Decimal("0"):
            change = (last_price - prev_close).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
            change_pct = ((change / prev_close) * Decimal("100")).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )

        return QuoteSnapshot(
            instrument_id=instrument.id,
            symbol=instrument.symbol,
            exchange=instrument.exchange,
            market=instrument.market,
            currency=instrument.currency,
            last_price=last_price,
            previous_close=prev_close,
            open_price=open_p,
            high_price=high_p,
            low_price=low_p,
            bid_price=bid_p,
            ask_price=ask_p,
            change=change,
            change_percent=change_pct,
            volume=volume,
            provenance=self._build_provenance(instrument=instrument, as_of=as_of),
        )

    async def get_quotes_batch(
        self,
        *,
        instrument_ids: Sequence[uuid.UUID],
    ) -> dict[uuid.UUID, QuoteSnapshot]:
        """Fetch multi-symbol snapshots via official GET /v2/stocks/snapshots."""
        if not instrument_ids:
            return {}
        unique_ids = list(dict.fromkeys(instrument_ids))
        inst_map = await self._market_repo.get_instruments_by_ids(unique_ids)
        us_equities = [
            inst_map[iid]
            for iid in unique_ids
            if iid in inst_map
            and inst_map[iid].market == "US"
            and inst_map[iid].asset_class != "INDEX"
        ]
        if not us_equities:
            return {}

        symbols_csv = ",".join(inst.symbol for inst in us_equities)
        payload = await self._get_json(
            "/v2/stocks/snapshots",
            params={"symbols": symbols_csv, "feed": self._feed},
        )
        results: dict[uuid.UUID, QuoteSnapshot] = {}
        for inst in us_equities:
            snap = payload.get(inst.symbol)
            if isinstance(snap, dict):
                results[inst.id] = self._parse_snapshot(instrument=inst, snap=snap)
        return results

    async def get_quote(self, *, instrument_id: uuid.UUID) -> QuoteSnapshot | None:
        inst = await self._market_repo.get_instrument_by_id(instrument_id)
        if inst is None or not inst.is_active or inst.market != "US" or inst.asset_class == "INDEX":
            return None
        payload = await self._get_json(
            f"/v2/stocks/{inst.symbol}/snapshot",
            params={"feed": self._feed},
        )
        return self._parse_snapshot(instrument=inst, snap=payload)

    async def list_instrument_snapshots(
        self,
        *,
        market: MarketCode,
        exchange: str | None = None,
        asset_class: str | None = None,
        query: str | None = None,
    ) -> list[InstrumentSnapshot]:
        if market != MarketCode.US:
            return []
        instruments = await self._market_repo.list_instruments(
            market=MarketCode.US.value,
            exchange=exchange,
            asset_class=asset_class,
            query=query,
        )
        if not instruments:
            return []
        quotes = await self.get_quotes_batch(instrument_ids=[inst.id for inst in instruments])
        snapshots: list[InstrumentSnapshot] = []
        now = datetime.now(UTC)
        for inst in instruments:
            quote = quotes.get(inst.id)
            if quote is None:
                prov = self._build_provenance(instrument=inst, as_of=now, data_mode="UNAVAILABLE")
                snapshots.append(
                    InstrumentSnapshot(
                        id=inst.id,
                        symbol=inst.symbol,
                        exchange=inst.exchange,
                        market=inst.market,
                        currency=inst.currency,
                        name=inst.name,
                        asset_class=inst.asset_class,
                        sector=inst.sector,
                        tick_size=inst.tick_size,
                        lot_size=inst.lot_size,
                        latest_close=None,
                        previous_close=None,
                        change=None,
                        change_percent=None,
                        latest_volume=None,
                        period_high=None,
                        period_low=None,
                        provenance=prov,
                    )
                )
            else:
                snapshots.append(
                    InstrumentSnapshot(
                        id=inst.id,
                        symbol=inst.symbol,
                        exchange=inst.exchange,
                        market=inst.market,
                        currency=inst.currency,
                        name=inst.name,
                        asset_class=inst.asset_class,
                        sector=inst.sector,
                        tick_size=inst.tick_size,
                        lot_size=inst.lot_size,
                        latest_close=quote.last_price,
                        previous_close=quote.previous_close,
                        change=quote.change,
                        change_percent=quote.change_percent,
                        latest_volume=quote.volume,
                        period_high=quote.high_price,
                        period_low=quote.low_price,
                        provenance=quote.provenance,
                    )
                )
        return snapshots

    async def get_instrument_snapshot(
        self,
        *,
        instrument_id: uuid.UUID,
    ) -> InstrumentSnapshot | None:
        inst = await self._market_repo.get_instrument_by_id(instrument_id)
        if inst is None or not inst.is_active or inst.market != "US":
            return None
        quote = await self.get_quote(instrument_id=inst.id)
        if quote is None:
            return None
        return InstrumentSnapshot(
            id=inst.id,
            symbol=inst.symbol,
            exchange=inst.exchange,
            market=inst.market,
            currency=inst.currency,
            name=inst.name,
            asset_class=inst.asset_class,
            sector=inst.sector,
            tick_size=inst.tick_size,
            lot_size=inst.lot_size,
            latest_close=quote.last_price,
            previous_close=quote.previous_close,
            change=quote.change,
            change_percent=quote.change_percent,
            latest_volume=quote.volume,
            period_high=quote.high_price,
            period_low=quote.low_price,
            provenance=quote.provenance,
        )

    async def get_candles(
        self,
        *,
        instrument_id: uuid.UUID,
        interval: CandleInterval = "1d",
        range_code: CandleRange = "6m",
    ) -> CandleSeriesResult | None:
        """Fetch paginated historical bars via official GET /v2/stocks/bars."""
        if interval not in _ALPACA_TIMEFRAME_MAP:
            raise ValueError(f"Unsupported Alpaca candle interval: '{interval}'.")

        inst = await self._market_repo.get_instrument_by_id(instrument_id)
        if inst is None or not inst.is_active or inst.market != "US":
            return None

        timeframe = _ALPACA_TIMEFRAME_MAP[interval]
        now_utc = datetime.now(UTC)
        start_dt = now_utc - timedelta(days=_RANGE_LOOKBACK_DAYS[range_code])
        start_iso = start_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        end_iso = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")

        parsed: list[CandlePoint] = []
        page_token: str | None = None

        for _ in range(MAX_BAR_PAGES):
            params: dict[str, str] = {
                "symbols": inst.symbol,
                "timeframe": timeframe,
                "start": start_iso,
                "end": end_iso,
                "feed": self._feed,
                "limit": "1000",
            }
            if page_token:
                params["page_token"] = page_token

            payload = await self._get_json("/v2/stocks/bars", params=params)
            bars_obj = payload.get("bars")
            if not isinstance(bars_obj, dict):
                raise MarketDataValidationError(
                    "MALFORMED_PAYLOAD",
                    "Alpaca /v2/stocks/bars response missing 'bars' mapping.",
                )
            symbol_bars = bars_obj.get(inst.symbol, [])
            if not isinstance(symbol_bars, list):
                raise MarketDataValidationError(
                    "MALFORMED_PAYLOAD",
                    f"Alpaca bars for '{inst.symbol}' must be a list.",
                )

            for bar in symbol_bars:
                if not isinstance(bar, dict):
                    raise MarketDataValidationError(
                        "MALFORMED_CANDLE", "Alpaca bar must be a JSON object."
                    )
                ts = _parse_rfc3339(bar.get("t"), field_name="bar.t")
                o_val = _parse_decimal(bar.get("o"), "bar.o", allow_none=False)
                h_val = _parse_decimal(bar.get("h"), "bar.h", allow_none=False)
                l_val = _parse_decimal(bar.get("l"), "bar.l", allow_none=False)
                c_val = _parse_decimal(bar.get("c"), "bar.c", allow_none=False)
                vol_raw = bar.get("v")
                if isinstance(vol_raw, bool) or not isinstance(vol_raw, int) or vol_raw < 0:
                    raise MarketDataValidationError(
                        "INVALID_VOLUME",
                        f"Alpaca bar.v must be non-negative int (got {vol_raw!r}).",
                    )
                assert o_val is not None and h_val is not None
                assert l_val is not None and c_val is not None
                parsed.append(
                    CandlePoint(
                        timestamp=ts,
                        open=o_val,
                        high=h_val,
                        low=l_val,
                        close=c_val,
                        volume=vol_raw,
                    )
                )

            next_token = payload.get("next_page_token")
            if isinstance(next_token, str) and next_token.strip():
                page_token = next_token.strip()
            else:
                break

        parsed.sort(key=lambda b: b.timestamp)
        as_of = parsed[-1].timestamp if parsed else now_utc
        data_mode: DataMode = (
            self._quote_data_mode if interval in {"1m", "5m", "15m", "1h"} else "EOD"
        )

        return CandleSeriesResult(
            instrument_id=inst.id,
            symbol=inst.symbol,
            exchange=inst.exchange,
            market=inst.market,
            currency=inst.currency,
            interval=interval,
            range_code=range_code,
            candles=parsed,
            provenance=self._build_provenance(
                instrument=inst,
                as_of=as_of,
                data_mode=data_mode,
            ),
        )

    def get_websocket_url(self) -> str:
        """Return official Alpaca stock stream URL: wss://stream.data.alpaca.markets/v2/{feed}."""
        return f"{self._settings.ALPACA_STREAM_BASE_URL.rstrip('/')}/v2/{self._feed}"

    async def health_check(self, *, market: MarketCode) -> ProviderHealthReport:
        if self._creds.has_alpaca_credentials():
            return ProviderHealthReport(
                provider_key=self.provider_key,
                provider_name=self.provider_name,
                market=market,
                status="HEALTHY",
                data_mode=self._quote_data_mode,
                redistribution_scope="PERSONAL_ONLY",
                supports_intraday=True,
                supports_streaming=True,
                ws_state="POLLING_FALLBACK",
            )

        token_meta = await self._creds.get_token_metadata(self.provider_key)
        if token_meta.has_token and not token_meta.is_expired:
            return ProviderHealthReport(
                provider_key=self.provider_key,
                provider_name=self.provider_name,
                market=market,
                status="HEALTHY",
                data_mode=self._quote_data_mode,
                redistribution_scope="PERSONAL_ONLY",
                supports_intraday=True,
                supports_streaming=True,
                ws_state="POLLING_FALLBACK",
                token_expires_at=token_meta.expires_at,
            )

        if self._creds.has_alpaca_oauth_config():
            return ProviderHealthReport(
                provider_key=self.provider_key,
                provider_name=self.provider_name,
                market=market,
                status="TOKEN_EXPIRED",
                data_mode="UNAVAILABLE",
                redistribution_scope="PERSONAL_ONLY",
                supports_intraday=True,
                supports_streaming=True,
                ws_state="DISCONNECTED",
                last_error_message=(
                    "Alpaca read-only OAuth token missing or expired. Connect to authenticate."
                ),
                token_expires_at=token_meta.expires_at,
            )

        return ProviderHealthReport(
            provider_key=self.provider_key,
            provider_name=self.provider_name,
            market=market,
            status="UNCONFIGURED",
            data_mode="UNAVAILABLE",
            redistribution_scope="PERSONAL_ONLY",
            supports_intraday=True,
            supports_streaming=True,
            ws_state="DISCONNECTED",
            last_error_message=(
                "ALPACA_API_KEY_ID / ALPACA_API_SECRET_KEY (or OAuth client) not configured."
            ),
        )
