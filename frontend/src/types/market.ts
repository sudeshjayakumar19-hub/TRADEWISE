import type { CurrencyCode, MarketCode } from "@/config/markets";

export type DataMode = "SAMPLE" | "EOD" | "DELAYED";
export type CandleInterval = "1d" | "1w" | "1mo";
export type CandleRange = "1m" | "3m" | "6m" | "1y" | "all";
export type IndicatorKey = "sma" | "ema" | "rsi" | "macd" | "bbands" | "vwap";
export type IndicatorCategory = "overlay" | "oscillator";

export interface DataProvenance {
  provider: string;
  data_mode: DataMode;
  is_sample: boolean;
  as_of: string;
  dataset_version: string;
  disclaimer: string;
}

export interface InstrumentSnapshot {
  id: string;
  symbol: string;
  exchange: string;
  market: MarketCode;
  currency: CurrencyCode;
  name: string;
  asset_class: "EQUITY" | "INDEX" | "ETF";
  sector: string | null;
  tick_size: string;
  lot_size: number;
  latest_close: string | null;
  previous_close: string | null;
  change: string | null;
  change_percent: string | null;
  latest_volume: number | null;
  period_high: string | null;
  period_low: string | null;
  provenance: DataProvenance;
}

export interface ExchangeSection {
  exchange: string;
  instrument_count: number;
  instruments: InstrumentSnapshot[];
}

export interface MarketOverviewResponse {
  market: MarketCode;
  name: string;
  currency: CurrencyCode;
  currency_symbol: string;
  timezone: string;
  regular_hours: string;
  exchanges: string[];
  indices: InstrumentSnapshot[];
  exchange_sections: ExchangeSection[];
  provenance: DataProvenance;
}

export interface CandlePoint {
  time: number;
  timestamp: string;
  open: string;
  high: string;
  low: string;
  close: string;
  volume: number;
}

export interface CandleSeriesResponse {
  instrument_id: string;
  symbol: string;
  exchange: string;
  market: MarketCode;
  currency: CurrencyCode;
  interval: CandleInterval;
  range: CandleRange;
  candles: CandlePoint[];
  provenance: DataProvenance;
}

export interface IndicatorPoint {
  time: number;
  timestamp: string;
  values: Record<string, number | null>;
}

export interface IndicatorSeries {
  key: IndicatorKey;
  name: string;
  category: IndicatorCategory;
  parameters: Record<string, number>;
  description: string;
  series: IndicatorPoint[];
}

export interface IndicatorsResponse {
  instrument_id: string;
  symbol: string;
  exchange: string;
  market: MarketCode;
  currency: CurrencyCode;
  interval: CandleInterval;
  range: CandleRange;
  indicators: IndicatorSeries[];
  provenance: DataProvenance;
}

export interface WatchlistItem {
  id: string;
  instrument_id: string;
  market: MarketCode;
  currency: CurrencyCode;
  position_order: number;
  created_at: string;
  instrument: InstrumentSnapshot;
}

export interface Watchlist {
  id: string;
  user_id: string;
  name: string;
  market: MarketCode;
  currency: CurrencyCode;
  is_default: boolean;
  created_at: string;
  updated_at: string;
  items: WatchlistItem[];
}
