from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from fastapi import HTTPException, status

StrategyKey = Literal["sma_crossover", "ema_crossover", "rsi_threshold", "bollinger_bands"]


@dataclass(frozen=True, slots=True)
class StrategyParamSpec:
    name: str
    label: str
    param_type: Literal["int", "float", "choice"]
    default: int | float | str
    min_value: float | None = None
    max_value: float | None = None
    step: float | None = None
    choices: tuple[str, ...] = ()
    description: str = ""


@dataclass(frozen=True, slots=True)
class StrategyDefinition:
    key: StrategyKey
    name: str
    summary: str
    beginner_explanation: str
    entry_rule: str
    exit_rule: str
    academy_lesson_slug: str
    academy_lesson_title: str
    parameters: tuple[StrategyParamSpec, ...]


STRATEGY_REGISTRY: dict[StrategyKey, StrategyDefinition] = {
    "sma_crossover": StrategyDefinition(
        key="sma_crossover",
        name="SMA Crossover (Fast / Slow)",
        summary=(
            "Tracks trend transitions when a shorter Simple Moving Average crosses a longer SMA."
        ),
        beginner_explanation=(
            "A Simple Moving Average (SMA) averages recent closing prices equally. When a faster "
            "SMA rises above a slower SMA, recent historical momentum has strengthened relative to "
            "the longer window; when it falls below, momentum has weakened. Moving averages lag "
            "price and can whipsaw in sideways markets."
        ),
        entry_rule=(
            "Enter LONG at next candle OPEN after Fast SMA crosses strictly above Slow SMA at "
            "candle CLOSE (prev Fast <= prev Slow and current Fast > current Slow)."
        ),
        exit_rule=(
            "Exit LONG at next candle OPEN after Fast SMA crosses strictly below Slow SMA at "
            "candle CLOSE (prev Fast >= prev Slow and current Fast < current Slow)."
        ),
        academy_lesson_slug="sma-and-ema",
        academy_lesson_title="SMA and EMA",
        parameters=(
            StrategyParamSpec(
                name="fast_period",
                label="Fast SMA Period",
                param_type="int",
                default=10,
                min_value=2,
                max_value=50,
                step=1,
                description="Number of candles for the faster moving average (must be < slow).",
            ),
            StrategyParamSpec(
                name="slow_period",
                label="Slow SMA Period",
                param_type="int",
                default=25,
                min_value=5,
                max_value=100,
                step=1,
                description="Number of candles for the slower baseline moving average.",
            ),
        ),
    ),
    "ema_crossover": StrategyDefinition(
        key="ema_crossover",
        name="EMA Crossover (Fast / Slow)",
        summary="Uses Exponential Moving Averages that weight recent closes more heavily than SMA.",
        beginner_explanation=(
            "An Exponential Moving Average (EMA) reacts faster to recent price changes than an "
            "SMA of the same length. Faster reaction can reduce entry lag during sustained trends "
            "but can also trigger more frequent false crossovers during choppy consolidation."
        ),
        entry_rule=(
            "Enter LONG at next candle OPEN after Fast EMA crosses strictly above Slow EMA at "
            "candle CLOSE."
        ),
        exit_rule=(
            "Exit LONG at next candle OPEN after Fast EMA crosses strictly below Slow EMA at "
            "candle CLOSE."
        ),
        academy_lesson_slug="sma-and-ema",
        academy_lesson_title="SMA and EMA",
        parameters=(
            StrategyParamSpec(
                name="fast_period",
                label="Fast EMA Period",
                param_type="int",
                default=9,
                min_value=2,
                max_value=50,
                step=1,
                description="Shorter EMA window (must be strictly less than slow_period).",
            ),
            StrategyParamSpec(
                name="slow_period",
                label="Slow EMA Period",
                param_type="int",
                default=21,
                min_value=5,
                max_value=100,
                step=1,
                description="Longer EMA baseline window.",
            ),
        ),
    ),
    "rsi_threshold": StrategyDefinition(
        key="rsi_threshold",
        name="RSI Threshold (Mean Reversion)",
        summary="Enters after Wilder RSI drops to an oversold threshold and exits at overbought.",
        beginner_explanation=(
            "The Relative Strength Index (RSI) compares recent historical gains to losses on a "
            "0–100 scale. A threshold strategy studies historical mean reversion after stretched "
            "declines—however, in strong downtrends RSI can remain oversold for extended periods."
        ),
        entry_rule=(
            "Enter LONG at next candle OPEN when candle CLOSE produces RSI <= Oversold threshold "
            "(while flat)."
        ),
        exit_rule=(
            "Exit LONG at next candle OPEN when candle CLOSE produces RSI >= Overbought threshold "
            "(while holding a position)."
        ),
        academy_lesson_slug="rsi-and-macd",
        academy_lesson_title="RSI and MACD",
        parameters=(
            StrategyParamSpec(
                name="period",
                label="RSI Period",
                param_type="int",
                default=14,
                min_value=5,
                max_value=30,
                step=1,
                description="Wilder RSI lookback length in candles.",
            ),
            StrategyParamSpec(
                name="oversold",
                label="Oversold Entry Threshold",
                param_type="float",
                default=35.0,
                min_value=10.0,
                max_value=45.0,
                step=1.0,
                description="RSI level at or below which a long entry signal fires.",
            ),
            StrategyParamSpec(
                name="overbought",
                label="Overbought Exit Threshold",
                param_type="float",
                default=65.0,
                min_value=55.0,
                max_value=90.0,
                step=1.0,
                description="RSI level at or above which an open long position exits.",
            ),
        ),
    ),
    "bollinger_bands": StrategyDefinition(
        key="bollinger_bands",
        name="Bollinger Bands Mean Reversion",
        summary="Studies price excursions below the lower statistical band and mean reversions.",
        beginner_explanation=(
            "Bollinger Bands plot a rolling Simple Moving Average flanked by upper and lower "
            "bands set a fixed number of standard deviations away. Touching the lower band does "
            "not guarantee a bounce—trending markets frequently 'walk the band' lower."
        ),
        entry_rule=(
            "Enter LONG at next candle OPEN when candle CLOSE is at or below the Lower Bollinger "
            "Band (while flat)."
        ),
        exit_rule=(
            "Exit LONG at next candle OPEN when candle CLOSE reaches or exceeds the selected exit "
            "target (Middle SMA Band or Upper Bollinger Band)."
        ),
        academy_lesson_slug="bollinger-bands",
        academy_lesson_title="Bollinger Bands",
        parameters=(
            StrategyParamSpec(
                name="period",
                label="Band Period",
                param_type="int",
                default=20,
                min_value=5,
                max_value=50,
                step=1,
                description="Rolling SMA and standard-deviation lookback length.",
            ),
            StrategyParamSpec(
                name="std_dev",
                label="Standard Deviation Multiplier",
                param_type="float",
                default=2.0,
                min_value=1.0,
                max_value=3.5,
                step=0.1,
                description="Band width in rolling standard deviations.",
            ),
            StrategyParamSpec(
                name="exit_target",
                label="Exit Band Target",
                param_type="choice",
                default="middle_band",
                choices=("middle_band", "upper_band"),
                description="Exit when close returns to the middle SMA or reaches the upper band.",
            ),
        ),
    ),
}


def get_strategy_definition(key: str) -> StrategyDefinition:
    if key not in STRATEGY_REGISTRY:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"Unsupported strategy '{key}'. Supported: "
                f"{', '.join(STRATEGY_REGISTRY.keys())}"
            ),
        )
    return STRATEGY_REGISTRY[key]  # type: ignore[index]


def validate_strategy_params(
    strategy_key: StrategyKey,
    raw_params: dict[str, Any] | None,
) -> dict[str, int | float | str]:
    """Validate and normalize strategy parameters, rejecting impossible configurations."""
    defn = get_strategy_definition(strategy_key)
    supplied = dict(raw_params or {})
    allowed_names = {p.name for p in defn.parameters}
    unknown = set(supplied.keys()) - allowed_names
    if unknown:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Unsupported parameter(s) for {strategy_key}: {', '.join(sorted(unknown))}.",
        )

    validated: dict[str, int | float | str] = {}
    for spec in defn.parameters:
        raw_val = supplied.get(spec.name, spec.default)
        if spec.param_type == "int":
            if isinstance(raw_val, bool):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"Parameter '{spec.name}' must be an integer.",
                )
            try:
                val_int = int(raw_val)
            except (TypeError, ValueError) as exc:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"Parameter '{spec.name}' must be a valid integer.",
                ) from exc
            if spec.min_value is not None and val_int < spec.min_value:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"Parameter '{spec.name}' must be >= {int(spec.min_value)}.",
                )
            if spec.max_value is not None and val_int > spec.max_value:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"Parameter '{spec.name}' must be <= {int(spec.max_value)}.",
                )
            validated[spec.name] = val_int
        elif spec.param_type == "float":
            if isinstance(raw_val, bool):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"Parameter '{spec.name}' must be numeric.",
                )
            try:
                val_f = round(float(raw_val), 4)
            except (TypeError, ValueError) as exc:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"Parameter '{spec.name}' must be a valid number.",
                ) from exc
            if spec.min_value is not None and val_f < spec.min_value:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"Parameter '{spec.name}' must be >= {spec.min_value}.",
                )
            if spec.max_value is not None and val_f > spec.max_value:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"Parameter '{spec.name}' must be <= {spec.max_value}.",
                )
            validated[spec.name] = val_f
        else:
            val_str = str(raw_val).strip()
            if val_str not in spec.choices:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=(
                        f"Parameter '{spec.name}' must be one of: {', '.join(spec.choices)}."
                    ),
                )
            validated[spec.name] = val_str

    # Cross-parameter invariants
    if strategy_key in ("sma_crossover", "ema_crossover"):
        fast = int(validated["fast_period"])
        slow = int(validated["slow_period"])
        if fast >= slow:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    f"Fast period ({fast}) must be strictly less than slow period ({slow})."
                ),
            )
    elif strategy_key == "rsi_threshold":
        oversold = float(validated["oversold"])
        overbought = float(validated["overbought"])
        if oversold >= overbought:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    f"Oversold threshold ({oversold}) must be strictly less than "
                    f"overbought threshold ({overbought})."
                ),
            )

    return validated


def required_warmup_bars(
    strategy_key: StrategyKey,
    params: dict[str, int | float | str],
) -> int:
    """Minimum number of candles required before the first causal indicator signal can fire."""
    if strategy_key in ("sma_crossover", "ema_crossover"):
        return int(params["slow_period"]) + 1
    if strategy_key == "rsi_threshold":
        return int(params["period"]) + 1
    if strategy_key == "bollinger_bands":
        return int(params["period"])
    return 20
