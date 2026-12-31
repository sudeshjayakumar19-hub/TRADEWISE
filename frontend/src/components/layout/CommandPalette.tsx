import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  CandlestickChart,
  Globe2,
  LogIn,
  Moon,
  PanelLeft,
  Search,
  SlidersHorizontal,
  Sun,
  UserPlus,
  X,
  type LucideIcon,
} from "lucide-react";
import { useLocation, useNavigate } from "react-router-dom";
import { DESKTOP_NAV_PILLARS } from "@/config/navigation";
import { buildStockWorkstationPath, ROUTES } from "@/config/routes";
import { useAuth } from "@/context/AuthContext";
import { useTheme } from "@/context/ThemeContext";
import { useWorkspace } from "@/context/WorkspaceContext";
import { fetchMarketOverview } from "@/lib/api-client";
import { cn } from "@/lib/cn";
import type { InstrumentSnapshot } from "@/types/market";

interface CommandEntry {
  id: string;
  group: "Pages" | "Market Shortcuts" | "Instruments" | "Workspace";
  title: string;
  subtitle: string;
  icon: LucideIcon;
  badge?: string;
  keywords: string;
  onSelect: () => void;
}

export function CommandPalette() {
  const {
    commandPaletteOpen,
    closeCommandPalette,
    density,
    toggleDensity,
    sidebarCollapsed,
    toggleSidebar,
    setActiveMarket,
  } = useWorkspace();
  const { isAuthenticated } = useAuth();
  const { resolvedTheme, setTheme } = useTheme();
  const navigate = useNavigate();
  const location = useLocation();

  const [query, setQuery] = useState("");
  const [activeIndex, setActiveIndex] = useState(0);
  const [instruments, setInstruments] = useState<InstrumentSnapshot[]>([]);
  const [loadedInstruments, setLoadedInstruments] = useState(false);

  const inputRef = useRef<HTMLInputElement>(null);
  const dialogRef = useRef<HTMLDivElement>(null);
  const previouslyFocusedRef = useRef<HTMLElement | null>(null);
  const closeReasonRef = useRef<"dismiss" | "navigate" | "action">("dismiss");
  const prevRouteRef = useRef(`${location.pathname}${location.search}`);

  const handleDismiss = useCallback(() => {
    closeReasonRef.current = "dismiss";
    closeCommandPalette();
  }, [closeCommandPalette]);

  const executeEntry = useCallback(
    (entry: CommandEntry) => {
      const isNavigation = entry.group !== "Workspace";
      closeReasonRef.current = isNavigation ? "navigate" : "action";
      if (isNavigation) {
        // Never bounce focus back onto the "Open command palette" trigger button when navigating.
        previouslyFocusedRef.current = null;
      }
      inputRef.current?.blur();
      closeCommandPalette();
      entry.onSelect();
    },
    [closeCommandPalette],
  );

  // Ensure the palette always closes if the route changes while open
  useEffect(() => {
    const currentRoute = `${location.pathname}${location.search}`;
    if (prevRouteRef.current !== currentRoute) {
      prevRouteRef.current = currentRoute;
      if (commandPaletteOpen) {
        closeReasonRef.current = "navigate";
        previouslyFocusedRef.current = null;
        closeCommandPalette();
      }
    }
  }, [location.pathname, location.search, commandPaletteOpen, closeCommandPalette]);

  // Focus input when opened; on close, restore focus asynchronously (dismiss/action)
  // or focus #main-content (navigation) so in-flight Enter/keypress events never reactivate
  // the header's "Open command palette" button.
  useEffect(() => {
    if (commandPaletteOpen) {
      const activeEl = document.activeElement;
      if (activeEl instanceof HTMLElement && !dialogRef.current?.contains(activeEl)) {
        previouslyFocusedRef.current = activeEl;
      }
      closeReasonRef.current = "dismiss";
      setQuery("");
      setActiveIndex(0);
      const rafId = requestAnimationFrame(() => inputRef.current?.focus());
      return () => cancelAnimationFrame(rafId);
    }

    if (closeReasonRef.current === "navigate") {
      previouslyFocusedRef.current = null;
      const rafId = requestAnimationFrame(() => {
        const mainEl = document.getElementById("main-content");
        if (mainEl instanceof HTMLElement) {
          mainEl.focus({ preventScroll: true });
        }
      });
      return () => cancelAnimationFrame(rafId);
    }

    const restoreTarget = previouslyFocusedRef.current;
    previouslyFocusedRef.current = null;
    if (restoreTarget) {
      const timerId = window.setTimeout(() => {
        if (restoreTarget.isConnected) {
          restoreTarget.focus();
        }
      }, 0);
      return () => window.clearTimeout(timerId);
    }
  }, [commandPaletteOpen]);

  // Lazily fetch real available IN & US instruments once when the palette is first opened
  useEffect(() => {
    if (!commandPaletteOpen || loadedInstruments) return;
    let active = true;
    const controller = new AbortController();

    void Promise.allSettled([
      fetchMarketOverview("IN", controller.signal),
      fetchMarketOverview("US", controller.signal),
    ]).then((results) => {
      if (!active) return;
      const collected: InstrumentSnapshot[] = [];
      const seen = new Set<string>();
      for (const res of results) {
        if (res.status !== "fulfilled" || !res.value) continue;
        const all = [
          ...(res.value.indices ?? []),
          ...(res.value.exchange_sections ?? []).flatMap((sec) => sec.instruments ?? []),
        ];
        for (const inst of all) {
          if (!seen.has(inst.id)) {
            seen.add(inst.id);
            collected.push(inst);
          }
        }
      }
      setInstruments(collected);
      setLoadedInstruments(true);
    });

    return () => {
      active = false;
      controller.abort();
    };
  }, [commandPaletteOpen, loadedInstruments]);

  const entries = useMemo<CommandEntry[]>(() => {
    const list: CommandEntry[] = [];

    // 1. Page navigation from the 4 pillars
    for (const pillar of DESKTOP_NAV_PILLARS) {
      for (const item of pillar.items) {
        if (item.requiresAuth && !isAuthenticated) continue;
        list.push({
          id: `page-${item.id}`,
          group: "Pages",
          title: item.label,
          subtitle: item.description,
          icon: item.icon,
          badge: pillar.label,
          keywords: `${item.label} ${item.description} ${pillar.label} ${item.keywords.join(" ")}`,
          onSelect: () => {
            navigate(item.to);
          },
        });
      }
    }

    if (!isAuthenticated) {
      list.push(
        {
          id: "page-login",
          group: "Pages",
          title: "Sign in",
          subtitle: "Access your isolated watchlists, paper accounts & journal",
          icon: LogIn,
          badge: "Account",
          keywords: "sign in login account auth",
          onSelect: () => {
            navigate(ROUTES.LOGIN);
          },
        },
        {
          id: "page-register",
          group: "Pages",
          title: "Create account",
          subtitle: "Register a new TRADEWISE user account",
          icon: UserPlus,
          badge: "Account",
          keywords: "register signup create account",
          onSelect: () => {
            navigate(ROUTES.REGISTER);
          },
        },
      );
    }

    // 2. Market shortcuts (strict India INR & US USD separation)
    list.push(
      {
        id: "market-in",
        group: "Market Shortcuts",
        title: "India Markets (NSE / BSE · INR)",
        subtitle: "Open Indian indices, stocks & INR watchlists",
        icon: Globe2,
        badge: "IN · INR ₹",
        keywords: "india inr nse bse nifty sensex reliance tcs",
        onSelect: () => {
          setActiveMarket("IN");
          navigate(`${ROUTES.MARKETS}?market=IN`);
        },
      },
      {
        id: "market-us",
        group: "Market Shortcuts",
        title: "US Markets (NYSE / NASDAQ · USD)",
        subtitle: "Open US indices, stocks & USD watchlists",
        icon: Globe2,
        badge: "US · USD $",
        keywords: "us usa usd nyse nasdaq sp500 dow aapl msft nvda",
        onSelect: () => {
          setActiveMarket("US");
          navigate(`${ROUTES.MARKETS}?market=US`);
        },
      },
    );

    // 3. Real catalog instruments (fetched from backend overview)
    for (const inst of instruments) {
      list.push({
        id: `inst-${inst.id}`,
        group: "Instruments",
        title: `${inst.exchange}:${inst.symbol} — ${inst.name}`,
        subtitle: `${inst.market === "IN" ? "India" : "United States"} · ${inst.currency} · ${inst.sector ?? inst.asset_class}`,
        icon: CandlestickChart,
        badge: `${inst.market} · ${inst.currency}`,
        keywords: `${inst.symbol} ${inst.name} ${inst.exchange} ${inst.market} ${inst.currency} ${inst.sector ?? ""}`,
        onSelect: () => {
          setActiveMarket(inst.market);
          navigate(
            buildStockWorkstationPath(inst.symbol, {
              exchange: inst.exchange,
              market: inst.market,
            }),
          );
        },
      });
    }

    // 4. Real workspace actions
    list.push(
      {
        id: "action-theme",
        group: "Workspace",
        title: resolvedTheme === "dark" ? "Switch to Light Theme" : "Switch to Dark Theme",
        subtitle: "Toggle TRADEWISE Navy & Teal light/dark appearance",
        icon: resolvedTheme === "dark" ? Sun : Moon,
        badge: "Theme",
        keywords: "theme dark light mode appearance color",
        onSelect: () => {
          setTheme(resolvedTheme === "dark" ? "light" : "dark");
        },
      },
      {
        id: "action-density",
        group: "Workspace",
        title:
          density === "comfortable"
            ? "Switch to Compact Density"
            : "Switch to Comfortable Density",
        subtitle: "Adjust card and spacing density across workspace panels",
        icon: SlidersHorizontal,
        badge: density === "comfortable" ? "Comfortable" : "Compact",
        keywords: "density compact comfortable spacing layout",
        onSelect: () => {
          toggleDensity();
        },
      },
      {
        id: "action-sidebar",
        group: "Workspace",
        title: sidebarCollapsed ? "Expand Navigation Sidebar" : "Collapse Navigation Sidebar",
        subtitle: "Toggle desktop four-pillar navigation rail width",
        icon: PanelLeft,
        badge: "Layout",
        keywords: "sidebar rail collapse expand navigation",
        onSelect: () => {
          toggleSidebar();
        },
      },
    );

    return list;
  }, [
    isAuthenticated,
    instruments,
    resolvedTheme,
    density,
    sidebarCollapsed,
    navigate,
    setActiveMarket,
    setTheme,
    toggleDensity,
    toggleSidebar,
  ]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) {
      // Show all pages, market shortcuts, workspace actions, and top 6 instruments by default
      const nonInst = entries.filter((e) => e.group !== "Instruments");
      const topInst = entries.filter((e) => e.group === "Instruments").slice(0, 6);
      return [...nonInst.filter((e) => e.group !== "Workspace"), ...topInst, ...nonInst.filter((e) => e.group === "Workspace")];
    }
    const tokens = q.split(/\s+/).filter(Boolean);
    return entries.filter((entry) => {
      const hay = entry.keywords.toLowerCase();
      return tokens.every((tok) => hay.includes(tok));
    });
  }, [entries, query]);

  useEffect(() => {
    setActiveIndex(0);
  }, [query]);

  // Handle Escape and keyboard navigation inside the dialog
  useEffect(() => {
    if (!commandPaletteOpen) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.isComposing) return;
      if (event.key === "Escape") {
        event.preventDefault();
        event.stopPropagation();
        handleDismiss();
        return;
      }
      if (filtered.length === 0) return;

      if (event.key === "ArrowDown") {
        event.preventDefault();
        setActiveIndex((prev) => (prev + 1) % filtered.length);
      } else if (event.key === "ArrowUp") {
        event.preventDefault();
        setActiveIndex((prev) => (prev - 1 + filtered.length) % filtered.length);
      } else if (event.key === "Home") {
        event.preventDefault();
        setActiveIndex(0);
      } else if (event.key === "End") {
        event.preventDefault();
        setActiveIndex(filtered.length - 1);
      } else if (event.key === "Enter") {
        if (event.repeat) return;
        event.preventDefault();
        event.stopPropagation();
        const safeIndex = Math.min(activeIndex, filtered.length - 1);
        const chosen = filtered[safeIndex];
        if (chosen) executeEntry(chosen);
      }
    };
    window.addEventListener("keydown", onKeyDown, true);
    return () => window.removeEventListener("keydown", onKeyDown, true);
  }, [commandPaletteOpen, filtered, activeIndex, handleDismiss, executeEntry]);

  if (!commandPaletteOpen) {
    return null;
  }

  // Group filtered entries while preserving flat index for keyboard highlight
  const groupOrder: CommandEntry["group"][] = [
    "Pages",
    "Market Shortcuts",
    "Instruments",
    "Workspace",
  ];
  const indexedEntries = filtered.map((entry, idx) => ({ entry, idx }));

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center px-4 pt-[10vh] sm:pt-[14vh]"
      role="presentation"
    >
      {/* Backdrop */}
      <button
        type="button"
        aria-label="Close command palette"
        onClick={handleDismiss}
        className="fixed inset-0 bg-slate-950/60 backdrop-blur-[2px]"
      />

      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-label="Global command palette"
        className="relative z-10 flex max-h-[75vh] w-full max-w-xl flex-col overflow-hidden rounded-2xl border border-line bg-surface shadow-2xl"
      >
        {/* Search Header */}
        <div className="flex items-center gap-2.5 border-b border-line px-4 py-3">
          <Search className="h-4 w-4 shrink-0 text-brand" aria-hidden="true" />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search pages, India/US markets, symbols, or workspace actions…"
            aria-label="Search TRADEWISE destinations"
            aria-controls="command-palette-listbox"
            aria-activedescendant={
              filtered[activeIndex] ? `cmd-opt-${filtered[activeIndex].id}` : undefined
            }
            role="combobox"
            aria-expanded="true"
            aria-autocomplete="list"
            className="w-full bg-transparent text-sm text-ink placeholder:text-ink-muted focus:outline-none"
          />
          <button
            type="button"
            onClick={handleDismiss}
            aria-label="Close command palette"
            className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-md border border-line bg-surface-muted text-ink-muted hover:text-ink"
          >
            <X className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>

        {/* Results List */}
        <div
          id="command-palette-listbox"
          role="listbox"
          aria-label="Command palette results"
          className="flex-1 overflow-y-auto p-2"
        >
          {filtered.length === 0 ? (
            <div className="px-4 py-10 text-center text-sm text-ink-muted">
              No matching TRADEWISE destinations for <span className="font-semibold text-ink">“{query}”</span>.
            </div>
          ) : (
            groupOrder.map((groupName) => {
              const itemsInGroup = indexedEntries.filter((x) => x.entry.group === groupName);
              if (itemsInGroup.length === 0) return null;
              return (
                <div key={groupName} className="mb-2 last:mb-0">
                  <p className="px-3 py-1.5 text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                    {groupName}
                  </p>
                  <div className="space-y-0.5">
                    {itemsInGroup.map(({ entry, idx }) => {
                      const Icon = entry.icon;
                      const isActive = idx === activeIndex;
                      return (
                        <button
                          key={entry.id}
                          id={`cmd-opt-${entry.id}`}
                          type="button"
                          role="option"
                          aria-selected={isActive}
                          onMouseEnter={() => setActiveIndex(idx)}
                          onClick={() => executeEntry(entry)}
                          className={cn(
                            "flex w-full items-center justify-between gap-3 rounded-xl px-3 py-2.5 text-left transition-colors",
                            isActive
                              ? "bg-brand/12 text-ink"
                              : "text-ink-muted hover:bg-surface-muted hover:text-ink",
                          )}
                        >
                          <div className="flex min-w-0 items-center gap-3">
                            <span
                              className={cn(
                                "flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border",
                                isActive
                                  ? "border-brand/30 bg-brand/15 text-brand"
                                  : "border-line bg-surface-muted text-ink-muted",
                              )}
                            >
                              <Icon className="h-4 w-4" aria-hidden="true" />
                            </span>
                            <div className="min-w-0">
                              <p className="truncate text-sm font-medium text-ink">{entry.title}</p>
                              <p className="truncate text-xs text-ink-muted">{entry.subtitle}</p>
                            </div>
                          </div>
                          {entry.badge && (
                            <span className="shrink-0 rounded-full border border-line bg-surface-muted px-2 py-0.5 font-mono text-[10px] font-medium text-ink-muted">
                              {entry.badge}
                            </span>
                          )}
                        </button>
                      );
                    })}
                  </div>
                </div>
              );
            })
          )}
        </div>

        {/* Keyboard Footer */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line bg-surface-muted/60 px-4 py-2 text-[11px] text-ink-muted">
          <div className="flex items-center gap-3">
            <span>
              <kbd className="rounded border border-line bg-surface px-1.5 py-0.5 font-mono text-[10px] text-ink">
                ↑↓
              </kbd>{" "}
              Navigate
            </span>
            <span>
              <kbd className="rounded border border-line bg-surface px-1.5 py-0.5 font-mono text-[10px] text-ink">
                ↵
              </kbd>{" "}
              Open
            </span>
            <span>
              <kbd className="rounded border border-line bg-surface px-1.5 py-0.5 font-mono text-[10px] text-ink">
                Esc
              </kbd>{" "}
              Close
            </span>
          </div>
          <span>TRADEWISE Navigation</span>
        </div>
      </div>
    </div>
  );
}
