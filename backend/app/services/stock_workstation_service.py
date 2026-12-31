from __future__ import annotations

import uuid
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.market_hours import get_market_session_info
from app.core.markets import MARKET_REGISTRY, MarketCode
from app.models.market import Instrument
from app.providers.base import (
    CandleInterval,
    DataProvenance,
    ProviderUnavailableError,
    QuoteSnapshot,
)
from app.providers.engine import MarketDataEngine, get_market_data_engine
from app.providers.rate_limiter import ProviderAuthExpiredError, ProviderCircuitOpenError
from app.providers.registry import MarketDataProviderRegistry
from app.providers.sample_catalog import (
    SAMPLE_DATA_SOURCE,
    SAMPLE_DATASET_DISCLAIMER,
    SAMPLE_DATASET_VERSION,
)
from app.repositories.backtest_repo import BacktestRepository
from app.repositories.journal_repo import JournalRepository
from app.repositories.market_repo import MarketRepository
from app.repositories.trading_repo import PaperTradingRepository
from app.repositories.watchlist_repo import WatchlistRepository
from app.schemas.market import DataProvenanceResponse
from app.schemas.stocks import (
    StockAlternateListingResponse,
    StockBacktestRunSnippet,
    StockCapabilitiesResponse,
    StockFinancialStatementsResponse,
    StockFundamentalsResponse,
    StockJournalEntrySnippet,
    StockMyActivityResponse,
    StockPaperAccountSnippet,
    StockPaperOrderSnippet,
    StockPaperPositionSnippet,
    StockPaperTradeSnippet,
    StockWatchlistMembershipItem,
    StockWorkstationOverviewResponse,
)
from app.services.fundamentals_service import FundamentalsService
from app.services.market_service import _to_provenance_response, quote_to_response
from app.services.quote_service import QuoteService

_EXCHANGE_PRIORITY: dict[str, int] = {
    "NSE": 0,
    "NASDAQ": 1,
    "NYSE": 2,
    "BSE": 3,
}

_INTERVAL_ORDER: tuple[CandleInterval, ...] = ("1m", "5m", "15m", "1h", "1d", "1w", "1mo")
_INTRADAY_INTERVALS: frozenset[str] = frozenset({"1m", "5m", "15m", "1h"})
_DECIMAL_ZERO = Decimal("0.0000")
_MONEY_QUANT = Decimal("0.0001")


class StockWorkstationService:
    """Orchestrates the /stocks/:symbol workstation overview and tenant-isolated My Activity."""

    def __init__(
        self,
        db: AsyncSession,
        app_settings: Settings,
        *,
        registry: MarketDataProviderRegistry | None = None,
        engine: MarketDataEngine | None = None,
    ) -> None:
        self._db = db
        self._settings = app_settings
        self._market_repo = MarketRepository(db)
        self._watchlist_repo = WatchlistRepository(db)
        self._trading_repo = PaperTradingRepository(db)
        self._journal_repo = JournalRepository(db)
        self._backtest_repo = BacktestRepository(db)
        self._engine = engine or get_market_data_engine(app_settings)
        self._registry = registry or MarketDataProviderRegistry(db, app_settings)
        self._quote_service = QuoteService(
            db,
            app_settings,
            registry=self._registry,
            engine=self._engine,
        )
        self._fundamentals_service = FundamentalsService(
            db,
            app_settings,
            market_registry=self._registry,
            engine=self._engine,
        )

    def _parse_optional_market(self, raw_market: str | None) -> str | None:
        if raw_market is None or not raw_market.strip():
            return None
        try:
            return MarketCode(raw_market.strip().upper()).value
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Unsupported market filter. Use 'IN' or 'US'.",
            ) from exc

    async def resolve_instrument(
        self,
        *,
        symbol_param: str,
        exchange: str | None = None,
        market: str | None = None,
    ) -> tuple[Instrument, list[Instrument]]:
        """Resolve a ticker (e.g. RELIANCE or NSE:RELIANCE) to a deterministic active instrument."""
        raw = symbol_param.strip().upper()
        if not raw:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Stock symbol is required.",
            )

        resolved_exchange = exchange.strip().upper() if exchange and exchange.strip() else None
        resolved_symbol = raw
        if ":" in raw:
            prefix, ticker = raw.split(":", 1)
            prefix = prefix.strip().upper()
            ticker = ticker.strip().upper()
            if not ticker:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Instrument '{symbol_param}' not found.",
                )
            if resolved_exchange is None and prefix:
                resolved_exchange = prefix
            resolved_symbol = ticker

        resolved_market = self._parse_optional_market(market)

        matches = await self._market_repo.find_instruments_by_symbol(
            resolved_symbol,
            exchange=resolved_exchange,
            market=resolved_market,
        )
        if not matches:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Instrument '{symbol_param}' not found.",
            )

        matches.sort(
            key=lambda inst: (
                _EXCHANGE_PRIORITY.get(inst.exchange.upper(), 99),
                inst.market,
                inst.exchange,
                str(inst.id),
            )
        )
        primary = matches[0]

        all_listings = await self._market_repo.find_instruments_by_symbol(primary.symbol)
        alternates = [inst for inst in all_listings if inst.id != primary.id]
        alternates.sort(
            key=lambda inst: (
                _EXCHANGE_PRIORITY.get(inst.exchange.upper(), 99),
                inst.exchange,
            )
        )
        return primary, alternates

    async def get_workstation_overview(
        self,
        *,
        symbol_param: str,
        exchange: str | None = None,
        market: str | None = None,
        acting_user_email: str | None = None,
    ) -> StockWorkstationOverviewResponse:
        primary, alternates = await self.resolve_instrument(
            symbol_param=symbol_param,
            exchange=exchange,
            market=market,
        )
        market_code = MarketCode(primary.market)
        try:
            provider = self._registry.get_provider(
                market_code,
                acting_user_email=acting_user_email,
            )
        except ProviderUnavailableError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc

        snapshot = None
        quote: QuoteSnapshot | None = None
        candle_series = None

        try:
            snapshot = await provider.get_instrument_snapshot(instrument_id=primary.id)
        except (ProviderUnavailableError, ProviderCircuitOpenError, ProviderAuthExpiredError):
            snapshot = None

        try:
            quote = await self._quote_service.get_quote_for_instrument(
                instrument=primary,
                acting_user_email=acting_user_email,
            )
        except (ProviderUnavailableError, ProviderCircuitOpenError, ProviderAuthExpiredError):
            quote = None

        try:
            candle_series = await provider.get_candles(
                instrument_id=primary.id,
                interval="1d",
                range_code="all",
            )
        except (ProviderUnavailableError, ProviderCircuitOpenError, ProviderAuthExpiredError):
            candle_series = None

        candles = candle_series.candles if candle_series is not None else []
        earliest_candle_at = candles[0].timestamp if candles else None
        latest_candle_at = candles[-1].timestamp if candles else None
        trading_days_available = len(candles)

        period_high = snapshot.period_high if snapshot is not None else None
        period_low = snapshot.period_low if snapshot is not None else None
        if candles:
            if period_high is None:
                period_high = max(bar.high for bar in candles)
            if period_low is None:
                period_low = min(bar.low for bar in candles)

        latest_close = (
            quote.last_price
            if quote is not None and quote.last_price is not None
            else (snapshot.latest_close if snapshot is not None else None)
        )
        previous_close = (
            quote.previous_close
            if quote is not None and quote.previous_close is not None
            else (snapshot.previous_close if snapshot is not None else None)
        )
        change = (
            quote.change
            if quote is not None and quote.change is not None
            else (snapshot.change if snapshot is not None else None)
        )
        change_percent = (
            quote.change_percent
            if quote is not None and quote.change_percent is not None
            else (snapshot.change_percent if snapshot is not None else None)
        )
        latest_volume = (
            quote.volume
            if quote is not None and quote.volume is not None
            else (snapshot.latest_volume if snapshot is not None else None)
        )

        provenance_obj: DataProvenance | None = None
        if quote is not None:
            provenance_obj = quote.provenance
        elif snapshot is not None:
            provenance_obj = snapshot.provenance
        elif candle_series is not None:
            provenance_obj = candle_series.provenance

        if provenance_obj is not None:
            provenance_resp = _to_provenance_response(provenance_obj)
        else:
            session_info = get_market_session_info(market_code)
            market_def = MARKET_REGISTRY[market_code]
            from datetime import UTC, datetime

            now = datetime.now(UTC)
            provenance_resp = DataProvenanceResponse(
                provider=provider.provider_name or SAMPLE_DATA_SOURCE,
                provider_key=provider.provider_key,
                data_mode="UNAVAILABLE",
                is_sample=provider.provider_key == "sample",
                as_of=now,
                last_updated_at=now,
                fetched_at=now,
                exchange=primary.exchange,
                currency=market_def.currency.value,  # type: ignore[arg-type]
                market_status=session_info.status,
                delay_minutes=None,
                is_stale=True,
                stale_reason=(
                    "No verified market quote or historical candles available from provider."
                ),
                redistribution_scope=provider.redistribution_scope,
                dataset_version=SAMPLE_DATASET_VERSION,
                disclaimer=SAMPLE_DATASET_DISCLAIMER,
            )

        profile_summary = await self._fundamentals_service.get_profile_summary(
            instrument=primary,
            acting_user_email=acting_user_email,
        )

        supported_intervals = [
            iv for iv in _INTERVAL_ORDER if iv in provider.supported_intervals
        ]
        capabilities = StockCapabilitiesResponse(
            supports_intraday=any(iv in _INTRADAY_INTERVALS for iv in supported_intervals),
            supported_intervals=supported_intervals,
            supports_streaming=bool(provider.supports_streaming),
            has_company_profile=profile_summary is not None,
            has_fundamentals=profile_summary is not None,
            has_financial_statements=profile_summary is not None,
            has_news_feed=True,
        )

        return StockWorkstationOverviewResponse(
            id=primary.id,
            symbol=primary.symbol,
            exchange=primary.exchange,
            market=primary.market,  # type: ignore[arg-type]
            currency=primary.currency,  # type: ignore[arg-type]
            name=primary.name,
            isin=primary.isin,
            asset_class=primary.asset_class,  # type: ignore[arg-type]
            sector=primary.sector,
            tick_size=primary.tick_size,
            lot_size=primary.lot_size,
            latest_close=latest_close,
            previous_close=previous_close,
            change=change,
            change_percent=change_percent,
            latest_volume=latest_volume,
            period_high=period_high,
            period_low=period_low,
            trading_days_available=trading_days_available,
            earliest_candle_at=earliest_candle_at,
            latest_candle_at=latest_candle_at,
            quote=quote_to_response(quote) if quote is not None else None,
            profile_summary=profile_summary,
            alternate_listings=[
                StockAlternateListingResponse(
                    instrument_id=alt.id,
                    symbol=alt.symbol,
                    exchange=alt.exchange,
                    market=alt.market,  # type: ignore[arg-type]
                    currency=alt.currency,  # type: ignore[arg-type]
                )
                for alt in alternates
            ],
            capabilities=capabilities,
            provenance=provenance_resp,
        )

    async def get_stock_fundamentals(
        self,
        *,
        symbol_param: str,
        exchange: str | None = None,
        market: str | None = None,
        acting_user_email: str | None = None,
    ) -> StockFundamentalsResponse:
        primary, _ = await self.resolve_instrument(
            symbol_param=symbol_param,
            exchange=exchange,
            market=market,
        )
        return await self._fundamentals_service.get_fundamentals_for_instrument(
            instrument=primary,
            acting_user_email=acting_user_email,
        )

    async def get_stock_financials(
        self,
        *,
        symbol_param: str,
        statement: str = "all",
        period_type: str = "annual",
        consolidation: str = "consolidated",
        limit: int = 8,
        exchange: str | None = None,
        market: str | None = None,
        acting_user_email: str | None = None,
    ) -> StockFinancialStatementsResponse:
        primary, _ = await self.resolve_instrument(
            symbol_param=symbol_param,
            exchange=exchange,
            market=market,
        )
        return await self._fundamentals_service.get_financial_statements_for_instrument(
            instrument=primary,
            statement=statement,
            period_type=period_type,
            consolidation=consolidation,
            limit=limit,
            acting_user_email=acting_user_email,
        )

    async def get_my_activity(
        self,
        *,
        symbol_param: str,
        user_id: uuid.UUID,
        exchange: str | None = None,
        market: str | None = None,
        acting_user_email: str | None = None,
    ) -> StockMyActivityResponse:
        """Aggregate strictly tenant-isolated personal activity for a resolved instrument."""
        primary, _ = await self.resolve_instrument(
            symbol_param=symbol_param,
            exchange=exchange,
            market=market,
        )

        # 1. Watchlist memberships strictly for this user & instrument market
        user_watchlists = await self._watchlist_repo.list_for_user(
            user_id=user_id,
            market=primary.market,
        )
        watchlist_memberships: list[StockWatchlistMembershipItem] = []
        is_watchlisted = False
        for wl in user_watchlists:
            item = await self._watchlist_repo.get_item(
                watchlist_id=wl.id,
                user_id=user_id,
                instrument_id=primary.id,
            )
            contains = item is not None
            if contains:
                is_watchlisted = True
            watchlist_memberships.append(
                StockWatchlistMembershipItem(
                    watchlist_id=wl.id,
                    watchlist_name=wl.name,
                    is_default=wl.is_default,
                    contains_instrument=contains,
                )
            )

        # 2. Matching-market Paper Trading account, position, orders & executions (strict user_id)
        paper_account_snippet: StockPaperAccountSnippet | None = None
        paper_position_snippet: StockPaperPositionSnippet | None = None
        recent_orders: list[StockPaperOrderSnippet] = []
        recent_trades: list[StockPaperTradeSnippet] = []

        account = await self._trading_repo.get_account_by_market_for_user(
            user_id=user_id,
            market=primary.market,
        )
        if account is not None and account.is_active:
            available_cash = (account.cash_balance - account.reserved_cash).quantize(_MONEY_QUANT)
            paper_account_snippet = StockPaperAccountSnippet(
                account_id=account.id,
                account_name=account.name,
                market=account.market,  # type: ignore[arg-type]
                currency=account.currency,  # type: ignore[arg-type]
                available_cash=available_cash,
                cash_balance=account.cash_balance,
                is_simulated=True,
            )

            all_instrument_trades = await self._trading_repo.list_trades_for_account(
                account_id=account.id,
                user_id=user_id,
                instrument_id=primary.id,
            )
            instrument_realized_pnl = sum(
                (
                    trade.simulated_realized_pnl
                    for trade in all_instrument_trades
                    if trade.simulated_realized_pnl is not None
                ),
                _DECIMAL_ZERO,
            ).quantize(_MONEY_QUANT)

            position = await self._trading_repo.get_position_for_account(
                account_id=account.id,
                user_id=user_id,
                instrument_id=primary.id,
            )
            if position is not None and position.quantity > Decimal("0"):
                ref_price: Decimal | None = None
                market_value: Decimal | None = None
                unrealized_pnl: Decimal | None = None
                try:
                    quote = await self._quote_service.get_quote_for_instrument(
                        instrument=primary,
                        acting_user_email=acting_user_email,
                    )
                    if (
                        quote is not None
                        and quote.last_price is not None
                        and not quote.provenance.is_stale
                    ):
                        ref_price = quote.last_price
                        market_value = (position.quantity * ref_price).quantize(_MONEY_QUANT)
                        cost_basis = (position.quantity * position.avg_cost_price).quantize(
                            _MONEY_QUANT
                        )
                        unrealized_pnl = (market_value - cost_basis).quantize(_MONEY_QUANT)
                except (
                    ProviderUnavailableError,
                    ProviderCircuitOpenError,
                    ProviderAuthExpiredError,
                ):
                    ref_price = None

                paper_position_snippet = StockPaperPositionSnippet(
                    quantity=position.quantity,
                    reserved_quantity=position.reserved_quantity,
                    average_cost=position.avg_cost_price,
                    realized_pnl=instrument_realized_pnl,
                    reference_price=ref_price,
                    market_value=market_value,
                    unrealized_pnl=unrealized_pnl,
                )

            orders = await self._trading_repo.list_orders_for_account(
                account_id=account.id,
                user_id=user_id,
                instrument_id=primary.id,
            )
            recent_orders = [
                StockPaperOrderSnippet(
                    id=order.id,
                    side=order.side,
                    order_type=order.order_type,
                    quantity=order.quantity,
                    limit_price=order.limit_price,
                    executed_price=order.executed_price,
                    status=order.status,
                    created_at=order.created_at,
                )
                for order in orders[:10]
            ]

            recent_trades = [
                StockPaperTradeSnippet(
                    id=trade.id,
                    side=trade.side,
                    quantity=trade.executed_qty,
                    executed_price=trade.executed_price,
                    simulated_fee=trade.simulated_fee,
                    net_amount=trade.net_amount,
                    simulated_realized_pnl=trade.simulated_realized_pnl,
                    executed_at=trade.executed_at,
                )
                for trade in all_instrument_trades[:10]
            ]

        # 3. Trading Journal entries strictly for this user & instrument (same market + symbol/id)
        market_journal_entries = await self._journal_repo.list_entries(
            user_id=user_id,
            market=primary.market,
        )
        matching_journal = [
            entry
            for entry in market_journal_entries
            if entry.instrument_id == primary.id
            or entry.symbol.strip().upper() == primary.symbol.upper()
        ]
        journal_snippets = [
            StockJournalEntrySnippet(
                id=entry.id,
                source_type=entry.source_type,
                status=entry.status,
                strategy_name=entry.strategy_name,
                entry_date=entry.entry_date,
                entry_price=entry.entry_price,
                exit_price=entry.exit_price,
                quantity=entry.quantity,
                actual_pnl=entry.actual_pnl,
                notes_preview=(
                    entry.notes[:140] + ("…" if len(entry.notes) > 140 else "")
                    if entry.notes
                    else None
                ),
            )
            for entry in matching_journal[:10]
        ]

        # 4. Saved Backtest runs strictly for this user & instrument
        backtests = await self._backtest_repo.list_runs_for_user(
            user_id=user_id,
            market=primary.market,
            instrument_id=primary.id,
        )
        backtest_snippets = [
            StockBacktestRunSnippet(
                id=run.id,
                strategy_key=run.strategy_key,
                strategy_name=run.strategy_name,
                timeframe=run.timeframe,
                total_return_percent=run.total_return_percent,
                total_trades=run.total_trades,
                status=run.status,
                created_at=run.created_at,
            )
            for run in backtests[:10]
        ]

        return StockMyActivityResponse(
            instrument_id=primary.id,
            symbol=primary.symbol,
            exchange=primary.exchange,
            market=primary.market,  # type: ignore[arg-type]
            currency=primary.currency,  # type: ignore[arg-type]
            is_watchlisted=is_watchlisted,
            watchlists=watchlist_memberships,
            paper_account=paper_account_snippet,
            paper_position=paper_position_snippet,
            recent_orders=recent_orders,
            recent_trades=recent_trades,
            journal_entries=journal_snippets,
            backtest_runs=backtest_snippets,
        )
