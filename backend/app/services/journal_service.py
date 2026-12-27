from __future__ import annotations

import json
import re
import uuid
from collections import Counter, defaultdict
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.journal import JournalEntry, JournalEntryTag
from app.models.trading import PaperTradeExecution
from app.repositories.journal_repo import JournalRepository
from app.schemas.journal import (
    CreateJournalEntryRequest,
    CurrencyPerformanceSummary,
    CurrencyValue,
    EligiblePaperTradeResponse,
    EquityCurvePoint,
    JournalEntryResponse,
    JournalStatsResponse,
    JournalTagResponse,
    LinkedPaperTradeSummary,
    LinkPaperTradeRequest,
    MarketValue,
    MistakeCountItem,
    StrategyPerformanceItem,
    UpdateJournalEntryRequest,
)

MONEY_Q = Decimal("0.01")
RATIO_Q = Decimal("0.01")
MIN_RELIABLE_WIN_RATE_SAMPLE = 5


def _q2(val: Decimal) -> Decimal:
    return val.quantize(MONEY_Q, rounding=ROUND_HALF_UP)


def _currency_for_market(market: str) -> CurrencyValue:
    return "INR" if market == "IN" else "USD"


def _slugify_tag(raw: str) -> tuple[str, str] | None:
    cleaned = " ".join(raw.strip().split())
    if not cleaned:
        return None
    slug = re.sub(r"[^a-z0-9]+", "-", cleaned.lower()).strip("-")
    if not slug:
        return None
    return cleaned[:48], slug[:64]


def _normalize_mistakes(mistakes: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in mistakes:
        cleaned = " ".join(item.strip().split())
        if not cleaned:
            continue
        key = cleaned.lower()
        if key not in seen:
            seen.add(key)
            out.append(cleaned[:80])
    return out


def _compute_expected_rr(
    *,
    entry_price: Decimal,
    stop_loss: Decimal | None,
    target_price: Decimal | None,
    explicit_rr: Decimal | None,
) -> Decimal | None:
    if explicit_rr is not None:
        return _q2(explicit_rr)
    if (
        stop_loss is not None
        and target_price is not None
        and stop_loss < entry_price
        and target_price > entry_price
    ):
        risk = entry_price - stop_loss
        reward = target_price - entry_price
        if risk > 0:
            return _q2(reward / risk)
    return None


def _compute_actual_pnl_if_possible(
    *,
    status_val: str,
    entry_price: Decimal,
    exit_price: Decimal | None,
    quantity: Decimal,
    fees: Decimal,
    explicit_pnl: Decimal | None,
) -> Decimal | None:
    if status_val == "OPEN":
        return None
    if explicit_pnl is not None:
        return _q2(explicit_pnl)
    if exit_price is not None:
        return _q2(((exit_price - entry_price) * quantity) - fees)
    return None


def _to_trade_summary(trade: PaperTradeExecution) -> LinkedPaperTradeSummary:
    inst = trade.instrument
    return LinkedPaperTradeSummary(
        id=trade.id,
        order_id=trade.order_id,
        account_id=trade.account_id,
        symbol=inst.symbol if inst else "UNKNOWN",
        exchange=inst.exchange if inst else trade.market,
        market=trade.market,  # type: ignore[arg-type]
        currency=trade.currency,  # type: ignore[arg-type]
        side=trade.side,  # type: ignore[arg-type]
        executed_qty=trade.executed_qty,
        executed_price=trade.executed_price,
        simulated_fee=trade.simulated_fee,
        simulated_realized_pnl=trade.simulated_realized_pnl,
        is_simulated=trade.is_simulated,
        executed_at=trade.executed_at,
    )


def _source_label(entry: JournalEntry) -> str:
    if entry.source_type == "PAPER_TRADE":
        if entry.linked_trade_id is None:
            return "Linked Simulated Execution (Archived)"
        return "Linked Simulated Paper Execution"
    return "Manual Journal Entry (Not Executed)"


def _to_entry_response(entry: JournalEntry) -> JournalEntryResponse:
    tags = sorted(
        [link.tag.name for link in entry.tag_links if link.tag is not None],
        key=str.lower,
    )
    try:
        mistakes = list(json.loads(entry.mistakes_json or "[]"))
    except json.JSONDecodeError:
        mistakes = []

    return JournalEntryResponse(
        id=entry.id,
        user_id=entry.user_id,
        source_type=entry.source_type,  # type: ignore[arg-type]
        source_label=_source_label(entry),
        linked_trade_id=entry.linked_trade_id,
        linked_trade=_to_trade_summary(entry.linked_trade) if entry.linked_trade else None,
        instrument_id=entry.instrument_id,
        symbol=entry.symbol,
        market=entry.market,  # type: ignore[arg-type]
        currency=entry.currency,  # type: ignore[arg-type]
        direction="LONG",
        status=entry.status,  # type: ignore[arg-type]
        strategy_name=entry.strategy_name,
        entry_date=entry.entry_date,
        exit_date=entry.exit_date,
        entry_price=entry.entry_price,
        exit_price=entry.exit_price,
        quantity=entry.quantity,
        stop_loss=entry.stop_loss,
        target_price=entry.target_price,
        expected_rr=entry.expected_rr,
        fees=entry.fees,
        actual_pnl=entry.actual_pnl,
        entry_reason=entry.entry_reason,
        exit_reason=entry.exit_reason,
        notes=entry.notes,
        emotional_state=entry.emotional_state,
        lessons_learned=entry.lessons_learned,
        tags=tags,
        mistakes=mistakes,
        created_at=entry.created_at,
        updated_at=entry.updated_at,
    )


class JournalService:
    """User-isolated personal trading journal CRUD, paper-trade linking, and honest analytics."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._repo = JournalRepository(db)

    async def _sync_tags(
        self,
        *,
        user_id: uuid.UUID,
        entry: JournalEntry,
        raw_tags: list[str],
    ) -> None:
        normalized: dict[str, str] = {}
        for raw in raw_tags:
            parsed = _slugify_tag(raw)
            if parsed is not None:
                display, slug = parsed
                normalized.setdefault(slug, display)

        await self._db.execute(
            delete(JournalEntryTag).where(
                JournalEntryTag.entry_id == entry.id,
                JournalEntryTag.user_id == user_id,
            )
        )
        await self._db.flush()

        for slug, display in normalized.items():
            tag = await self._repo.get_or_create_tag(user_id=user_id, name=display, slug=slug)
            self._db.add(JournalEntryTag(entry_id=entry.id, tag_id=tag.id, user_id=user_id))
        await self._db.flush()

    async def _validate_and_load_owned_trade(
        self,
        *,
        user_id: uuid.UUID,
        trade_id: uuid.UUID,
        ignore_entry_id: uuid.UUID | None = None,
    ) -> PaperTradeExecution:
        trade = await self._repo.get_paper_trade_for_user(user_id=user_id, trade_id=trade_id)
        if trade is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Paper trade execution not found.",
            )
        existing = await self._repo.get_entry_by_linked_trade_for_user(
            user_id=user_id,
            trade_id=trade_id,
        )
        if existing is not None and existing.id != ignore_entry_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This paper trade execution is already linked to another journal entry.",
            )
        return trade

    async def list_entries(
        self,
        *,
        user_id: uuid.UUID,
        market: str | None = None,
        status_filter: str | None = None,
        source_type: str | None = None,
        strategy: str | None = None,
        tag: str | None = None,
        query: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> list[JournalEntryResponse]:
        tag_slug: str | None = None
        if tag:
            parsed = _slugify_tag(tag)
            tag_slug = parsed[1] if parsed else tag.strip().lower()

        entries = await self._repo.list_entries(
            user_id=user_id,
            market=market,
            status=status_filter,
            source_type=source_type,
            strategy=strategy.strip() if strategy else None,
            tag_slug=tag_slug,
            query=query,
            date_from=date_from,
            date_to=date_to,
        )
        return [_to_entry_response(item) for item in entries]

    async def get_entry(
        self,
        *,
        user_id: uuid.UUID,
        entry_id: uuid.UUID,
    ) -> JournalEntryResponse:
        entry = await self._repo.get_entry_for_user(user_id=user_id, entry_id=entry_id)
        if entry is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Journal entry not found.",
            )
        return _to_entry_response(entry)

    async def create_entry(
        self,
        *,
        user_id: uuid.UUID,
        payload: CreateJournalEntryRequest,
    ) -> JournalEntryResponse:
        symbol = payload.symbol.strip().upper()
        market: MarketValue = payload.market
        currency = _currency_for_market(market)
        source_type = "MANUAL"
        linked_trade: PaperTradeExecution | None = None
        instrument_id: uuid.UUID | None = None

        entry_price = payload.entry_price
        quantity = payload.quantity
        fees = payload.fees
        actual_pnl = payload.actual_pnl
        status_val = payload.status
        exit_price = payload.exit_price
        exit_date = payload.exit_date

        if payload.linked_trade_id is not None:
            linked_trade = await self._validate_and_load_owned_trade(
                user_id=user_id,
                trade_id=payload.linked_trade_id,
            )
            source_type = "PAPER_TRADE"
            market = linked_trade.market  # type: ignore[assignment]
            currency = linked_trade.currency  # type: ignore[assignment]
            instrument_id = linked_trade.instrument_id
            if linked_trade.instrument is not None:
                symbol = linked_trade.instrument.symbol
            # If user linked a completed SELL execution with realized P&L, surface honest defaults
            if (
                linked_trade.side == "SELL"
                and linked_trade.simulated_realized_pnl is not None
                and status_val == "COMPLETED"
                and actual_pnl is None
            ):
                actual_pnl = linked_trade.simulated_realized_pnl
            if fees == Decimal("0"):
                fees = linked_trade.simulated_fee
        else:
            inst = await self._repo.get_instrument_by_symbol_and_market(
                symbol=symbol,
                market=market,
            )
            instrument_id = inst.id if inst else None

        expected_rr = _compute_expected_rr(
            entry_price=entry_price,
            stop_loss=payload.stop_loss,
            target_price=payload.target_price,
            explicit_rr=payload.expected_rr,
        )
        computed_pnl = _compute_actual_pnl_if_possible(
            status_val=status_val,
            entry_price=entry_price,
            exit_price=exit_price,
            quantity=quantity,
            fees=fees,
            explicit_pnl=actual_pnl,
        )

        entry = JournalEntry(
            user_id=user_id,
            source_type=source_type,
            linked_trade_id=linked_trade.id if linked_trade else None,
            instrument_id=instrument_id,
            symbol=symbol,
            market=market,
            currency=currency,
            direction="LONG",
            status=status_val,
            strategy_name=(
                payload.strategy_name.strip() if payload.strategy_name else None
            ),
            entry_date=payload.entry_date,
            exit_date=exit_date,
            entry_price=entry_price,
            exit_price=exit_price,
            quantity=quantity,
            stop_loss=payload.stop_loss,
            target_price=payload.target_price,
            expected_rr=expected_rr,
            fees=fees,
            actual_pnl=computed_pnl,
            entry_reason=payload.entry_reason.strip() if payload.entry_reason else None,
            exit_reason=payload.exit_reason.strip() if payload.exit_reason else None,
            notes=payload.notes.strip() if payload.notes else None,
            emotional_state=(
                payload.emotional_state.strip() if payload.emotional_state else None
            ),
            lessons_learned=(
                payload.lessons_learned.strip() if payload.lessons_learned else None
            ),
            mistakes_json=json.dumps(_normalize_mistakes(payload.mistakes)),
        )
        self._db.add(entry)
        await self._db.flush()

        if payload.tags:
            await self._sync_tags(user_id=user_id, entry=entry, raw_tags=payload.tags)

        entry_id = entry.id
        await self._db.commit()
        self._db.expire_all()
        reloaded = await self._repo.get_entry_for_user(user_id=user_id, entry_id=entry_id)
        assert reloaded is not None
        return _to_entry_response(reloaded)

    async def update_entry(
        self,
        *,
        user_id: uuid.UUID,
        entry_id: uuid.UUID,
        payload: UpdateJournalEntryRequest,
    ) -> JournalEntryResponse:
        entry = await self._repo.get_entry_for_user(user_id=user_id, entry_id=entry_id)
        if entry is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Journal entry not found.",
            )

        if payload.symbol is not None:
            entry.symbol = payload.symbol.strip().upper()
        if payload.market is not None:
            if entry.linked_trade_id is not None and payload.market != entry.market:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=(
                        "Cannot change market while linked to a paper trade execution. "
                        "Unlink the paper trade first."
                    ),
                )
            entry.market = payload.market
            entry.currency = _currency_for_market(payload.market)
        if payload.strategy_name is not None:
            entry.strategy_name = payload.strategy_name.strip() or None
        if payload.status is not None:
            entry.status = payload.status
        if payload.entry_date is not None:
            entry.entry_date = payload.entry_date
        if payload.clear_exit_fields:
            entry.exit_date = None
            entry.exit_price = None
        else:
            if payload.exit_date is not None:
                entry.exit_date = payload.exit_date
            if payload.exit_price is not None:
                entry.exit_price = payload.exit_price
        if payload.entry_price is not None:
            entry.entry_price = payload.entry_price
        if payload.quantity is not None:
            entry.quantity = payload.quantity
        if payload.stop_loss is not None:
            entry.stop_loss = payload.stop_loss
        if payload.target_price is not None:
            entry.target_price = payload.target_price
        if payload.fees is not None:
            entry.fees = payload.fees
        if payload.entry_reason is not None:
            entry.entry_reason = payload.entry_reason.strip() or None
        if payload.exit_reason is not None:
            entry.exit_reason = payload.exit_reason.strip() or None
        if payload.notes is not None:
            entry.notes = payload.notes.strip() or None
        if payload.emotional_state is not None:
            entry.emotional_state = payload.emotional_state.strip() or None
        if payload.lessons_learned is not None:
            entry.lessons_learned = payload.lessons_learned.strip() or None
        if payload.mistakes is not None:
            entry.mistakes_json = json.dumps(_normalize_mistakes(payload.mistakes))

        # Validate long-only price invariants after updates
        if entry.stop_loss is not None and entry.stop_loss >= entry.entry_price:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="For a long trade, stop-loss must be strictly below entry price.",
            )
        if entry.target_price is not None and entry.target_price <= entry.entry_price:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="For a long trade, target price must be strictly above entry price.",
            )
        if entry.exit_date is not None and entry.exit_date < entry.entry_date:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Exit date cannot be earlier than entry date.",
            )

        entry.expected_rr = _compute_expected_rr(
            entry_price=entry.entry_price,
            stop_loss=entry.stop_loss,
            target_price=entry.target_price,
            explicit_rr=payload.expected_rr,
        )

        if entry.status == "OPEN" or payload.clear_actual_pnl:
            entry.actual_pnl = None
        else:
            explicit_pnl = (
                payload.actual_pnl
                if payload.actual_pnl is not None
                else entry.actual_pnl
            )
            entry.actual_pnl = _compute_actual_pnl_if_possible(
                status_val=entry.status,
                entry_price=entry.entry_price,
                exit_price=entry.exit_price,
                quantity=entry.quantity,
                fees=entry.fees,
                explicit_pnl=explicit_pnl,
            )

        if payload.tags is not None:
            await self._sync_tags(user_id=user_id, entry=entry, raw_tags=payload.tags)

        entry_id = entry.id
        await self._db.commit()
        self._db.expire_all()
        reloaded = await self._repo.get_entry_for_user(user_id=user_id, entry_id=entry_id)
        assert reloaded is not None
        return _to_entry_response(reloaded)

    async def delete_entry(
        self,
        *,
        user_id: uuid.UUID,
        entry_id: uuid.UUID,
    ) -> None:
        entry = await self._repo.get_entry_for_user(user_id=user_id, entry_id=entry_id)
        if entry is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Journal entry not found.",
            )
        await self._db.delete(entry)
        await self._db.commit()

    async def link_paper_trade(
        self,
        *,
        user_id: uuid.UUID,
        entry_id: uuid.UUID,
        payload: LinkPaperTradeRequest,
    ) -> JournalEntryResponse:
        entry = await self._repo.get_entry_for_user(user_id=user_id, entry_id=entry_id)
        if entry is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Journal entry not found.",
            )

        trade = await self._validate_and_load_owned_trade(
            user_id=user_id,
            trade_id=payload.paper_trade_id,
            ignore_entry_id=entry.id,
        )

        entry.source_type = "PAPER_TRADE"
        entry.linked_trade_id = trade.id
        entry.instrument_id = trade.instrument_id
        entry.market = trade.market
        entry.currency = trade.currency
        if trade.instrument is not None:
            entry.symbol = trade.instrument.symbol

        if payload.sync_trade_fields:
            entry.quantity = trade.executed_qty
            entry.fees = trade.simulated_fee
            if trade.side == "BUY":
                entry.entry_price = trade.executed_price
                entry.entry_date = trade.executed_at
            else:
                entry.exit_price = trade.executed_price
                entry.exit_date = trade.executed_at
                entry.status = "COMPLETED"
                if trade.simulated_realized_pnl is not None:
                    entry.actual_pnl = trade.simulated_realized_pnl

        entry_id = entry.id
        await self._db.commit()
        self._db.expire_all()
        reloaded = await self._repo.get_entry_for_user(user_id=user_id, entry_id=entry_id)
        assert reloaded is not None
        return _to_entry_response(reloaded)

    async def unlink_paper_trade(
        self,
        *,
        user_id: uuid.UUID,
        entry_id: uuid.UUID,
    ) -> JournalEntryResponse:
        entry = await self._repo.get_entry_for_user(user_id=user_id, entry_id=entry_id)
        if entry is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Journal entry not found.",
            )
        entry.linked_trade_id = None
        entry.source_type = "MANUAL"
        entry_id = entry.id
        await self._db.commit()
        self._db.expire_all()
        reloaded = await self._repo.get_entry_for_user(user_id=user_id, entry_id=entry_id)
        assert reloaded is not None
        return _to_entry_response(reloaded)

    async def list_eligible_paper_trades(
        self,
        *,
        user_id: uuid.UUID,
        market: str | None = None,
    ) -> list[EligiblePaperTradeResponse]:
        trades = await self._repo.list_paper_trades_for_user(user_id=user_id, market=market)
        linked_map = await self._repo.get_linked_trade_map_for_user(user_id=user_id)
        out: list[EligiblePaperTradeResponse] = []
        for trade in trades:
            summary = _to_trade_summary(trade)
            linked_entry_id = linked_map.get(trade.id)
            out.append(
                EligiblePaperTradeResponse(
                    **summary.model_dump(),
                    already_linked=linked_entry_id is not None,
                    linked_journal_entry_id=linked_entry_id,
                )
            )
        return out

    async def list_tags(self, *, user_id: uuid.UUID) -> list[JournalTagResponse]:
        rows = await self._repo.list_tags_with_counts(user_id=user_id)
        return [
            JournalTagResponse(id=tag.id, name=tag.name, slug=tag.slug, usage_count=count)
            for tag, count in rows
        ]

    async def get_stats(
        self,
        *,
        user_id: uuid.UUID,
        market_filter: Literal["ALL", "IN", "US"] = "ALL",
    ) -> JournalStatsResponse:
        entries = await self._repo.list_entries(
            user_id=user_id,
            market=None if market_filter == "ALL" else market_filter,
        )

        total_entries = len(entries)
        completed = [e for e in entries if e.status == "COMPLETED"]
        open_entries = [e for e in entries if e.status == "OPEN"]
        manual_entries = sum(1 for e in entries if e.source_type == "MANUAL")
        linked_paper_entries = sum(1 for e in entries if e.source_type == "PAPER_TRADE")

        completed_with_pnl = [e for e in completed if e.actual_pnl is not None]
        completed_missing_pnl = len(completed) - len(completed_with_pnl)

        wins = [e for e in completed_with_pnl if (e.actual_pnl or Decimal("0")) > 0]
        losses = [e for e in completed_with_pnl if (e.actual_pnl or Decimal("0")) < 0]
        breakeven = [e for e in completed_with_pnl if (e.actual_pnl or Decimal("0")) == 0]

        if len(completed_with_pnl) == 0:
            win_rate: Decimal | None = None
            win_rate_note = (
                "No completed trades with recorded P&L yet. Open entries are excluded from "
                "win-rate calculations."
            )
        else:
            win_rate = _q2(
                (Decimal(len(wins)) / Decimal(len(completed_with_pnl))) * Decimal("100")
            )
            if len(completed_with_pnl) < MIN_RELIABLE_WIN_RATE_SAMPLE:
                win_rate_note = (
                    f"Based on {len(completed_with_pnl)} completed trade(s) with recorded P&L "
                    f"(small sample size; at least {MIN_RELIABLE_WIN_RATE_SAMPLE} completed "
                    "records are recommended before drawing conclusions)."
                )
            else:
                win_rate_note = (
                    f"Computed across {len(completed_with_pnl)} completed trades with recorded "
                    "P&L (open and incomplete entries excluded)."
                )

        # Average expected R:R across entries that define expected_rr
        rr_values = [e.expected_rr for e in entries if e.expected_rr is not None]
        avg_rr = (
            _q2(sum(rr_values, Decimal("0")) / Decimal(len(rr_values)))
            if rr_values
            else None
        )

        # Currency-safe monetary totals: never mix INR and USD silently!
        currencies_present = {e.currency for e in completed_with_pnl}
        single_currency: CurrencyValue | None = None
        if market_filter == "IN":
            single_currency = "INR"
        elif market_filter == "US":
            single_currency = "USD"
        elif len(currencies_present) == 1:
            single_currency = next(iter(currencies_present))  # type: ignore[assignment]

        total_recorded_pnl: Decimal | None = None
        average_pnl: Decimal | None = None
        pnl_aggregation_note: str | None = None

        if len(completed_with_pnl) == 0:
            pnl_aggregation_note = "Record completed trade results to view monetary P&L averages."
        elif single_currency is None:
            pnl_aggregation_note = (
                "Contains both INR (India) and USD (US) records. Currencies are never mixed — "
                "select India (INR) or US (USD) to view combined monetary totals and equity curve."
            )
        else:
            pnl_vals = [e.actual_pnl for e in completed_with_pnl if e.actual_pnl is not None]
            total_recorded_pnl = _q2(sum(pnl_vals, Decimal("0")))
            average_pnl = _q2(total_recorded_pnl / Decimal(len(completed_with_pnl)))

        # Per-currency breakdown (always honest & separated)
        currency_summaries: list[CurrencyPerformanceSummary] = []
        for mkt, cur in (("IN", "INR"), ("US", "USD")):
            if market_filter != "ALL" and market_filter != mkt:
                continue
            mkt_entries = [e for e in entries if e.market == mkt]
            mkt_completed = [e for e in mkt_entries if e.status == "COMPLETED"]
            mkt_open = [e for e in mkt_entries if e.status == "OPEN"]
            mkt_pnl_entries = [e for e in mkt_completed if e.actual_pnl is not None]
            mkt_wins = sum(1 for e in mkt_pnl_entries if (e.actual_pnl or Decimal("0")) > 0)
            mkt_losses = sum(1 for e in mkt_pnl_entries if (e.actual_pnl or Decimal("0")) < 0)
            mkt_be = sum(1 for e in mkt_pnl_entries if (e.actual_pnl or Decimal("0")) == 0)
            mkt_wr = (
                _q2((Decimal(mkt_wins) / Decimal(len(mkt_pnl_entries))) * Decimal("100"))
                if mkt_pnl_entries
                else None
            )
            mkt_pnls = [e.actual_pnl for e in mkt_pnl_entries if e.actual_pnl is not None]
            mkt_total_pnl = _q2(sum(mkt_pnls, Decimal("0"))) if mkt_pnls else None
            mkt_avg_pnl = (
                _q2(mkt_total_pnl / Decimal(len(mkt_pnl_entries)))
                if mkt_total_pnl is not None and mkt_pnl_entries
                else None
            )
            currency_summaries.append(
                CurrencyPerformanceSummary(
                    market=mkt,  # type: ignore[arg-type]
                    currency=cur,  # type: ignore[arg-type]
                    total_entries=len(mkt_entries),
                    completed_entries=len(mkt_completed),
                    open_entries=len(mkt_open),
                    completed_with_pnl=len(mkt_pnl_entries),
                    winning_trades=mkt_wins,
                    losing_trades=mkt_losses,
                    breakeven_trades=mkt_be,
                    win_rate_percent=mkt_wr,
                    total_recorded_pnl=mkt_total_pnl,
                    average_pnl=mkt_avg_pnl,
                )
            )

        # Strategy-wise performance (grouped by strategy + market/currency so INR/USD never mix)
        strat_groups: dict[tuple[str, str, str], list[JournalEntry]] = defaultdict(list)
        for e in entries:
            strat_label = e.strategy_name or "Unclassified Setup"
            strat_groups[(strat_label, e.market, e.currency)].append(e)

        strategy_performance: list[StrategyPerformanceItem] = []
        for (strat_name, mkt, cur), grp in sorted(
            strat_groups.items(),
            key=lambda kv: (-len(kv[1]), kv[0][0].lower()),
        ):
            grp_comp = [e for e in grp if e.status == "COMPLETED"]
            grp_pnl = [e for e in grp_comp if e.actual_pnl is not None]
            grp_wins = sum(1 for e in grp_pnl if (e.actual_pnl or Decimal("0")) > 0)
            grp_losses = sum(1 for e in grp_pnl if (e.actual_pnl or Decimal("0")) < 0)
            grp_wr = (
                _q2((Decimal(grp_wins) / Decimal(len(grp_pnl))) * Decimal("100"))
                if grp_pnl
                else None
            )
            grp_total_pnl = (
                _q2(sum((e.actual_pnl for e in grp_pnl if e.actual_pnl is not None), Decimal("0")))
                if grp_pnl
                else None
            )
            grp_avg_pnl = (
                _q2(grp_total_pnl / Decimal(len(grp_pnl)))
                if grp_total_pnl is not None and grp_pnl
                else None
            )
            grp_rrs = [e.expected_rr for e in grp if e.expected_rr is not None]
            grp_avg_rr = (
                _q2(sum(grp_rrs, Decimal("0")) / Decimal(len(grp_rrs)))
                if grp_rrs
                else None
            )
            strategy_performance.append(
                StrategyPerformanceItem(
                    strategy_name=strat_name,
                    market=mkt,  # type: ignore[arg-type]
                    currency=cur,  # type: ignore[arg-type]
                    total_entries=len(grp),
                    completed_entries=len(grp_comp),
                    completed_with_pnl=len(grp_pnl),
                    winning_trades=grp_wins,
                    losing_trades=grp_losses,
                    win_rate_percent=grp_wr,
                    total_pnl=grp_total_pnl,
                    average_pnl=grp_avg_pnl,
                    average_expected_rr=grp_avg_rr,
                )
            )

        # Common mistakes frequency
        mistake_counter: Counter[str] = Counter()
        for e in entries:
            try:
                items = json.loads(e.mistakes_json or "[]")
            except json.JSONDecodeError:
                items = []
            for m in items:
                if isinstance(m, str) and m.strip():
                    mistake_counter[m.strip()] += 1

        common_mistakes = [
            MistakeCountItem(mistake=label, count=cnt)
            for label, cnt in mistake_counter.most_common(10)
        ]

        # Chronological equity curve ONLY for single-currency valid completed trades with P&L
        equity_curve: list[EquityCurvePoint] = []
        if single_currency is not None and completed_with_pnl:
            ordered_completed = sorted(
                completed_with_pnl,
                key=lambda e: (e.exit_date or e.entry_date, e.created_at),
            )
            running = Decimal("0.00")
            for e in ordered_completed:
                pnl = _q2(e.actual_pnl or Decimal("0"))
                running = _q2(running + pnl)
                equity_curve.append(
                    EquityCurvePoint(
                        entry_id=e.id,
                        symbol=e.symbol,
                        recorded_at=e.exit_date or e.entry_date,
                        trade_pnl=pnl,
                        cumulative_pnl=running,
                        source_type=e.source_type,  # type: ignore[arg-type]
                    )
                )

        return JournalStatsResponse(
            market_filter=market_filter,
            currency=single_currency,
            total_entries=total_entries,
            completed_entries=len(completed),
            open_entries=len(open_entries),
            manual_entries=manual_entries,
            linked_paper_entries=linked_paper_entries,
            completed_with_pnl_count=len(completed_with_pnl),
            completed_missing_pnl_count=completed_missing_pnl,
            winning_trades=len(wins),
            losing_trades=len(losses),
            breakeven_trades=len(breakeven),
            win_rate_percent=win_rate,
            win_rate_note=win_rate_note,
            total_recorded_pnl=total_recorded_pnl,
            average_pnl=average_pnl,
            average_risk_reward=avg_rr,
            pnl_aggregation_note=pnl_aggregation_note,
            currency_summaries=currency_summaries,
            strategy_performance=strategy_performance,
            common_mistakes=common_mistakes,
            equity_curve=equity_curve,
        )
