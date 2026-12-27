export type MarketCode = "IN" | "US";
export type CurrencyCode = "INR" | "USD";

export interface MarketMetadata {
  code: MarketCode;
  name: string;
  exchanges: readonly string[];
  currency: CurrencyCode;
  currencySymbol: string;
  locale: string;
  timezone: string;
  regularHours: string;
}

export const MARKETS: Record<MarketCode, MarketMetadata> = {
  IN: {
    code: "IN",
    name: "India",
    exchanges: ["NSE", "BSE"],
    currency: "INR",
    currencySymbol: "₹",
    locale: "en-IN",
    timezone: "Asia/Kolkata",
    regularHours: "09:15–15:30 IST (Mon–Fri)",
  },
  US: {
    code: "US",
    name: "United States",
    exchanges: ["NYSE", "NASDAQ"],
    currency: "USD",
    currencySymbol: "$",
    locale: "en-US",
    timezone: "America/New_York",
    regularHours: "09:30–16:00 ET (Mon–Fri)",
  },
} as const;
