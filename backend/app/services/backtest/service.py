from __future__ import annotations

import asyncio
import json
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.backtest import BacktestRun, BacktestTrade
from app.models.market import Instrument, MarketCandle
from app.providers.base import CandlePoint
from app.providers.sample_catalog import SAMPLE_DATA_SOURCE, SAMPLE_DATASET_VERSION
from app.providers.sample_provider import _aggregate_candles
from app.repositories.backtest_repo import BacktestRepository
from app.schemas.backtest import (
    BacktestChartMarkerResponse,
    BacktestDetailResponse,
    BacktestEquityPointResponse,
    BacktestInstrumentOption,
    BacktestPriceCandleResponse,
    BacktestProvenanceResponse,
    BacktestSummaryResponse,
    BacktestTimeframe,
    BacktestTradeResponse,
    CompareStrategiesRequest,
    CompareStrategiesResponse,
    RunBacktestRequest,
    StrategyDefinitionResponse,
    StrategyParamSpecResponse,
)
from app.services.backtest.metrics import BacktestPerformanceMetrics, compute_backtest_metrics
from app.services.backtest.signals import generate_causal_signals
from app.services.backtest.simulator import (
    SimulationOutput,
    run_deterministic_simulation,
)
from app.services.backtest.strategies import (
    STRATEGY_REGISTRY,
    StrategyKey,
    get_strategy_definition,
    required_warmup_bars,
    validate_strategy_params,
)

MAX_BACKTEST_BARS = 5000

BACKTEST_DISCLAIMERS = [
    "Historical backtesting is a mathematical simulation, not a live trading result.",
    "Historical sample OHLCV data is demonstration data and is not live exchange market data.",
    "Past simulated performance does not guarantee or predict future market results.",
    "Fees, slippage, liquidity gaps, and chosen date ranges materially affect outcomes.",
    "Backtests never guarantee that a strategy will work in real-money markets.",
]


def _candle_date(ts: datetime) -> date:
    return ts.astimezone(UTC).date()


def _to_price_candles(candles: list[CandlePoint]) -> list[BacktestPriceCandleResponse]:
    return [
        BacktestPriceCandleResponse(
            time=int(c.timestamp.timestamp()),
            timestamp=c.timestamp,
            open=c.open,
            high=c.high,
            low=c.low,
            close=c.close,
            volume=c.volume,
        )
        for c in candles
    ]


def _build_markers_from_trades(
    trades: list[BacktestTradeResponse],
) -> list[BacktestChartMarkerResponse]:
    markers: list[BacktestChartMarkerResponse] = []
    for t in trades:
        markers.append(
            BacktestChartMarkerResponse(
                time=int(t.entry_time.timestamp()),
                timestamp=t.entry_time,
                position="belowBar",
                action="BUY",
                price=t.entry_price,
                label=f"BUY #{t.trade_number} ({t.quantity} sh)",
                reason=t.entry_reason,
                trade_number=t.trade_number,
            )
        )
        markers.append(
            BacktestChartMarkerResponse(
                time=int(t.exit_time.timestamp()),
                timestamp=t.exit_time,
                position="aboveBar",
                action="SELL",
                price=t.exit_price,
                label=(
                    f"END #{t.trade_number}"
                    if t.is_forced_final_exit
                    else f"SELL #{t.trade_number}"
                ),
                reason=t.exit_reason,
                trade_number=t.trade_number,
            )
        )
    markers.sort(key=lambda m: (m.time, 0 if m.action == "BUY" else 1))
    return markers


def _execute_backtest_sync(
    *,
    full_candles: list[CandlePoint],
    eval_start_idx: int,
    eval_end_idx: int,
    strategy_key: StrategyKey,
    params: dict[str, int | float | str],
    initial_capital: Decimal,
    fee_bps: Decimal,
    flat_fee: Decimal,
    slippage_bps: Decimal,
    benchmark_symbol: str | None,
    benchmark_window_candles: list[CandlePoint],
) -> tuple[SimulationOutput, BacktestPerformanceMetrics]:
    """Pure CPU-bound backtest execution offloaded via asyncio.to_thread."""
    active_slice = full_candles[: eval_end_idx + 1]
    signals = generate_causal_signals(
        candles=active_slice,
        strategy_key=strategy_key,
        params=params,
        eval_start_index=eval_start_idx,
    )
    sim = run_deterministic_simulation(
        candles=active_slice,
        eval_start_index=eval_start_idx,
        signals=signals,
        initial_capital=initial_capital,
        fee_bps=fee_bps,
        flat_fee=flat_fee,
        slippage_bps=slippage_bps,
    )
    metrics = compute_backtest_metrics(
        initial_capital=initial_capital,
        sim=sim,
        benchmark_symbol=benchmark_symbol,
        benchmark_candles=benchmark_window_candles,
    )
    return sim, metrics


class BacktestService:
    """Orchestrates validation, non-blocking historical simulation, persistence, and comparison."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._repo = BacktestRepository(db)

    def list_strategies(self) -> list[StrategyDefinitionResponse]:
        out: list[StrategyDefinitionResponse] = []
        for defn in STRATEGY_REGISTRY.values():
            out.append(
                StrategyDefinitionResponse(
                    key=defn.key,
                    name=defn.name,
                    summary=defn.summary,
                    beginner_explanation=defn.beginner_explanation,
                    entry_rule=defn.entry_rule,
                    exit_rule=defn.exit_rule,
                    academy_lesson_slug=defn.academy_lesson_slug,
                    academy_lesson_title=defn.academy_lesson_title,
                    parameters=[
                        StrategyParamSpecResponse(
                            name=p.name,
                            label=p.label,
                            param_type=p.param_type,
                            default=p.default,
                            min_value=p.min_value,
                            max_value=p.max_value,
                            step=p.step,
                            choices=list(p.choices),
                            description=p.description,
                        )
                        for p in defn.parameters
                    ],
                )
            )
        return out

    async def list_instruments(
        self,
        *,
        market: str | None = None,
    ) -> list[BacktestInstrumentOption]:
        instruments = await self._repo.list_tradable_instruments(market=market)
        out: list[BacktestInstrumentOption] = []
        for inst in instruments:
            daily = await self._repo.get_daily_sample_candles(inst.id)
            if len(daily) < 2:
                continue
            weekly = _aggregate_candles(daily, "1w")
            supported: list[BacktestTimeframe] = ["1d"]
            if len(weekly) >= 15:
                supported.append("1w")
            out.append(
                BacktestInstrumentOption(
                    id=inst.id,
                    symbol=inst.symbol,
                    exchange=inst.exchange,
                    market=inst.market,  # type: ignore[arg-type]
                    currency=inst.currency,  # type: ignore[arg-type]
                    name=inst.name,
                    asset_class=inst.asset_class,
                    available_start_date=_candle_date(daily[0].timestamp),
                    available_end_date=_candle_date(daily[-1].timestamp),
                    total_daily_candles=len(daily),
                    supported_timeframes=supported,
                    data_source=daily[-1].data_source or SAMPLE_DATA_SOURCE,
                    dataset_version=SAMPLE_DATASET_VERSION,
                    is_sample=True,
                    as_of=daily[-1].timestamp,
                )
            )
        return out

    async def _prepare_candles_and_validate_window(
        self,
        *,
        instrument_id: uuid.UUID,
        timeframe: BacktestTimeframe,
        start_date: date,
        end_date: date,
        strategy_key: StrategyKey,
        validated_params: dict[str, int | float | str],
    ) -> tuple[
        Instrument,
        list[CandlePoint],
        int,
        int,
        str,
        datetime,
        str | None,
        list[CandlePoint],
    ]:
        instrument = await self._repo.get_instrument_by_id(instrument_id)
        if instrument is None or instrument.asset_class != "EQUITY":
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Backtestable equity instrument not found.",
            )

        daily_bars: list[MarketCandle] = await self._repo.get_daily_sample_candles(instrument.id)
        if len(daily_bars) < 2:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Insufficient historical sample data available for this instrument.",
            )

        avail_start = _candle_date(daily_bars[0].timestamp)
        avail_end = _candle_date(daily_bars[-1].timestamp)

        # Explicitly reject out-of-range dates rather than silently substituting!
        if start_date < avail_start or end_date > avail_end:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    f"Selected date range ({start_date} to {end_date}) falls outside the "
                    f"available historical sample dataset for {instrument.symbol} "
                    f"({avail_start} to {avail_end}). Please choose dates within the available "
                    "window."
                ),
            )

        candles = _aggregate_candles(daily_bars, timeframe)
        if len(candles) > MAX_BACKTEST_BARS:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Candle count exceeds safe bound ({MAX_BACKTEST_BARS}).",
            )

        in_window_indices = [
            idx
            for idx, c in enumerate(candles)
            if start_date <= _candle_date(c.timestamp) <= end_date
        ]
        if len(in_window_indices) < 2:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    "Selected date range contains fewer than 2 candles for timeframe "
                    f"'{timeframe}'. Expand the date range or switch to daily ('1d') candles."
                ),
            )

        eval_start_idx = in_window_indices[0]
        eval_end_idx = in_window_indices[-1]
        min_warmup = required_warmup_bars(strategy_key, validated_params)

        # Ensure sufficient historical bars exist up to eval_end_idx to compute at least 2 signals
        if (eval_end_idx + 1) < (min_warmup + 2):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    f"Insufficient indicator warmup history: strategy '{strategy_key}' with "
                    f"parameters {validated_params} requires at least {min_warmup + 2} "
                    f"'{timeframe}' candles up to {end_date}, but only {eval_end_idx + 1} exist."
                ),
            )

        # Load comparable market benchmark (NIFTY50 for IN, SP500 for US) over same date window
        bench_symbol: str | None = None
        bench_window: list[CandlePoint] = []
        bench_inst = await self._repo.get_benchmark_instrument(market=instrument.market)
        if bench_inst is not None:
            bench_daily = await self._repo.get_daily_sample_candles(bench_inst.id)
            if bench_daily:
                bench_all = _aggregate_candles(bench_daily, timeframe)
                bench_window = [
                    c for c in bench_all if start_date <= _candle_date(c.timestamp) <= end_date
                ]
                if len(bench_window) >= 2:
                    bench_symbol = bench_inst.symbol

        data_source = daily_bars[-1].data_source or SAMPLE_DATA_SOURCE
        data_as_of = daily_bars[-1].timestamp
        return (
            instrument,
            candles,
            eval_start_idx,
            eval_end_idx,
            data_source,
            data_as_of,
            bench_symbol,
            bench_window,
        )

    async def run_backtest(
        self,
        *,
        user_id: uuid.UUID,
        payload: RunBacktestRequest,
    ) -> BacktestDetailResponse:
        defn = get_strategy_definition(payload.strategy_key)
        validated_params = validate_strategy_params(payload.strategy_key, payload.strategy_params)

        (
            instrument,
            candles,
            eval_start_idx,
            eval_end_idx,
            data_source,
            data_as_of,
            bench_symbol,
            bench_window,
        ) = await self._prepare_candles_and_validate_window(
            instrument_id=payload.instrument_id,
            timeframe=payload.timeframe,
            start_date=payload.start_date,
            end_date=payload.end_date,
            strategy_key=payload.strategy_key,
            validated_params=validated_params,
        )

        # Offload CPU-bound simulation to worker thread to keep FastAPI event loop non-blocking
        sim, metrics = await asyncio.to_thread(
            _execute_backtest_sync,
            full_candles=candles,
            eval_start_idx=eval_start_idx,
            eval_end_idx=eval_end_idx,
            strategy_key=payload.strategy_key,
            params=validated_params,
            initial_capital=payload.initial_capital,
            fee_bps=payload.fee_bps,
            flat_fee=payload.flat_fee,
            slippage_bps=payload.slippage_bps,
            benchmark_symbol=bench_symbol,
            benchmark_window_candles=bench_window,
        )

        combined_warnings = [*sim.warnings, *metrics.metric_warnings]
        window_candles = candles[eval_start_idx : eval_end_idx + 1]
        start_dt = window_candles[0].timestamp
        end_dt = window_candles[-1].timestamp

        equity_payload = [
            {
                "timestamp": pt.timestamp.isoformat(),
                "equity": str(pt.equity),
                "cash": str(pt.cash),
                "position_value": str(pt.position_value),
                "drawdown_percent": str(pt.drawdown_percent),
                "close_price": str(pt.close_price),
            }
            for pt in sim.equity_curve
        ]

        now_utc = datetime.now(UTC)
        run_id = uuid.uuid4()
        trades_out: list[BacktestTradeResponse] = []

        if payload.save_run:
            run_row = BacktestRun(
                id=run_id,
                user_id=user_id,
                instrument_id=instrument.id,
                symbol=instrument.symbol,
                exchange=instrument.exchange,
                market=instrument.market,
                currency=instrument.currency,
                strategy_key=defn.key,
                strategy_name=defn.name,
                strategy_params_json=json.dumps(validated_params),
                timeframe=payload.timeframe,
                start_date=start_dt,
                end_date=end_dt,
                initial_capital=metrics.initial_capital,
                fee_bps=payload.fee_bps,
                flat_fee=payload.flat_fee,
                slippage_bps=payload.slippage_bps,
                status="COMPLETED",
                data_source=data_source,
                dataset_version=SAMPLE_DATASET_VERSION,
                is_sample=True,
                data_as_of=data_as_of,
                candles_evaluated=sim.total_evaluated_bars,
                warmup_candles=eval_start_idx,
                final_capital=metrics.final_capital,
                net_pnl=metrics.net_pnl,
                total_return_percent=metrics.total_return_percent,
                benchmark_symbol=metrics.benchmark_symbol,
                benchmark_return_percent=metrics.benchmark_return_percent,
                total_trades=metrics.total_trades,
                winning_trades=metrics.winning_trades,
                losing_trades=metrics.losing_trades,
                breakeven_trades=metrics.breakeven_trades,
                win_rate_percent=metrics.win_rate_percent,
                average_profit=metrics.average_profit,
                average_loss=metrics.average_loss,
                profit_factor=metrics.profit_factor,
                max_drawdown_percent=metrics.max_drawdown_percent,
                average_rr=metrics.average_rr,
                expectancy_per_trade=metrics.expectancy_per_trade,
                total_fees_and_slippage=metrics.total_fees_and_slippage,
                exposure_percent=metrics.exposure_percent,
                equity_curve_json=json.dumps(equity_payload),
                assumptions_json=json.dumps(sim.assumptions),
                warnings_json=json.dumps(combined_warnings),
            )
            self._db.add(run_row)
            await self._db.flush()

            for t in sim.trades:
                trade_id = uuid.uuid4()
                self._db.add(
                    BacktestTrade(
                        id=trade_id,
                        run_id=run_id,
                        user_id=user_id,
                        trade_number=t.trade_number,
                        direction="LONG",
                        entry_signal_time=t.entry_signal_time,
                        entry_time=t.entry_time,
                        entry_reference_open=t.entry_reference_open,
                        entry_price=t.entry_price,
                        entry_fee=t.entry_fee,
                        entry_reason=t.entry_reason,
                        exit_signal_time=t.exit_signal_time,
                        exit_time=t.exit_time,
                        exit_reference_price=t.exit_reference_price,
                        exit_price=t.exit_price,
                        exit_fee=t.exit_fee,
                        exit_reason=t.exit_reason,
                        quantity=t.quantity,
                        gross_pnl=t.gross_pnl,
                        total_fees=t.total_fees,
                        total_slippage=t.total_slippage,
                        net_pnl=t.net_pnl,
                        return_percent=t.return_percent,
                        holding_bars=t.holding_bars,
                        is_forced_final_exit=t.is_forced_final_exit,
                    )
                )
                trades_out.append(
                    BacktestTradeResponse(
                        id=trade_id,
                        trade_number=t.trade_number,
                        entry_signal_time=t.entry_signal_time,
                        entry_time=t.entry_time,
                        entry_reference_open=t.entry_reference_open,
                        entry_price=t.entry_price,
                        entry_fee=t.entry_fee,
                        entry_reason=t.entry_reason,
                        exit_signal_time=t.exit_signal_time,
                        exit_time=t.exit_time,
                        exit_reference_price=t.exit_reference_price,
                        exit_price=t.exit_price,
                        exit_fee=t.exit_fee,
                        exit_reason=t.exit_reason,
                        quantity=t.quantity,
                        gross_pnl=t.gross_pnl,
                        total_fees=t.total_fees,
                        total_slippage=t.total_slippage,
                        net_pnl=t.net_pnl,
                        return_percent=t.return_percent,
                        holding_bars=t.holding_bars,
                        is_forced_final_exit=t.is_forced_final_exit,
                    )
                )

            await self._db.commit()
            created_at = run_row.created_at or now_utc
        else:
            created_at = now_utc
            for t in sim.trades:
                trades_out.append(
                    BacktestTradeResponse(
                        id=uuid.uuid4(),
                        trade_number=t.trade_number,
                        entry_signal_time=t.entry_signal_time,
                        entry_time=t.entry_time,
                        entry_reference_open=t.entry_reference_open,
                        entry_price=t.entry_price,
                        entry_fee=t.entry_fee,
                        entry_reason=t.entry_reason,
                        exit_signal_time=t.exit_signal_time,
                        exit_time=t.exit_time,
                        exit_reference_price=t.exit_reference_price,
                        exit_price=t.exit_price,
                        exit_fee=t.exit_fee,
                        exit_reason=t.exit_reason,
                        quantity=t.quantity,
                        gross_pnl=t.gross_pnl,
                        total_fees=t.total_fees,
                        total_slippage=t.total_slippage,
                        net_pnl=t.net_pnl,
                        return_percent=t.return_percent,
                        holding_bars=t.holding_bars,
                        is_forced_final_exit=t.is_forced_final_exit,
                    )
                )

        return BacktestDetailResponse(
            id=run_id,
            instrument_id=instrument.id,
            symbol=instrument.symbol,
            exchange=instrument.exchange,
            market=instrument.market,  # type: ignore[arg-type]
            currency=instrument.currency,  # type: ignore[arg-type]
            strategy_key=defn.key,
            strategy_name=defn.name,
            strategy_params=validated_params,
            timeframe=payload.timeframe,
            start_date=start_dt,
            end_date=end_dt,
            initial_capital=metrics.initial_capital,
            final_capital=metrics.final_capital,
            net_pnl=metrics.net_pnl,
            total_return_percent=metrics.total_return_percent,
            benchmark_symbol=metrics.benchmark_symbol,
            benchmark_return_percent=metrics.benchmark_return_percent,
            total_trades=metrics.total_trades,
            winning_trades=metrics.winning_trades,
            losing_trades=metrics.losing_trades,
            breakeven_trades=metrics.breakeven_trades,
            win_rate_percent=metrics.win_rate_percent,
            average_profit=metrics.average_profit,
            average_loss=metrics.average_loss,
            profit_factor=metrics.profit_factor,
            max_drawdown_percent=metrics.max_drawdown_percent,
            average_rr=metrics.average_rr,
            expectancy_per_trade=metrics.expectancy_per_trade,
            total_fees_and_slippage=metrics.total_fees_and_slippage,
            exposure_percent=metrics.exposure_percent,
            fee_bps=payload.fee_bps,
            flat_fee=payload.flat_fee,
            slippage_bps=payload.slippage_bps,
            status="COMPLETED",
            is_saved=payload.save_run,
            created_at=created_at,
            provenance=BacktestProvenanceResponse(
                data_source=data_source,
                dataset_version=SAMPLE_DATASET_VERSION,
                is_sample=True,
                data_as_of=data_as_of,
                market=instrument.market,  # type: ignore[arg-type]
                currency=instrument.currency,  # type: ignore[arg-type]
                candles_evaluated=sim.total_evaluated_bars,
                warmup_candles=eval_start_idx,
                disclaimers=BACKTEST_DISCLAIMERS,
            ),
            assumptions=sim.assumptions,
            warnings=combined_warnings,
            trades=trades_out,
            equity_curve=[
                BacktestEquityPointResponse(
                    timestamp=pt.timestamp,
                    equity=pt.equity,
                    cash=pt.cash,
                    position_value=pt.position_value,
                    drawdown_percent=pt.drawdown_percent,
                    close_price=pt.close_price,
                )
                for pt in sim.equity_curve
            ],
            price_candles=_to_price_candles(window_candles),
            markers=_build_markers_from_trades(trades_out),
        )

    async def compare_strategies(
        self,
        *,
        user_id: uuid.UUID,
        payload: CompareStrategiesRequest,
    ) -> CompareStrategiesResponse:
        """Evaluate 2–4 strategies side by side on the exact same instrument, window, and costs."""
        summaries: list[BacktestSummaryResponse] = []
        last_detail: BacktestDetailResponse | None = None

        for spec in payload.strategies:
            detail = await self.run_backtest(
                user_id=user_id,
                payload=RunBacktestRequest(
                    instrument_id=payload.instrument_id,
                    strategy_key=spec.strategy_key,
                    strategy_params=spec.strategy_params,
                    timeframe=payload.timeframe,
                    start_date=payload.start_date,
                    end_date=payload.end_date,
                    initial_capital=payload.initial_capital,
                    fee_bps=payload.fee_bps,
                    flat_fee=payload.flat_fee,
                    slippage_bps=payload.slippage_bps,
                    save_run=False,
                ),
            )
            last_detail = detail
            summaries.append(BacktestSummaryResponse(**detail.model_dump()))

        assert last_detail is not None
        return CompareStrategiesResponse(
            instrument_id=last_detail.instrument_id,
            symbol=last_detail.symbol,
            exchange=last_detail.exchange,
            market=last_detail.market,
            currency=last_detail.currency,
            timeframe=payload.timeframe,
            start_date=payload.start_date,
            end_date=payload.end_date,
            benchmark_symbol=last_detail.benchmark_symbol,
            benchmark_return_percent=last_detail.benchmark_return_percent,
            provenance=last_detail.provenance,
            results=summaries,
        )

    def _run_to_summary(self, run: BacktestRun) -> BacktestSummaryResponse:
        return BacktestSummaryResponse(
            id=run.id,
            instrument_id=run.instrument_id,
            symbol=run.symbol,
            exchange=run.exchange,
            market=run.market,  # type: ignore[arg-type]
            currency=run.currency,  # type: ignore[arg-type]
            strategy_key=run.strategy_key,  # type: ignore[arg-type]
            strategy_name=run.strategy_name,
            strategy_params=json.loads(run.strategy_params_json),
            timeframe=run.timeframe,  # type: ignore[arg-type]
            start_date=run.start_date,
            end_date=run.end_date,
            initial_capital=run.initial_capital,
            final_capital=run.final_capital,
            net_pnl=run.net_pnl,
            total_return_percent=run.total_return_percent,
            benchmark_symbol=run.benchmark_symbol,
            benchmark_return_percent=run.benchmark_return_percent,
            total_trades=run.total_trades,
            winning_trades=run.winning_trades,
            losing_trades=run.losing_trades,
            breakeven_trades=run.breakeven_trades,
            win_rate_percent=run.win_rate_percent,
            average_profit=run.average_profit,
            average_loss=run.average_loss,
            profit_factor=run.profit_factor,
            max_drawdown_percent=run.max_drawdown_percent,
            average_rr=run.average_rr,
            expectancy_per_trade=run.expectancy_per_trade,
            total_fees_and_slippage=run.total_fees_and_slippage,
            exposure_percent=run.exposure_percent,
            fee_bps=run.fee_bps,
            flat_fee=run.flat_fee,
            slippage_bps=run.slippage_bps,
            status=run.status,  # type: ignore[arg-type]
            is_saved=True,
            created_at=run.created_at,
        )

    async def list_saved_runs(
        self,
        *,
        user_id: uuid.UUID,
        market: str | None = None,
        instrument_id: uuid.UUID | None = None,
        strategy_key: str | None = None,
    ) -> list[BacktestSummaryResponse]:
        runs = await self._repo.list_runs_for_user(
            user_id=user_id,
            market=market,
            instrument_id=instrument_id,
            strategy_key=strategy_key,
        )
        return [self._run_to_summary(r) for r in runs]

    async def get_saved_run(
        self,
        *,
        user_id: uuid.UUID,
        run_id: uuid.UUID,
    ) -> BacktestDetailResponse:
        run = await self._repo.get_run_for_user(user_id=user_id, run_id=run_id)
        if run is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Saved backtest run not found.",
            )

        summary = self._run_to_summary(run)
        trades_out = [
            BacktestTradeResponse(
                id=t.id,
                trade_number=t.trade_number,
                entry_signal_time=t.entry_signal_time,
                entry_time=t.entry_time,
                entry_reference_open=t.entry_reference_open,
                entry_price=t.entry_price,
                entry_fee=t.entry_fee,
                entry_reason=t.entry_reason,
                exit_signal_time=t.exit_signal_time,
                exit_time=t.exit_time,
                exit_reference_price=t.exit_reference_price,
                exit_price=t.exit_price,
                exit_fee=t.exit_fee,
                exit_reason=t.exit_reason,
                quantity=t.quantity,
                gross_pnl=t.gross_pnl,
                total_fees=t.total_fees,
                total_slippage=t.total_slippage,
                net_pnl=t.net_pnl,
                return_percent=t.return_percent,
                holding_bars=t.holding_bars,
                is_forced_final_exit=t.is_forced_final_exit,
            )
            for t in run.trades
        ]

        raw_curve = json.loads(run.equity_curve_json or "[]")
        equity_curve = [
            BacktestEquityPointResponse(
                timestamp=datetime.fromisoformat(pt["timestamp"]),
                equity=Decimal(pt["equity"]),
                cash=Decimal(pt["cash"]),
                position_value=Decimal(pt["position_value"]),
                drawdown_percent=Decimal(pt["drawdown_percent"]),
                close_price=Decimal(pt["close_price"]),
            )
            for pt in raw_curve
        ]

        # Reload historical price candles for the saved window so entry/exit chart renders cleanly
        daily_bars = await self._repo.get_daily_sample_candles(run.instrument_id)
        all_candles = _aggregate_candles(daily_bars, run.timeframe)  # type: ignore[arg-type]
        s_date = _candle_date(run.start_date)
        e_date = _candle_date(run.end_date)
        window_candles = [
            c for c in all_candles if s_date <= _candle_date(c.timestamp) <= e_date
        ]

        return BacktestDetailResponse(
            **summary.model_dump(),
            provenance=BacktestProvenanceResponse(
                data_source=run.data_source,
                dataset_version=run.dataset_version,
                is_sample=run.is_sample,
                data_as_of=run.data_as_of,
                market=run.market,  # type: ignore[arg-type]
                currency=run.currency,  # type: ignore[arg-type]
                candles_evaluated=run.candles_evaluated,
                warmup_candles=run.warmup_candles,
                disclaimers=BACKTEST_DISCLAIMERS,
            ),
            assumptions=list(json.loads(run.assumptions_json or "[]")),
            warnings=list(json.loads(run.warnings_json or "[]")),
            trades=trades_out,
            equity_curve=equity_curve,
            price_candles=_to_price_candles(window_candles),
            markers=_build_markers_from_trades(trades_out),
        )

    async def delete_saved_run(
        self,
        *,
        user_id: uuid.UUID,
        run_id: uuid.UUID,
    ) -> None:
        run = await self._repo.get_run_for_user(user_id=user_id, run_id=run_id)
        if run is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Saved backtest run not found.",
            )
        await self._db.delete(run)
        await self._db.commit()
