import { useMemo, useState } from "react";
import {
  Activity,
  BarChart3,
  FileSpreadsheet,
  Info,
  RefreshCw,
  Scale,
  ShieldCheck,
  TrendingUp,
} from "lucide-react";
import { cn } from "@/lib/cn";
import {
  formatCompactMonetary,
  formatCurrency,
  formatHistoricalDate,
} from "@/lib/formatters";
import type {
  FinancialStatementRow,
  StockFinancialStatements,
  StockWorkstationOverview,
} from "@/types/stocks";
import { FinancialMetricChart } from "@/components/stocks/FinancialMetricChart";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

type StatementSubTab = "income" | "balance_sheet" | "cash_flow" | "charts";

interface StockFinancialsTabProps {
  overview: StockWorkstationOverview;
  financials: StockFinancialStatements | null;
  loading: boolean;
  error: string | null;
  periodType: "annual" | "quarterly";
  consolidation: "consolidated" | "standalone";
  onPeriodTypeChange: (next: "annual" | "quarterly") => void;
  onConsolidationChange: (next: "consolidated" | "standalone") => void;
  onRetry: () => void;
}

function toNumber(raw: string | null | undefined): number | null {
  if (raw === null || raw === undefined || raw === "") return null;
  const parsed = Number(raw);
  return Number.isFinite(parsed) ? parsed : null;
}

function formatStatementValue(
  raw: string | null,
  unitType: FinancialStatementRow["unit_type"],
  currency: StockWorkstationOverview["currency"],
): string {
  if (raw === null || raw === undefined || raw === "") return "—";
  if (unitType === "PER_SHARE") return formatCurrency(raw, currency);
  if (unitType === "PERCENT") {
    const n = Number(raw);
    return Number.isFinite(n) ? `${n.toFixed(2)}%` : "—";
  }
  if (unitType === "RATIO") {
    const n = Number(raw);
    return Number.isFinite(n) ? `${n.toFixed(2)}x` : "—";
  }
  return formatCompactMonetary(raw, currency);
}

function formatDeltaPct(raw: string | null): { text: string; tone: "bull" | "bear" | "neutral" } | null {
  if (raw === null || raw === undefined || raw === "") return null;
  const n = Number(raw);
  if (!Number.isFinite(n)) return null;
  const sign = n > 0 ? "+" : "";
  return {
    text: `${sign}${n.toFixed(1)}%`,
    tone: n > 0 ? "bull" : n < 0 ? "bear" : "neutral",
  };
}

export function StockFinancialsTab({
  overview,
  financials,
  loading,
  error,
  periodType,
  consolidation,
  onPeriodTypeChange,
  onConsolidationChange,
  onRetry,
}: StockFinancialsTabProps) {
  const [subTab, setSubTab] = useState<StatementSubTab>("income");
  const [showDeltas, setShowDeltas] = useState<boolean>(true);
  const [deltaMode, setDeltaMode] = useState<"yoy" | "qoq">("yoy");

  const activeRows: FinancialStatementRow[] = useMemo(() => {
    if (!financials) return [];
    if (subTab === "income") return financials.income_statement;
    if (subTab === "balance_sheet") return financials.balance_sheet;
    if (subTab === "cash_flow") return financials.cash_flow;
    return [];
  }, [financials, subTab]);

  if (loading && !financials) {
    return (
      <div className="space-y-4">
        <Card className="h-24 animate-pulse bg-surface-muted/50">
          <span className="sr-only">Loading financial statements…</span>
        </Card>
        <Card className="h-80 animate-pulse bg-surface-muted/50">
          <span className="sr-only">Loading multi-period comparison table…</span>
        </Card>
      </div>
    );
  }

  if (error) {
    return (
      <div className="space-y-3">
        <Alert variant="error" title="Unable to Load Financial Statements">
          <p className="text-xs">{error}</p>
        </Alert>
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface px-3.5 py-2 text-xs font-semibold text-ink hover:border-brand/50"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          Retry Statements
        </button>
      </div>
    );
  }

  if (!financials) {
    return (
      <Card className="py-10 text-center text-sm text-ink-muted">
        Financial statement data is currently unavailable for {overview.exchange}:{overview.symbol}.
      </Card>
    );
  }

  if (!financials.is_applicable) {
    return (
      <Card className="space-y-3 py-8 text-center">
        <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-xl border border-line bg-surface-muted text-ink-muted">
          <FileSpreadsheet className="h-5 w-5" aria-hidden="true" />
        </div>
        <h2 className="text-base font-semibold text-ink">
          Financial Statements Not Applicable for {overview.exchange}:{overview.symbol}
        </h2>
        <p className="mx-auto max-w-lg text-xs leading-relaxed text-ink-muted">
          {financials.inapplicable_reason ??
            "Income Statement, Balance Sheet, and Cash Flow data apply to individual equities."}
        </p>
      </Card>
    );
  }

  const prov = financials.provenance;
  const analysis = financials.analysis;
  const chartPoints = analysis?.chart_series ?? [];
  const chartLabels = chartPoints.map((pt) => pt.period_label);
  const effectiveDeltaMode = periodType === "quarterly" ? deltaMode : "yoy";

  return (
    <div className="space-y-5">
      {/* Provenance & Unit Disclosure Banner */}
      <Alert
        variant={prov.is_sample ? "warning" : prov.is_stale ? "error" : "info"}
        title={
          prov.is_sample
            ? "Historical Sample Financial Statements (Educational Demonstration — Not Audited Filings)"
            : `${prov.data_source} · ${prov.data_mode} Financial Statements`
        }
      >
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs">
          <span>{prov.stale_reason ?? prov.disclaimer}</span>
          <span className="font-mono text-ink">
            {financials.accounting_standard.replace("_", "-")} · {financials.display_unit_label} ·
            Scope: {prov.redistribution_scope}
          </span>
        </div>
      </Alert>

      {/* Controls Bar: Statement Sub-tabs + Period / Consolidation / Delta Toggles */}
      <Card className="space-y-3 p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          {/* Statement Switcher */}
          <div
            role="tablist"
            aria-label="Financial statement views"
            className="inline-flex flex-wrap items-center gap-1 rounded-xl border border-line bg-surface-muted/40 p-1"
          >
            {(
              [
                { id: "income", label: "Income Statement" },
                { id: "balance_sheet", label: "Balance Sheet" },
                { id: "cash_flow", label: "Cash Flow" },
                { id: "charts", label: "Performance Charts" },
              ] as const
            ).map((tab) => (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={subTab === tab.id}
                onClick={() => setSubTab(tab.id)}
                className={cn(
                  "rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors",
                  subTab === tab.id
                    ? "bg-brand text-brand-foreground shadow-sm"
                    : "text-ink-muted hover:text-ink",
                )}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {/* Period & Consolidation Controls */}
          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex rounded-lg border border-line bg-surface p-0.5 text-xs">
              <button
                type="button"
                onClick={() => onPeriodTypeChange("annual")}
                className={cn(
                  "rounded-md px-2.5 py-1 font-semibold transition-colors",
                  periodType === "annual"
                    ? "bg-surface-muted text-brand"
                    : "text-ink-muted hover:text-ink",
                )}
              >
                Annual
              </button>
              <button
                type="button"
                onClick={() => onPeriodTypeChange("quarterly")}
                className={cn(
                  "rounded-md px-2.5 py-1 font-semibold transition-colors",
                  periodType === "quarterly"
                    ? "bg-surface-muted text-brand"
                    : "text-ink-muted hover:text-ink",
                )}
              >
                Quarterly
              </button>
            </div>

            <div className="inline-flex rounded-lg border border-line bg-surface p-0.5 text-xs">
              <button
                type="button"
                onClick={() => onConsolidationChange("consolidated")}
                className={cn(
                  "rounded-md px-2.5 py-1 font-semibold transition-colors",
                  consolidation === "consolidated"
                    ? "bg-surface-muted text-brand"
                    : "text-ink-muted hover:text-ink",
                )}
              >
                Consolidated
              </button>
              <button
                type="button"
                onClick={() => onConsolidationChange("standalone")}
                className={cn(
                  "rounded-md px-2.5 py-1 font-semibold transition-colors",
                  consolidation === "standalone"
                    ? "bg-surface-muted text-brand"
                    : "text-ink-muted hover:text-ink",
                )}
              >
                Standalone
              </button>
            </div>

            {subTab !== "charts" && (
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => setShowDeltas((prev) => !prev)}
                  className={cn(
                    "rounded-lg border px-2.5 py-1 text-xs font-semibold transition-colors",
                    showDeltas
                      ? "border-brand/50 bg-brand/10 text-brand"
                      : "border-line bg-surface text-ink-muted hover:text-ink",
                  )}
                >
                  {showDeltas ? "Deltas: On" : "Deltas: Off"}
                </button>
                {showDeltas && periodType === "quarterly" && (
                  <div className="inline-flex rounded-lg border border-line bg-surface p-0.5 text-[11px]">
                    <button
                      type="button"
                      onClick={() => setDeltaMode("yoy")}
                      className={cn(
                        "rounded px-2 py-0.5 font-semibold",
                        deltaMode === "yoy" ? "bg-surface-muted text-brand" : "text-ink-muted",
                      )}
                    >
                      YoY %
                    </button>
                    <button
                      type="button"
                      onClick={() => setDeltaMode("qoq")}
                      className={cn(
                        "rounded px-2 py-0.5 font-semibold",
                        deltaMode === "qoq" ? "bg-surface-muted text-brand" : "text-ink-muted",
                      )}
                    >
                      QoQ %
                    </button>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>

        {/* Reporting Standard & Scale Strip */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line/70 pt-2.5 text-[11px] text-ink-muted">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant={prov.is_sample ? "warning" : "bull"}>
              {prov.is_sample ? "SAMPLE" : prov.data_mode}
            </Badge>
            <span>
              Currency: <strong className="font-mono text-ink">{financials.reporting_currency}</strong>
            </span>
            <span>
              Scale: <strong className="text-ink">{financials.display_unit_label}</strong>
            </span>
            <span>
              Standard:{" "}
              <strong className="font-mono text-ink">
                {financials.accounting_standard.replace("_", "-")}
              </strong>
            </span>
          </div>
          {loading && <span className="font-mono text-brand">Refreshing…</span>}
        </div>
      </Card>

      {/* Empty State when requested combination (e.g. US Standalone) is genuinely unavailable */}
      {financials.periods.length === 0 ? (
        <Card className="space-y-2 py-8 text-center">
          <h3 className="text-sm font-semibold text-ink">
            No {periodType} {consolidation} statements reported for {overview.symbol}
          </h3>
          <p className="mx-auto max-w-lg text-xs text-ink-muted">
            {financials.inapplicable_reason ??
              "The active source does not publish this period/consolidation view. TRADEWISE never fabricates missing financial statements."}
          </p>
          {consolidation === "standalone" && (
            <button
              type="button"
              onClick={() => onConsolidationChange("consolidated")}
              className="mt-2 rounded-lg bg-brand px-3.5 py-1.5 text-xs font-semibold text-brand-foreground hover:opacity-90"
            >
              Switch to Consolidated View
            </button>
          )}
        </Card>
      ) : (
        <>
          {/* Financial Analysis Highlights (4 Compact Cards) */}
          {analysis && (
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              <Card className="space-y-1 p-3.5">
                <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
                  <TrendingUp className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
                  Growth &amp; Consistency
                </div>
                <p className="font-mono text-base font-bold tabular-nums text-ink">
                  {analysis.latest_revenue_yoy_pct !== null
                    ? `${Number(analysis.latest_revenue_yoy_pct) >= 0 ? "+" : ""}${Number(analysis.latest_revenue_yoy_pct).toFixed(2)}% YoY`
                    : "N/A"}
                </p>
                <p className="text-[11px] text-ink-muted">
                  {analysis.revenue_cagr_pct !== null
                    ? `Multi-yr CAGR: ${Number(analysis.revenue_cagr_pct).toFixed(2)}% · `
                    : ""}
                  Profitable: {analysis.profitable_periods_count}/{analysis.total_periods_evaluated}{" "}
                  periods
                </p>
              </Card>

              <Card className="space-y-1 p-3.5">
                <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
                  <BarChart3 className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
                  Profitability Margins
                </div>
                <p className="font-mono text-base font-bold tabular-nums text-ink">
                  {analysis.latest_net_margin_pct !== null
                    ? `${Number(analysis.latest_net_margin_pct).toFixed(2)}% Net`
                    : "N/A"}
                </p>
                <p className="text-[11px] text-ink-muted">
                  Operating:{" "}
                  {analysis.latest_operating_margin_pct !== null
                    ? `${Number(analysis.latest_operating_margin_pct).toFixed(1)}%`
                    : "N/A"}{" "}
                  · Gross:{" "}
                  {analysis.latest_gross_margin_pct !== null
                    ? `${Number(analysis.latest_gross_margin_pct).toFixed(1)}%`
                    : "N/A"}
                </p>
              </Card>

              <Card className="space-y-1 p-3.5">
                <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
                  <Scale className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
                  Debt &amp; Liquidity
                </div>
                <p className="font-mono text-base font-bold tabular-nums text-ink">
                  {analysis.latest_debt_to_equity !== null
                    ? `${Number(analysis.latest_debt_to_equity).toFixed(2)}x D/E`
                    : "N/A"}
                </p>
                <p className="text-[11px] text-ink-muted">
                  Current Ratio:{" "}
                  {analysis.latest_current_ratio !== null
                    ? `${Number(analysis.latest_current_ratio).toFixed(2)}x`
                    : "N/A"}{" "}
                  · Net Debt:{" "}
                  {analysis.latest_net_debt !== null
                    ? formatCompactMonetary(analysis.latest_net_debt, overview.currency)
                    : "N/A"}
                </p>
              </Card>

              <Card className="space-y-1 p-3.5">
                <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
                  <Activity className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
                  Cash Generation
                </div>
                <p className="font-mono text-base font-bold tabular-nums text-ink">
                  {analysis.latest_fcf_margin_pct !== null
                    ? `${Number(analysis.latest_fcf_margin_pct).toFixed(2)}% FCF Margin`
                    : "N/A"}
                </p>
                <p className="text-[11px] text-ink-muted">
                  OCF / Net Income:{" "}
                  {analysis.latest_ocf_to_net_income !== null
                    ? `${Number(analysis.latest_ocf_to_net_income).toFixed(2)}x`
                    : "N/A"}
                </p>
              </Card>
            </div>
          )}

          {/* Statement Table View (Income, Balance Sheet, Cash Flow) */}
          {subTab !== "charts" && (
            <Card className="overflow-hidden p-0">
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left text-xs">
                  <thead>
                    <tr className="border-b border-line bg-surface-muted/50 text-[11px] text-ink-muted">
                      <th
                        scope="col"
                        className="sticky left-0 z-10 min-w-[210px] border-r border-line/70 bg-surface-muted px-4 py-3 font-semibold text-ink"
                      >
                        Line Item ({financials.reporting_currency})
                      </th>
                      {financials.periods.map((col) => (
                        <th
                          key={col.period_label}
                          scope="col"
                          className="min-w-[128px] px-3.5 py-3 text-right font-mono font-semibold text-ink"
                        >
                          <div className="flex flex-col items-end gap-0.5">
                            <span className="inline-flex items-center gap-1">
                              {col.period_label}
                              {col.is_restated && (
                                <span
                                  title={`Amended filing (${col.form_type ?? "Restated"})`}
                                  className="rounded bg-amber-500/20 px-1 py-0.2 text-[9px] font-bold text-amber-500"
                                >
                                  AMENDED
                                </span>
                              )}
                            </span>
                            <span className="text-[10px] font-normal text-ink-muted">
                              End {formatHistoricalDate(col.period_end_date)}
                            </span>
                            {col.filing_date && (
                              <span className="text-[9px] font-normal text-ink-muted">
                                Filed {formatHistoricalDate(col.filing_date)}
                              </span>
                            )}
                          </div>
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line/60">
                    {activeRows.map((row) => (
                      <tr key={row.line_key} className="hover:bg-surface-muted/30">
                        <th
                          scope="row"
                          className="sticky left-0 z-10 border-r border-line/70 bg-surface px-4 py-2.5 font-medium text-ink"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span>{row.label}</span>
                            <span
                              className={cn(
                                "rounded px-1.5 py-0.5 text-[9px] font-semibold uppercase",
                                row.is_derived
                                  ? "bg-brand/10 text-brand"
                                  : "bg-surface-muted text-ink-muted",
                              )}
                            >
                              {row.is_derived ? "Derived" : "Reported"}
                            </span>
                          </div>
                        </th>
                        {row.values.map((cell) => {
                          const delta = showDeltas
                            ? formatDeltaPct(
                                effectiveDeltaMode === "qoq"
                                  ? cell.qoq_change_pct
                                  : cell.yoy_change_pct,
                              )
                            : null;
                          return (
                            <td
                              key={`${row.line_key}-${cell.period_label}`}
                              className="px-3.5 py-2.5 text-right font-mono tabular-nums text-ink"
                            >
                              <div className="font-semibold">
                                {formatStatementValue(
                                  cell.value,
                                  row.unit_type,
                                  financials.reporting_currency,
                                )}
                              </div>
                              {delta && (
                                <div
                                  className={cn(
                                    "text-[10px]",
                                    delta.tone === "bull" && "text-bull",
                                    delta.tone === "bear" && "text-bear",
                                    delta.tone === "neutral" && "text-ink-muted",
                                  )}
                                >
                                  {delta.text} {effectiveDeltaMode.toUpperCase()}
                                </div>
                              )}
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line bg-surface-muted/30 px-4 py-2.5 text-[11px] text-ink-muted">
                <span className="inline-flex items-center gap-1.5">
                  <ShieldCheck className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
                  Missing or inapplicable lines (such as Gross Profit for banking institutions) are
                  shown as “—” and never coerced to zero.
                </span>
                <span className="inline-flex items-center gap-1">
                  <Info className="h-3.5 w-3.5" aria-hidden="true" />
                  Values stored in exact base {financials.reporting_currency} Decimal precision.
                </span>
              </div>
            </Card>
          )}

          {/* Performance Charts View (Approved 3x2 / 3x3 Visual Grid) */}
          {subTab === "charts" && (
            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
              <FinancialMetricChart
                title="Revenue & Operating Income"
                subtitle={financials.display_unit_label}
                labels={chartLabels}
                unitKind="monetary"
                currency={financials.reporting_currency}
                series={[
                  {
                    key: "revenue",
                    label: "Revenue",
                    colorClass: "text-brand",
                    fill: "#14B8A6",
                    values: chartPoints.map((p) => toNumber(p.revenue)),
                  },
                  {
                    key: "operating_income",
                    label: "EBIT",
                    colorClass: "text-sky-400",
                    fill: "#38BDF8",
                    values: chartPoints.map((p) => toNumber(p.operating_income)),
                  },
                ]}
              />

              <FinancialMetricChart
                title="Net Income"
                subtitle={financials.display_unit_label}
                labels={chartLabels}
                unitKind="monetary"
                currency={financials.reporting_currency}
                series={[
                  {
                    key: "net_income",
                    label: "Net Income",
                    colorClass: "text-bull",
                    fill: "#22C55E",
                    values: chartPoints.map((p) => toNumber(p.net_income)),
                  },
                ]}
              />

              <FinancialMetricChart
                title="Operating & Free Cash Flow"
                subtitle={financials.display_unit_label}
                labels={chartLabels}
                unitKind="monetary"
                currency={financials.reporting_currency}
                series={[
                  {
                    key: "ocf",
                    label: "OCF",
                    colorClass: "text-brand",
                    fill: "#0F766E",
                    values: chartPoints.map((p) => toNumber(p.operating_cash_flow)),
                  },
                  {
                    key: "fcf",
                    label: "FCF",
                    colorClass: "text-bull",
                    fill: "#22C55E",
                    values: chartPoints.map((p) => toNumber(p.free_cash_flow)),
                  },
                ]}
              />

              <FinancialMetricChart
                title="Diluted EPS Trend"
                subtitle={`Per share (${financials.reporting_currency})`}
                labels={chartLabels}
                unitKind="per_share"
                currency={financials.reporting_currency}
                series={[
                  {
                    key: "eps",
                    label: "Diluted EPS",
                    colorClass: "text-brand",
                    fill: "#14B8A6",
                    values: chartPoints.map((p) => toNumber(p.eps_diluted)),
                  },
                ]}
              />

              <FinancialMetricChart
                title="Total Assets vs. Liabilities"
                subtitle={financials.display_unit_label}
                labels={chartLabels}
                unitKind="monetary"
                currency={financials.reporting_currency}
                series={[
                  {
                    key: "assets",
                    label: "Assets",
                    colorClass: "text-sky-400",
                    fill: "#38BDF8",
                    values: chartPoints.map((p) => toNumber(p.total_assets)),
                  },
                  {
                    key: "liabilities",
                    label: "Liabilities",
                    colorClass: "text-amber-500",
                    fill: "#F59E0B",
                    values: chartPoints.map((p) => toNumber(p.total_liabilities)),
                  },
                ]}
              />

              <FinancialMetricChart
                title="Cash & Equivalents vs. Debt"
                subtitle={financials.display_unit_label}
                labels={chartLabels}
                unitKind="monetary"
                currency={financials.reporting_currency}
                series={[
                  {
                    key: "cash",
                    label: "Cash",
                    colorClass: "text-bull",
                    fill: "#22C55E",
                    values: chartPoints.map((p) => toNumber(p.cash_and_equivalents)),
                  },
                  {
                    key: "debt",
                    label: "Total Debt",
                    colorClass: "text-bear",
                    fill: "#F43F5E",
                    values: chartPoints.map((p) => toNumber(p.total_debt)),
                  },
                ]}
              />

              <FinancialMetricChart
                title="Profitability Margins (%)"
                subtitle="Gross, Operating & Net Margins"
                labels={chartLabels}
                unitKind="percent"
                currency={financials.reporting_currency}
                series={[
                  {
                    key: "gross",
                    label: "Gross %",
                    colorClass: "text-sky-400",
                    fill: "#38BDF8",
                    values: chartPoints.map((p) => toNumber(p.gross_margin_pct)),
                  },
                  {
                    key: "operating",
                    label: "Operating %",
                    colorClass: "text-brand",
                    fill: "#14B8A6",
                    values: chartPoints.map((p) => toNumber(p.operating_margin_pct)),
                  },
                  {
                    key: "net",
                    label: "Net %",
                    colorClass: "text-bull",
                    fill: "#22C55E",
                    values: chartPoints.map((p) => toNumber(p.net_margin_pct)),
                  },
                ]}
              />
            </div>
          )}
        </>
      )}
    </div>
  );
}
