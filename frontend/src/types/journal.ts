import type { CurrencyCode, MarketCode } from "@/config/markets";

export type JournalSourceType = "MANUAL" | "PAPER_TRADE";
export type JournalStatus = "OPEN" | "COMPLETED";

export interface JournalTag {
  id: string;
  name: string;
  slug: string;
  usage_count: number;
}

export interface LinkedPaperTradeSummary {
  id: string;
  order_id: string;
  account_id: string;
  symbol: string;
  exchange: string;
  market: MarketCode;
  currency: CurrencyCode;
  side: "BUY" | "SELL";
  executed_qty: string;
  executed_price: string;
  simulated_fee: string;
  simulated_realized_pnl: string | null;
  is_simulated: boolean;
  executed_at: string;
}

export interface EligiblePaperTrade extends LinkedPaperTradeSummary {
  already_linked: boolean;
  linked_journal_entry_id: string | null;
}

export interface JournalEntry {
  id: string;
  user_id: string;
  source_type: JournalSourceType;
  source_label: string;
  linked_trade_id: string | null;
  linked_trade: LinkedPaperTradeSummary | null;
  instrument_id: string | null;
  symbol: string;
  market: MarketCode;
  currency: CurrencyCode;
  direction: "LONG";
  status: JournalStatus;
  strategy_name: string | null;
  entry_date: string;
  exit_date: string | null;
  entry_price: string;
  exit_price: string | null;
  quantity: string;
  stop_loss: string | null;
  target_price: string | null;
  expected_rr: string | null;
  fees: string;
  actual_pnl: string | null;
  entry_reason: string | null;
  exit_reason: string | null;
  notes: string | null;
  emotional_state: string | null;
  lessons_learned: string | null;
  tags: string[];
  mistakes: string[];
  created_at: string;
  updated_at: string;
}

export interface CreateJournalEntryPayload {
  symbol: string;
  market: MarketCode;
  strategy_name?: string | null;
  status: JournalStatus;
  entry_date: string;
  exit_date?: string | null;
  entry_price: string;
  exit_price?: string | null;
  quantity: string;
  stop_loss?: string | null;
  target_price?: string | null;
  expected_rr?: string | null;
  fees?: string;
  actual_pnl?: string | null;
  entry_reason?: string | null;
  exit_reason?: string | null;
  notes?: string | null;
  emotional_state?: string | null;
  lessons_learned?: string | null;
  tags?: string[];
  mistakes?: string[];
  linked_trade_id?: string | null;
}

export interface UpdateJournalEntryPayload {
  symbol?: string;
  market?: MarketCode;
  strategy_name?: string | null;
  status?: JournalStatus;
  entry_date?: string;
  exit_date?: string | null;
  entry_price?: string;
  exit_price?: string | null;
  quantity?: string;
  stop_loss?: string | null;
  target_price?: string | null;
  expected_rr?: string | null;
  fees?: string;
  actual_pnl?: string | null;
  clear_actual_pnl?: boolean;
  clear_exit_fields?: boolean;
  entry_reason?: string | null;
  exit_reason?: string | null;
  notes?: string | null;
  emotional_state?: string | null;
  lessons_learned?: string | null;
  tags?: string[];
  mistakes?: string[];
}

export interface CurrencyPerformanceSummary {
  market: MarketCode;
  currency: CurrencyCode;
  total_entries: number;
  completed_entries: number;
  open_entries: number;
  completed_with_pnl: number;
  winning_trades: number;
  losing_trades: number;
  breakeven_trades: number;
  win_rate_percent: string | null;
  total_recorded_pnl: string | null;
  average_pnl: string | null;
}

export interface StrategyPerformanceItem {
  strategy_name: string;
  market: MarketCode;
  currency: CurrencyCode;
  total_entries: number;
  completed_entries: number;
  completed_with_pnl: number;
  winning_trades: number;
  losing_trades: number;
  win_rate_percent: string | null;
  total_pnl: string | null;
  average_pnl: string | null;
  average_expected_rr: string | null;
}

export interface MistakeCountItem {
  mistake: string;
  count: number;
}

export interface EquityCurvePoint {
  entry_id: string;
  symbol: string;
  recorded_at: string;
  trade_pnl: string;
  cumulative_pnl: string;
  source_type: JournalSourceType;
}

export interface JournalStats {
  market_filter: "ALL" | MarketCode;
  currency: CurrencyCode | null;
  total_entries: number;
  completed_entries: number;
  open_entries: number;
  manual_entries: number;
  linked_paper_entries: number;
  completed_with_pnl_count: number;
  completed_missing_pnl_count: number;
  winning_trades: number;
  losing_trades: number;
  breakeven_trades: number;
  win_rate_percent: string | null;
  win_rate_note: string;
  total_recorded_pnl: string | null;
  average_pnl: string | null;
  average_risk_reward: string | null;
  pnl_aggregation_note: string | null;
  currency_summaries: CurrencyPerformanceSummary[];
  strategy_performance: StrategyPerformanceItem[];
  common_mistakes: MistakeCountItem[];
  equity_curve: EquityCurvePoint[];
}
