import {
  AlertTriangle,
  Building2,
  Calendar,
  Clock,
  Database,
  ExternalLink,
  Globe,
  Info,
  Landmark,
  RefreshCw,
  Scale,
  ShieldCheck,
  TrendingUp,
  Users,
} from "lucide-react";
import { cn } from "@/lib/cn";
import {
  formatCompactMonetary,
  formatCurrency,
  formatHistoricalDate,
  formatPercent,
  formatRatio,
  formatShares,
} from "@/lib/formatters";
import type {
  FundamentalsProvenance,
  StockFundamentals,
  StockWorkstationOverview,
} from "@/types/stocks";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

interface StockFundamentalsTabProps {
  overview: StockWorkstationOverview;
  fundamentals: StockFundamentals | null;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
}

const MONTH_NAMES = [
  "",
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
];

function safeExternalUrl(raw: string | null | undefined): string | null {
  if (!raw) return null;
  try {
    const parsed = new URL(raw);
    if (parsed.protocol === "https:" || parsed.protocol === "http:") {
      return parsed.toString();
    }
  } catch {
    return null;
  }
  return null;
}

function provenanceBadgeInfo(prov: FundamentalsProvenance): {
  label: string;
  variant: "warning" | "bull" | "bear" | "brand" | "neutral";
} {
  if (prov.data_mode === "UNAVAILABLE") {
    return { label: "UNAVAILABLE", variant: "bear" };
  }
  if (prov.is_sample || prov.data_mode === "SAMPLE") {
    return { label: "HISTORICAL SAMPLE FUNDAMENTALS", variant: "warning" };
  }
  if (prov.is_stale) {
    return { label: `STALE ${prov.data_mode}`, variant: "bear" };
  }
  if (prov.data_mode === "OFFICIAL_FILING") {
    return { label: "OFFICIAL SEC FILING", variant: "bull" };
  }
  if (prov.data_mode === "LIVE") {
    return { label: "LIVE FUNDAMENTALS", variant: "bull" };
  }
  if (prov.data_mode === "DELAYED") {
    return { label: "DELAYED FUNDAMENTALS", variant: "brand" };
  }
  return { label: `${prov.data_mode} FUNDAMENTALS`, variant: "brand" };
}

interface MetricCardProps {
  label: string;
  value: string;
  isReported: boolean;
  note?: string;
  methodology?: string;
  tone?: "default" | "bull" | "bear";
}

function MetricCard({
  label,
  value,
  isReported,
  note,
  methodology,
  tone = "default",
}: MetricCardProps) {
  const isNA = value === "N/A";
  return (
    <div
      className="flex flex-col justify-between gap-1.5 rounded-xl border border-line bg-surface-muted/35 p-3"
      title={note ?? methodology}
    >
      <div className="flex items-start justify-between gap-2">
        <span className="text-[11px] font-medium text-ink-muted">{label}</span>
        <span
          className={cn(
            "shrink-0 rounded px-1.5 py-0.5 font-mono text-[9px] font-semibold uppercase tracking-wide",
            isNA
              ? "bg-surface text-ink-muted border border-line"
              : isReported
                ? "bg-brand/12 text-brand"
                : "bg-surface text-ink-muted border border-line",
          )}
        >
          {isNA ? "N/A" : isReported ? "Reported" : "Derived"}
        </span>
      </div>
      <p
        className={cn(
          "font-mono text-base font-bold tabular-nums",
          isNA
            ? "text-ink-muted"
            : tone === "bull"
              ? "text-bull"
              : tone === "bear"
                ? "text-bear"
                : "text-ink",
        )}
      >
        {value}
      </p>
      {note && <p className="text-[10px] leading-snug text-ink-muted">{note}</p>}
    </div>
  );
}

export function StockFundamentalsTab({
  overview,
  fundamentals,
  loading,
  error,
  onRetry,
}: StockFundamentalsTabProps) {
  if (loading) {
    return (
      <div className="space-y-5" aria-busy="true" aria-label="Loading fundamentals">
        <Card className="h-36 animate-pulse bg-surface-muted/50">
          <span className="sr-only">Loading company profile…</span>
        </Card>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((i) => (
            <Card key={i} className="h-28 animate-pulse bg-surface-muted/50">
              <span className="sr-only">Loading metric group…</span>
            </Card>
          ))}
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="space-y-3">
        <Alert variant="error" title="Unable to Load Company Profile & Fundamentals">
          <p className="text-xs">{error}</p>
        </Alert>
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-1.5 text-xs font-semibold text-ink hover:border-brand/50"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          Retry
        </button>
      </div>
    );
  }

  if (!fundamentals) {
    return null;
  }

  if (!fundamentals.is_applicable) {
    return (
      <Card className="space-y-3">
        <div className="flex items-center gap-2.5">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl border border-line bg-surface-muted text-brand">
            <Info className="h-4 w-4" aria-hidden="true" />
          </span>
          <div>
            <h2 className="text-base font-semibold text-ink">
              Fundamentals Not Applicable for {overview.exchange}:{overview.symbol}
            </h2>
            <p className="text-xs text-ink-muted">
              {fundamentals.inapplicable_reason ??
                "Company profiles and fundamental ratios apply to individual equities."}
            </p>
          </div>
        </div>
      </Card>
    );
  }

  const prov = fundamentals.provenance;
  const provBadge = provenanceBadgeInfo(prov);
  const profile = fundamentals.profile;
  const snap = fundamentals.latest_snapshot;
  const reportedSet = new Set(snap?.reported_fields ?? []);
  const notes = snap?.metric_notes ?? {};
  const methods = fundamentals.methodology_notes ?? {};
  const currency = fundamentals.currency;
  const websiteHref = safeExternalUrl(profile?.website_url);

  if (prov.data_mode === "UNAVAILABLE" && !profile && !snap) {
    return (
      <Alert
        variant="error"
        title={`Fundamentals Currently Unavailable for ${overview.exchange}:${overview.symbol}`}
      >
        <p className="text-xs">
          {fundamentals.inapplicable_reason ??
            prov.stale_reason ??
            "No verified company profile or filing data is currently available from the configured provider. TRADEWISE never fabricates financial figures."}
        </p>
      </Alert>
    );
  }

  const revGrowthTone =
    snap?.revenue_growth_yoy_pct === null || snap?.revenue_growth_yoy_pct === undefined
      ? "default"
      : Number(snap.revenue_growth_yoy_pct) > 0
        ? "bull"
        : Number(snap.revenue_growth_yoy_pct) < 0
          ? "bear"
          : "default";

  return (
    <div className="space-y-6">
      {/* 1. Provenance, Licensing & Freshness Disclosure */}
      <Alert
        variant={
          prov.is_sample
            ? "warning"
            : prov.is_stale || prov.data_mode === "UNAVAILABLE"
              ? "error"
              : "info"
        }
        title={
          prov.is_sample
            ? "Sample Educational Fundamentals (Not Live or Audited Filings)"
            : `${prov.data_source} · ${prov.data_mode}`
        }
      >
        <div className="space-y-2 text-xs">
          <div className="flex flex-wrap items-center gap-1.5">
            <Badge variant={provBadge.variant}>
              {prov.is_stale || prov.data_mode === "UNAVAILABLE" ? (
                <AlertTriangle className="h-3 w-3" aria-hidden="true" />
              ) : (
                <Database className="h-3 w-3" aria-hidden="true" />
              )}
              <span>{provBadge.label}</span>
            </Badge>
            {prov.is_cached && (
              <Badge variant="neutral">
                <Clock className="h-3 w-3" aria-hidden="true" />
                <span>
                  CACHED
                  {typeof prov.cache_age_seconds === "number"
                    ? ` · ${prov.cache_age_seconds}s ago`
                    : ""}
                </span>
              </Badge>
            )}
            <Badge variant="neutral">
              {prov.accounting_standard.replace("_", "-")} · {prov.reporting_currency}
            </Badge>
            {fundamentals.reporting_period_label && (
              <Badge variant="neutral">
                Period {fundamentals.reporting_period_label}
                {fundamentals.form_type ? ` (${fundamentals.form_type})` : ""}
              </Badge>
            )}
            <Badge variant="neutral">Scope: {prov.redistribution_scope}</Badge>
          </div>
          <p>{prov.stale_reason ?? prov.disclaimer}</p>
          <p className="font-mono text-[11px] text-ink-muted">
            Source: {prov.data_source} · As of {formatHistoricalDate(prov.as_of)}
            {fundamentals.filing_date
              ? ` · Filing Date: ${formatHistoricalDate(fundamentals.filing_date)}`
              : ""}
            {fundamentals.native_unit_scale
              ? ` · Normalized from ${fundamentals.native_unit_scale}`
              : ""}
          </p>
        </div>
      </Alert>

      {/* 2. Company Profile Card */}
      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Building2 className="h-4 w-4 text-brand" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-ink">Company Profile</h2>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            <Badge variant="neutral">
              {overview.exchange}:{overview.symbol}
            </Badge>
            <Badge variant="neutral">
              {overview.market} · {currency}
            </Badge>
            {profile?.cik && (
              <span className="rounded-full border border-line bg-surface-muted px-2 py-0.5 font-mono text-[11px] text-ink-muted">
                SEC CIK {profile.cik}
              </span>
            )}
          </div>
        </div>

        {profile?.description ? (
          <p className="text-sm leading-relaxed text-ink-muted">{profile.description}</p>
        ) : (
          <p className="text-xs italic text-ink-muted">
            Business description is not available from the active fundamentals source.
          </p>
        )}

        <dl className="grid gap-3 text-xs sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-xl border border-line bg-surface-muted/30 p-3">
            <dt className="text-ink-muted">Sector / Industry</dt>
            <dd className="mt-0.5 font-semibold text-ink">
              {profile?.industry ?? overview.sector ?? "N/A"}
            </dd>
            {profile?.sub_industry && (
              <dd className="mt-0.5 text-[11px] text-ink-muted">{profile.sub_industry}</dd>
            )}
          </div>

          <div className="rounded-xl border border-line bg-surface-muted/30 p-3">
            <dt className="text-ink-muted">Market Capitalization</dt>
            <dd className="mt-0.5 font-mono font-semibold tabular-nums text-ink">
              {formatCompactMonetary(snap?.market_cap ?? profile?.market_cap, currency)}
            </dd>
            <dd className="mt-0.5 font-mono text-[11px] text-ink-muted">
              Shares: {formatShares(profile?.shares_outstanding)}
            </dd>
          </div>

          <div className="rounded-xl border border-line bg-surface-muted/30 p-3">
            <dt className="flex items-center gap-1 text-ink-muted">
              <Landmark className="h-3 w-3" aria-hidden="true" />
              Headquarters
            </dt>
            <dd className="mt-0.5 font-semibold text-ink">{profile?.headquarters ?? "N/A"}</dd>
            <dd className="mt-0.5 flex items-center gap-1 text-[11px] text-ink-muted">
              <Users className="h-3 w-3" aria-hidden="true" />
              Employees:{" "}
              {profile?.employees ? profile.employees.toLocaleString("en-US") : "N/A"}
            </dd>
          </div>

          <div className="rounded-xl border border-line bg-surface-muted/30 p-3">
            <dt className="flex items-center gap-1 text-ink-muted">
              <Calendar className="h-3 w-3" aria-hidden="true" />
              Fiscal Year &amp; Website
            </dt>
            <dd className="mt-0.5 font-semibold text-ink">
              {profile?.fiscal_year_end_month
                ? `FY ends ${MONTH_NAMES[profile.fiscal_year_end_month]}`
                : "FY end N/A"}
              {profile?.founded_year ? ` · Est. ${profile.founded_year}` : ""}
            </dd>
            <dd className="mt-0.5 truncate text-[11px]">
              {websiteHref ? (
                <a
                  href={websiteHref}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 text-brand hover:underline"
                >
                  <Globe className="h-3 w-3 shrink-0" aria-hidden="true" />
                  <span className="truncate">{websiteHref.replace(/^https?:\/\//, "")}</span>
                  <ExternalLink className="h-2.5 w-2.5 shrink-0" aria-hidden="true" />
                </a>
              ) : (
                <span className="text-ink-muted">Website: N/A</span>
              )}
            </dd>
          </div>
        </dl>
      </Card>

      {/* 3. Valuation & Financial Health / Profitability / Cash Flow Metric Sections */}
      {snap ? (
        <div className="grid gap-5 lg:grid-cols-2">
          {/* Valuation Metrics */}
          <Card className="min-w-0 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Scale className="h-4 w-4 text-brand" aria-hidden="true" />
                <h3 className="text-sm font-semibold text-ink">Valuation Metrics</h3>
              </div>
              {snap.price_used && (
                <span className="font-mono text-[11px] text-ink-muted">
                  Ref Px: {formatCurrency(snap.price_used, currency)}
                </span>
              )}
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <MetricCard
                label="Market Cap"
                value={formatCompactMonetary(snap.market_cap, currency)}
                isReported={reportedSet.has("market_cap")}
                note={notes.market_cap}
              />
              <MetricCard
                label="P/E Ratio"
                value={formatRatio(snap.pe_ratio)}
                isReported={reportedSet.has("pe_ratio")}
                note={notes.pe_ratio}
                methodology={methods.pe_ratio}
              />
              <MetricCard
                label="P/B Ratio"
                value={formatRatio(snap.pb_ratio)}
                isReported={reportedSet.has("pb_ratio")}
                note={notes.pb_ratio}
                methodology={methods.pb_ratio}
              />
              <MetricCard
                label="Dividend Yield"
                value={formatPercent(snap.dividend_yield_pct)}
                isReported={reportedSet.has("dividend_yield_pct")}
                note={notes.dividend_yield_pct}
                methodology={methods.dividend_yield_pct}
              />
            </div>
          </Card>

          {/* Financial Health & Returns */}
          <Card className="min-w-0 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 text-brand" aria-hidden="true" />
                <h3 className="text-sm font-semibold text-ink">
                  Returns &amp; Financial Health
                </h3>
              </div>
              <Badge variant="neutral">{snap.period_basis}</Badge>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <MetricCard
                label="Return on Equity (ROE)"
                value={formatPercent(snap.roe_pct)}
                isReported={reportedSet.has("roe_pct")}
                note={notes.roe_pct}
                methodology={methods.roe_pct}
              />
              <MetricCard
                label="ROCE"
                value={formatPercent(snap.roce_pct)}
                isReported={reportedSet.has("roce_pct")}
                note={notes.roce_pct}
                methodology={methods.roce_pct}
              />
              <MetricCard
                label="Debt-to-Equity"
                value={formatRatio(snap.debt_to_equity)}
                isReported={reportedSet.has("debt_to_equity")}
                note={notes.debt_to_equity}
                methodology={methods.debt_to_equity}
              />
              <MetricCard
                label="Revenue Growth (YoY)"
                value={formatPercent(snap.revenue_growth_yoy_pct, { signed: true })}
                isReported={reportedSet.has("revenue_growth_yoy_pct")}
                note={notes.revenue_growth_yoy_pct}
                methodology={methods.revenue_growth_yoy_pct}
                tone={revGrowthTone}
              />
            </div>
          </Card>

          {/* Profitability & Per-Share Metrics */}
          <Card className="min-w-0 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <TrendingUp className="h-4 w-4 text-brand" aria-hidden="true" />
                <h3 className="text-sm font-semibold text-ink">
                  Profitability &amp; Per-Share ({currency})
                </h3>
              </div>
              <span className="font-mono text-[11px] text-ink-muted">
                {fundamentals.reporting_period_label ?? snap.as_of_date}
              </span>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <MetricCard
                label="Revenue"
                value={formatCompactMonetary(snap.revenue_ttm, currency)}
                isReported={reportedSet.has("revenue_ttm")}
                note={notes.revenue_ttm}
              />
              <MetricCard
                label="Gross Profit / Margin"
                value={
                  snap.gross_profit_ttm !== null
                    ? `${formatCompactMonetary(snap.gross_profit_ttm, currency)} (${formatPercent(snap.gross_margin_pct)})`
                    : "N/A"
                }
                isReported={reportedSet.has("gross_profit_ttm")}
                note={notes.gross_profit_ttm ?? notes.gross_margin_pct}
                methodology={methods.gross_margin_pct}
              />
              <MetricCard
                label="Operating Income / Margin"
                value={
                  snap.operating_income_ttm !== null
                    ? `${formatCompactMonetary(snap.operating_income_ttm, currency)} (${formatPercent(snap.operating_margin_pct)})`
                    : "N/A"
                }
                isReported={reportedSet.has("operating_income_ttm")}
                note={notes.operating_margin_pct}
                methodology={methods.operating_margin_pct}
              />
              <MetricCard
                label="Net Income / Margin"
                value={
                  snap.net_income_ttm !== null
                    ? `${formatCompactMonetary(snap.net_income_ttm, currency)} (${formatPercent(snap.net_margin_pct)})`
                    : "N/A"
                }
                isReported={reportedSet.has("net_income_ttm")}
                note={notes.net_margin_pct}
                methodology={methods.net_margin_pct}
              />
              <MetricCard
                label="Basic EPS"
                value={
                  snap.eps_basic_ttm !== null
                    ? formatCurrency(snap.eps_basic_ttm, currency)
                    : "N/A"
                }
                isReported={reportedSet.has("eps_basic_ttm")}
              />
              <MetricCard
                label="Diluted EPS"
                value={
                  snap.eps_diluted_ttm !== null
                    ? formatCurrency(snap.eps_diluted_ttm, currency)
                    : "N/A"
                }
                isReported={reportedSet.has("eps_diluted_ttm")}
              />
            </div>
          </Card>

          {/* Cash Flow Metrics */}
          <Card className="min-w-0 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Database className="h-4 w-4 text-brand" aria-hidden="true" />
                <h3 className="text-sm font-semibold text-ink">Cash Flow Metrics</h3>
              </div>
              <Badge variant="neutral">{currency}</Badge>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <MetricCard
                label="Operating Cash Flow"
                value={formatCompactMonetary(snap.operating_cash_flow_ttm, currency)}
                isReported={reportedSet.has("operating_cash_flow_ttm")}
                note={notes.operating_cash_flow_ttm}
              />
              <MetricCard
                label="Free Cash Flow"
                value={formatCompactMonetary(snap.free_cash_flow_ttm, currency)}
                isReported={reportedSet.has("free_cash_flow_ttm")}
                note={notes.free_cash_flow_ttm}
                methodology={methods.free_cash_flow_ttm}
              />
            </div>
            <div className="rounded-xl border border-line bg-surface-muted/30 p-3 text-[11px] leading-relaxed text-ink-muted">
              <p className="font-semibold text-ink">Calculation &amp; Non-Advisory Note</p>
              <p className="mt-1">
                Items tagged <span className="font-mono text-brand">REPORTED</span> come directly
                from the active fundamental dataset; items tagged{" "}
                <span className="font-mono text-ink">DERIVED</span> are computed in exact Decimal
                arithmetic from currency-compatible values. Metrics are for educational analysis
                only and never constitute buy/sell recommendations.
              </p>
            </div>
          </Card>
        </div>
      ) : (
        <Alert variant="warning" title="Fundamental Metric Snapshot Unavailable">
          <p className="text-xs">
            Company profile metadata loaded, but no complete annual fundamental snapshot is
            available from the active provider yet.
          </p>
        </Alert>
      )}

      {/* 4. Historical Annual Fundamental Metrics Summary */}
      {fundamentals.historical_snapshots.length > 1 && (
        <Card className="min-w-0 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-ink">
              Historical Annual Fundamental Trend ({fundamentals.historical_snapshots.length}{" "}
              Periods · {currency})
            </h3>
            <span className="text-[11px] text-ink-muted">
              {currency === "INR" ? "Monetary values in INR Crores (₹ Cr)" : "Monetary values in USD"}
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-line text-[11px] uppercase tracking-wider text-ink-muted">
                <tr>
                  <th className="py-2 pr-3 font-semibold">Period End</th>
                  <th className="py-2 pr-3 text-right font-semibold">Revenue</th>
                  <th className="py-2 pr-3 text-right font-semibold">YoY Growth</th>
                  <th className="py-2 pr-3 text-right font-semibold">Net Income</th>
                  <th className="py-2 pr-3 text-right font-semibold">Diluted EPS</th>
                  <th className="py-2 pr-3 text-right font-semibold">Net Margin</th>
                  <th className="py-2 pr-3 text-right font-semibold">ROE</th>
                  <th className="py-2 text-right font-semibold">Free Cash Flow</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {fundamentals.historical_snapshots.map((row) => (
                  <tr key={`${row.as_of_date}-${row.period_basis}`}>
                    <td className="py-2 pr-3 font-mono font-semibold text-ink">
                      {formatHistoricalDate(row.as_of_date)}
                    </td>
                    <td className="py-2 pr-3 text-right font-mono tabular-nums text-ink">
                      {formatCompactMonetary(row.revenue_ttm, currency)}
                    </td>
                    <td
                      className={cn(
                        "py-2 pr-3 text-right font-mono tabular-nums",
                        row.revenue_growth_yoy_pct === null
                          ? "text-ink-muted"
                          : Number(row.revenue_growth_yoy_pct) >= 0
                            ? "text-bull"
                            : "text-bear",
                      )}
                    >
                      {formatPercent(row.revenue_growth_yoy_pct, { signed: true })}
                    </td>
                    <td className="py-2 pr-3 text-right font-mono tabular-nums text-ink">
                      {formatCompactMonetary(row.net_income_ttm, currency)}
                    </td>
                    <td className="py-2 pr-3 text-right font-mono tabular-nums text-ink">
                      {row.eps_diluted_ttm !== null
                        ? formatCurrency(row.eps_diluted_ttm, currency)
                        : "N/A"}
                    </td>
                    <td className="py-2 pr-3 text-right font-mono tabular-nums text-ink">
                      {formatPercent(row.net_margin_pct)}
                    </td>
                    <td className="py-2 pr-3 text-right font-mono tabular-nums text-ink">
                      {formatPercent(row.roe_pct)}
                    </td>
                    <td className="py-2 text-right font-mono tabular-nums text-ink">
                      {formatCompactMonetary(row.free_cash_flow_ttm, currency)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
