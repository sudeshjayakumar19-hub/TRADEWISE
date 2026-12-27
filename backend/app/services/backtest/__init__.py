"""Modular historical strategy backtesting engine."""

from app.services.backtest.metrics import BacktestPerformanceMetrics, compute_backtest_metrics
from app.services.backtest.signals import CausalSignal, generate_causal_signals
from app.services.backtest.simulator import (
    EquityCurveBar,
    SimulatedBacktestTrade,
    SimulationOutput,
    run_deterministic_simulation,
)
from app.services.backtest.strategies import (
    STRATEGY_REGISTRY,
    StrategyDefinition,
    StrategyKey,
    StrategyParamSpec,
    get_strategy_definition,
    required_warmup_bars,
    validate_strategy_params,
)

__all__ = [
    "BacktestPerformanceMetrics",
    "CausalSignal",
    "EquityCurveBar",
    "STRATEGY_REGISTRY",
    "SimulatedBacktestTrade",
    "SimulationOutput",
    "StrategyDefinition",
    "StrategyKey",
    "StrategyParamSpec",
    "compute_backtest_metrics",
    "generate_causal_signals",
    "get_strategy_definition",
    "required_warmup_bars",
    "run_deterministic_simulation",
    "validate_strategy_params",
]
