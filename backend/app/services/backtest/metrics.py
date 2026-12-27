from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from app.providers.base import CandlePoint
from app.services.backtest.simulator import SimulationOutput

MONEY_Q = Decimal("0.01")
HUNDRED = Decimal("100")


def _q2(v: Decimal) -> Decimal:
    return v.quantize(MONEY_Q, rounding=ROUND_HALF_UP)


@dataclass(frozen=True, slots=True)
class BacktestPerformanceMetrics:
    initial_capital: Decimal
    final_capital: Decimal
    net_pnl: Decimal
    total_return_percent: Decimal
    benchmark_symbol: str | None
    benchmark_return_percent: Decimal | None
    total_trades: int
    winning_trades: int
    losing_trades: int
    breakeven_trades: int
    win_rate_percent: Decimal | None
    average_profit: Decimal | None
    average_loss: Decimal | None
    profit_factor: Decimal | None
    max_drawdown_percent: Decimal
    average_rr: Decimal | None
    expectancy_per_trade: Decimal | None
    total_fees_and_slippage: Decimal
    exposure_percent: Decimal
    metric_warnings: list[str]


def compute_benchmark_return(benchmark_candles: list[CandlePoint]) -> Decimal | None:
    """Compute buy-and-hold percentage return across the exact matching benchmark date window."""
    if len(benchmark_candles) < 2:
        return None
    first_open = benchmark_candles[0].open
    last_close = benchmark_candles[-1].close
    if first_open <= 0:
        return None
    return _q2(((last_close - first_open) / first_open) * HUNDRED)


def compute_backtest_metrics(
    *,
    initial_capital: Decimal,
    sim: SimulationOutput,
    benchmark_symbol: str | None = None,
    benchmark_candles: list[CandlePoint] | None = None,
) -> BacktestPerformanceMetrics:
    """Compute all performance metrics strictly from actual simulated trade & equity records."""
    init_cap = _q2(initial_capital)
    final_cap = _q2(sim.final_capital)
    net_pnl = _q2(final_cap - init_cap)
    total_return_pct = _q2((net_pnl / init_cap) * HUNDRED) if init_cap > 0 else Decimal("0.00")

    trades = sim.trades
    total_trades = len(trades)
    wins = [t for t in trades if t.net_pnl > 0]
    losses = [t for t in trades if t.net_pnl < 0]
    breakevens = [t for t in trades if t.net_pnl == 0]

    metric_warnings: list[str] = []
    if total_trades == 0:
        metric_warnings.append(
            "Zero completed trades occurred under these strategy parameters and date range. "
            "Win rate, profit factor, and expectancy are intentionally omitted (N/A)."
        )
    elif total_trades < 5:
        metric_warnings.append(
            f"Only {total_trades} completed trade(s) occurred in this historical window. "
            "Small trade samples are statistically unreliable and should not be extrapolated."
        )

    win_rate = (
        _q2((Decimal(len(wins)) / Decimal(total_trades)) * HUNDRED)
        if total_trades > 0
        else None
    )

    gross_win_sum = sum((t.net_pnl for t in wins), Decimal("0.00"))
    gross_loss_sum = sum((t.net_pnl for t in losses), Decimal("0.00"))  # negative or 0

    avg_profit = _q2(gross_win_sum / Decimal(len(wins))) if wins else None
    avg_loss = _q2(gross_loss_sum / Decimal(len(losses))) if losses else None

    if wins and losses and abs(gross_loss_sum) > 0:
        profit_factor: Decimal | None = _q2(gross_win_sum / abs(gross_loss_sum))
    else:
        profit_factor = None
        if total_trades > 0 and not losses:
            metric_warnings.append(
                "Profit factor and Avg R:R are N/A because zero losing trades occurred in this "
                "sample window."
            )

    if avg_profit is not None and avg_loss is not None and abs(avg_loss) > 0:
        avg_rr: Decimal | None = _q2(avg_profit / abs(avg_loss))
    else:
        avg_rr = None

    expectancy = (
        _q2(sum((t.net_pnl for t in trades), Decimal("0.00")) / Decimal(total_trades))
        if total_trades > 0
        else None
    )

    max_dd = max(
        (pt.drawdown_percent for pt in sim.equity_curve),
        default=Decimal("0.00"),
    )

    total_costs = _q2(
        sum((t.total_fees + t.total_slippage for t in trades), Decimal("0.00"))
    )

    exposure_pct = (
        _q2((Decimal(sim.bars_in_position) / Decimal(sim.total_evaluated_bars)) * HUNDRED)
        if sim.total_evaluated_bars > 0
        else Decimal("0.00")
    )

    bench_ret = compute_benchmark_return(benchmark_candles or [])

    return BacktestPerformanceMetrics(
        initial_capital=init_cap,
        final_capital=final_cap,
        net_pnl=net_pnl,
        total_return_percent=total_return_pct,
        benchmark_symbol=benchmark_symbol if bench_ret is not None else None,
        benchmark_return_percent=bench_ret,
        total_trades=total_trades,
        winning_trades=len(wins),
        losing_trades=len(losses),
        breakeven_trades=len(breakevens),
        win_rate_percent=win_rate,
        average_profit=avg_profit,
        average_loss=avg_loss,
        profit_factor=profit_factor,
        max_drawdown_percent=_q2(max_dd),
        average_rr=avg_rr,
        expectancy_per_trade=expectancy,
        total_fees_and_slippage=total_costs,
        exposure_percent=exposure_pct,
        metric_warnings=metric_warnings,
    )
