import { ColorType, CrosshairMode, type DeepPartial, type ChartOptions } from "lightweight-charts";
import type { ResolvedTheme } from "@/context/ThemeContext";

export interface ChartPalette {
  options: DeepPartial<ChartOptions>;
  upColor: string;
  downColor: string;
  lineColor: string;
  volumeUp: string;
  volumeDown: string;
  smaColor: string;
  emaColor: string;
  bbUpperColor: string;
  bbMiddleColor: string;
  bbLowerColor: string;
  vwapColor: string;
  rsiColor: string;
  macdColor: string;
  signalColor: string;
}

export const CHART_PALETTES: Record<ResolvedTheme, ChartPalette> = {
  light: {
    options: {
      layout: {
        background: { type: ColorType.Solid, color: "#ffffff" },
        textColor: "#475569",
      },
      grid: {
        vertLines: { color: "#f1f5f9" },
        horzLines: { color: "#e2e8f0" },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
      },
      rightPriceScale: {
        borderColor: "#cbd5e1",
      },
      timeScale: {
        borderColor: "#cbd5e1",
        timeVisible: false,
      },
    },
    upColor: "#059669",
    downColor: "#dc2626",
    lineColor: "#0f766e",
    volumeUp: "rgba(5, 150, 105, 0.28)",
    volumeDown: "rgba(220, 38, 38, 0.28)",
    smaColor: "#d97706",
    emaColor: "#2563eb",
    bbUpperColor: "#7c3aed",
    bbMiddleColor: "#94a3b8",
    bbLowerColor: "#7c3aed",
    vwapColor: "#0d9488",
    rsiColor: "#7c3aed",
    macdColor: "#2563eb",
    signalColor: "#ea580c",
  },
  dark: {
    options: {
      layout: {
        background: { type: ColorType.Solid, color: "#111827" },
        textColor: "#94a3b8",
      },
      grid: {
        vertLines: { color: "#1e293b" },
        horzLines: { color: "#1e293b" },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
      },
      rightPriceScale: {
        borderColor: "#334155",
      },
      timeScale: {
        borderColor: "#334155",
        timeVisible: false,
      },
    },
    upColor: "#34d399",
    downColor: "#f87171",
    lineColor: "#14b8a6",
    volumeUp: "rgba(52, 211, 153, 0.28)",
    volumeDown: "rgba(248, 113, 113, 0.28)",
    smaColor: "#fbbf24",
    emaColor: "#60a5fa",
    bbUpperColor: "#a78bfa",
    bbMiddleColor: "#64748b",
    bbLowerColor: "#a78bfa",
    vwapColor: "#2dd4bf",
    rsiColor: "#c084fc",
    macdColor: "#60a5fa",
    signalColor: "#fb923c",
  },
};
