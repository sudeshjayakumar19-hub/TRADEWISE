import type { CurrencyCode, MarketCode } from "@/config/markets";

export interface PortfolioHoldingAnalyticsItem {
  instrument_id: string;
  symbol: string;
  name: string;
  exchange: string;
  sector: string;
  market: MarketCode;
  currency: CurrencyCode;
  quantity: string;
  avg_cost_price: string;
  cost_basis: string;
  reference_price: string | null;
  market_value: string;
  unrealized_pnl: string;
  unrealized_pnl_pct: string | null;
  daily_change_pct: string | null;
  weight_pct: string;
  is_sample_price: boolean;
}

export interface EquityCurvePoint {
  date_label: string;
  portfolio_value: string;
  portfolio_return_pct: string;
  benchmark_return_pct: string | null;
}

export interface AllocationSlice {
  label: string;
  category: "SECTOR" | "HOLDING" | "CASH";
  value: string;
  weight_pct: string;
}

export interface RebalanceDriftItem {
  target_id: string | null;
  target_type: "SECTOR" | "CASH" | "HOLDING";
  target_key: string;
  current_weight_pct: string;
  target_weight_pct: string;
  drift_pct: string;
  illustrative_delta_amount: string;
}

export interface PortfolioRiskSummary {
  invested_exposure_pct: string;
  cash_reserve_pct: string;
  largest_holding_symbol: string | null;
  largest_holding_weight_pct: string;
  largest_sector_name: string | null;
  largest_sector_weight_pct: string;
  hhi_concentration_index: string;
  diversification_rating: "WELL_DIVERSIFIED" | "MODERATE" | "CONCENTRATED" | "CASH_ONLY";
  max_drawdown_pct: string;
  total_simulated_fees_paid: string;
  total_simulated_slippage: string;
  risk_notes: string[];
}

export interface PortfolioAnalytics {
  market: MarketCode;
  currency: CurrencyCode;
  has_paper_account: boolean;
  account_id: string | null;
  account_name: string | null;
  is_simulated: boolean;
  initial_capital: string;
  available_cash: string;
  reserved_cash: string;
  cash_balance: string;
  invested_cost_basis: string;
  holdings_market_value: string;
  total_portfolio_value: string;
  realized_pnl: string;
  unrealized_pnl: string;
  total_pnl: string;
  total_return_pct: string;
  daily_pnl_estimate: string;
  daily_return_pct: string;
  benchmark_symbol: string;
  benchmark_return_pct: string | null;
  holdings: PortfolioHoldingAnalyticsItem[];
  sector_allocation: AllocationSlice[];
  holding_allocation: AllocationSlice[];
  equity_curve: EquityCurvePoint[];
  risk_summary: PortfolioRiskSummary;
  rebalance_drift: RebalanceDriftItem[];
  top_winner_symbol: string | null;
  top_loser_symbol: string | null;
  open_orders_count: number;
  total_executions_count: number;
  journal_entries_count: number;
  watchlist_count: number;
  data_mode: string;
  is_sample_data: boolean;
  disclaimer: string;
}

export interface TrackedHolding {
  id: string;
  symbol: string;
  exchange: string;
  market: MarketCode;
  currency: CurrencyCode;
  sector: string | null;
  quantity: string;
  avg_cost_price: string;
  cost_basis: string;
  notes: string | null;
  source_label: string;
  created_at: string;
}

export interface SipYearlySchedulePoint {
  year: number;
  annual_contribution: string;
  cumulative_invested: string;
  conservative_value: string;
  moderate_value: string;
  optimistic_value: string;
  inflation_adjusted_moderate_value: string;
}

export interface SipScenarioSummary {
  label: "CONSERVATIVE" | "MODERATE" | "OPTIMISTIC";
  annual_return_pct: string;
  total_invested: string;
  projected_value: string;
  estimated_wealth_gain: string;
  inflation_adjusted_value: string;
  goal_gap: string | null;
  goal_achieved: boolean | null;
}

export interface SipProjection {
  market: MarketCode;
  currency: CurrencyCode;
  total_invested: string;
  scenarios: SipScenarioSummary[];
  yearly_schedule: SipYearlySchedulePoint[];
  required_monthly_sip_for_goal: string | null;
  actual_invested_so_far: string;
  actual_current_value: string;
  actual_vs_target_progress_pct: string | null;
  assumptions: string[];
  disclaimer: string;
}

export interface InvestmentPlan {
  id: string;
  name: string;
  market: MarketCode;
  currency: CurrencyCode;
  initial_lump_sum: string;
  monthly_sip_amount: string;
  annual_step_up_pct: string;
  horizon_years: number;
  expected_return_conservative_pct: string;
  expected_return_moderate_pct: string;
  expected_return_optimistic_pct: string;
  inflation_rate_pct: string;
  target_goal_amount: string | null;
  actual_invested_so_far: string;
  actual_current_value: string;
  notes: string | null;
  projection: SipProjection;
  created_at: string;
  updated_at: string;
}
