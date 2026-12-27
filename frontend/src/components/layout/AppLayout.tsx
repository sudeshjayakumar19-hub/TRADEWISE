import { useState } from "react";
import {
  BookOpen,
  Calculator,
  CandlestickChart,
  FlaskConical,
  LayoutDashboard,
  LogOut,
  Menu,
  NotebookPen,
  Settings,
  TrendingUp,
  Wallet,
  X,
} from "lucide-react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import { env } from "@/config/env";
import { ROUTES } from "@/config/routes";
import { useAuth } from "@/context/AuthContext";
import { cn } from "@/lib/cn";
import { ThemeToggle } from "@/components/layout/ThemeToggle";
import { Badge } from "@/components/ui/Badge";

const NAV_ITEMS = [
  { to: ROUTES.HOME, label: "Overview", icon: LayoutDashboard, end: true },
  { to: ROUTES.MARKETS, label: "Markets", icon: CandlestickChart, end: false },
  { to: ROUTES.PAPER_TRADING, label: "Paper Trading", icon: Wallet, end: false },
  { to: ROUTES.RISK_CALCULATOR, label: "Risk Calculator", icon: Calculator, end: false },
  { to: ROUTES.JOURNAL, label: "Trading Journal", icon: NotebookPen, end: false },
  { to: ROUTES.BACKTEST, label: "Backtesting", icon: FlaskConical, end: false },
  { to: ROUTES.EDUCATION, label: "Education", icon: BookOpen, end: false },
] as const;

export function AppLayout() {
  const { user, isAuthenticated, logout } = useAuth();
  const navigate = useNavigate();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const handleLogout = async () => {
    await logout();
    setMobileMenuOpen(false);
    navigate(ROUTES.HOME);
  };

  return (
    <div className="flex min-h-screen bg-canvas text-ink">
      {/* Desktop Sidebar Navigation */}
      <aside className="hidden w-60 shrink-0 flex-col border-r border-line bg-surface lg:flex">
        <div className="flex h-16 items-center border-b border-line px-5">
          <Link
            to={ROUTES.HOME}
            className="flex items-center gap-2.5 text-ink focus:outline-none focus-visible:ring-2 focus-visible:ring-brand"
          >
            <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand text-brand-foreground shadow-sm">
              <TrendingUp className="h-5 w-5" aria-hidden="true" />
            </span>
            <div className="flex flex-col leading-tight">
              <span className="text-base font-bold tracking-tight">{env.appName}</span>
              <span className="text-[11px] font-medium text-ink-muted">India · US Markets</span>
            </div>
          </Link>
        </div>

        <nav aria-label="Main navigation" className="flex-1 space-y-1 p-3">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                  isActive
                    ? "bg-brand/12 text-brand"
                    : "text-ink-muted hover:bg-surface-muted hover:text-ink",
                )
              }
            >
              <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
              {label}
            </NavLink>
          ))}

          {isAuthenticated && (
            <NavLink
              to={ROUTES.SETTINGS}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                  isActive
                    ? "bg-brand/12 text-brand"
                    : "text-ink-muted hover:bg-surface-muted hover:text-ink",
                )
              }
            >
              <Settings className="h-4 w-4 shrink-0" aria-hidden="true" />
              Profile &amp; Settings
            </NavLink>
          )}
        </nav>

        <div className="space-y-3 border-t border-line p-4">
          <div className="flex flex-wrap gap-1.5">
            <Badge variant="neutral">IN · INR ₹</Badge>
            <Badge variant="neutral">US · USD $</Badge>
          </div>
          {isAuthenticated && user ? (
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
          ) : (
            <div className="flex flex-col gap-2">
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
      </aside>

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Persistent Phase 1 simulation & historical sample transparency banner */}
        <div className="border-b border-line bg-surface-muted/80 px-4 py-1.5 text-center text-xs text-ink-muted">
          <span className="font-medium text-ink">
            TRADEWISE Educational &amp; Paper Trading Platform
          </span>
          <span className="mx-2 hidden sm:inline">•</span>
          <span className="block sm:inline">
            Historical sample data only. No live exchange prices or real-money execution.
          </span>
        </div>

        {/* Sticky Top Header */}
        <header className="sticky top-0 z-30 border-b border-line bg-surface/95 backdrop-blur">
          <div className="flex h-16 items-center justify-between gap-3 px-4 sm:px-6 lg:px-8">
            <div className="flex items-center gap-3 lg:hidden">
              <Link to={ROUTES.HOME} className="flex items-center gap-2 text-ink">
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand text-brand-foreground">
                  <TrendingUp className="h-4 w-4" aria-hidden="true" />
                </span>
                <span className="text-sm font-bold tracking-tight">{env.appName}</span>
              </Link>
            </div>

            <div className="hidden items-center gap-2 text-xs text-ink-muted lg:flex">
              <Badge variant="warning">Sample Historical Data</Badge>
              <span>India (NSE/BSE · INR) &amp; US (NYSE/NASDAQ · USD)</span>
            </div>

            <div className="flex items-center gap-2 sm:gap-3">
              <ThemeToggle />

              <button
                type="button"
                onClick={() => setMobileMenuOpen((prev) => !prev)}
                aria-expanded={mobileMenuOpen}
                aria-label="Toggle navigation menu"
                className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-line bg-surface text-ink-muted hover:text-ink lg:hidden"
              >
                {mobileMenuOpen ? (
                  <X className="h-5 w-5" aria-hidden="true" />
                ) : (
                  <Menu className="h-5 w-5" aria-hidden="true" />
                )}
              </button>
            </div>
          </div>

          {/* Mobile Collapsible Navigation */}
          {mobileMenuOpen && (
            <nav
              aria-label="Mobile navigation"
              className="border-t border-line bg-surface px-4 py-3 lg:hidden"
            >
              <div className="flex flex-col gap-1">
                {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
                  <NavLink
                    key={to}
                    to={to}
                    end={end}
                    onClick={() => setMobileMenuOpen(false)}
                    className={({ isActive }) =>
                      cn(
                        "flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                        isActive
                          ? "bg-brand/10 text-brand"
                          : "text-ink-muted hover:bg-surface-muted hover:text-ink",
                      )
                    }
                  >
                    <Icon className="h-4 w-4" aria-hidden="true" />
                    {label}
                  </NavLink>
                ))}
              </div>

              <div className="mt-3 flex flex-col gap-2 border-t border-line pt-3">
                {isAuthenticated && user ? (
                  <>
                    <Link
                      to={ROUTES.SETTINGS}
                      onClick={() => setMobileMenuOpen(false)}
                      className="rounded-lg border border-line bg-surface-muted px-3 py-2 text-sm font-semibold text-ink"
                    >
                      Profile &amp; Settings ({user.full_name})
                    </Link>
                    <button
                      type="button"
                      onClick={handleLogout}
                      className="rounded-lg border border-line px-3 py-2 text-left text-sm font-semibold text-ink-muted hover:text-ink"
                    >
                      Sign out
                    </button>
                  </>
                ) : (
                  <div className="flex gap-2">
                    <Link
                      to={ROUTES.LOGIN}
                      onClick={() => setMobileMenuOpen(false)}
                      className="flex-1 rounded-lg border border-line px-3 py-2 text-center text-sm font-semibold text-ink"
                    >
                      Sign in
                    </Link>
                    <Link
                      to={ROUTES.REGISTER}
                      onClick={() => setMobileMenuOpen(false)}
                      className="flex-1 rounded-lg bg-brand px-3 py-2 text-center text-sm font-semibold text-brand-foreground"
                    >
                      Create account
                    </Link>
                  </div>
                )}
              </div>
            </nav>
          )}
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <Outlet />
        </main>

        <footer className="border-t border-line bg-surface py-5">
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
    </div>
  );
}
