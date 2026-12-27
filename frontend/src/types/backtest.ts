import type { CurrencyCode, MarketCode } from "@/config/markets";

export type StrategyKey = "sma_crossover" | "ema_crossover" | "rsi_threshold" | "bollinger_bands";
export type BacktestTimeframe = "1d" | "1w";

export interface BacktestInstrumentOption {
  id: string;
  symbol: string;
  exchange: string;
  market: MarketCode;
  currency: CurrencyCode;
  name: string;
  asset_class: string;
  available_start_date: string;
  available_end_date: string;
  total_daily_candles: number;
  supported_timeframes: BacktestTimeframe[];
  data_source: string;
  dataset_version: string;
  is_sample: boolean;
  as_of: string;
}

export interface StrategyParamSpec {
  name: string;
  label: string;
  param_type: "int" | "float" | "choice";
  default: number | string;
  min_value: number | null;
  max_value: number | null;
  step: number | null;
  choices: string[];
  description: string;
}

export interface StrategyDefinition {
  key: StrategyKey;
  name: string;
  summary: string;
  beginner_explanation: string;
  entry_rule: string;
  exit_rule: string;
  academy_lesson_slug: string;
  academy_lesson_title: string;
  parameters: StrategyParamSpec[];
}

export interface RunBacktestPayload {
  instrument_id: string;
  strategy_key: StrategyKey;
  strategy_params: Record<string, number | string>;
  timeframe: BacktestTimeframe;
  start_date: string;
  end_date: string;
  initial_capital: string;
  fee_bps: string;
  flat_fee: string;
  slippage_bps: string;
  save_run: boolean;
}

export interface BacktestTrade {
  id: string;
  trade_number: number;
  direction: "LONG";
  entry_signal_time: string;
  entry_time: string;
  entry_reference_open: string;
  entry_price: string;
  entry_fee: string;
  entry_reason: string;
  exit_signal_time: string;
  exit_time: string;
  exit_reference_price: string;
  exit_price: string;
  exit_fee: string;
  exit_reason: string;
  quantity: number;
  gross_pnl: string;
  total_fees: string;
  total_slippage: string;
  net_pnl: string;
  return_percent: string;
  holding_bars: number;
  is_forced_final_exit: boolean;
}

export interface BacktestEquityPoint {
  timestamp: string;
  equity: string;
  cash: string;
  position_value: string;
  drawdown_percent: string;
  close_price: string;
}

export interface BacktestPriceCandle {
  time: number;
  timestamp: string;
  open: string;
  high: string;
  low: string;
  close: string;
  volume: number;
}

export interface BacktestChartMarker {
  time: number;
  timestamp: string;
  position: "belowBar" | "aboveBar";
  action: "BUY" | "SELL";
  price: string;
  label: string;
  reason: string;
  trade_number: number;
}

export interface BacktestProvenance {
  data_source: string;
  dataset_version: string;
  is_sample: boolean;
  data_as_of: string;
  market: MarketCode;
  currency: CurrencyCode;
  candles_evaluated: number;
  warmup_candles: number;
  disclaimers: string[];
}

export interface BacktestSummary {
  id: string;
  instrument_id: string;
  symbol: string;
  exchange: string;
  market: MarketCode;
  currency: CurrencyCode;
  strategy_key: StrategyKey;
  strategy_name: string;
  strategy_params: Record<string, number | string>;
  timeframe: BacktestTimeframe;
  start_date: string;
  end_date: string;
  initial_capital: string;
  final_capital: string;
  net_pnl: string;
  total_return_percent: string;
  benchmark_symbol: string | null;
  benchmark_return_percent: string | null;
  total_trades: number;
  winning_trades: number;
  losing_trades: number;
  breakeven_trades: number;
  win_rate_percent: string | null;
  average_profit: string | null;
  average_loss: string | null;
  profit_factor: string | null;
  max_drawdown_percent: string;
  average_rr: string | null;
  expectancy_per_trade: string | null;
  total_fees_and_slippage: string;
  exposure_percent: string;
  fee_bps: string;
  flat_fee: string;
  slippage_bps: string;
  status: "COMPLETED" | "FAILED";
  is_saved: boolean;
  created_at: string;
}

export interface BacktestDetail extends BacktestSummary {
  provenance: BacktestProvenance;
  assumptions: string[];
  warnings: string[];
  trades: BacktestTrade[];
  equity_curve: BacktestEquityPoint[];
  price_candles: BacktestPriceCandle[];
  markers: BacktestChartMarker[];
}

export interface CompareStrategiesPayload {
  instrument_id: string;
  timeframe: BacktestTimeframe;
  start_date: string;
  end_date: string;
  initial_capital: string;
  fee_bps: string;
  flat_fee: string;
  slippage_bps: string;
  strategies: Array<{
    strategy_key: StrategyKey;
    strategy_params: Record<string, number | string>;
  }>;
}

export interface CompareStrategiesResponse {
  instrument_id: string;
  symbol: string;
  exchange: string;
  market: MarketCode;
  currency: CurrencyCode;
  timeframe: BacktestTimeframe;
  start_date: string;
  end_date: string;
  benchmark_symbol: string | null;
  benchmark_return_percent: string | null;
  provenance: BacktestProvenance;
  results: BacktestSummary[];
}
