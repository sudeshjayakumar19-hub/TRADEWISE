import {
  Activity,
  ArrowLeftRight,
  Bell,
  Calculator,
  ChevronRight,
  Star,
  Wallet,
} from "lucide-react";
import { Link } from "react-router-dom";
import { MARKETS } from "@/config/markets";
import { buildStockWorkstationPath, ROUTES } from "@/config/routes";
import { cn } from "@/lib/cn";
import { formatCompactMonetary, formatCurrency, formatSignedChange } from "@/lib/formatters";
import type { QuoteSnapshotResponse } from "@/types/market";
import type { StockWorkstationOverview } from "@/types/stocks";
import { DataSourceBadge } from "@/components/charts/DataSourceBadge";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

interface StockHeroHeaderProps {
  overview: StockWorkstationOverview;
  liveQuote: QuoteSnapshotResponse | null;
  isAuthenticated: boolean;
  isWatchlisted: boolean;
  watchlistBusy: boolean;
  onToggleWatchlist: () => void;
  onOpenProviderHealth: () => void;
  availableCapital?: string | null;
}

export function StockHeroHeader({
  overview,
  liveQuote,
  isAuthenticated,
  isWatchlisted,
  watchlistBusy,
  onToggleWatchlist,
  onOpenProviderHealth,
  availableCapital,
}: StockHeroHeaderProps) {
  const marketMeta = MARKETS[overview.market];
  const activePrice = liveQuote?.last_price ?? overview.latest_close;
  const activeChange = liveQuote?.change ?? overview.change;
  const activeChangePercent = liveQuote?.change_percent ?? overview.change_percent;
  const activeProvenance = liveQuote?.provenance ?? overview.provenance;
  const signedChange = formatSignedChange(activeChange, activeChangePercent);

  const riskSearchParams = new URLSearchParams({
    market: overview.market,
    symbol: overview.symbol,
  });
  if (activePrice) riskSearchParams.set("entry", activePrice);
  if (availableCapital) riskSearchParams.set("capital", availableCapital);

  const paperTradeHref = `${ROUTES.PAPER_TRADING}?market=${encodeURIComponent(overview.market)}&symbol=${encodeURIComponent(overview.symbol)}`;

  return (
    <Card className="space-y-4">
      {/* Breadcrumb */}
      <nav aria-label="Stock workstation breadcrumb" className="flex flex-wrap items-center gap-1.5 text-xs text-ink-muted">
        <Link to={ROUTES.MARKETS} className="hover:text-brand hover:underline">
          Markets
        </Link>
        <ChevronRight className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <Link
          to={`${ROUTES.MARKETS}?market=${overview.market}`}
          className="hover:text-brand hover:underline"
        >
          {marketMeta.name} ({marketMeta.currency} {marketMeta.currencySymbol})
        </Link>
        <ChevronRight className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span className="font-mono font-semibold text-ink">
          {overview.exchange}:{overview.symbol}
        </span>
      </nav>

      {/* Main Hero Row */}
      <div className="flex flex-col gap-5 lg:flex-row lg:items-start lg:justify-between">
        {/* Identity & Metadata */}
        <div className="min-w-0 space-y-2.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-lg border border-brand/30 bg-brand/10 px-2.5 py-1 font-mono text-xs font-bold text-brand">
              {overview.exchange}:{overview.symbol}
            </span>
            <Badge variant="neutral">
              {overview.market} · {overview.currency} {marketMeta.currencySymbol}
            </Badge>
            <Badge variant="neutral">{overview.asset_class}</Badge>
            {overview.sector && <Badge variant="neutral">{overview.sector}</Badge>}
            {overview.isin && (
              <span className="rounded-full border border-line bg-surface-muted px-2.5 py-0.5 font-mono text-[11px] text-ink-muted">
                ISIN {overview.isin}
              </span>
            )}
            {overview.profile_summary?.market_cap && (
              <span className="rounded-full border border-line bg-surface-muted px-2.5 py-0.5 font-mono text-[11px] text-ink">
                Mkt Cap{" "}
                {formatCompactMonetary(overview.profile_summary.market_cap, overview.currency)}
              </span>
            )}
          </div>

          <h1 className="truncate text-2xl font-bold tracking-tight text-ink sm:text-3xl">
            {overview.name}
          </h1>

          {/* Alternate Exchange Switcher (e.g. NSE <-> BSE) */}
          {overview.alternate_listings.length > 0 && (
            <div className="flex flex-wrap items-center gap-2 text-xs text-ink-muted">
              <span className="inline-flex items-center gap-1">
                <ArrowLeftRight className="h-3.5 w-3.5" aria-hidden="true" />
                Also listed on:
              </span>
              {overview.alternate_listings.map((alt) => (
                <Link
                  key={alt.instrument_id}
                  to={buildStockWorkstationPath(alt.symbol, {
                    exchange: alt.exchange,
                    market: alt.market,
                  })}
                  className="rounded-md border border-line bg-surface-muted px-2 py-0.5 font-mono text-[11px] font-semibold text-ink hover:border-brand/50 hover:text-brand"
                >
                  {alt.exchange}:{alt.symbol}
                </Link>
              ))}
            </div>
          )}

          {/* Mandatory Data Provenance & Market Session Status */}
          <div className="pt-0.5">
            <DataSourceBadge provenance={activeProvenance} showMarketStatus />
          </div>
        </div>

        {/* Right: Price Readout & Quick Actions */}
        <div className="flex flex-col items-start gap-3 lg:items-end">
          <div className="space-y-1 lg:text-right">
            <div className="flex flex-wrap items-baseline gap-2.5 lg:justify-end">
              <span
                data-testid="stock-hero-price"
                className="font-mono text-3xl font-bold tabular-nums tracking-tight text-ink"
              >
                {activePrice !== null
                  ? formatCurrency(activePrice, overview.currency)
                  : "Unavailable"}
              </span>
              <span
                data-testid="stock-hero-change"
                className={cn(
                  "rounded-lg px-2 py-0.5 font-mono text-xs font-semibold tabular-nums",
                  signedChange.direction === "up"
                    ? "bg-bull/15 text-bull"
                    : signedChange.direction === "down"
                      ? "bg-bear/15 text-bear"
                      : "bg-surface-muted text-ink-muted",
                )}
              >
                {signedChange.text}
              </span>
            </div>
            <p className="text-[11px] text-ink-muted">
              {activeProvenance.is_sample
                ? `Historical sample reference close (${activeProvenance.provider}) — not a live executable price.`
                : `Source: ${activeProvenance.provider} · ${activeProvenance.data_mode} (${overview.currency})`}
            </p>
          </div>

          {/* Action Bar */}
          <div className="flex flex-wrap items-center gap-2">
            {isAuthenticated ? (
              <button
                type="button"
                disabled={watchlistBusy}
                onClick={onToggleWatchlist}
                aria-pressed={isWatchlisted}
                className={cn(
                  "inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition-colors disabled:opacity-50",
                  isWatchlisted
                    ? "border-brand bg-brand/15 text-brand hover:bg-brand/25"
                    : "border-line bg-surface-muted text-ink hover:border-brand/50 hover:text-brand",
                )}
              >
                <Star
                  className={cn("h-3.5 w-3.5", isWatchlisted && "fill-current")}
                  aria-hidden="true"
                />
                {watchlistBusy ? "Updating…" : isWatchlisted ? "Watchlisted" : "Add to Watchlist"}
              </button>
            ) : (
              <Link
                to={ROUTES.LOGIN}
                className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface-muted px-3 py-1.5 text-xs font-semibold text-ink hover:border-brand/50 hover:text-brand"
              >
                <Star className="h-3.5 w-3.5" aria-hidden="true" />
                Sign in to Watchlist
              </Link>
            )}

            <Link
              to={`${ROUTES.RISK_CALCULATOR}?${riskSearchParams.toString()}`}
              className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface-muted px-3 py-1.5 text-xs font-semibold text-ink hover:border-brand/50 hover:text-brand"
            >
              <Calculator className="h-3.5 w-3.5" aria-hidden="true" />
              Size Risk
            </Link>

            {isAuthenticated && (
              <Link
                to={`${ROUTES.ALERTS}?symbol=${encodeURIComponent(overview.symbol)}&market=${encodeURIComponent(overview.market)}`}
                className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface-muted px-3 py-1.5 text-xs font-semibold text-ink hover:border-brand/50 hover:text-brand"
              >
                <Bell className="h-3.5 w-3.5" aria-hidden="true" />
                Set Alert
              </Link>
            )}

            {overview.asset_class === "EQUITY" && (
              <Link
                to={paperTradeHref}
                className="inline-flex items-center gap-1.5 rounded-lg bg-brand px-3 py-1.5 text-xs font-semibold text-brand-foreground shadow-sm transition-colors hover:opacity-90"
              >
                <Wallet className="h-3.5 w-3.5" aria-hidden="true" />
                Paper Trade (Sim)
              </Link>
            )}

            <button
              type="button"
              onClick={onOpenProviderHealth}
              className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-1.5 text-xs font-semibold text-ink-muted transition-colors hover:border-brand/50 hover:text-ink"
            >
              <Activity className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
              Provider Health
            </button>
          </div>
        </div>
      </div>
    </Card>
  );
}
