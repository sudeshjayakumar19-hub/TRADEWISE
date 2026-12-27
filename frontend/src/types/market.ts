import type { CurrencyCode, MarketCode } from "@/config/markets";

export type DataMode = "REALTIME" | "DELAYED" | "EOD" | "SAMPLE" | "UNAVAILABLE";
export type MarketSessionStatus = "OPEN" | "CLOSED" | "PRE_MARKET" | "POST_MARKET" | "HOLIDAY";
export type RedistributionScope = "SAMPLE_ONLY" | "PERSONAL_ONLY" | "COMMERCIAL_DISPLAY";
export type CandleInterval = "1m" | "5m" | "15m" | "1h" | "1d" | "1w" | "1mo";
export type CandleRange = "1d" | "5d" | "1m" | "3m" | "6m" | "1y" | "all";
export type IndicatorKey = "sma" | "ema" | "rsi" | "macd" | "bbands" | "vwap";
export type IndicatorCategory = "overlay" | "oscillator";

export interface DataProvenance {
  provider: string;
  provider_key?: string;
  data_mode: DataMode;
  is_sample: boolean;
  as_of: string;
  last_updated_at?: string | null;
  fetched_at?: string | null;
  exchange?: string | null;
  currency?: CurrencyCode | null;
  market_status?: MarketSessionStatus;
  delay_minutes?: number | null;
  is_stale?: boolean;
  stale_reason?: string | null;
  is_cached?: boolean;
  cache_age_seconds?: number | null;
  cache_expires_at?: string | null;
  redistribution_scope?: RedistributionScope;
  dataset_version: string;
  disclaimer: string;
}

export type ProviderHealthStatus =
  | "HEALTHY"
  | "DEGRADED"
  | "TOKEN_EXPIRED"
  | "CIRCUIT_OPEN"
  | "UNCONFIGURED"
  | "SAMPLE_ONLY";

export type StreamConnectionState =
  | "CONNECTED"
  | "CONNECTING"
  | "POLLING_FALLBACK"
  | "DISCONNECTED"
  | "UNSUPPORTED";

export interface ProviderHealthItem {
  provider_key: string;
  provider_name: string;
  market: MarketCode;
  status: ProviderHealthStatus;
  data_mode: DataMode;
  redistribution_scope: RedistributionScope;
  supports_intraday: boolean;
  supports_streaming: boolean;
  ws_state: StreamConnectionState;
  market_status: MarketSessionStatus;
  last_success_at: string | null;
  last_error_at: string | null;
  last_error_message: string | null;
  avg_latency_ms: number | null;
  error_count_1h: number;
  stale_data_detected: boolean;
  token_expires_at: string | null;
}

export interface MarketProvidersStatusResponse {
  data_license_mode: "sample" | "personal_single_user" | "commercial_licensed";
  personal_owner_session_active: boolean;
  providers: ProviderHealthItem[];
}

export interface QuoteSnapshotResponse {
  instrument_id: string;
  symbol: string;
  exchange: string;
  market: MarketCode;
  currency: CurrencyCode;
  last_price: string | null;
  previous_close: string | null;
  open_price: string | null;
  high_price: string | null;
  low_price: string | null;
  bid_price: string | null;
  ask_price: string | null;
  change: string | null;
  change_percent: string | null;
  volume: number | null;
  provenance: DataProvenance;
}

export interface BatchQuotesResponse {
  quotes: QuoteSnapshotResponse[];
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
  market_status?: MarketSessionStatus;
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
