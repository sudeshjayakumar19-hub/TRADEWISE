from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from urllib.parse import quote as url_quote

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
    DataProvenance,
    InstrumentSnapshot,
    ProviderHealthReport,
    ProviderUnavailableError,
    QuoteSnapshot,
    RedistributionScope,
)
from app.providers.credentials import UPSTOX_PROVIDER_KEY, ProviderCredentialManager
from app.providers.rate_limiter import (
    ProviderAuthExpiredError,
    ProviderRateLimitError,
    ProviderTransientError,
)
from app.providers.validator import MarketDataValidationError
from app.repositories.market_data_ops_repo import MarketDataOpsRepository
from app.repositories.market_repo import MarketRepository

UPSTOX_SUPPORTED_INTERVALS: frozenset[CandleInterval] = frozenset(
    {"1m", "5m", "15m", "1h", "1d", "1w", "1mo"}
)

_UPSTOX_V3_INTERVAL_MAP: dict[CandleInterval, tuple[str, str]] = {
    "1m": ("minutes", "1"),
    "5m": ("minutes", "5"),
    "15m": ("minutes", "15"),
    "1h": ("hours", "1"),
    "1d": ("days", "1"),
    "1w": ("weeks", "1"),
    "1mo": ("months", "1"),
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

UPSTOX_DISCLAIMER = (
    "Personal-use Indian market data via Upstox Developer API (NSE/BSE). "
    "Strictly restricted to the authenticated owner account; non-redistributable and "
    "not investment advice or real-money order execution."
)


def _parse_decimal(raw: object, field_name: str, *, allow_none: bool = True) -> Decimal | None:
    if raw is None:
        if allow_none:
            return None
        raise MarketDataValidationError("MISSING_PRICE", f"Upstox field '{field_name}' is missing.")
    try:
        dec = Decimal(str(raw))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise MarketDataValidationError(
            "INVALID_DECIMAL",
            f"Upstox field '{field_name}' could not be parsed as Decimal: {raw!r}",
        ) from exc
    if not dec.is_finite():
        raise MarketDataValidationError(
            "INVALID_DECIMAL",
            f"Upstox field '{field_name}' is non-finite.",
        )
    return dec


def _parse_optional_positive_decimal(raw: object, field_name: str) -> Decimal | None:
    dec = _parse_decimal(raw, field_name, allow_none=True)
    if dec is None or dec <= Decimal("0"):
        return None
    return dec


def _parse_upstox_timestamp(raw: object, *, fallback: datetime) -> datetime:
    if raw is None:
        return fallback
    if isinstance(raw, (int, float)):
        # Upstox may emit epoch milliseconds or seconds
        epoch_sec = float(raw) / 1000.0 if float(raw) > 1e11 else float(raw)
        return datetime.fromtimestamp(epoch_sec, tz=UTC)
    if isinstance(raw, str) and raw.strip():
        text = raw.strip()
        if text.isdigit():
            val = float(text)
            epoch_sec = val / 1000.0 if val > 1e11 else val
            return datetime.fromtimestamp(epoch_sec, tz=UTC)
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError as exc:
            raise MarketDataValidationError(
                "INVALID_TIMESTAMP",
                f"Malformed Upstox timestamp: {raw!r}",
            ) from exc
        if parsed.tzinfo is None:
            raise MarketDataValidationError(
                "NAIVE_TIMESTAMP",
                f"Upstox timestamp missing timezone offset: {raw!r}",
            )
        return parsed.astimezone(UTC)
    raise MarketDataValidationError("INVALID_TIMESTAMP", f"Unsupported timestamp value: {raw!r}")


def _parse_retry_after(response: httpx.Response) -> float | None:
    raw = response.headers.get("Retry-After")
    if not raw:
        return None
    try:
        val = float(raw.strip())
        return val if val > 0 else None
    except ValueError:
        return None


class UpstoxMarketDataProvider:
    """Read-only Upstox Developer API v2/v3 adapter for India (NSE/BSE) personal mode."""

    provider_key: str = UPSTOX_PROVIDER_KEY
    provider_name: str = "Upstox Developer API (Personal)"
    supported_markets: frozenset[MarketCode] = frozenset({MarketCode.IN})
    redistribution_scope: RedistributionScope = "PERSONAL_ONLY"
    supported_intervals: frozenset[CandleInterval] = UPSTOX_SUPPORTED_INTERVALS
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
        self._ops_repo = MarketDataOpsRepository(db)
        self._creds = credential_manager or ProviderCredentialManager(
            db,
            app_settings,
            http_transport=http_transport,
        )
        self._http_transport = http_transport
        self._base_url = app_settings.UPSTOX_BASE_URL.rstrip("/")

    def _build_client(self) -> httpx.AsyncClient:
        kwargs: dict[str, object] = {"timeout": httpx.Timeout(10.0, connect=5.0)}
        if self._http_transport is not None:
            kwargs["transport"] = self._http_transport
        return httpx.AsyncClient(**kwargs)  # type: ignore[arg-type]

    async def _auth_headers(self) -> dict[str, str]:
        token = await self._creds.get_valid_oauth_token(self.provider_key)
        return {
            "Authorization": f"{token.token_type} {token.access_token}",
            "Accept": "application/json",
        }

    async def _get_json(
        self,
        path: str,
        *,
        params: dict[str, str] | None = None,
    ) -> dict[str, object]:
        headers = await self._auth_headers()
        url = f"{self._base_url}{path}"
        try:
            async with self._build_client() as client:
                response = await client.get(url, params=params, headers=headers)
        except httpx.TimeoutException as exc:
            raise ProviderTransientError(
                self.provider_key, f"Upstox request timeout: {exc}"
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderTransientError(
                self.provider_key, f"Upstox network error: {exc}"
            ) from exc

        if response.status_code in {401, 403}:
            raise ProviderAuthExpiredError(
                self.provider_key,
                f"Upstox rejected access token (HTTP {response.status_code}). Re-login required.",
            )
        if response.status_code == 429:
            raise ProviderRateLimitError(
                self.provider_key,
                "Upstox rate limit exceeded (HTTP 429).",
                retry_after_seconds=_parse_retry_after(response),
            )
        if response.status_code >= 500:
            raise ProviderTransientError(
                self.provider_key,
                f"Upstox server error (HTTP {response.status_code}).",
            )
        if response.status_code >= 400:
            raise ProviderUnavailableError(
                self.provider_key,
                f"Upstox API returned HTTP {response.status_code}.",
            )

        try:
            body = response.json()
        except ValueError as exc:
            raise MarketDataValidationError(
                "MALFORMED_JSON",
                "Upstox returned non-JSON response payload.",
            ) from exc

        if not isinstance(body, dict) or body.get("status") != "success":
            raise MarketDataValidationError(
                "MALFORMED_PAYLOAD",
                "Upstox response missing status='success' envelope.",
            )
        return body

    async def resolve_instrument_keys(
        self,
        instruments: Sequence[Instrument],
    ) -> dict[uuid.UUID, str]:
        """Resolve official Upstox instrument_key (e.g. NSE_EQ|INE002A01018) via DB mapping/ISIN."""
        mappings = await self._ops_repo.get_provider_mappings_batch(
            instrument_ids=[inst.id for inst in instruments],
            provider_key=self.provider_key,
        )
        resolved: dict[uuid.UUID, str] = {}
        for inst in instruments:
            if inst.market != "IN":
                continue
            mapping = mappings.get(inst.id)
            if mapping is not None and mapping.provider_token:
                resolved[inst.id] = mapping.provider_token
            elif inst.isin:
                segment = "NSE_EQ" if inst.exchange == "NSE" else "BSE_EQ"
                resolved[inst.id] = f"{segment}|{inst.isin}"
        return resolved

    def _build_provenance(
        self,
        *,
        instrument: Instrument,
        as_of: datetime,
        data_mode: str = "REALTIME",
    ) -> DataProvenance:
        now = datetime.now(UTC)
        session = get_market_session_info(MarketCode.IN, now=now)
        return DataProvenance(
            provider=self.provider_name,
            provider_key=self.provider_key,
            data_mode=data_mode,  # type: ignore[arg-type]
            is_sample=False,
            as_of=as_of,
            last_updated_at=as_of,
            fetched_at=now,
            exchange=instrument.exchange,
            currency=instrument.currency,
            market_status=session.status,
            delay_minutes=0 if data_mode == "REALTIME" else None,
            is_stale=False,
            stale_reason=None,
            redistribution_scope="PERSONAL_ONLY",
            dataset_version="upstox-v2-v3-personal",
            disclaimer=UPSTOX_DISCLAIMER,
        )

    def _parse_quote_entry(
        self,
        *,
        instrument: Instrument,
        entry: dict[str, object],
    ) -> QuoteSnapshot:
        now = datetime.now(UTC)
        last_price = _parse_decimal(entry.get("last_price"), "last_price", allow_none=False)
        ohlc = entry.get("ohlc") if isinstance(entry.get("ohlc"), dict) else {}
        open_p = _parse_optional_positive_decimal(ohlc.get("open"), "ohlc.open")
        high_p = _parse_optional_positive_decimal(ohlc.get("high"), "ohlc.high")
        low_p = _parse_optional_positive_decimal(ohlc.get("low"), "ohlc.low")
        prev_close = _parse_optional_positive_decimal(ohlc.get("close"), "ohlc.close")

        bid_price: Decimal | None = None
        ask_price: Decimal | None = None
        depth = entry.get("depth")
        if isinstance(depth, dict):
            buys = depth.get("buy")
            sells = depth.get("sell")
            if isinstance(buys, list) and buys and isinstance(buys[0], dict):
                bid_price = _parse_optional_positive_decimal(buys[0].get("price"), "depth.buy[0]")
            if isinstance(sells, list) and sells and isinstance(sells[0], dict):
                ask_price = _parse_optional_positive_decimal(
                    sells[0].get("price"), "depth.sell[0]"
                )

        raw_vol = entry.get("volume")
        volume: int | None = None
        if raw_vol is not None:
            if isinstance(raw_vol, bool) or not isinstance(raw_vol, int):
                raise MarketDataValidationError(
                    "INVALID_VOLUME",
                    f"Upstox volume must be integer (got {raw_vol!r}).",
                )
            volume = raw_vol

        change: Decimal | None = None
        change_pct: Decimal | None = None
        if last_price is not None and prev_close is not None and prev_close > Decimal("0"):
            change = (last_price - prev_close).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
            change_pct = ((change / prev_close) * Decimal("100")).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        elif entry.get("net_change") is not None:
            change = _parse_decimal(entry.get("net_change"), "net_change", allow_none=True)

        ts_raw = entry.get("last_trade_time") or entry.get("timestamp")
        as_of = _parse_upstox_timestamp(ts_raw, fallback=now)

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
            bid_price=bid_price,
            ask_price=ask_price,
            change=change,
            change_percent=change_pct,
            volume=volume,
            provenance=self._build_provenance(
                instrument=instrument,
                as_of=as_of,
                data_mode="REALTIME",
            ),
        )

    async def get_quotes_batch(
        self,
        *,
        instrument_ids: Sequence[uuid.UUID],
    ) -> dict[uuid.UUID, QuoteSnapshot]:
        """Fetch quotes via official GET /v2/market-quote/quotes?instrument_key=..."""
        if not instrument_ids:
            return {}
        unique_ids = list(dict.fromkeys(instrument_ids))
        inst_map = await self._market_repo.get_instruments_by_ids(unique_ids)
        in_instruments = [
            inst_map[iid] for iid in unique_ids if iid in inst_map and inst_map[iid].market == "IN"
        ]
        if not in_instruments:
            return {}

        key_by_id = await self.resolve_instrument_keys(in_instruments)
        if not key_by_id:
            return {}

        # Upstox supports up to 500 instrument keys per request
        keys_csv = ",".join(key_by_id.values())
        payload = await self._get_json(
            "/v2/market-quote/quotes",
            params={"instrument_key": keys_csv},
        )
        data = payload.get("data")
        if not isinstance(data, dict):
            raise MarketDataValidationError(
                "MALFORMED_PAYLOAD",
                "Upstox quotes response missing 'data' object.",
            )

        entries_by_token: dict[str, dict[str, object]] = {}
        for raw_key, entry in data.items():
            if not isinstance(entry, dict):
                continue
            token = entry.get("instrument_token")
            if isinstance(token, str) and token:
                entries_by_token[token] = entry
            entries_by_token[str(raw_key)] = entry

        results: dict[uuid.UUID, QuoteSnapshot] = {}
        for inst in in_instruments:
            upstox_key = key_by_id.get(inst.id)
            if not upstox_key:
                continue
            entry = entries_by_token.get(upstox_key)
            if entry is None:
                continue
            results[inst.id] = self._parse_quote_entry(instrument=inst, entry=entry)
        return results

    async def get_quote(self, *, instrument_id: uuid.UUID) -> QuoteSnapshot | None:
        batch = await self.get_quotes_batch(instrument_ids=[instrument_id])
        return batch.get(instrument_id)

    async def list_instrument_snapshots(
        self,
        *,
        market: MarketCode,
        exchange: str | None = None,
        asset_class: str | None = None,
        query: str | None = None,
    ) -> list[InstrumentSnapshot]:
        if market != MarketCode.IN:
            return []
        instruments = await self._market_repo.list_instruments(
            market=MarketCode.IN.value,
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
        if inst is None or not inst.is_active or inst.market != "IN":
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
        """Fetch historical OHLCV via official Upstox V3 Historical Candle Data API."""
        if interval not in _UPSTOX_V3_INTERVAL_MAP:
            raise ValueError(f"Unsupported Upstox candle interval: '{interval}'.")

        inst = await self._market_repo.get_instrument_by_id(instrument_id)
        if inst is None or not inst.is_active or inst.market != "IN":
            return None

        key_map = await self.resolve_instrument_keys([inst])
        upstox_key = key_map.get(inst.id)
        if not upstox_key:
            raise ProviderUnavailableError(
                self.provider_key,
                f"No Upstox instrument_key mapping or ISIN found for '{inst.symbol}'.",
            )

        unit, step = _UPSTOX_V3_INTERVAL_MAP[interval]
        now_utc = datetime.now(UTC)
        to_date = now_utc.date().isoformat()
        from_date = (now_utc.date() - timedelta(days=_RANGE_LOOKBACK_DAYS[range_code])).isoformat()
        encoded_key = url_quote(upstox_key, safe="")

        path = f"/v3/historical-candle/{encoded_key}/{unit}/{step}/{to_date}/{from_date}"
        payload = await self._get_json(path)
        data = payload.get("data")
        raw_candles = data.get("candles") if isinstance(data, dict) else None
        if not isinstance(raw_candles, list):
            raise MarketDataValidationError(
                "MALFORMED_PAYLOAD",
                "Upstox V3 historical candle response missing 'data.candles' array.",
            )

        parsed: list[CandlePoint] = []
        for row in raw_candles:
            if not isinstance(row, list) or len(row) < 6:
                raise MarketDataValidationError(
                    "MALFORMED_CANDLE",
                    f"Upstox V3 candle tuple must have >= 6 fields (got {row!r}).",
                )
            ts = _parse_upstox_timestamp(row[0], fallback=now_utc)
            o_val = _parse_decimal(row[1], "open", allow_none=False)
            h_val = _parse_decimal(row[2], "high", allow_none=False)
            l_val = _parse_decimal(row[3], "low", allow_none=False)
            c_val = _parse_decimal(row[4], "close", allow_none=False)
            vol_raw = row[5]
            if isinstance(vol_raw, bool) or not isinstance(vol_raw, int) or vol_raw < 0:
                raise MarketDataValidationError(
                    "INVALID_VOLUME",
                    f"Upstox candle volume must be non-negative int (got {vol_raw!r}).",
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

        # Upstox returns reverse-chronological bars -> normalize ascending
        parsed.sort(key=lambda bar: bar.timestamp)
        as_of = parsed[-1].timestamp if parsed else now_utc
        data_mode = "REALTIME" if interval in {"1m", "5m", "15m", "1h"} else "EOD"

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

    async def authorize_websocket_feed(self) -> str:
        """Call official GET /v3/feed/market-data-feed/authorize to get one-time wss:// URI."""
        payload = await self._get_json("/v3/feed/market-data-feed/authorize")
        data = payload.get("data")
        uri = data.get("authorized_redirect_uri") if isinstance(data, dict) else None
        if not isinstance(uri, str) or not uri.startswith(("wss://", "ws://")):
            raise MarketDataValidationError(
                "MALFORMED_WS_AUTH",
                "Upstox WebSocket authorize response missing valid authorized_redirect_uri.",
            )
        return uri

    async def health_check(self, *, market: MarketCode) -> ProviderHealthReport:
        meta = await self._creds.get_token_metadata(self.provider_key)
        if not meta.has_token:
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
                    "Upstox daily OAuth access token not present. Sign in to connect."
                ),
                token_expires_at=None,
            )
        if meta.is_expired:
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
                last_error_message="Upstox daily OAuth access token expired (03:30 IST cutoff).",
                token_expires_at=meta.expires_at,
            )
        return ProviderHealthReport(
            provider_key=self.provider_key,
            provider_name=self.provider_name,
            market=market,
            status="HEALTHY",
            data_mode="REALTIME",
            redistribution_scope="PERSONAL_ONLY",
            supports_intraday=True,
            supports_streaming=True,
            ws_state="POLLING_FALLBACK",
            token_expires_at=meta.expires_at,
        )
