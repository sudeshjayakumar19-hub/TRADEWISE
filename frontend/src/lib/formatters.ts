import type { CurrencyCode } from "@/config/markets";

export function formatCurrency(
  value: string | number | null | undefined,
  currency: CurrencyCode,
): string {
  if (value === null || value === undefined || value === "") {
    return "—";
  }
  const numeric = typeof value === "number" ? value : Number(value);
  if (!Number.isFinite(numeric)) {
    return "—";
  }
  const locale = currency === "INR" ? "en-IN" : "en-US";
  return new Intl.NumberFormat(locale, {
    style: "currency",
    currency,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(numeric);
}

export function formatSignedChange(
  change: string | number | null | undefined,
  changePercent: string | number | null | undefined,
): { text: string; direction: "up" | "down" | "flat" } {
  if (change === null || change === undefined || changePercent === null || changePercent === undefined) {
    return { text: "—", direction: "flat" };
  }
  const numChange = typeof change === "number" ? change : Number(change);
  const numPct = typeof changePercent === "number" ? changePercent : Number(changePercent);
  if (!Number.isFinite(numChange) || !Number.isFinite(numPct)) {
    return { text: "—", direction: "flat" };
  }
  const sign = numChange > 0 ? "+" : "";
  const direction = numChange > 0 ? "up" : numChange < 0 ? "down" : "flat";
  return {
    text: `${sign}${numChange.toFixed(2)} (${sign}${numPct.toFixed(2)}%)`,
    direction,
  };
}

export function formatVolume(volume: number | null | undefined): string {
  if (volume === null || volume === undefined || !Number.isFinite(volume)) {
    return "—";
  }
  if (volume >= 1_000_000_000) {
    return `${(volume / 1_000_000_000).toFixed(2)}B`;
  }
  if (volume >= 1_000_000) {
    return `${(volume / 1_000_000).toFixed(2)}M`;
  }
  if (volume >= 1_000) {
    return `${(volume / 1_000).toFixed(1)}K`;
  }
  return String(volume);
}

export function formatHistoricalDate(isoOrUnix: string | number): string {
  const date = typeof isoOrUnix === "number" ? new Date(isoOrUnix * 1000) : new Date(isoOrUnix);
  if (Number.isNaN(date.getTime())) {
    return String(isoOrUnix);
  }
  return new Intl.DateTimeFormat("en-US", {
    year: "numeric",
    month: "short",
    day: "2-digit",
    timeZone: "UTC",
  }).format(date);
}
