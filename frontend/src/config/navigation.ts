import {
  Bell,
  BookMarked,
  BookOpen,
  Calculator,
  CandlestickChart,
  FlaskConical,
  LayoutDashboard,
  Newspaper,
  NotebookPen,
  PieChart,
  Settings,
  Sparkles,
  Wallet,
  type LucideIcon,
} from "lucide-react";
import { ROUTES } from "@/config/routes";

export interface NavItemConfig {
  id: string;
  to: string;
  label: string;
  description: string;
  icon: LucideIcon;
  end?: boolean;
  requiresAuth?: boolean;
  keywords: string[];
}

export interface NavPillarConfig {
  id: "market-intelligence" | "portfolio-execution" | "strategy-learning" | "account";
  label: string;
  items: NavItemConfig[];
}

/**
 * Approved Phase 2 four-pillar navigation architecture organizing all verified
 * TRADEWISE routes cleanly without inventing unsupported destinations.
 */
export const DESKTOP_NAV_PILLARS: NavPillarConfig[] = [
  {
    id: "market-intelligence",
    label: "Market Intelligence",
    items: [
      {
        id: "overview",
        to: ROUTES.HOME,
        label: "Overview",
        description: "Customizable TRADEWISE workspace hub & market pulse",
        icon: LayoutDashboard,
        end: true,
        keywords: ["home", "dashboard", "hub", "overview", "widgets"],
      },
      {
        id: "markets",
        to: ROUTES.MARKETS,
        label: "Markets",
        description: "India (NSE/BSE · INR) & US (NYSE/NASDAQ · USD) charts & watchlists",
        icon: CandlestickChart,
        end: false,
        keywords: ["markets", "charts", "nifty", "sensex", "sp500", "nasdaq", "watchlist", "indicators"],
      },
      {
        id: "news",
        to: ROUTES.NEWS,
        label: "Market News",
        description: "India, US & global financial wire, filings, earnings & macro calendars",
        icon: Newspaper,
        end: false,
        keywords: ["news", "events", "earnings", "calendar", "macro", "filings", "rbi", "fomc"],
      },
      {
        id: "research",
        to: ROUTES.RESEARCH,
        label: "AI Research Studio",
        description: "Grounded stock deep-dives, anomaly detection, scenarios & trading coach",
        icon: Sparkles,
        end: false,
        requiresAuth: true,
        keywords: ["ai", "research", "studio", "copilot", "scenarios", "anomalies", "coach"],
      },
    ],
  },
  {
    id: "portfolio-execution",
    label: "Portfolio & Execution",
    items: [
      {
        id: "portfolio",
        to: ROUTES.PORTFOLIO,
        label: "Portfolio & Planner",
        description: "Multi-currency analytics, benchmark curves, risk & SIP planner",
        icon: PieChart,
        end: false,
        keywords: ["portfolio", "analytics", "sip", "planner", "allocation", "rebalance", "goal"],
      },
      {
        id: "paper-trading",
        to: ROUTES.PAPER_TRADING,
        label: "Paper Trading",
        description: "Multi-currency simulated accounts, order ticket & ledger",
        icon: Wallet,
        end: false,
        keywords: ["paper", "portfolio", "orders", "holdings", "simulator", "virtual", "inr", "usd"],
      },
      {
        id: "risk-calculator",
        to: ROUTES.RISK_CALCULATOR,
        label: "Risk Calculator",
        description: "Decimal position sizing, stop-loss & risk/reward calculator",
        icon: Calculator,
        end: false,
        keywords: ["risk", "position", "sizing", "stop loss", "calculator", "rr"],
      },
      {
        id: "alerts",
        to: ROUTES.ALERTS,
        label: "Smart Alerts",
        description: "Price, RSI, MA crossover, watchlist, portfolio & event notifications",
        icon: Bell,
        end: false,
        requiresAuth: true,
        keywords: ["alerts", "notifications", "price alert", "rsi", "push", "bell"],
      },
    ],
  },
  {
    id: "strategy-learning",
    label: "Strategy & Learning",
    items: [
      {
        id: "backtest",
        to: ROUTES.BACKTEST,
        label: "Backtesting",
        description: "Historical strategy simulation (SMA, EMA, RSI, Bollinger)",
        icon: FlaskConical,
        end: false,
        keywords: ["backtest", "strategy", "sma", "ema", "rsi", "bollinger", "drawdown"],
      },
      {
        id: "journal",
        to: ROUTES.JOURNAL,
        label: "Trading Journal",
        description: "Personal trade journal, mistake tracking & performance stats",
        icon: NotebookPen,
        end: false,
        keywords: ["journal", "notes", "mistakes", "psychology", "trades"],
      },
      {
        id: "education",
        to: ROUTES.EDUCATION,
        label: "Education",
        description: "3-level interactive Trading Academy, chart labs & quizzes",
        icon: BookOpen,
        end: true,
        keywords: ["education", "academy", "courses", "lessons", "learn", "quiz", "research"],
      },
      {
        id: "glossary",
        to: ROUTES.EDUCATION_GLOSSARY,
        label: "Glossary",
        description: "Searchable trading & financial terminology reference",
        icon: BookMarked,
        end: false,
        keywords: ["glossary", "terms", "definitions", "ohlc", "spread", "slippage"],
      },
    ],
  },
  {
    id: "account",
    label: "Account",
    items: [
      {
        id: "settings",
        to: ROUTES.SETTINGS,
        label: "Profile & Settings",
        description: "Preferences, security sessions & owner provider diagnostics",
        icon: Settings,
        end: false,
        requiresAuth: true,
        keywords: ["settings", "profile", "password", "sessions", "oauth", "providers", "diagnostics"],
      },
    ],
  },
];

export interface MobileTabConfig {
  id: "home" | "markets" | "research" | "portfolio";
  label: string;
  ariaLabel: string;
  to: string;
  icon: LucideIcon;
  matchPrefixes: string[];
  exact?: boolean;
}

/**
 * Five-tab mobile bottom navigation (4 direct route tabs + 5th "More" bottom-sheet trigger).
 * Every tab resolves to a verified existing TRADEWISE route; accessible labels follow WCAG 2.5.3.
 */
export const MOBILE_BOTTOM_TABS: MobileTabConfig[] = [
  {
    id: "home",
    label: "Home",
    ariaLabel: "Home tab",
    to: ROUTES.HOME,
    icon: LayoutDashboard,
    matchPrefixes: [ROUTES.HOME],
    exact: true,
  },
  {
    id: "markets",
    label: "Markets",
    ariaLabel: "Markets tab",
    to: ROUTES.MARKETS,
    icon: CandlestickChart,
    matchPrefixes: [ROUTES.MARKETS],
  },
  {
    id: "research",
    label: "Research",
    ariaLabel: "Research tab",
    to: ROUTES.RESEARCH,
    icon: Sparkles,
    matchPrefixes: [ROUTES.RESEARCH, ROUTES.NEWS, ROUTES.EDUCATION],
  },
  {
    id: "portfolio",
    label: "Portfolio",
    ariaLabel: "Portfolio tab",
    to: ROUTES.PORTFOLIO,
    icon: Wallet,
    matchPrefixes: [ROUTES.PORTFOLIO, ROUTES.PAPER_TRADING],
  },
];

/** Destinations inside the mobile "More" bottom sheet so every tool stays 1-2 taps away. */
export const MOBILE_MORE_ITEMS: NavItemConfig[] = [
  {
    id: "news",
    to: ROUTES.NEWS,
    label: "Market News & Events",
    description: "Financial wire, earnings & macro calendars",
    icon: Newspaper,
    keywords: ["news", "events", "macro"],
  },
  {
    id: "alerts",
    to: ROUTES.ALERTS,
    label: "Smart Alerts",
    description: "Price, RSI, watchlist & event alerts",
    icon: Bell,
    requiresAuth: true,
    keywords: ["alerts", "notifications"],
  },
  {
    id: "education",
    to: ROUTES.EDUCATION,
    label: "Trading Academy",
    description: "3-level lessons, chart labs & quizzes",
    icon: BookOpen,
    keywords: ["education", "academy"],
  },
  {
    id: "paper-trading",
    to: ROUTES.PAPER_TRADING,
    label: "Paper Trading",
    description: "INR & USD simulated order execution",
    icon: Wallet,
    requiresAuth: true,
    keywords: ["paper", "trading"],
  },
  {
    id: "backtest",
    to: ROUTES.BACKTEST,
    label: "Backtesting",
    description: "Historical strategy testing & comparison",
    icon: FlaskConical,
    keywords: ["backtest"],
  },
  {
    id: "journal",
    to: ROUTES.JOURNAL,
    label: "Trading Journal",
    description: "Log setups, mistakes & lessons",
    icon: NotebookPen,
    keywords: ["journal"],
  },
  {
    id: "risk-calculator",
    to: ROUTES.RISK_CALCULATOR,
    label: "Risk Calculator",
    description: "INR & USD position sizing",
    icon: Calculator,
    keywords: ["risk"],
  },
  {
    id: "glossary",
    to: ROUTES.EDUCATION_GLOSSARY,
    label: "Glossary",
    description: "Search trading terminology",
    icon: BookMarked,
    keywords: ["glossary"],
  },
  {
    id: "settings",
    to: ROUTES.SETTINGS,
    label: "Profile & Settings",
    description: "Account, security & owner provider diagnostics",
    icon: Settings,
    requiresAuth: true,
    keywords: ["settings"],
  },
];
