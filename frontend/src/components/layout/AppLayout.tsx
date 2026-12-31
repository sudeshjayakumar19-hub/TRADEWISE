import { useEffect, useState } from "react";
import {
  Bell,
  Download,
  LayoutGrid,
  LogOut,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  SlidersHorizontal,
  Sparkles,
  TrendingUp,
  WifiOff,
  X,
} from "lucide-react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { env } from "@/config/env";
import {
  DESKTOP_NAV_PILLARS,
  MOBILE_BOTTOM_TABS,
  MOBILE_MORE_ITEMS,
} from "@/config/navigation";
import { ROUTES } from "@/config/routes";
import { useAuth } from "@/context/AuthContext";
import { useWorkspace } from "@/context/WorkspaceContext";
import { fetchMarketProvidersStatus, fetchNotifications } from "@/lib/api-client";
import { cn } from "@/lib/cn";
import type { MarketProvidersStatusResponse } from "@/types/market";
import { AICopilotDrawer } from "@/components/ai/AICopilotDrawer";
import { CommandPalette } from "@/components/layout/CommandPalette";
import { ThemeToggle } from "@/components/layout/ThemeToggle";
import { Badge } from "@/components/ui/Badge";

export function AppLayout() {
  const { user, isAuthenticated, logout } = useAuth();
  const {
    sidebarCollapsed,
    toggleSidebar,
    density,
    toggleDensity,
    openCommandPalette,
  } = useWorkspace();
  const navigate = useNavigate();
  const location = useLocation();
  const [moreSheetOpen, setMoreSheetOpen] = useState(false);
  const [copilotOpen, setCopilotOpen] = useState(false);
  const [providersStatus, setProvidersStatus] = useState<MarketProvidersStatusResponse | null>(
    null,
  );
  const [unreadAlerts, setUnreadAlerts] = useState(0);
  const [isOffline, setIsOffline] = useState(
    typeof navigator !== "undefined" ? !navigator.onLine : false,
  );
  const [installPromptEvent, setInstallPromptEvent] = useState<{
    prompt: () => Promise<void>;
  } | null>(null);

  useEffect(() => {
    const onOnline = () => setIsOffline(false);
    const onOffline = () => setIsOffline(true);
    const onBeforeInstall = (event: Event) => {
      event.preventDefault();
      setInstallPromptEvent(event as unknown as { prompt: () => Promise<void> });
    };
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    window.addEventListener("beforeinstallprompt", onBeforeInstall);
    return () => {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
      window.removeEventListener("beforeinstallprompt", onBeforeInstall);
    };
  }, []);

  useEffect(() => {
    if (!isAuthenticated) {
      setUnreadAlerts(0);
      return;
    }
    const controller = new AbortController();
    void fetchNotifications({ unreadOnly: true, limit: 10 }, controller.signal)
      .then((res) => setUnreadAlerts(res.unread_count ?? 0))
      .catch(() => undefined);
    return () => controller.abort();
  }, [isAuthenticated, location.pathname]);

  // Close mobile "More" drawer whenever navigation completes
  useEffect(() => {
    setMoreSheetOpen(false);
  }, [location.pathname]);

  // Close mobile "More" drawer on Escape
  useEffect(() => {
    if (!moreSheetOpen) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setMoreSheetOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [moreSheetOpen]);

  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    void fetchMarketProvidersStatus(controller.signal)
      .then((res) => {
        if (active && res && Array.isArray(res.providers)) {
          setProvidersStatus(res);
        }
      })
      .catch(() => {
        // Default gracefully to sample historical disclosure when status endpoint is unavailable.
      });
    return () => {
      active = false;
      controller.abort();
    };
  }, [isAuthenticated, user?.id]);

  const ownerPersonalActive = Boolean(
    providersStatus?.personal_owner_session_active &&
      providersStatus?.data_license_mode === "personal_single_user",
  );
  const anyVerifiedLive = Boolean(
    providersStatus?.providers?.some((p) => p.verified_live && p.provider_key !== "sample"),
  );
  const topBannerSummary = ownerPersonalActive
    ? anyVerifiedLive
      ? "Personal single-user owner mode active (verified external feed). Paper trading only — no real-money execution."
      : "Personal single-user owner mode configured (unverified until a live diagnostic succeeds). No real-money execution."
    : "Historical sample data only. No live exchange prices or real-money execution.";
  const topBadgeVariant = ownerPersonalActive ? (anyVerifiedLive ? "bull" : "brand") : "warning";
  const topBadgeLabel = ownerPersonalActive
    ? anyVerifiedLive
      ? "Personal Owner Feed · Verified"
      : "Personal Owner Mode · Unverified"
    : "Sample Historical Data";

  const handleLogout = async () => {
    await logout();
    setMoreSheetOpen(false);
    navigate(ROUTES.HOME);
  };

  const isMoreRouteActive = MOBILE_MORE_ITEMS.some((item) =>
    location.pathname.startsWith(item.to),
  );

  return (
    <div className="flex min-h-screen bg-canvas text-ink">
      {/* Keyboard Skip Link */}
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-brand focus:px-3 focus:py-2 focus:text-xs focus:font-semibold focus:text-brand-foreground"
      >
        Skip to main content
      </a>

      {/* Desktop Four-Pillar Collapsible Navigation Rail */}
      <aside
        aria-label="Primary sidebar"
        className={cn(
          "hidden shrink-0 flex-col border-r border-line bg-surface transition-[width] duration-200 lg:flex",
          sidebarCollapsed ? "w-[72px]" : "w-64",
        )}
      >
        {/* Brand Header & Collapse Control */}
        <div
          className={cn(
            "flex h-16 items-center border-b border-line",
            sidebarCollapsed ? "justify-center px-2" : "justify-between px-4",
          )}
        >
          <Link
            to={ROUTES.HOME}
            title={env.appName}
            className="flex items-center gap-2.5 text-ink focus:outline-none focus-visible:ring-2 focus-visible:ring-brand rounded-lg"
          >
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-brand text-brand-foreground shadow-sm">
              <TrendingUp className="h-5 w-5" aria-hidden="true" />
            </span>
            {!sidebarCollapsed && (
              <div className="flex flex-col leading-tight">
                <span className="text-base font-bold tracking-tight">{env.appName}</span>
                <span className="text-[11px] font-medium text-ink-muted">India · US Markets</span>
              </div>
            )}
          </Link>

          {!sidebarCollapsed && (
            <button
              type="button"
              onClick={toggleSidebar}
              aria-expanded={!sidebarCollapsed}
              aria-label="Collapse navigation sidebar"
              title="Collapse sidebar"
              className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-line bg-surface-muted text-ink-muted hover:text-ink"
            >
              <PanelLeftClose className="h-4 w-4" aria-hidden="true" />
            </button>
          )}
        </div>

        {sidebarCollapsed && (
          <div className="flex justify-center border-b border-line py-2">
            <button
              type="button"
              onClick={toggleSidebar}
              aria-expanded={!sidebarCollapsed}
              aria-label="Expand navigation sidebar"
              title="Expand sidebar"
              className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-line bg-surface-muted text-ink-muted hover:text-ink"
            >
              <PanelLeftOpen className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        )}

        {/* Four-Pillar Grouped Navigation */}
        <nav aria-label="Main navigation" className="flex-1 space-y-4 overflow-y-auto p-3">
          {DESKTOP_NAV_PILLARS.map((pillar) => {
            const visibleItems = pillar.items.filter(
              (item) => !item.requiresAuth || isAuthenticated,
            );
            if (visibleItems.length === 0 && pillar.id !== "account") {
              return null;
            }

            return (
              <div key={pillar.id} className="space-y-1">
                {!sidebarCollapsed ? (
                  <p className="px-3 pb-1 text-[10px] font-semibold uppercase tracking-wider text-ink-muted">
                    {pillar.label}
                  </p>
                ) : (
                  <div className="mx-2 my-1 border-t border-line first:hidden" aria-hidden="true" />
                )}

                {visibleItems.map(({ id, to, label, icon: Icon, end }) => (
                  <NavLink
                    key={id}
                    to={to}
                    end={end}
                    title={sidebarCollapsed ? label : undefined}
                    className={({ isActive }) =>
                      cn(
                        "flex items-center rounded-lg text-sm font-medium transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-brand",
                        sidebarCollapsed ? "justify-center px-2 py-2.5" : "gap-2.5 px-3 py-2",
                        isActive
                          ? "bg-brand/12 text-brand"
                          : "text-ink-muted hover:bg-surface-muted hover:text-ink",
                      )
                    }
                  >
                    <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                    <span className={sidebarCollapsed ? "sr-only" : "truncate"}>{label}</span>
                  </NavLink>
                ))}

                {/* Guest auth shortcuts cleanly nested under the Account pillar */}
                {pillar.id === "account" && !isAuthenticated && !sidebarCollapsed && (
                  <div className="flex flex-col gap-2 px-1 pt-1">
                    <Link
                      to={ROUTES.LOGIN}
                      className="rounded-lg border border-line bg-surface-muted px-3 py-2 text-center text-xs font-semibold text-ink hover:bg-line/40"
                    >
                      Sign in
                    </Link>
                    <Link
                      to={ROUTES.REGISTER}
                      className="rounded-lg bg-brand px-3 py-2 text-center text-xs font-semibold text-brand-foreground hover:opacity-90"
                    >
                      Create account
                    </Link>
                  </div>
                )}
              </div>
            );
          })}
        </nav>

        {/* Footer Currency Badges & Authenticated Account Summary */}
        <div className={cn("space-y-3 border-t border-line", sidebarCollapsed ? "p-2.5" : "p-4")}>
          {!sidebarCollapsed && (
            <div className="flex flex-wrap gap-1.5">
              <Badge variant="neutral">IN · INR ₹</Badge>
              <Badge variant="neutral">US · USD $</Badge>
            </div>
          )}

          {isAuthenticated && user && (
            sidebarCollapsed ? (
              <button
                type="button"
                onClick={handleLogout}
                title={`Sign out (${user.full_name})`}
                aria-label="Sign out"
                className="flex w-full items-center justify-center rounded-lg border border-line bg-surface-muted p-2 text-ink-muted hover:text-ink"
              >
                <LogOut className="h-4 w-4" aria-hidden="true" />
              </button>
            ) : (
              <div className="space-y-2 rounded-xl border border-line bg-surface-muted/60 p-3">
                <p className="truncate text-xs font-semibold text-ink">{user.full_name}</p>
                <p className="truncate text-[11px] text-ink-muted">{user.email}</p>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-line bg-surface px-2.5 py-1.5 text-xs font-semibold text-ink-muted hover:text-ink"
                >
                  <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                  Sign out
                </button>
              </div>
            )
          )}
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Persistent simulation & data-provenance transparency banner */}
        <div className="border-b border-line bg-surface-muted/80 px-4 py-1.5 text-center text-xs text-ink-muted">
          <span className="font-medium text-ink">
            TRADEWISE Educational &amp; Paper Trading Platform
          </span>
          <span className="mx-2 hidden sm:inline">•</span>
          <span className="block sm:inline">{topBannerSummary}</span>
        </div>

        {isOffline && (
          <div
            role="status"
            className="flex items-center justify-center gap-2 border-b border-amber-500/30 bg-amber-500/15 px-4 py-1.5 text-xs font-medium text-amber-500"
          >
            <WifiOff className="h-3.5 w-3.5" aria-hidden="true" />
            <span>
              You are offline. Cached Trading Academy lessons remain available; live quotes and
              simulated trading require connectivity.
            </span>
          </div>
        )}

        {/* Global Top Utility Bar */}
        <header className="sticky top-0 z-30 border-b border-line bg-surface/95 backdrop-blur">
          <div className="flex h-14 items-center justify-between gap-2 px-4 sm:h-16 sm:gap-3 sm:px-6 lg:px-8">
            {/* Mobile Brand Mark */}
            <div className="flex items-center gap-2 lg:hidden">
              <Link to={ROUTES.HOME} className="flex items-center gap-2 text-ink">
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand text-brand-foreground">
                  <TrendingUp className="h-4 w-4" aria-hidden="true" />
                </span>
                <span className="text-sm font-bold tracking-tight">{env.appName}</span>
              </Link>
            </div>

            {/* Global Command Palette Trigger (Desktop & Tablet) */}
            <div className="hidden min-w-0 flex-1 items-center gap-3 md:flex">
              <button
                type="button"
                onClick={openCommandPalette}
                aria-label="Open command palette"
                className="flex w-full max-w-sm items-center justify-between gap-2 rounded-xl border border-line bg-surface-muted/70 px-3 py-1.5 text-xs text-ink-muted transition-colors hover:border-brand/40 hover:text-ink"
              >
                <span className="inline-flex min-w-0 items-center gap-2 truncate">
                  <Search className="h-3.5 w-3.5 shrink-0 text-brand" aria-hidden="true" />
                  <span className="truncate">Search destinations, markets, symbols…</span>
                </span>
                <kbd className="shrink-0 rounded border border-line bg-surface px-1.5 py-0.5 font-mono text-[10px] font-semibold text-ink">
                  ⌘K
                </kbd>
              </button>

              <Link
                to={ROUTES.MARKETS}
                className="hidden items-center gap-2 text-xs text-ink-muted xl:inline-flex"
              >
                <Badge variant={topBadgeVariant}>{topBadgeLabel}</Badge>
                <span>IN (INR) · US (USD)</span>
              </Link>
            </div>

            {/* Right Utility Controls */}
            <div className="flex items-center gap-1.5 sm:gap-2.5">
              {/* Mobile Search / Command Palette Trigger */}
              <button
                type="button"
                onClick={openCommandPalette}
                aria-label="Search TRADEWISE"
                className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-line bg-surface text-ink-muted hover:text-ink md:hidden"
              >
                <Search className="h-4 w-4" aria-hidden="true" />
              </button>

              {/* Density Mode Switcher */}
              <button
                type="button"
                onClick={toggleDensity}
                aria-label={`Switch workspace density (currently ${density})`}
                title={`Density: ${density === "comfortable" ? "Comfortable" : "Compact"}`}
                className="hidden h-9 items-center gap-1.5 rounded-lg border border-line bg-surface px-2.5 text-xs font-medium text-ink-muted hover:text-ink sm:inline-flex"
              >
                <SlidersHorizontal className="h-3.5 w-3.5" aria-hidden="true" />
                <span className="hidden xl:inline">
                  {density === "comfortable" ? "Comfortable" : "Compact"}
                </span>
              </button>

              {installPromptEvent && (
                <button
                  type="button"
                  onClick={() => {
                    void installPromptEvent.prompt().finally(() => setInstallPromptEvent(null));
                  }}
                  aria-label="Install TRADEWISE app"
                  className="hidden h-9 items-center gap-1.5 rounded-lg border border-brand/40 bg-brand/10 px-2.5 text-xs font-semibold text-brand hover:bg-brand/20 sm:inline-flex"
                >
                  <Download className="h-3.5 w-3.5" aria-hidden="true" />
                  <span className="hidden xl:inline">Install App</span>
                </button>
              )}

              <button
                type="button"
                onClick={() => setCopilotOpen(true)}
                aria-label="Open AI Research Copilot"
                title="Ask TRADEWISE AI Copilot"
                className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-brand/40 bg-brand/10 px-2.5 text-xs font-semibold text-brand hover:bg-brand/20"
              >
                <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                <span className="hidden sm:inline">Ask AI</span>
              </button>

              {isAuthenticated && (
                <Link
                  to={ROUTES.ALERTS}
                  aria-label={`Smart alerts (${unreadAlerts} unread)`}
                  title="Smart Alerts & Notifications"
                  className="relative inline-flex h-9 w-9 items-center justify-center rounded-lg border border-line bg-surface text-ink-muted hover:border-brand/50 hover:text-ink"
                >
                  <Bell className="h-4 w-4" aria-hidden="true" />
                  {unreadAlerts > 0 && (
                    <span className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-brand px-1 font-mono text-[10px] font-bold text-brand-foreground">
                      {unreadAlerts > 9 ? "9+" : unreadAlerts}
                    </span>
                  )}
                </Link>
              )}

              <ThemeToggle />
            </div>
          </div>
        </header>

        <main
          id="main-content"
          tabIndex={-1}
          className={cn(
            "mx-auto w-full max-w-7xl flex-1 px-4 pb-24 pt-5 focus:outline-none sm:px-6 lg:px-8 lg:pb-8",
            density === "compact" ? "py-4" : "py-6",
          )}
        >
          <Outlet />
        </main>

        <footer className="border-t border-line bg-surface pb-20 pt-5 lg:pb-5">
          <div className="mx-auto flex max-w-7xl flex-col items-start justify-between gap-2 px-4 text-xs text-ink-muted sm:flex-row sm:items-center sm:px-6 lg:px-8">
            <p>
              <span className="font-semibold text-ink">{env.appName}</span> — Trading Education,
              Market Analysis, Risk Sizing &amp; Paper Trading
            </p>
            <p>
              Educational demonstration only. Historical sample data is never represented as live
              market prices.
            </p>
          </div>
        </footer>
      </div>

      {/* Five-Tab Mobile Bottom Navigation Bar (< 1024px) */}
      <nav
        aria-label="Mobile bottom navigation"
        className="fixed inset-x-0 bottom-0 z-40 border-t border-line bg-surface/95 backdrop-blur lg:hidden"
        style={{ paddingBottom: "env(safe-area-inset-bottom, 0px)" }}
      >
        <div className="grid h-16 grid-cols-5 items-center">
          {MOBILE_BOTTOM_TABS.map(({ id, label, ariaLabel, to, icon: Icon, exact, matchPrefixes }) => {
            const isTabActive = exact
              ? location.pathname === to
              : matchPrefixes.some((prefix) => location.pathname.startsWith(prefix));
            return (
              <NavLink
                key={id}
                to={to}
                end={exact}
                aria-label={ariaLabel}
                className={cn(
                  "flex flex-col items-center justify-center gap-1 py-1.5 text-[11px] font-medium transition-colors",
                  isTabActive ? "text-brand" : "text-ink-muted hover:text-ink",
                )}
              >
                <Icon className="h-5 w-5" aria-hidden="true" />
                <span>{label}</span>
              </NavLink>
            );
          })}

          <button
            type="button"
            onClick={() => setMoreSheetOpen((prev) => !prev)}
            aria-expanded={moreSheetOpen}
            aria-label="More destinations"
            className={cn(
              "flex flex-col items-center justify-center gap-1 py-1.5 text-[11px] font-medium transition-colors",
              moreSheetOpen || isMoreRouteActive
                ? "text-brand"
                : "text-ink-muted hover:text-ink",
            )}
          >
            <LayoutGrid className="h-5 w-5" aria-hidden="true" />
            <span>More</span>
          </button>
        </div>
      </nav>

      {/* Mobile "More" Bottom Sheet Drawer */}
      {moreSheetOpen && (
        <div className="fixed inset-0 z-50 flex items-end lg:hidden" role="presentation">
          <button
            type="button"
            aria-label="Close more menu"
            onClick={() => setMoreSheetOpen(false)}
            className="fixed inset-0 bg-slate-950/60 backdrop-blur-[1px]"
          />
          <div
            role="dialog"
            aria-modal="true"
            aria-label="More TRADEWISE destinations"
            className="relative z-10 w-full rounded-t-2xl border-t border-line bg-surface p-5 shadow-2xl"
            style={{ paddingBottom: "calc(1.25rem + env(safe-area-inset-bottom, 0px))" }}
          >
            <div className="mb-4 flex items-center justify-between">
              <div>
                <p className="text-sm font-bold text-ink">More Workspaces &amp; Account</p>
                <p className="text-xs text-ink-muted">
                  All Strategy, Risk, Learning &amp; Account destinations
                </p>
              </div>
              <button
                type="button"
                onClick={() => setMoreSheetOpen(false)}
                aria-label="Close more destinations"
                className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-line bg-surface-muted text-ink-muted hover:text-ink"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>

            <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2">
              {MOBILE_MORE_ITEMS.filter((item) => !item.requiresAuth || isAuthenticated).map(
                ({ id, to, label, description, icon: Icon }) => (
                  <NavLink
                    key={id}
                    to={to}
                    onClick={() => setMoreSheetOpen(false)}
                    className={({ isActive }) =>
                      cn(
                        "flex items-center gap-3 rounded-xl border p-3 transition-colors",
                        isActive
                          ? "border-brand/40 bg-brand/10 text-brand"
                          : "border-line bg-surface-muted/40 text-ink hover:bg-surface-muted",
                      )
                    }
                  >
                    <Icon className="h-4 w-4 shrink-0 text-brand" aria-hidden="true" />
                    <div className="min-w-0">
                      <p className="truncate text-sm font-semibold">{label}</p>
                      <p className="truncate text-xs text-ink-muted">{description}</p>
                    </div>
                  </NavLink>
                ),
              )}

              <button
                type="button"
                onClick={() => {
                  setMoreSheetOpen(false);
                  openCommandPalette();
                }}
                className="flex items-center gap-3 rounded-xl border border-line bg-surface-muted/40 p-3 text-left text-ink hover:bg-surface-muted"
              >
                <Search className="h-4 w-4 shrink-0 text-brand" aria-hidden="true" />
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold">Command Search</p>
                  <p className="truncate text-xs text-ink-muted">Jump to pages or symbols</p>
                </div>
              </button>
            </div>

            <div className="mt-4 border-t border-line pt-4">
              {isAuthenticated && user ? (
                <div className="flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <p className="truncate text-xs font-semibold text-ink">{user.full_name}</p>
                    <p className="truncate text-[11px] text-ink-muted">{user.email}</p>
                  </div>
                  <button
                    type="button"
                    onClick={handleLogout}
                    className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-line bg-surface-muted px-3 py-2 text-xs font-semibold text-ink hover:bg-line/40"
                  >
                    <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                    Sign out
                  </button>
                </div>
              ) : (
                <div className="flex gap-2">
                  <Link
                    to={ROUTES.LOGIN}
                    onClick={() => setMoreSheetOpen(false)}
                    className="flex-1 rounded-lg border border-line px-3 py-2 text-center text-sm font-semibold text-ink"
                  >
                    Sign in
                  </Link>
                  <Link
                    to={ROUTES.REGISTER}
                    onClick={() => setMoreSheetOpen(false)}
                    className="flex-1 rounded-lg bg-brand px-3 py-2 text-center text-sm font-semibold text-brand-foreground"
                  >
                    Create account
                  </Link>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Global Keyboard-Accessible Command Palette (Cmd+K / Ctrl+K) */}
      <CommandPalette />

      {/* Contextual AI Research Copilot Slide-Over Drawer */}
      <AICopilotDrawer
        open={copilotOpen}
        onClose={() => setCopilotOpen(false)}
      />
    </div>
  );
}
