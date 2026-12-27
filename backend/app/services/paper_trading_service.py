from __future__ import annotations

import asyncio
import uuid
from collections.abc import Awaitable, Callable
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.brokers.base import ExecutionContext, ExecutionDecision, ReferencePriceSnapshot
from app.brokers.paper_broker import (
    ZERO,
    PaperExecutionEngine,
    calculate_simulated_fee,
    quantize_money,
    validate_reference_price,
)
from app.core.config import Settings
from app.core.markets import MARKET_REGISTRY, MarketCode
from app.core.security import utc_now
from app.models.market import Instrument
from app.models.trading import (
    PaperAccountResetAudit,
    PaperCashLedgerEntry,
    PaperOrder,
    PaperPosition,
    PaperTradeExecution,
    PaperTradingAccount,
)
from app.providers.base import ProviderUnavailableError
from app.providers.engine import MarketDataEngine, get_market_data_engine
from app.providers.registry import MarketDataProviderRegistry
from app.providers.validator import MarketDataValidationError
from app.repositories.market_repo import MarketRepository
from app.repositories.trading_repo import PaperTradingRepository
from app.schemas.trading import (
    CreatePaperAccountRequest,
    EvaluateOrdersResponse,
    PaperAccountResponse,
    PaperHoldingResponse,
    PaperLedgerEntryResponse,
    PaperLedgerResponse,
    PaperOrderResponse,
    PaperResetAuditResponse,
    PaperTradeExecutionResponse,
    PlacePaperOrderRequest,
    PortfolioSummaryResponse,
    ResetPaperAccountRequest,
    ResetPaperAccountResponse,
    UpdatePaperAccountConfigRequest,
)
from app.services.quote_service import QuoteService

# Per-account in-process lock for safe concurrency serialization under SQLite development.
# On PostgreSQL, this complements SELECT ... FOR UPDATE row-level locking across workers.
_ACCOUNT_LOCKS: dict[uuid.UUID, asyncio.Lock] = {}

DEFAULT_SIMULATION_COSTS: dict[MarketCode, dict[str, Decimal]] = {
    MarketCode.IN: {
        "fee_bps": Decimal("10.0000"),  # 0.10% simulated brokerage & statutory estimate
        "flat_fee": Decimal("20.0000"),  # ₹20 flat simulated order charge
        "slippage_bps": Decimal("5.0000"),  # 0.05% simulated market slippage
    },
    MarketCode.US: {
        "fee_bps": Decimal("0.0000"),  # 0% commission-free US retail baseline (configurable)
        "flat_fee": Decimal("0.0000"),
        "slippage_bps": Decimal("5.0000"),  # 0.05% simulated market slippage
    },
}

PAPER_PORTFOLIO_DISCLAIMER = (
    "Simulated virtual paper trading portfolio. Balances, fees, slippage, fills, and P&L are "
    "computed using historical sample reference prices and virtual capital — not real money or "
    "live exchange execution."
)

ReferencePriceResolver = Callable[[Instrument], Awaitable[ReferencePriceSnapshot]]


def _get_account_lock(account_id: uuid.UUID) -> asyncio.Lock:
    lock = _ACCOUNT_LOCKS.get(account_id)
    if lock is None:
        lock = asyncio.Lock()
        _ACCOUNT_LOCKS[account_id] = lock
    return lock


def _pct(part: Decimal, total: Decimal) -> Decimal:
    if total <= ZERO:
        return Decimal("0.00")
    return ((part / total) * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _to_account_response(account: PaperTradingAccount) -> PaperAccountResponse:
    available_cash = quantize_money(account.cash_balance - account.reserved_cash)
    return PaperAccountResponse(
        id=account.id,
        user_id=account.user_id,
        name=account.name,
        market=account.market,  # type: ignore[arg-type]
        currency=account.currency,  # type: ignore[arg-type]
        broker_type="PAPER",
        initial_capital=account.initial_capital,
        cash_balance=account.cash_balance,
        reserved_cash=account.reserved_cash,
        available_cash=available_cash,
        realized_pnl=account.realized_pnl,
        simulated_fee_bps=account.simulated_fee_bps,
        simulated_flat_fee=account.simulated_flat_fee,
        simulated_slippage_bps=account.simulated_slippage_bps,
        reset_count=account.reset_count,
        last_reset_at=account.last_reset_at,
        is_simulated=True,
        created_at=account.created_at,
        updated_at=account.updated_at,
    )


def _to_trade_response(
    trade: PaperTradeExecution,
    *,
    symbol: str,
    exchange: str,
) -> PaperTradeExecutionResponse:
    return PaperTradeExecutionResponse(
        id=trade.id,
        order_id=trade.order_id,
        account_id=trade.account_id,
        instrument_id=trade.instrument_id,
        symbol=symbol,
        exchange=exchange,
        market=trade.market,  # type: ignore[arg-type]
        currency=trade.currency,  # type: ignore[arg-type]
        side=trade.side,  # type: ignore[arg-type]
        executed_qty=trade.executed_qty,
        reference_price=trade.reference_price,
        simulated_slippage_total=trade.simulated_slippage_total,
        executed_price=trade.executed_price,
        gross_amount=trade.gross_amount,
        simulated_fee=trade.simulated_fee,
        net_amount=trade.net_amount,
        simulated_realized_pnl=trade.simulated_realized_pnl,
        price_source=trade.price_source,
        is_sample_price=trade.is_sample_price,
        is_simulated=trade.is_simulated,
        executed_at=trade.executed_at,
    )


def _to_order_response(order: PaperOrder) -> PaperOrderResponse:
    symbol = order.instrument.symbol if order.instrument else "UNKNOWN"
    name = order.instrument.name if order.instrument else "Unknown Instrument"
    exchange = order.instrument.exchange if order.instrument else ""
    exec_dto = (
        _to_trade_response(order.execution, symbol=symbol, exchange=exchange)
        if order.execution is not None
        else None
    )
    return PaperOrderResponse(
        id=order.id,
        account_id=order.account_id,
        instrument_id=order.instrument_id,
        symbol=symbol,
        name=name,
        exchange=exchange,
        market=order.market,  # type: ignore[arg-type]
        currency=order.currency,  # type: ignore[arg-type]
        client_order_id=order.client_order_id,
        side=order.side,  # type: ignore[arg-type]
        order_type=order.order_type,  # type: ignore[arg-type]
        quantity=order.quantity,
        filled_quantity=order.filled_quantity,
        limit_price=order.limit_price,
        reserved_cash_amount=order.reserved_cash_amount,
        status=order.status,  # type: ignore[arg-type]
        rejection_reason=order.rejection_reason,
        reference_price=order.reference_price,
        reference_as_of=order.reference_as_of,
        price_source=order.price_source,
        is_sample_price=order.is_sample_price,
        is_simulated=order.is_simulated,
        executed_price=order.executed_price,
        executed_at=order.executed_at,
        cancelled_at=order.cancelled_at,
        broker_order_ref=order.broker_order_ref,
        created_at=order.created_at,
        updated_at=order.updated_at,
        execution=exec_dto,
    )


class PaperTradingService:
    """Transactional, user-isolated multi-currency paper trading service."""

    def __init__(
        self,
        db: AsyncSession,
        app_settings: Settings,
        *,
        execution_engine: PaperExecutionEngine | None = None,
        reference_price_resolver: ReferencePriceResolver | None = None,
        registry: MarketDataProviderRegistry | None = None,
        engine: MarketDataEngine | None = None,
    ) -> None:
        self._db = db
        self._settings = app_settings
        self._repo = PaperTradingRepository(db)
        self._market_repo = MarketRepository(db)
        self._provider_registry = registry or MarketDataProviderRegistry(db, app_settings)
        self._data_engine = engine or get_market_data_engine(app_settings)
        self._quote_service = QuoteService(
            db,
            app_settings,
            registry=self._provider_registry,
            engine=self._data_engine,
        )
        self._engine = execution_engine or PaperExecutionEngine()
        self._custom_resolver = reference_price_resolver

    async def _resolve_reference_price(
        self,
        instrument: Instrument,
        *,
        acting_user_email: str | None = None,
        require_history_bounds: bool = False,
    ) -> ReferencePriceSnapshot:
        if self._custom_resolver is not None:
            return await self._custom_resolver(instrument)

        provider_key = self._provider_registry.configured_provider_key(
            MarketCode(instrument.market)
        )
        try:
            quote = await self._quote_service.get_quote_for_instrument(
                instrument=instrument,
                acting_user_email=acting_user_email,
            )
        except (ProviderUnavailableError, MarketDataValidationError) as exc:
            return ReferencePriceSnapshot(
                price=None,
                as_of=None,
                price_source=provider_key,
                is_sample=False,
                is_stale=True,
                stale_reason=str(exc),
            )

        if quote is None or quote.last_price is None:
            return ReferencePriceSnapshot(
                price=None,
                as_of=None,
                price_source=quote.provenance.provider if quote else provider_key,
                is_sample=quote.provenance.is_sample if quote else True,
                is_stale=quote.provenance.is_stale if quote else False,
                stale_reason=quote.provenance.stale_reason if quote else None,
            )

        earliest: datetime | None = None
        latest_avail: datetime | None = quote.provenance.last_updated_at or quote.provenance.as_of
        if require_history_bounds and quote.provenance.is_sample:
            bars = await self._market_repo.get_daily_candles(instrument.id, is_sample=True)
            if bars:
                earliest = bars[0].timestamp
                latest_avail = bars[-1].timestamp

        return ReferencePriceSnapshot(
            price=quote.last_price,
            as_of=quote.provenance.last_updated_at or quote.provenance.as_of,
            price_source=quote.provenance.provider,
            is_sample=quote.provenance.is_sample,
            earliest_available=earliest,
            latest_available=latest_avail,
            is_stale=quote.provenance.is_stale,
            stale_reason=quote.provenance.stale_reason,
        )

    async def _resolve_reference_prices_batch(
        self,
        instruments: list[Instrument],
        *,
        acting_user_email: str | None = None,
    ) -> dict[uuid.UUID, ReferencePriceSnapshot]:
        if not instruments:
            return {}
        if self._custom_resolver is not None:
            return {inst.id: await self._custom_resolver(inst) for inst in instruments}

        try:
            quote_map = await self._quote_service.get_quotes_batch(
                instrument_ids=[inst.id for inst in instruments],
                acting_user_email=acting_user_email,
            )
        except ProviderUnavailableError as exc:
            return {
                inst.id: ReferencePriceSnapshot(
                    price=None,
                    as_of=None,
                    price_source=self._provider_registry.configured_provider_key(
                        MarketCode(inst.market)
                    ),
                    is_sample=False,
                    is_stale=True,
                    stale_reason=str(exc),
                )
                for inst in instruments
            }

        snapshots: dict[uuid.UUID, ReferencePriceSnapshot] = {}
        for inst in instruments:
            quote = quote_map.get(inst.id)
            if quote is None or quote.last_price is None:
                snapshots[inst.id] = ReferencePriceSnapshot(
                    price=None,
                    as_of=None,
                    price_source=quote.provenance.provider if quote else "unavailable",
                    is_sample=quote.provenance.is_sample if quote else True,
                    is_stale=quote.provenance.is_stale if quote else False,
                    stale_reason=quote.provenance.stale_reason if quote else None,
                )
            else:
                ts = quote.provenance.last_updated_at or quote.provenance.as_of
                snapshots[inst.id] = ReferencePriceSnapshot(
                    price=quote.last_price,
                    as_of=ts,
                    price_source=quote.provenance.provider,
                    is_sample=quote.provenance.is_sample,
                    latest_available=ts,
                    is_stale=quote.provenance.is_stale,
                    stale_reason=quote.provenance.stale_reason,
                )
        return snapshots

    # --- Accounts ---

    async def list_accounts(
        self,
        *,
        user_id: uuid.UUID,
        market: str | None = None,
    ) -> list[PaperAccountResponse]:
        normalized_market: str | None = None
        if market:
            try:
                normalized_market = MarketCode(market.upper()).value
            except ValueError as exc:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Invalid market filter. Use 'IN' or 'US'.",
                ) from exc

        accounts = await self._repo.list_accounts_for_user(
            user_id=user_id,
            market=normalized_market,
        )
        return [_to_account_response(acc) for acc in accounts]

    async def create_account(
        self,
        *,
        user_id: uuid.UUID,
        payload: CreatePaperAccountRequest,
    ) -> PaperAccountResponse:
        market_code = MarketCode(payload.market)
        market_def = MARKET_REGISTRY[market_code]

        existing = await self._repo.get_account_by_market_for_user(
            user_id=user_id,
            market=market_code.value,
        )
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"You already have a {market_def.name} ({market_def.currency.value}) "
                    "paper trading account."
                ),
            )

        defaults = DEFAULT_SIMULATION_COSTS[market_code]
        initial_capital = quantize_money(payload.initial_capital)
        account_name = (
            payload.name.strip()
            if payload.name
            else f"{market_def.name} Paper Account ({market_def.currency.value})"
        )

        account = PaperTradingAccount(
            user_id=user_id,
            name=account_name,
            market=market_code.value,
            currency=market_def.currency.value,
            broker_type="PAPER",
            initial_capital=initial_capital,
            cash_balance=initial_capital,
            reserved_cash=ZERO,
            realized_pnl=ZERO,
            simulated_fee_bps=quantize_money(
                payload.simulated_fee_bps
                if payload.simulated_fee_bps is not None
                else defaults["fee_bps"]
            ),
            simulated_flat_fee=quantize_money(
                payload.simulated_flat_fee
                if payload.simulated_flat_fee is not None
                else defaults["flat_fee"]
            ),
            simulated_slippage_bps=quantize_money(
                payload.simulated_slippage_bps
                if payload.simulated_slippage_bps is not None
                else defaults["slippage_bps"]
            ),
            reset_count=0,
        )

        try:
            await self._repo.create_account(account)
            await self._repo.append_ledger_entry(
                PaperCashLedgerEntry(
                    account_id=account.id,
                    user_id=user_id,
                    market=account.market,
                    currency=account.currency,
                    reset_generation=0,
                    entry_type="INITIAL_DEPOSIT",
                    amount=initial_capital,
                    balance_after=initial_capital,
                    is_simulated=True,
                    note=(
                        f"Initial virtual capital deposit ({account.currency} "
                        f"{initial_capital:.2f}) — simulated paper account"
                    ),
                )
            )
            await self._db.commit()
        except IntegrityError as exc:
            await self._db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"A {market_def.name} paper trading account already exists.",
            ) from exc

        await self._db.refresh(account)
        return _to_account_response(account)

    async def get_account(
        self,
        *,
        user_id: uuid.UUID,
        account_id: uuid.UUID,
    ) -> PaperAccountResponse:
        account = await self._repo.get_account_for_user(account_id=account_id, user_id=user_id)
        if account is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Paper trading account not found.",
            )
        return _to_account_response(account)

    async def update_account_config(
        self,
        *,
        user_id: uuid.UUID,
        account_id: uuid.UUID,
        payload: UpdatePaperAccountConfigRequest,
    ) -> PaperAccountResponse:
        async with _get_account_lock(account_id):
            account = await self._repo.get_account_for_user(
                account_id=account_id,
                user_id=user_id,
                for_update=True,
            )
            if account is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Paper trading account not found.",
                )

            if payload.name is not None:
                account.name = payload.name.strip()
            if payload.simulated_fee_bps is not None:
                account.simulated_fee_bps = quantize_money(payload.simulated_fee_bps)
            if payload.simulated_flat_fee is not None:
                account.simulated_flat_fee = quantize_money(payload.simulated_flat_fee)
            if payload.simulated_slippage_bps is not None:
                account.simulated_slippage_bps = quantize_money(payload.simulated_slippage_bps)

            await self._db.commit()
            await self._db.refresh(account)
            return _to_account_response(account)

    # --- Portfolio & Holdings ---

    async def get_portfolio_summary(
        self,
        *,
        user_id: uuid.UUID,
        account_id: uuid.UUID,
        acting_user_email: str | None = None,
    ) -> PortfolioSummaryResponse:
        account = await self._repo.get_account_for_user(account_id=account_id, user_id=user_id)
        if account is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Paper trading account not found.",
            )

        positions = await self._repo.list_positions_for_account(
            account_id=account.id,
            user_id=user_id,
        )
        ledger_balance = await self._repo.sum_ledger_balance(
            account_id=account.id,
            user_id=user_id,
        )

        # Compute per-holding reference valuation via batched QuoteService to avoid N+1 requests.
        held_instruments = [pos.instrument for pos in positions if pos.instrument is not None]
        ref_map = await self._resolve_reference_prices_batch(
            held_instruments,
            acting_user_email=acting_user_email,
        )

        raw_rows: list[tuple[PaperPosition, ReferencePriceSnapshot, Decimal, Decimal | None]] = []
        invested_total = ZERO
        holdings_market_total = ZERO
        unrealized_total = ZERO

        for pos in positions:
            inst = pos.instrument
            if inst is None:
                continue
            ref = ref_map[inst.id]
            invested_val = quantize_money(pos.quantity * pos.avg_cost_price)
            invested_total = quantize_money(invested_total + invested_val)

            if ref.price is not None:
                current_val = quantize_money(pos.quantity * ref.price)
                holdings_market_total = quantize_money(holdings_market_total + current_val)
                unrealized_total = quantize_money(unrealized_total + (current_val - invested_val))
            else:
                current_val = None
                holdings_market_total = quantize_money(holdings_market_total + invested_val)

            raw_rows.append((pos, ref, invested_val, current_val))

        total_portfolio_value = quantize_money(account.cash_balance + holdings_market_total)
        holdings: list[PaperHoldingResponse] = []

        for pos, ref, invested_val, current_val in raw_rows:
            inst = pos.instrument
            assert inst is not None
            unrealized = (
                quantize_money(current_val - invested_val) if current_val is not None else None
            )
            unrealized_pct = (
                _pct(unrealized, invested_val)
                if (unrealized is not None and invested_val > ZERO)
                else None
            )
            valuation_for_alloc = current_val if current_val is not None else invested_val
            holdings.append(
                PaperHoldingResponse(
                    id=pos.id,
                    instrument_id=pos.instrument_id,
                    symbol=inst.symbol,
                    name=inst.name,
                    exchange=inst.exchange,
                    market=pos.market,  # type: ignore[arg-type]
                    currency=pos.currency,  # type: ignore[arg-type]
                    quantity=pos.quantity,
                    reserved_quantity=pos.reserved_quantity,
                    available_quantity=pos.quantity - pos.reserved_quantity,
                    avg_cost_price=pos.avg_cost_price,
                    invested_value=invested_val,
                    reference_price=ref.price,
                    reference_as_of=ref.as_of,
                    price_source=ref.price_source,
                    is_sample_price=ref.is_sample,
                    current_value=current_val,
                    unrealized_pnl=unrealized,
                    unrealized_pnl_percent=unrealized_pct,
                    allocation_percent=_pct(valuation_for_alloc, total_portfolio_value),
                    is_simulated=True,
                )
            )

        total_pnl = quantize_money(account.realized_pnl + unrealized_total)
        total_pnl_pct = _pct(total_pnl, account.initial_capital)
        available_cash = quantize_money(account.cash_balance - account.reserved_cash)

        return PortfolioSummaryResponse(
            account=_to_account_response(account),
            total_virtual_capital=account.initial_capital,
            available_cash=available_cash,
            reserved_cash=account.reserved_cash,
            cash_balance=account.cash_balance,
            invested_value=invested_total,
            holdings_market_value=holdings_market_total,
            total_portfolio_value=total_portfolio_value,
            unrealized_pnl=unrealized_total,
            realized_pnl=account.realized_pnl,
            total_pnl=total_pnl,
            total_pnl_percent=total_pnl_pct,
            cash_allocation_percent=_pct(account.cash_balance, total_portfolio_value),
            holdings_allocation_percent=_pct(holdings_market_total, total_portfolio_value),
            ledger_balance=ledger_balance,
            ledger_reconciled=(ledger_balance == account.cash_balance),
            is_simulated=True,
            disclaimer=PAPER_PORTFOLIO_DISCLAIMER,
            holdings=holdings,
        )

    async def list_holdings(
        self,
        *,
        user_id: uuid.UUID,
        account_id: uuid.UUID,
        acting_user_email: str | None = None,
    ) -> list[PaperHoldingResponse]:
        summary = await self.get_portfolio_summary(
            user_id=user_id,
            account_id=account_id,
            acting_user_email=acting_user_email,
        )
        return summary.holdings

    # --- Order Execution, Cancellation & Limit Evaluation ---

    async def place_order(
        self,
        *,
        user_id: uuid.UUID,
        account_id: uuid.UUID,
        payload: PlacePaperOrderRequest,
        acting_user_email: str | None = None,
    ) -> PaperOrderResponse:
        async with _get_account_lock(account_id):
            # Canonical lock step 1: lock account row
            account = await self._repo.get_account_for_user(
                account_id=account_id,
                user_id=user_id,
                for_update=True,
            )
            if account is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Paper trading account not found.",
                )

            # Duplicate order / idempotency guard
            if payload.client_order_id:
                existing_order = await self._repo.get_order_by_client_id(
                    account_id=account.id,
                    user_id=user_id,
                    client_order_id=payload.client_order_id,
                )
                if existing_order is not None:
                    return _to_order_response(existing_order)

            instrument = await self._market_repo.get_instrument_by_id(payload.instrument_id)
            if instrument is None or not instrument.is_active:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Instrument not found.",
                )

            if instrument.asset_class == "INDEX":
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Cannot place equity orders on non-tradable market index benchmarks.",
                )

            if instrument.market != account.market or instrument.currency != account.currency:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=(
                        f"Currency/market mismatch: cannot trade {instrument.market} "
                        f"({instrument.currency}) instrument in a {account.market} "
                        f"({account.currency}) paper account."
                    ),
                )

            # Canonical lock step 2: lock position row if exists
            position = await self._repo.get_position_for_account(
                account_id=account.id,
                user_id=user_id,
                instrument_id=instrument.id,
                for_update=True,
            )

            reference = await self._resolve_reference_price(
                instrument,
                acting_user_email=acting_user_email,
                require_history_bounds=payload.simulated_trade_date is not None,
            )
            now = utc_now()
            available_cash = quantize_money(account.cash_balance - account.reserved_cash)
            available_shares = (
                (position.quantity - position.reserved_quantity)
                if position is not None
                else Decimal("0")
            )
            avg_cost = position.avg_cost_price if position is not None else ZERO

            ctx = ExecutionContext(
                side=payload.side,
                order_type=payload.order_type,
                quantity=payload.quantity,
                limit_price=quantize_money(payload.limit_price) if payload.limit_price else None,
                tick_size=instrument.tick_size,
                available_cash=available_cash,
                available_shares=available_shares,
                avg_cost_price=avg_cost,
                simulated_fee_bps=account.simulated_fee_bps,
                simulated_flat_fee=account.simulated_flat_fee,
                simulated_slippage_bps=account.simulated_slippage_bps,
                reference=reference,
                now=now,
                simulated_trade_date=payload.simulated_trade_date,
            )
            decision = self._engine.evaluate_order(ctx)

            order = PaperOrder(
                account_id=account.id,
                user_id=user_id,
                instrument_id=instrument.id,
                market=account.market,
                currency=account.currency,
                client_order_id=payload.client_order_id,
                side=payload.side,
                order_type=payload.order_type,
                quantity=payload.quantity,
                filled_quantity=payload.quantity if decision.status == "FILLED" else Decimal("0"),
                limit_price=ctx.limit_price,
                reserved_cash_amount=(
                    decision.reserved_cash_needed if decision.status == "PENDING" else ZERO
                ),
                status=decision.status,
                rejection_reason=decision.rejection_reason,
                reference_price=reference.price,
                reference_as_of=reference.as_of,
                price_source=reference.price_source,
                is_sample_price=reference.is_sample,
                is_simulated=True,
                executed_price=decision.executed_price,
                executed_at=now if decision.status == "FILLED" else None,
                broker_order_ref=decision.broker_order_ref,
            )
            self._db.add(order)
            await self._db.flush()

            if decision.status == "FILLED":
                await self._settle_fill(
                    account=account,
                    order=order,
                    instrument=instrument,
                    position=position,
                    decision=decision,
                    reference=reference,
                    executed_at=now,
                )
            elif decision.status == "PENDING":
                if order.side == "BUY":
                    account.reserved_cash = quantize_money(
                        account.reserved_cash + decision.reserved_cash_needed
                    )
                else:
                    assert position is not None
                    position.reserved_quantity = position.reserved_quantity + order.quantity

            # REJECTED orders leave balances, reserved_cash, positions, and ledger untouched.
            await self._db.commit()

            refreshed = await self._repo.get_order_for_account(
                account_id=account.id,
                user_id=user_id,
                order_id=order.id,
            )
            assert refreshed is not None
            await self._db.refresh(refreshed, attribute_names=["execution", "instrument"])
            return _to_order_response(refreshed)

    async def _settle_fill(
        self,
        *,
        account: PaperTradingAccount,
        order: PaperOrder,
        instrument: Instrument,
        position: PaperPosition | None,
        decision: ExecutionDecision,
        reference: ReferencePriceSnapshot,
        executed_at: datetime,
    ) -> None:
        assert decision.executed_price is not None
        assert decision.gross_amount is not None
        assert decision.simulated_fee is not None
        assert decision.net_amount is not None
        assert reference.price is not None

        if order.side == "BUY":
            # Post gross buy debit + separate simulated fee debit on immutable ledger
            balance_after_gross = quantize_money(account.cash_balance - decision.gross_amount)
            await self._repo.append_ledger_entry(
                PaperCashLedgerEntry(
                    account_id=account.id,
                    user_id=account.user_id,
                    market=account.market,
                    currency=account.currency,
                    reset_generation=account.reset_count,
                    entry_type="BUY_DEBIT",
                    amount=-decision.gross_amount,
                    balance_after=balance_after_gross,
                    reference_order_id=order.id,
                    is_simulated=True,
                    note=(
                        f"Simulated BUY {int(order.quantity)} {instrument.symbol} @ "
                        f"{account.currency} {decision.executed_price:.2f}"
                    ),
                )
            )
            final_balance = quantize_money(balance_after_gross - decision.simulated_fee)
            if decision.simulated_fee > ZERO:
                await self._repo.append_ledger_entry(
                    PaperCashLedgerEntry(
                        account_id=account.id,
                        user_id=account.user_id,
                        market=account.market,
                        currency=account.currency,
                        reset_generation=account.reset_count,
                        entry_type="SIMULATED_FEE_DEBIT",
                        amount=-decision.simulated_fee,
                        balance_after=final_balance,
                        reference_order_id=order.id,
                        is_simulated=True,
                        note=f"Simulated brokerage fee for BUY {instrument.symbol}",
                    )
                )
            account.cash_balance = final_balance

            if position is None:
                new_pos = PaperPosition(
                    account_id=account.id,
                    user_id=account.user_id,
                    instrument_id=instrument.id,
                    market=account.market,
                    currency=account.currency,
                    quantity=order.quantity,
                    reserved_quantity=Decimal("0"),
                    avg_cost_price=decision.executed_price,
                )
                self._db.add(new_pos)
            else:
                total_cost = (position.quantity * position.avg_cost_price) + decision.gross_amount
                new_qty = position.quantity + order.quantity
                position.quantity = new_qty
                position.avg_cost_price = quantize_money(total_cost / new_qty)
        else:
            assert position is not None
            balance_after_gross = quantize_money(account.cash_balance + decision.gross_amount)
            await self._repo.append_ledger_entry(
                PaperCashLedgerEntry(
                    account_id=account.id,
                    user_id=account.user_id,
                    market=account.market,
                    currency=account.currency,
                    reset_generation=account.reset_count,
                    entry_type="SELL_CREDIT",
                    amount=decision.gross_amount,
                    balance_after=balance_after_gross,
                    reference_order_id=order.id,
                    is_simulated=True,
                    note=(
                        f"Simulated SELL {int(order.quantity)} {instrument.symbol} @ "
                        f"{account.currency} {decision.executed_price:.2f}"
                    ),
                )
            )
            final_balance = quantize_money(balance_after_gross - decision.simulated_fee)
            if decision.simulated_fee > ZERO:
                await self._repo.append_ledger_entry(
                    PaperCashLedgerEntry(
                        account_id=account.id,
                        user_id=account.user_id,
                        market=account.market,
                        currency=account.currency,
                        reset_generation=account.reset_count,
                        entry_type="SIMULATED_FEE_DEBIT",
                        amount=-decision.simulated_fee,
                        balance_after=final_balance,
                        reference_order_id=order.id,
                        is_simulated=True,
                        note=f"Simulated brokerage fee for SELL {instrument.symbol}",
                    )
                )
            account.cash_balance = final_balance
            if decision.simulated_realized_pnl is not None:
                account.realized_pnl = quantize_money(
                    account.realized_pnl + decision.simulated_realized_pnl
                )

            position.quantity = position.quantity - order.quantity
            if position.quantity == ZERO and position.reserved_quantity == ZERO:
                await self._repo.delete_position(position)

        execution = PaperTradeExecution(
            order_id=order.id,
            account_id=account.id,
            user_id=account.user_id,
            instrument_id=instrument.id,
            market=account.market,
            currency=account.currency,
            side=order.side,
            executed_qty=order.quantity,
            reference_price=quantize_money(reference.price),
            simulated_slippage_total=decision.simulated_slippage_total or ZERO,
            executed_price=decision.executed_price,
            gross_amount=decision.gross_amount,
            simulated_fee=decision.simulated_fee,
            net_amount=decision.net_amount,
            simulated_realized_pnl=decision.simulated_realized_pnl,
            price_source=reference.price_source,
            is_sample_price=reference.is_sample,
            is_simulated=True,
            executed_at=executed_at,
        )
        self._db.add(execution)
        await self._db.flush()

    async def cancel_order(
        self,
        *,
        user_id: uuid.UUID,
        account_id: uuid.UUID,
        order_id: uuid.UUID,
    ) -> PaperOrderResponse:
        async with _get_account_lock(account_id):
            account = await self._repo.get_account_for_user(
                account_id=account_id,
                user_id=user_id,
                for_update=True,
            )
            if account is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Paper trading account not found.",
                )

            order = await self._repo.get_order_for_account(
                account_id=account.id,
                user_id=user_id,
                order_id=order_id,
                for_update=True,
            )
            if order is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Order not found.",
                )

            if order.status != "PENDING":
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Cannot cancel order in '{order.status}' status.",
                )

            if order.side == "BUY":
                account.reserved_cash = quantize_money(
                    max(ZERO, account.reserved_cash - order.reserved_cash_amount)
                )
                order.reserved_cash_amount = ZERO
            else:
                position = await self._repo.get_position_for_account(
                    account_id=account.id,
                    user_id=user_id,
                    instrument_id=order.instrument_id,
                    for_update=True,
                )
                if position is not None:
                    position.reserved_quantity = max(
                        Decimal("0"),
                        position.reserved_quantity - order.quantity,
                    )

            order.status = "CANCELLED"
            order.cancelled_at = utc_now()
            await self._db.commit()
            await self._db.refresh(order, attribute_names=["execution", "instrument"])
            return _to_order_response(order)

    async def evaluate_pending_orders(
        self,
        *,
        user_id: uuid.UUID,
        account_id: uuid.UUID,
        acting_user_email: str | None = None,
    ) -> EvaluateOrdersResponse:
        """Deterministically evaluate PENDING limit orders in FIFO (created_at, id) order."""
        async with _get_account_lock(account_id):
            account = await self._repo.get_account_for_user(
                account_id=account_id,
                user_id=user_id,
                for_update=True,
            )
            if account is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Paper trading account not found.",
                )

            pending_orders = await self._repo.list_pending_orders_fifo(
                account_id=account.id,
                user_id=user_id,
                for_update=True,
            )
            now = utc_now()
            filled_order_ids: list[uuid.UUID] = []
            skipped = 0

            for order in pending_orders:
                instrument = order.instrument or await self._market_repo.get_instrument_by_id(
                    order.instrument_id
                )
                if instrument is None:
                    skipped += 1
                    continue

                reference = await self._resolve_reference_price(
                    instrument,
                    acting_user_email=acting_user_email,
                )
                if (
                    validate_reference_price(
                        reference,
                        now_ts=now,
                        max_staleness_seconds=900,
                    )
                    is not None
                ):
                    skipped += 1
                    continue

                assert reference.price is not None and order.limit_price is not None
                ref_price = quantize_money(reference.price)
                limit_price = quantize_money(order.limit_price)

                if order.side == "BUY" and ref_price <= limit_price:
                    executed_price = min(limit_price, ref_price)
                    gross = quantize_money(order.quantity * executed_price)
                    fee = calculate_simulated_fee(
                        gross_amount=gross,
                        fee_bps=account.simulated_fee_bps,
                        flat_fee=account.simulated_flat_fee,
                    )
                    total_debit = quantize_money(gross + fee)
                    # Release reserved cash before checking & settling exact fill debit.
                    account.reserved_cash = quantize_money(
                        max(ZERO, account.reserved_cash - order.reserved_cash_amount)
                    )
                    if account.cash_balance - account.reserved_cash < total_debit:
                        # Re-lock reservation if insufficient cash (defensive guard).
                        account.reserved_cash = quantize_money(
                            account.reserved_cash + order.reserved_cash_amount
                        )
                        skipped += 1
                        continue

                    position = await self._repo.get_position_for_account(
                        account_id=account.id,
                        user_id=user_id,
                        instrument_id=instrument.id,
                        for_update=True,
                    )
                    decision = ExecutionDecision(
                        status="FILLED",
                        executed_price=executed_price,
                        gross_amount=gross,
                        simulated_fee=fee,
                        simulated_slippage_total=ZERO,
                        net_amount=total_debit,
                        broker_order_ref=f"PAPER-{uuid.uuid4().hex[:12].upper()}",
                    )
                    order.status = "FILLED"
                    order.filled_quantity = order.quantity
                    order.reserved_cash_amount = ZERO
                    order.executed_price = executed_price
                    order.executed_at = now
                    order.reference_price = ref_price
                    order.reference_as_of = reference.as_of
                    order.price_source = reference.price_source
                    order.is_sample_price = reference.is_sample
                    order.broker_order_ref = decision.broker_order_ref

                    await self._settle_fill(
                        account=account,
                        order=order,
                        instrument=instrument,
                        position=position,
                        decision=decision,
                        reference=reference,
                        executed_at=now,
                    )
                    filled_order_ids.append(order.id)

                elif order.side == "SELL" and ref_price >= limit_price:
                    position = await self._repo.get_position_for_account(
                        account_id=account.id,
                        user_id=user_id,
                        instrument_id=instrument.id,
                        for_update=True,
                    )
                    if position is None or position.quantity < order.quantity:
                        skipped += 1
                        continue

                    executed_price = max(limit_price, ref_price)
                    gross = quantize_money(order.quantity * executed_price)
                    fee = calculate_simulated_fee(
                        gross_amount=gross,
                        fee_bps=account.simulated_fee_bps,
                        flat_fee=account.simulated_flat_fee,
                    )
                    net_proceeds = quantize_money(gross - fee)
                    if net_proceeds < ZERO:
                        skipped += 1
                        continue
                    realized_pnl = quantize_money(
                        ((executed_price - position.avg_cost_price) * order.quantity) - fee
                    )
                    position.reserved_quantity = max(
                        Decimal("0"),
                        position.reserved_quantity - order.quantity,
                    )
                    decision = ExecutionDecision(
                        status="FILLED",
                        executed_price=executed_price,
                        gross_amount=gross,
                        simulated_fee=fee,
                        simulated_slippage_total=ZERO,
                        net_amount=net_proceeds,
                        simulated_realized_pnl=realized_pnl,
                        broker_order_ref=f"PAPER-{uuid.uuid4().hex[:12].upper()}",
                    )
                    order.status = "FILLED"
                    order.filled_quantity = order.quantity
                    order.executed_price = executed_price
                    order.executed_at = now
                    order.reference_price = ref_price
                    order.reference_as_of = reference.as_of
                    order.price_source = reference.price_source
                    order.is_sample_price = reference.is_sample
                    order.broker_order_ref = decision.broker_order_ref

                    await self._settle_fill(
                        account=account,
                        order=order,
                        instrument=instrument,
                        position=position,
                        decision=decision,
                        reference=reference,
                        executed_at=now,
                    )
                    filled_order_ids.append(order.id)

            await self._db.commit()

            filled_responses: list[PaperOrderResponse] = []
            for oid in filled_order_ids:
                refreshed = await self._repo.get_order_for_account(
                    account_id=account.id,
                    user_id=user_id,
                    order_id=oid,
                )
                if refreshed is not None:
                    await self._db.refresh(refreshed, attribute_names=["execution", "instrument"])
                    filled_responses.append(_to_order_response(refreshed))

            return EvaluateOrdersResponse(
                evaluated_count=len(pending_orders),
                filled_count=len(filled_responses),
                skipped_count=skipped,
                filled_orders=filled_responses,
            )

    # --- Order Book, Trade History & Immutable Ledger ---

    async def list_orders(
        self,
        *,
        user_id: uuid.UUID,
        account_id: uuid.UUID,
        status_filter: str | None = None,
        instrument_id: uuid.UUID | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> list[PaperOrderResponse]:
        account = await self._repo.get_account_for_user(account_id=account_id, user_id=user_id)
        if account is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Paper trading account not found.",
            )
        if status_filter and status_filter.upper() not in {
            "PENDING",
            "FILLED",
            "CANCELLED",
            "REJECTED",
        }:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Invalid status filter. Use PENDING, FILLED, CANCELLED, or REJECTED.",
            )
        orders = await self._repo.list_orders_for_account(
            account_id=account.id,
            user_id=user_id,
            status_filter=status_filter,
            instrument_id=instrument_id,
            date_from=date_from,
            date_to=date_to,
        )
        return [_to_order_response(o) for o in orders]

    async def list_trades(
        self,
        *,
        user_id: uuid.UUID,
        account_id: uuid.UUID,
        instrument_id: uuid.UUID | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> list[PaperTradeExecutionResponse]:
        account = await self._repo.get_account_for_user(account_id=account_id, user_id=user_id)
        if account is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Paper trading account not found.",
            )
        trades = await self._repo.list_trades_for_account(
            account_id=account.id,
            user_id=user_id,
            instrument_id=instrument_id,
            date_from=date_from,
            date_to=date_to,
        )
        return [
            _to_trade_response(
                trade,
                symbol=trade.instrument.symbol if trade.instrument else "UNKNOWN",
                exchange=trade.instrument.exchange if trade.instrument else "",
            )
            for trade in trades
        ]

    async def get_ledger(
        self,
        *,
        user_id: uuid.UUID,
        account_id: uuid.UUID,
        entry_type: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> PaperLedgerResponse:
        account = await self._repo.get_account_for_user(account_id=account_id, user_id=user_id)
        if account is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Paper trading account not found.",
            )
        entries = await self._repo.list_ledger_entries(
            account_id=account.id,
            user_id=user_id,
            entry_type=entry_type,
            date_from=date_from,
            date_to=date_to,
        )
        ledger_balance = await self._repo.sum_ledger_balance(
            account_id=account.id,
            user_id=user_id,
        )
        return PaperLedgerResponse(
            account_id=account.id,
            market=account.market,  # type: ignore[arg-type]
            currency=account.currency,  # type: ignore[arg-type]
            cash_balance=account.cash_balance,
            ledger_balance=ledger_balance,
            ledger_reconciled=(ledger_balance == account.cash_balance),
            entries=[
                PaperLedgerEntryResponse(
                    id=entry.id,
                    account_id=entry.account_id,
                    market=entry.market,  # type: ignore[arg-type]
                    currency=entry.currency,  # type: ignore[arg-type]
                    reset_generation=entry.reset_generation,
                    entry_type=entry.entry_type,
                    amount=entry.amount,
                    balance_after=entry.balance_after,
                    reference_order_id=entry.reference_order_id,
                    is_simulated=entry.is_simulated,
                    note=entry.note,
                    created_at=entry.created_at,
                )
                for entry in entries
            ],
        )

    # --- Account Reset (with Immutable Audit + Ledger Reconciliation) ---

    async def reset_account(
        self,
        *,
        user_id: uuid.UUID,
        account_id: uuid.UUID,
        payload: ResetPaperAccountRequest,
    ) -> ResetPaperAccountResponse:
        async with _get_account_lock(account_id):
            account = await self._repo.get_account_for_user(
                account_id=account_id,
                user_id=user_id,
                for_update=True,
            )
            if account is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Paper trading account not found.",
                )

            now = utc_now()
            prev_initial = account.initial_capital
            prev_cash = account.cash_balance
            prev_realized = account.realized_pnl
            new_initial = quantize_money(
                payload.new_initial_capital
                if payload.new_initial_capital is not None
                else account.initial_capital
            )

            cleared_positions, cleared_orders, cleared_trades = (
                await self._repo.clear_active_trading_state(
                    account_id=account.id,
                    user_id=user_id,
                )
            )

            next_generation = account.reset_count + 1
            adjustment = quantize_money(new_initial - prev_cash)

            account.initial_capital = new_initial
            account.cash_balance = new_initial
            account.reserved_cash = ZERO
            account.realized_pnl = ZERO
            account.reset_count = next_generation
            account.last_reset_at = now

            audit = PaperAccountResetAudit(
                account_id=account.id,
                user_id=user_id,
                market=account.market,
                currency=account.currency,
                reset_generation=next_generation,
                previous_initial_capital=prev_initial,
                new_initial_capital=new_initial,
                previous_cash_balance=prev_cash,
                previous_realized_pnl=prev_realized,
                cleared_positions_count=cleared_positions,
                cleared_orders_count=cleared_orders,
                cleared_trades_count=cleared_trades,
                reason=payload.reason.strip() if payload.reason else None,
                reset_at=now,
            )
            self._db.add(audit)

            # Immutable ledger adjustment keeps SUM(ledger.amount) == cash_balance forever.
            await self._repo.append_ledger_entry(
                PaperCashLedgerEntry(
                    account_id=account.id,
                    user_id=user_id,
                    market=account.market,
                    currency=account.currency,
                    reset_generation=next_generation,
                    entry_type="RESET_ADJUSTMENT",
                    amount=adjustment,
                    balance_after=new_initial,
                    is_simulated=True,
                    note=(
                        f"Account reset #{next_generation}: restored virtual capital to "
                        f"{account.currency} {new_initial:.2f} "
                        f"(cleared {cleared_positions} positions, {cleared_orders} orders)"
                    ),
                )
            )

            await self._db.commit()
            await self._db.refresh(account)
            await self._db.refresh(audit)

            return ResetPaperAccountResponse(
                message=(
                    f"Paper account reset successfully. Starting virtual capital restored to "
                    f"{account.currency} {new_initial:.2f}."
                ),
                account=_to_account_response(account),
                audit=PaperResetAuditResponse(
                    id=audit.id,
                    account_id=audit.account_id,
                    market=audit.market,  # type: ignore[arg-type]
                    currency=audit.currency,  # type: ignore[arg-type]
                    reset_generation=audit.reset_generation,
                    previous_initial_capital=audit.previous_initial_capital,
                    new_initial_capital=audit.new_initial_capital,
                    previous_cash_balance=audit.previous_cash_balance,
                    previous_realized_pnl=audit.previous_realized_pnl,
                    cleared_positions_count=audit.cleared_positions_count,
                    cleared_orders_count=audit.cleared_orders_count,
                    cleared_trades_count=audit.cleared_trades_count,
                    reason=audit.reason,
                    reset_at=audit.reset_at,
                ),
            )
