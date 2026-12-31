export const ROUTES = {
  HOME: "/",
  MARKETS: "/markets",
  NEWS: "/news",
  RESEARCH: "/research",
  STOCK_DETAIL: "/stocks/:symbol",
  PORTFOLIO: "/portfolio",
  ALERTS: "/alerts",
  PAPER_TRADING: "/paper-trading",
  RISK_CALCULATOR: "/risk-calculator",
  JOURNAL: "/journal",
  BACKTEST: "/backtest",
  EDUCATION: "/education",
  EDUCATION_COURSE: "/education/courses/:courseSlug",
  EDUCATION_LESSON: "/education/lessons/:lessonSlug",
  EDUCATION_QUIZ: "/education/modules/:moduleSlug/quiz",
  EDUCATION_GLOSSARY: "/education/glossary",
  LOGIN: "/login",
  REGISTER: "/register",
  VERIFY_EMAIL: "/verify-email",
  FORGOT_PASSWORD: "/forgot-password",
  RESET_PASSWORD: "/reset-password",
  SETTINGS: "/settings",
} as const;

export function buildStockWorkstationPath(
  symbol: string,
  options?: { exchange?: string; market?: string },
): string {
  const base = `/stocks/${encodeURIComponent(symbol.trim().toUpperCase())}`;
  const params = new URLSearchParams();
  if (options?.exchange) params.set("exchange", options.exchange.trim().toUpperCase());
  if (options?.market) params.set("market", options.market.trim().toUpperCase());
  const qs = params.toString();
  return qs ? `${base}?${qs}` : base;
}
