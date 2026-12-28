export type DashboardWidgetId = "system_markets" | "market_pulse" | "platform_modules";

export interface DashboardWidgetDefinition {
  id: DashboardWidgetId;
  title: string;
  description: string;
  pillar: string;
}

export interface DashboardLayoutState {
  order: DashboardWidgetId[];
  hidden: DashboardWidgetId[];
}

export const DASHBOARD_WIDGET_REGISTRY: DashboardWidgetDefinition[] = [
  {
    id: "system_markets",
    title: "System Health & India / US Market Separation",
    description: "Live backend API health and currency-isolated NSE/BSE (INR) & NYSE/NASDAQ (USD) sessions.",
    pillar: "Market Intelligence",
  },
  {
    id: "market_pulse",
    title: "Market Pulse Snapshot",
    description: "Benchmark indices and quick stock jump-links with mandatory data provenance labelling.",
    pillar: "Market Intelligence",
  },
  {
    id: "platform_modules",
    title: "Active Platform Workspaces",
    description: "Quick-launch hub across Markets, Paper Trading, Risk Sizing, Journal, Backtesting & Academy.",
    pillar: "All Pillars",
  },
];

export const DEFAULT_DASHBOARD_LAYOUT: DashboardLayoutState = {
  order: ["system_markets", "market_pulse", "platform_modules"],
  hidden: [],
};

const LAYOUT_STORAGE_KEY = "tradewise-dashboard-layout-v1";
const VALID_IDS = new Set<DashboardWidgetId>(DEFAULT_DASHBOARD_LAYOUT.order);

export function loadDashboardLayout(): DashboardLayoutState {
  try {
    const raw = localStorage.getItem(LAYOUT_STORAGE_KEY);
    if (!raw) return DEFAULT_DASHBOARD_LAYOUT;
    const parsed = JSON.parse(raw) as Partial<DashboardLayoutState>;
    const validOrder = Array.isArray(parsed.order)
      ? parsed.order.filter((id): id is DashboardWidgetId => VALID_IDS.has(id as DashboardWidgetId))
      : [];
    // Ensure any newly registered widgets are appended automatically
    for (const defaultId of DEFAULT_DASHBOARD_LAYOUT.order) {
      if (!validOrder.includes(defaultId)) {
        validOrder.push(defaultId);
      }
    }
    const validHidden = Array.isArray(parsed.hidden)
      ? parsed.hidden.filter((id): id is DashboardWidgetId => VALID_IDS.has(id as DashboardWidgetId))
      : [];
    return { order: validOrder, hidden: validHidden };
  } catch {
    return DEFAULT_DASHBOARD_LAYOUT;
  }
}

export function saveDashboardLayout(layout: DashboardLayoutState): void {
  try {
    localStorage.setItem(LAYOUT_STORAGE_KEY, JSON.stringify(layout));
  } catch {
    // Ignore storage write errors in restricted browsing contexts.
  }
}
