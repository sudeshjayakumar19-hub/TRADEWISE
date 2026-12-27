import type { CurrencyCode, MarketCode } from "@/config/markets";

export type ConstraintReason = "RISK_BUDGET" | "CAPITAL_LIMIT";

export interface RiskCalculationInput {
  market: MarketCode;
  symbol?: string | null;
  account_capital: string;
  risk_percent: string;
  entry_price: string;
  stop_loss_price: string;
  target_price: string;
  brokerage_fee_bps?: string;
  flat_fee_per_order?: string;
  other_fees?: string;
}

export interface CalculationExplanationItem {
  label: string;
  formula: string;
  value: string;
  meaning: string;
}

export interface RiskCalculationResult {
  market: MarketCode;
  currency: CurrencyCode;
  symbol: string | null;
  direction: "LONG";
  account_capital: string;
  risk_percent: string;
  entry_price: string;
  stop_loss_price: string;
  target_price: string;
  brokerage_fee_bps: string;
  flat_fee_per_order: string;
  other_fees: string;
  max_risk_amount: string;
  risk_per_share: string;
  reward_per_share: string;
  suggested_quantity: number;
  raw_risk_based_quantity: number;
  max_affordable_quantity: number;
  constrained_by: ConstraintReason;
  total_position_value: string;
  estimated_entry_fee: string;
  estimated_stop_exit_fee: string;
  estimated_target_exit_fee: string;
  estimated_total_fees_at_stop: string;
  estimated_total_fees_at_target: string;
  estimated_max_loss: string;
  gross_potential_profit: string;
  potential_profit_at_target: string;
  risk_reward_ratio: string;
  net_risk_reward_ratio: string;
  capital_exposed_percent: string;
  remaining_capital: string;
  warnings: string[];
  explanations: CalculationExplanationItem[];
  is_estimate: boolean;
  disclaimer: string;
}

export interface RiskWorkedExample {
  id: string;
  title: string;
  market: MarketCode;
  currency: CurrencyCode;
  symbol: string;
  scenario_summary: string;
  inputs: RiskCalculationInput;
  result: RiskCalculationResult;
}
