import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  BarChart3,
  Eye,
  NotebookPen,
  Plus,
  Search,
  Tag,
} from "lucide-react";
import type { MarketCode } from "@/config/markets";
import {
  ApiRequestError,
  createJournalEntry,
  deleteJournalEntry,
  fetchEligiblePaperTrades,
  fetchJournalEntries,
  fetchJournalStats,
  fetchJournalTags,
  linkPaperTradeToJournal,
  unlinkPaperTradeFromJournal,
  updateJournalEntry,
} from "@/lib/api-client";
import { cn } from "@/lib/cn";
import { formatCurrency } from "@/lib/formatters";
import type {
  CreateJournalEntryPayload,
  EligiblePaperTrade,
  JournalEntry,
  JournalSourceType,
  JournalStats,
  JournalStatus,
  JournalTag,
  UpdateJournalEntryPayload,
} from "@/types/journal";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { JournalEntryDetailModal } from "@/features/journal/JournalEntryDetailModal";
import { JournalEntryModal } from "@/features/journal/JournalEntryModal";
import { JournalEquityChart } from "@/features/journal/JournalEquityChart";

export function TradingJournalPage() {
  const [marketFilter, setMarketFilter] = useState<"ALL" | MarketCode>("ALL");
  const [statusFilter, setStatusFilter] = useState<"ALL" | JournalStatus>("ALL");
  const [sourceFilter, setSourceFilter] = useState<"ALL" | JournalSourceType>("ALL");
  const [tagFilter, setTagFilter] = useState<string>("");
  const [searchQuery, setSearchQuery] = useState<string>("");

  const [entries, setEntries] = useState<JournalEntry[]>([]);
  const [stats, setStats] = useState<JournalStats | null>(null);
  const [tags, setTags] = useState<JournalTag[]>([]);
  const [eligibleTrades, setEligibleTrades] = useState<EligiblePaperTrade[]>([]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [showCreateModal, setShowCreateModal] = useState(false);
  const [editingEntry, setEditingEntry] = useState<JournalEntry | null>(null);
  const [viewingEntry, setViewingEntry] = useState<JournalEntry | null>(null);

  const loadJournal = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [entryList, statsData, tagList, tradesList] = await Promise.all([
        fetchJournalEntries({
          market: marketFilter === "ALL" ? undefined : marketFilter,
          status: statusFilter === "ALL" ? undefined : statusFilter,
          source_type: sourceFilter === "ALL" ? undefined : sourceFilter,
          tag: tagFilter || undefined,
          q: searchQuery.trim() || undefined,
        }),
        fetchJournalStats(marketFilter),
        fetchJournalTags(),
        fetchEligiblePaperTrades(),
      ]);
      setEntries(entryList);
      setStats(statsData);
      setTags(tagList);
      setEligibleTrades(tradesList);
    } catch (err) {
      setError(
        err instanceof ApiRequestError ? err.message : "Could not load your trading journal.",
      );
    } finally {
      setLoading(false);
    }
  }, [marketFilter, statusFilter, sourceFilter, tagFilter, searchQuery]);

  useEffect(() => {
    void loadJournal();
  }, [loadJournal]);

  const handleCreate = async (payload: CreateJournalEntryPayload) => {
    await createJournalEntry(payload);
    setNotice("Journal entry created.");
    await loadJournal();
  };

  const handleUpdate = async (entryId: string, payload: UpdateJournalEntryPayload) => {
    const updated = await updateJournalEntry(entryId, payload);
    setNotice("Journal entry updated.");
    if (viewingEntry?.id === entryId) {
      setViewingEntry(updated);
    }
    await loadJournal();
  };

  const handleDelete = async (entryId: string) => {
    await deleteJournalEntry(entryId);
    setNotice("Journal entry deleted.");
    await loadJournal();
  };

  const handleLinkTrade = async (entryId: string, tradeId: string) => {
    const updated = await linkPaperTradeToJournal(entryId, tradeId, true);
    setViewingEntry(updated);
    setNotice("Linked simulated paper execution to journal entry.");
    await loadJournal();
  };

  const handleUnlinkTrade = async (entryId: string) => {
    const updated = await unlinkPaperTradeFromJournal(entryId);
    setViewingEntry(updated);
    setNotice("Unlinked paper execution; entry reverted to Manual Journal Entry.");
    await loadJournal();
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="brand">
              <NotebookPen className="h-3.5 w-3.5" aria-hidden="true" />
              Personal Trading Journal
            </Badge>
            <Badge variant="neutral">User-Isolated · Manual &amp; Paper-Linked</Badge>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-ink sm:text-3xl">
            Trading Journal &amp; Performance Review
          </h1>
          <p className="max-w-2xl text-sm text-ink-muted">
            Log trade setups, emotions, mistakes, and lessons across Indian (INR) and US (USD)
            markets. Open entries are never mixed into completed-trade win rates, and INR/USD
            results are never silently combined.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div
            role="group"
            aria-label="Journal market filter"
            className="inline-flex rounded-xl border border-line bg-surface p-1 shadow-sm"
          >
            {(
              [
                { value: "ALL", label: "All Markets" },
                { value: "IN", label: "India (INR ₹)" },
                { value: "US", label: "US (USD $)" },
              ] as const
            ).map((opt) => (
              <button
                key={opt.value}
                type="button"
                aria-pressed={marketFilter === opt.value}
                onClick={() => setMarketFilter(opt.value)}
                className={cn(
                  "rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors",
                  marketFilter === opt.value
                    ? "bg-brand text-brand-foreground shadow-sm"
                    : "text-ink-muted hover:text-ink",
                )}
              >
                {opt.label}
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={() => {
              setEditingEntry(null);
              setShowCreateModal(true);
            }}
            className="inline-flex items-center gap-1.5 rounded-lg bg-brand px-4 py-2 text-xs font-semibold text-brand-foreground hover:opacity-90"
          >
            <Plus className="h-4 w-4" aria-hidden="true" />
            New Journal Entry
          </button>
        </div>
      </div>

      {error && <Alert variant="error">{error}</Alert>}
      {notice && <Alert variant="success">{notice}</Alert>}

      {/* KPI Summary Cards */}
      {stats && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            <Card className="space-y-1 p-4">
              <p className="text-[11px] font-medium text-ink-muted">Total Entries</p>
              <p className="font-mono text-2xl font-bold text-ink">{stats.total_entries}</p>
              <p className="text-[11px] text-ink-muted">
                {stats.completed_entries} completed · {stats.open_entries} open
              </p>
            </Card>

            <Card className="space-y-1 p-4">
              <p className="text-[11px] font-medium text-ink-muted">Recorded Wins / Losses</p>
              <p className="font-mono text-2xl font-bold text-ink">
                <span className="text-bull">{stats.winning_trades}W</span>
                <span className="mx-1 text-ink-muted">/</span>
                <span className="text-bear">{stats.losing_trades}L</span>
              </p>
              <p className="text-[11px] text-ink-muted">
                {stats.breakeven_trades} breakeven · {stats.completed_missing_pnl_count} missing P&amp;L
              </p>
            </Card>

            <Card className="space-y-1 p-4">
              <p className="text-[11px] font-medium text-ink-muted">Completed Win Rate</p>
              <p className="font-mono text-2xl font-bold text-ink">
                {stats.win_rate_percent !== null ? `${stats.win_rate_percent}%` : "N/A"}
              </p>
              <p className="text-[11px] text-ink-muted" title={stats.win_rate_note}>
                {stats.completed_with_pnl_count > 0
                  ? `${stats.completed_with_pnl_count} valid closed record(s)`
                  : "Open trades excluded"}
              </p>
            </Card>

            <Card className="space-y-1 p-4">
              <p className="text-[11px] font-medium text-ink-muted">
                Avg Recorded P&amp;L {stats.currency ? `(${stats.currency})` : ""}
              </p>
              <p
                className={cn(
                  "font-mono text-xl font-bold tabular-nums",
                  stats.average_pnl === null
                    ? "text-ink-muted"
                    : Number(stats.average_pnl) > 0
                      ? "text-bull"
                      : Number(stats.average_pnl) < 0
                        ? "text-bear"
                        : "text-ink",
                )}
              >
                {stats.average_pnl !== null && stats.currency
                  ? `${Number(stats.average_pnl) > 0 ? "+" : ""}${formatCurrency(stats.average_pnl, stats.currency)}`
                  : "Separated"}
              </p>
              <p className="text-[11px] text-ink-muted">
                {stats.currency
                  ? `Net: ${stats.total_recorded_pnl !== null ? formatCurrency(stats.total_recorded_pnl, stats.currency) : "—"}`
                  : "Filter IN or US to aggregate"}
              </p>
            </Card>

            <Card className="space-y-1 p-4">
              <p className="text-[11px] font-medium text-ink-muted">Avg Expected R:R</p>
              <p className="font-mono text-2xl font-bold text-ink">
                {stats.average_risk_reward ? `1 : ${stats.average_risk_reward}` : "—"}
              </p>
              <p className="text-[11px] text-ink-muted">
                {stats.linked_paper_entries} paper-linked · {stats.manual_entries} manual
              </p>
            </Card>
          </div>

          <Alert variant="info" title="Honest Statistics Transparency">
            {stats.win_rate_note}
            {stats.pnl_aggregation_note ? ` ${stats.pnl_aggregation_note}` : ""}
          </Alert>

          {/* Per-Currency Breakdown Strip (when viewing ALL markets) */}
          {marketFilter === "ALL" && stats.currency_summaries.length > 0 && (
            <div className="grid gap-4 md:grid-cols-2">
              {stats.currency_summaries.map((cs) => (
                <Card key={cs.market} className="flex items-center justify-between gap-3 p-4">
                  <div className="space-y-0.5">
                    <div className="flex items-center gap-2">
                      <Badge variant={cs.market === "IN" ? "bull" : "brand"}>
                        {cs.market === "IN" ? "India · INR ₹" : "US · USD $"}
                      </Badge>
                      <span className="text-xs text-ink-muted">
                        {cs.total_entries} entries ({cs.completed_entries} closed · {cs.open_entries}{" "}
                        open)
                      </span>
                    </div>
                    <p className="text-xs text-ink-muted">
                      Win rate: {cs.win_rate_percent !== null ? `${cs.win_rate_percent}%` : "N/A"} ·
                      Avg P&amp;L:{" "}
                      {cs.average_pnl !== null
                        ? formatCurrency(cs.average_pnl, cs.currency)
                        : "—"}
                    </p>
                  </div>
                  <div className="text-right font-mono">
                    <span className="block text-[11px] text-ink-muted">Net Recorded P&amp;L</span>
                    <strong
                      className={cn(
                        "text-sm",
                        cs.total_recorded_pnl === null
                          ? "text-ink-muted"
                          : Number(cs.total_recorded_pnl) > 0
                            ? "text-bull"
                            : Number(cs.total_recorded_pnl) < 0
                              ? "text-bear"
                              : "text-ink",
                      )}
                    >
                      {cs.total_recorded_pnl !== null
                        ? `${Number(cs.total_recorded_pnl) > 0 ? "+" : ""}${formatCurrency(cs.total_recorded_pnl, cs.currency)}`
                        : "—"}
                    </strong>
                  </div>
                </Card>
              ))}
            </div>
          )}

          {/* Equity Curve + Common Mistakes */}
          <div className="grid gap-6 lg:grid-cols-12">
            <div className="lg:col-span-8">
              <JournalEquityChart
                points={stats.equity_curve}
                currency={stats.currency}
                note={stats.pnl_aggregation_note}
              />
            </div>

            <Card className="space-y-3 p-5 lg:col-span-4">
              <div className="flex items-center gap-2">
                <AlertTriangle className="h-4 w-4 text-warning" aria-hidden="true" />
                <h2 className="text-sm font-bold text-ink">Commonly Recorded Mistakes</h2>
              </div>
              {stats.common_mistakes.length === 0 ? (
                <p className="text-xs text-ink-muted">
                  No behavioral or execution mistakes logged yet. Tagging mistakes helps spot
                  recurring patterns.
                </p>
              ) : (
                <ul className="space-y-2 text-xs">
                  {stats.common_mistakes.map((item) => (
                    <li
                      key={item.mistake}
                      className="flex items-center justify-between rounded-lg border border-line bg-surface-muted/50 px-3 py-2"
                    >
                      <span className="font-medium text-ink">{item.mistake}</span>
                      <Badge variant="warning">{item.count}×</Badge>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>

          {/* Strategy-Wise Performance Table */}
          {stats.strategy_performance.length > 0 && (
            <Card className="space-y-3 p-5">
              <div className="flex items-center gap-2">
                <BarChart3 className="h-4 w-4 text-brand" aria-hidden="true" />
                <h2 className="text-sm font-bold text-ink">Strategy-Wise Performance</h2>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-line text-[11px] uppercase tracking-wider text-ink-muted">
                    <tr>
                      <th className="py-2 pr-3 font-semibold">Strategy</th>
                      <th className="py-2 pr-3 font-semibold">Market</th>
                      <th className="py-2 pr-3 text-right font-semibold">Entries (Closed)</th>
                      <th className="py-2 pr-3 text-right font-semibold">W / L</th>
                      <th className="py-2 pr-3 text-right font-semibold">Win Rate</th>
                      <th className="py-2 pr-3 text-right font-semibold">Avg P&amp;L</th>
                      <th className="py-2 text-right font-semibold">Avg R:R</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line font-mono tabular-nums">
                    {stats.strategy_performance.map((row) => (
                      <tr key={`${row.strategy_name}-${row.market}`}>
                        <td className="py-2.5 pr-3 font-sans font-semibold text-ink">
                          {row.strategy_name}
                        </td>
                        <td className="py-2.5 pr-3 font-sans">
                          <Badge variant="neutral">
                            {row.market} · {row.currency}
                          </Badge>
                        </td>
                        <td className="py-2.5 pr-3 text-right text-ink">
                          {row.total_entries} ({row.completed_entries})
                        </td>
                        <td className="py-2.5 pr-3 text-right">
                          <span className="text-bull">{row.winning_trades}</span> /{" "}
                          <span className="text-bear">{row.losing_trades}</span>
                        </td>
                        <td className="py-2.5 pr-3 text-right text-ink">
                          {row.win_rate_percent !== null ? `${row.win_rate_percent}%` : "N/A"}
                        </td>
                        <td className="py-2.5 pr-3 text-right text-ink">
                          {row.average_pnl !== null
                            ? formatCurrency(row.average_pnl, row.currency)
                            : "—"}
                        </td>
                        <td className="py-2.5 text-right text-ink-muted">
                          {row.average_expected_rr ? `1:${row.average_expected_rr}` : "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}
        </>
      )}

      {/* Search, Filters & Tag Chips */}
      <Card className="space-y-4 p-5">
        <div className="flex flex-wrap items-center gap-3">
          <div className="relative min-w-[220px] flex-1">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
              aria-hidden="true"
            />
            <input
              type="search"
              aria-label="Search journal entries"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search symbol, strategy, notes, lessons…"
              className="w-full rounded-lg border border-line bg-canvas py-2 pl-9 pr-3 text-xs text-ink"
            />
          </div>

          <select
            aria-label="Filter by status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as "ALL" | JournalStatus)}
            className="rounded-lg border border-line bg-canvas px-3 py-2 text-xs font-semibold text-ink"
          >
            <option value="ALL">All Statuses</option>
            <option value="OPEN">Open</option>
            <option value="COMPLETED">Completed</option>
          </select>

          <select
            aria-label="Filter by source"
            value={sourceFilter}
            onChange={(e) => setSourceFilter(e.target.value as "ALL" | JournalSourceType)}
            className="rounded-lg border border-line bg-canvas px-3 py-2 text-xs font-semibold text-ink"
          >
            <option value="ALL">All Sources</option>
            <option value="PAPER_TRADE">Linked Paper Trades</option>
            <option value="MANUAL">Manual Entries Only</option>
          </select>
        </div>

        {tags.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-ink-muted">
              <Tag className="h-3 w-3" aria-hidden="true" />
              Tags:
            </span>
            <button
              type="button"
              onClick={() => setTagFilter("")}
              className={cn(
                "rounded-full border px-2.5 py-0.5 text-[11px] font-semibold",
                tagFilter === ""
                  ? "border-brand bg-brand/15 text-brand"
                  : "border-line bg-surface-muted text-ink-muted",
              )}
            >
              All
            </button>
            {tags.map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setTagFilter(tagFilter === t.slug ? "" : t.slug)}
                className={cn(
                  "rounded-full border px-2.5 py-0.5 text-[11px] font-semibold",
                  tagFilter === t.slug
                    ? "border-brand bg-brand/15 text-brand"
                    : "border-line bg-surface-muted text-ink-muted hover:text-ink",
                )}
              >
                #{t.name} ({t.usage_count})
              </button>
            ))}
          </div>
        )}

        {/* Entries Table */}
        {loading ? (
          <p className="py-8 text-center text-xs text-ink-muted">Loading journal entries…</p>
        ) : entries.length === 0 ? (
          <div className="rounded-xl border border-line bg-surface-muted/40 p-6 text-center">
            <p className="text-sm font-semibold text-ink">No journal entries match your filters</p>
            <p className="mt-1 text-xs text-ink-muted">
              Create your first manual observation or link an executed simulated paper trade to
              start building disciplined review habits.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-line text-[11px] uppercase tracking-wider text-ink-muted">
                <tr>
                  <th className="py-2 pr-3 font-semibold">Date &amp; Symbol</th>
                  <th className="py-2 pr-3 font-semibold">Source &amp; Status</th>
                  <th className="py-2 pr-3 font-semibold">Strategy &amp; Tags</th>
                  <th className="py-2 pr-3 text-right font-semibold">Entry / Exit</th>
                  <th className="py-2 pr-3 text-right font-semibold">Recorded P&amp;L</th>
                  <th className="py-2 text-right font-semibold">Inspect</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {entries.map((entry) => {
                  const pnl = entry.actual_pnl !== null ? Number(entry.actual_pnl) : null;
                  return (
                    <tr key={entry.id} className="hover:bg-surface-muted/50">
                      <td className="py-3 pr-3">
                        <span className="block font-mono font-bold text-ink">
                          {entry.symbol}{" "}
                          <span className="text-[10px] font-normal text-ink-muted">
                            ({entry.market} · {entry.currency})
                          </span>
                        </span>
                        <span className="block font-mono text-[11px] text-ink-muted">
                          {new Date(entry.entry_date).toLocaleDateString()}
                        </span>
                      </td>
                      <td className="py-3 pr-3">
                        <div className="flex flex-wrap gap-1">
                          <Badge
                            variant={entry.source_type === "PAPER_TRADE" ? "brand" : "neutral"}
                          >
                            {entry.source_type === "PAPER_TRADE" ? "Paper Trade" : "Manual"}
                          </Badge>
                          <Badge variant={entry.status === "COMPLETED" ? "bull" : "warning"}>
                            {entry.status}
                          </Badge>
                        </div>
                      </td>
                      <td className="py-3 pr-3">
                        <span className="block font-medium text-ink">
                          {entry.strategy_name ?? "Unclassified"}
                        </span>
                        {entry.tags.length > 0 && (
                          <span className="block text-[11px] text-ink-muted">
                            {entry.tags.map((t) => `#${t}`).join(" ")}
                          </span>
                        )}
                      </td>
                      <td className="py-3 pr-3 text-right font-mono tabular-nums text-ink">
                        <span className="block">
                          {formatCurrency(entry.entry_price, entry.currency)}
                        </span>
                        <span className="block text-[11px] text-ink-muted">
                          {entry.exit_price
                            ? `→ ${formatCurrency(entry.exit_price, entry.currency)}`
                            : `Qty ${Number(entry.quantity)}`}
                        </span>
                      </td>
                      <td
                        className={cn(
                          "py-3 pr-3 text-right font-mono font-semibold tabular-nums",
                          pnl === null
                            ? "text-ink-muted"
                            : pnl > 0
                              ? "text-bull"
                              : pnl < 0
                                ? "text-bear"
                                : "text-ink",
                        )}
                      >
                        {pnl !== null
                          ? `${pnl > 0 ? "+" : ""}${formatCurrency(pnl, entry.currency)}`
                          : entry.status === "OPEN"
                            ? "Open"
                            : "—"}
                      </td>
                      <td className="py-3 text-right">
                        <button
                          type="button"
                          onClick={() => setViewingEntry(entry)}
                          className="inline-flex items-center gap-1 rounded-lg border border-line bg-surface-muted px-2.5 py-1 text-[11px] font-semibold text-ink hover:bg-line/40"
                        >
                          <Eye className="h-3 w-3" aria-hidden="true" />
                          View
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {(showCreateModal || editingEntry) && (
        <JournalEntryModal
          initialEntry={editingEntry}
          eligibleTrades={eligibleTrades}
          defaultMarket={marketFilter === "US" ? "US" : "IN"}
          onClose={() => {
            setShowCreateModal(false);
            setEditingEntry(null);
          }}
          onCreate={handleCreate}
          onUpdate={handleUpdate}
        />
      )}

      {viewingEntry && !editingEntry && (
        <JournalEntryDetailModal
          entry={viewingEntry}
          eligibleTrades={eligibleTrades}
          onClose={() => setViewingEntry(null)}
          onEdit={(entry) => {
            setViewingEntry(null);
            setEditingEntry(entry);
          }}
          onDelete={handleDelete}
          onLinkTrade={handleLinkTrade}
          onUnlinkTrade={handleUnlinkTrade}
        />
      )}
    </div>
  );
}
