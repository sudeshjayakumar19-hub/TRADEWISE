import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import type { MarketCode } from "@/config/markets";

export type DensityMode = "comfortable" | "compact";

interface WorkspaceContextValue {
  sidebarCollapsed: boolean;
  setSidebarCollapsed: (collapsed: boolean) => void;
  toggleSidebar: () => void;
  density: DensityMode;
  setDensity: (density: DensityMode) => void;
  toggleDensity: () => void;
  activeMarket: MarketCode;
  setActiveMarket: (market: MarketCode) => void;
  commandPaletteOpen: boolean;
  openCommandPalette: () => void;
  closeCommandPalette: () => void;
  toggleCommandPalette: () => void;
}

const SIDEBAR_STORAGE_KEY = "tradewise-sidebar-collapsed";
const DENSITY_STORAGE_KEY = "tradewise-density";
const MARKET_STORAGE_KEY = "tradewise-active-market";

function readStoredBoolean(key: string, fallback: boolean): boolean {
  try {
    const raw = localStorage.getItem(key);
    if (raw === "true") return true;
    if (raw === "false") return false;
  } catch {
    // Ignore storage access errors in restricted browsing contexts.
  }
  return fallback;
}

function readStoredDensity(): DensityMode {
  try {
    const raw = localStorage.getItem(DENSITY_STORAGE_KEY);
    if (raw === "compact" || raw === "comfortable") {
      return raw;
    }
  } catch {
    // Ignore storage access errors.
  }
  return "comfortable";
}

function readStoredMarket(): MarketCode {
  try {
    const raw = localStorage.getItem(MARKET_STORAGE_KEY);
    if (raw === "IN" || raw === "US") {
      return raw;
    }
  } catch {
    // Ignore storage access errors.
  }
  return "IN";
}

const WorkspaceContext = createContext<WorkspaceContextValue | null>(null);

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const [sidebarCollapsed, setSidebarCollapsedState] = useState<boolean>(() =>
    readStoredBoolean(SIDEBAR_STORAGE_KEY, false),
  );
  const [density, setDensityState] = useState<DensityMode>(() => readStoredDensity());
  const [activeMarket, setActiveMarketState] = useState<MarketCode>(() => readStoredMarket());
  const [commandPaletteOpen, setCommandPaletteOpen] = useState(false);

  const setSidebarCollapsed = useCallback((collapsed: boolean) => {
    setSidebarCollapsedState(collapsed);
    try {
      localStorage.setItem(SIDEBAR_STORAGE_KEY, String(collapsed));
    } catch {
      // Ignore storage write errors.
    }
  }, []);

  const toggleSidebar = useCallback(() => {
    setSidebarCollapsedState((prev) => {
      const next = !prev;
      try {
        localStorage.setItem(SIDEBAR_STORAGE_KEY, String(next));
      } catch {
        // Ignore storage write errors.
      }
      return next;
    });
  }, []);

  const setDensity = useCallback((next: DensityMode) => {
    setDensityState(next);
    try {
      localStorage.setItem(DENSITY_STORAGE_KEY, next);
    } catch {
      // Ignore storage write errors.
    }
  }, []);

  const toggleDensity = useCallback(() => {
    setDensityState((prev) => {
      const next: DensityMode = prev === "comfortable" ? "compact" : "comfortable";
      try {
        localStorage.setItem(DENSITY_STORAGE_KEY, next);
      } catch {
        // Ignore storage write errors.
      }
      return next;
    });
  }, []);

  const setActiveMarket = useCallback((market: MarketCode) => {
    setActiveMarketState(market);
    try {
      localStorage.setItem(MARKET_STORAGE_KEY, market);
    } catch {
      // Ignore storage write errors.
    }
  }, []);

  const openCommandPalette = useCallback(() => setCommandPaletteOpen(true), []);
  const closeCommandPalette = useCallback(() => setCommandPaletteOpen(false), []);
  const toggleCommandPalette = useCallback(
    () => setCommandPaletteOpen((prev) => !prev),
    [],
  );

  // Sync density attribute on <html>
  useEffect(() => {
    document.documentElement.dataset.density = density;
  }, [density]);

  // Global Cmd+K / Ctrl+K shortcut to toggle Command Palette
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setCommandPaletteOpen((prev) => !prev);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const value = useMemo<WorkspaceContextValue>(
    () => ({
      sidebarCollapsed,
      setSidebarCollapsed,
      toggleSidebar,
      density,
      setDensity,
      toggleDensity,
      activeMarket,
      setActiveMarket,
      commandPaletteOpen,
      openCommandPalette,
      closeCommandPalette,
      toggleCommandPalette,
    }),
    [
      sidebarCollapsed,
      setSidebarCollapsed,
      toggleSidebar,
      density,
      setDensity,
      toggleDensity,
      activeMarket,
      setActiveMarket,
      commandPaletteOpen,
      openCommandPalette,
      closeCommandPalette,
      toggleCommandPalette,
    ],
  );

  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>;
}

const FALLBACK_WORKSPACE: WorkspaceContextValue = {
  sidebarCollapsed: false,
  setSidebarCollapsed: () => {},
  toggleSidebar: () => {},
  density: "comfortable",
  setDensity: () => {},
  toggleDensity: () => {},
  activeMarket: "IN",
  setActiveMarket: () => {},
  commandPaletteOpen: false,
  openCommandPalette: () => {},
  closeCommandPalette: () => {},
  toggleCommandPalette: () => {},
};

// eslint-disable-next-line react-refresh/only-export-components
export function useWorkspace(): WorkspaceContextValue {
  return useContext(WorkspaceContext) ?? FALLBACK_WORKSPACE;
}
