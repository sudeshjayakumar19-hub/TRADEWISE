import type { CurrencyCode, MarketCode } from "@/config/markets";

export type OrderSide = "BUY" | "SELL";
export type OrderType = "MARKET" | "LIMIT";
export type OrderStatus = "PENDING" | "FILLED" | "CANCELLED" | "REJECTED";

export interface PaperAccount {
  id: string;
  user_id: string;
  name: string;
  market: MarketCode;
  currency: CurrencyCode;
  broker_type: "PAPER";
  initial_capital: string;
  cash_balance: string;
  reserved_cash: string;
  available_cash: string;
  realized_pnl: string;
  simulated_fee_bps: string;
  simulated_flat_fee: string;
  simulated_slippage_bps: string;
  reset_count: number;
  last_reset_at: string | null;
  is_simulated: boolean;
  created_at: string;
  updated_at: string;
}

export interface PaperHolding {
  id: string;
  instrument_id: string;
  symbol: string;
  name: string;
  exchange: string;
  market: MarketCode;
  currency: CurrencyCode;
  quantity: string;
  reserved_quantity: string;
  available_quantity: string;
  avg_cost_price: string;
  invested_value: string;
  reference_price: string | null;
  reference_as_of: string | null;
  price_source: string | null;
  is_sample_price: boolean;
  current_value: string | null;
  unrealized_pnl: string | null;
  unrealized_pnl_percent: string | null;
  allocation_percent: string;
  is_simulated: boolean;
}

export interface PortfolioSummary {
  account: PaperAccount;
  total_virtual_capital: string;
  available_cash: string;
  reserved_cash: string;
  cash_balance: string;
  invested_value: string;
  holdings_market_value: string;
  total_portfolio_value: string;
  unrealized_pnl: string;
  realized_pnl: string;
  total_pnl: string;
  total_pnl_percent: string;
  cash_allocation_percent: string;
  holdings_allocation_percent: string;
  ledger_balance: string;
  ledger_reconciled: boolean;
  is_simulated: boolean;
  disclaimer: string;
  holdings: PaperHolding[];
}

export interface PaperTradeExecution {
  id: string;
  order_id: string;
  account_id: string;
  instrument_id: string;
  symbol: string;
  exchange: string;
  market: MarketCode;
  currency: CurrencyCode;
  side: OrderSide;
  executed_qty: string;
  reference_price: string;
  simulated_slippage_total: string;
  executed_price: string;
  gross_amount: string;
  simulated_fee: string;
  net_amount: string;
  simulated_realized_pnl: string | null;
  price_source: string;
  is_sample_price: boolean;
  is_simulated: boolean;
  executed_at: string;
}

export interface PaperOrder {
  id: string;
  account_id: string;
  instrument_id: string;
  symbol: string;
  name: string;
  exchange: string;
  market: MarketCode;
  currency: CurrencyCode;
  client_order_id: string | null;
  side: OrderSide;
  order_type: OrderType;
  quantity: string;
  filled_quantity: string;
  limit_price: string | null;
  reserved_cash_amount: string;
  status: OrderStatus;
  rejection_reason: string | null;
  reference_price: string | null;
  reference_as_of: string | null;
  price_source: string | null;
  is_sample_price: boolean;
  is_simulated: boolean;
  executed_price: string | null;
  executed_at: string | null;
  cancelled_at: string | null;
  broker_order_ref: string | null;
  created_at: string;
  updated_at: string;
  execution: PaperTradeExecution | null;
}

export interface PaperLedgerEntry {
  id: string;
  account_id: string;
  market: MarketCode;
  currency: CurrencyCode;
  reset_generation: number;
  entry_type: string;
  amount: string;
  balance_after: string;
  reference_order_id: string | null;
  is_simulated: boolean;
  note: string;
  created_at: string;
}

export interface PaperLedgerResponse {
  account_id: string;
  market: MarketCode;
  currency: CurrencyCode;
  cash_balance: string;
  ledger_balance: string;
  ledger_reconciled: boolean;
  entries: PaperLedgerEntry[];
}

export interface EvaluateOrdersResponse {
  evaluated_count: number;
  filled_count: number;
  skipped_count: number;
  filled_orders: PaperOrder[];
}

export interface ResetPaperAccountResponse {
  message: string;
  account: PaperAccount;
}
