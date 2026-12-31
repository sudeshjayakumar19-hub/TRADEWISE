export type NewsMarketFilter = "ALL" | "IN" | "US" | "GLOBAL";
export type NewsCategory =
  | "TOP_STORIES"
  | "EARNINGS"
  | "EXCHANGE_FILING"
  | "MACRO"
  | "SECTOR"
  | "CORPORATE_ACTION";

export interface NewsArticleItem {
  id: string;
  provider_key: string;
  headline: string;
  summary: string | null;
  publisher: string;
  source_url: string;
  published_at: string;
  fetched_at: string;
  market: "IN" | "US" | "GLOBAL";
  category: NewsCategory;
  is_official_filing: boolean;
  is_sample: boolean;
  redistribution_scope: string;
  provenance_source: string;
  related_symbols: string[];
  relevance_note: string | null;
}

export interface TrendingNewsSymbol {
  symbol: string;
  market: "IN" | "US" | "GLOBAL";
  mentions: number;
}

export interface NewsFeedResponse {
  articles: NewsArticleItem[];
  total_count: number;
  trending_symbols: TrendingNewsSymbol[];
  data_mode: "SAMPLE" | "RSS_FEED" | "PERSONAL_API";
  is_sample: boolean;
  last_refreshed_at: string | null;
  auto_refresh_enabled: boolean;
  refresh_interval_minutes: number;
  disclaimer: string;
}

export interface CorporateEventItem {
  id: string;
  instrument_id: string | null;
  symbol: string;
  exchange: string;
  market: "IN" | "US";
  event_type: "EARNINGS" | "DIVIDEND" | "SPLIT" | "BONUS" | "AGM" | "BOARD_MEETING";
  event_date: string;
  title: string;
  details: string | null;
  source: string;
  source_url: string | null;
  is_sample: boolean;
}

export interface MacroEventItem {
  id: string;
  region: "IN" | "US" | "GLOBAL";
  event_name: string;
  category: "CENTRAL_BANK" | "INFLATION" | "EMPLOYMENT" | "GDP" | "POLICY";
  scheduled_at: string;
  importance: "HIGH" | "MEDIUM" | "LOW";
  previous_value: string | null;
  consensus_value: string | null;
  actual_value: string | null;
  source: string;
  source_url: string | null;
  is_sample: boolean;
}

export interface NewsRefreshStatus {
  active_provider: string;
  data_mode: "SAMPLE" | "RSS_FEED" | "PERSONAL_API";
  is_sample: boolean;
  auto_refresh_enabled: boolean;
  refresh_interval_minutes: number;
  last_refreshed_at: string | null;
  last_status: string | null;
  articles_count: number;
  corporate_events_count: number;
  macro_events_count: number;
}
