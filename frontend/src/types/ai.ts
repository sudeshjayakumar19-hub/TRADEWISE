import type { CurrencyCode, MarketCode } from "@/config/markets";

export interface AICitation {
  label: string;
  source: string;
  metric_key: string;
  value: string;
  as_of: string | null;
  is_sample: boolean;
}

export interface AIQualityRadarDimension {
  dimension: string;
  score_100: number;
  status: "STRONG" | "MODERATE" | "WATCH" | "INSUFFICIENT_DATA";
  rationale: string;
}

export interface AIAnomalyItem {
  symbol: string;
  market: MarketCode;
  anomaly_type: "VOLUME_SPIKE" | "PRICE_RANGE_SPIKE" | "GAP_MOVE";
  severity: "MODERATE" | "HIGH";
  z_score: string;
  observed_date: string;
  description: string;
  is_sample: boolean;
}

export interface AITradingScenario {
  stance: "BULLISH" | "NEUTRAL" | "BEARISH";
  title: string;
  thesis: string;
  reference_entry_zone: string;
  reference_target_zone: string;
  reference_stop_loss: string;
  invalidation_condition: string;
  illustrative_rr_ratio: string | null;
  uncertainty_note: string;
}

export interface AIPositionSizingBridge {
  assumed_capital: string;
  risk_pct: string;
  entry_price: string;
  stop_loss_price: string;
  target_price: string;
  currency: CurrencyCode;
  suggested_whole_shares: number;
  max_monetary_risk: string;
  risk_reward_ratio: string | null;
  disclaimer: string;
}

export interface AIStockAnalysis {
  symbol: string;
  exchange: string;
  market: MarketCode;
  currency: CurrencyCode;
  company_name: string;
  provider_name: string;
  model_name: string;
  data_mode: string;
  is_sample_data: boolean;
  generated_at: string;
  verified_facts: AICitation[];
  calculated_values: AICitation[];
  scenarios: AITradingScenario[];
  interpretations: string[];
  quality_radar: AIQualityRadarDimension[];
  anomalies: AIAnomalyItem[];
  position_sizing_bridge: AIPositionSizingBridge | null;
  recent_news_count: number;
  upcoming_events_count: number;
  limitations: string[];
  non_advisory_disclaimer: string;
}

export interface AIPeerCompare {
  market: MarketCode;
  currency: CurrencyCode;
  symbols: string[];
  leaders: Record<string, string>;
  verified_facts: AICitation[];
  interpretations: string[];
  is_sample_data: boolean;
  non_advisory_disclaimer: string;
}

export interface AIMarketOpportunity {
  symbol: string;
  exchange: string;
  sector: string | null;
  latest_close: string | null;
  change_percent: string | null;
  roe_pct: string | null;
  pe_ratio: string | null;
  criteria_matched: string[];
  is_sample: boolean;
}

export interface AIMarketIntelligence {
  market: MarketCode;
  currency: CurrencyCode;
  benchmark_symbol: string;
  market_regime: "TRENDING_UP" | "TRENDING_DOWN" | "RANGE_BOUND" | "HIGH_VOLATILITY";
  regime_explanation: string;
  sector_leaders: string[];
  sector_laggards: string[];
  anomalies: AIAnomalyItem[];
  news_highlights: string[];
  quantitative_watchlist_ideas: AIMarketOpportunity[];
  verified_facts: AICitation[];
  is_sample_data: boolean;
  generated_at: string;
  non_advisory_disclaimer: string;
}

export interface AIAcademyRecommendation {
  lesson_slug: string;
  lesson_title: string;
  reason: string;
}

export interface AIPersonalCoach {
  market: MarketCode;
  currency: CurrencyCode;
  journal_entries_reviewed: number;
  paper_trades_reviewed: number;
  observed_strengths: string[];
  recurring_mistakes: string[];
  discipline_checklist: string[];
  recommended_lessons: AIAcademyRecommendation[];
  verified_facts: AICitation[];
  non_advisory_disclaimer: string;
}

export interface AIMessage {
  id: string;
  role: "USER" | "ASSISTANT";
  content: string;
  citations: AICitation[];
  data_mode: string;
  created_at: string;
}

export interface AISessionSummary {
  id: string;
  title: string;
  context_symbol: string | null;
  context_market: MarketCode | null;
  provider_name: string;
  model_name: string;
  last_message_at: string;
}

export interface AISessionDetail extends AISessionSummary {
  messages: AIMessage[];
}

export interface AIChatResponse {
  session_id: string;
  user_message: AIMessage;
  assistant_message: AIMessage;
  provider_name: string;
  model_name: string;
  used_external_llm: boolean;
  daily_requests_used: number;
  daily_request_limit: number;
}

export interface AISavedBrief {
  id: string;
  brief_type: string;
  market: MarketCode;
  symbol: string | null;
  title: string;
  summary: string;
  exported_journal_entry_id: string | null;
  created_at: string;
}

export interface AIStudioStatus {
  active_provider: string;
  active_model: string;
  external_llm_configured: boolean;
  data_license_mode: string;
  daily_requests_used: number;
  daily_request_limit: number;
}
