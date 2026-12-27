import type { CurrencyCode, MarketCode } from "@/config/markets";
import type { ThemePreference } from "@/context/ThemeContext";

export type EmailDeliveryMode = "smtp" | "local_outbox" | "unconfigured";

export interface UserPreferences {
  id: string;
  user_id: string;
  theme: ThemePreference;
  default_market: MarketCode;
  default_currency: CurrencyCode;
  updated_at: string;
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  is_email_verified: boolean;
  email_verified_at: string | null;
  role: string;
  created_at: string;
  updated_at: string;
  preferences: UserPreferences | null;
}

export interface AuthResponse {
  user: UserProfile;
  message: string;
  email_sent?: boolean | null;
  email_delivery_mode?: EmailDeliveryMode | null;
  delivery_notice?: string | null;
}

export interface EmailActionResponse {
  message: string;
  email_sent: boolean;
  email_delivery_mode: EmailDeliveryMode;
  delivery_notice: string;
}

export interface MessageResponse {
  message: string;
}

export interface SessionInfo {
  id: string;
  user_agent: string | null;
  ip_address: string | null;
  created_at: string;
  last_seen_at: string;
  expires_at: string;
  is_current: boolean;
}

export interface RegisterPayload {
  email: string;
  full_name: string;
  password: string;
  default_market?: MarketCode;
  theme?: ThemePreference;
}

export interface LoginPayload {
  email: string;
  password: string;
}
