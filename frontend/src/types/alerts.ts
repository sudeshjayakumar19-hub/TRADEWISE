import type { MarketCode } from "@/config/markets";

export type AlertRuleType =
  | "PRICE_ABOVE"
  | "PRICE_BELOW"
  | "PCT_CHANGE"
  | "VOLUME_SPIKE"
  | "INDICATOR_RSI_ABOVE"
  | "INDICATOR_RSI_BELOW"
  | "INDICATOR_MA_CROSS"
  | "WATCHLIST_MOVE"
  | "PORTFOLIO_DRAWDOWN"
  | "EARNINGS_EVENT"
  | "MARKET_NEWS"
  | "PROVIDER_TOKEN_EXPIRY";

export type NotificationCategory =
  | "PRICE_ALERT"
  | "INDICATOR_ALERT"
  | "WATCHLIST"
  | "PORTFOLIO"
  | "EVENT"
  | "NEWS"
  | "SYSTEM_PROVIDER";

export interface AlertRule {
  id: string;
  market: MarketCode;
  symbol: string | null;
  rule_type: AlertRuleType;
  threshold_value: string | null;
  secondary_param: string | null;
  cooldown_minutes: number;
  is_active: boolean;
  notify_in_app: boolean;
  notify_push: boolean;
  last_triggered_at: string | null;
  trigger_count: number;
  notes: string | null;
  created_at: string;
}

export interface NotificationItem {
  id: string;
  alert_rule_id: string | null;
  category: NotificationCategory;
  severity: "INFO" | "WARNING" | "HIGH";
  title: string;
  body: string;
  action_url: string | null;
  is_read: boolean;
  read_at: string | null;
  delivered_push: boolean;
  provenance_label: string;
  created_at: string;
}

export interface NotificationInbox {
  notifications: NotificationItem[];
  unread_count: number;
  total_count: number;
}

export interface AlertEvaluationSummary {
  rules_evaluated: number;
  triggered_count: number;
  suppressed_stale_count: number;
  suppressed_cooldown_or_quiet_count: number;
  created_notifications: NotificationItem[];
}

export interface NotificationPreferences {
  in_app_enabled: boolean;
  push_enabled: boolean;
  quiet_hours_enabled: boolean;
  quiet_start_hour_utc: number;
  quiet_end_hour_utc: number;
  max_notifications_per_hour: number;
  push_subscriptions_count: number;
  vapid_configured: boolean;
}

export interface PushVapidConfig {
  vapid_configured: boolean;
  public_key: string | null;
}
