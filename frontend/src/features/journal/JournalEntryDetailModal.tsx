import { useState } from "react";
import { Edit3, Link2, Trash2, Unlink, X } from "lucide-react";
import { cn } from "@/lib/cn";
import { formatCurrency } from "@/lib/formatters";
import type { EligiblePaperTrade, JournalEntry } from "@/types/journal";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";

interface JournalEntryDetailModalProps {
  entry: JournalEntry;
  eligibleTrades: EligiblePaperTrade[];
  onClose: () => void;
  onEdit: (entry: JournalEntry) => void;
  onDelete: (entryId: string) => Promise<void>;
  onLinkTrade: (entryId: string, tradeId: string) => Promise<void>;
  onUnlinkTrade: (entryId: string) => Promise<void>;
}

export function JournalEntryDetailModal({
  entry,
  eligibleTrades,
  onClose,
  onEdit,
  onDelete,
  onLinkTrade,
  onUnlinkTrade,
}: JournalEntryDetailModalProps) {
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [selectedTradeId, setSelectedTradeId] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const linkableTrades = eligibleTrades.filter(
    (t) => !t.already_linked && t.market === entry.market,
  );

  const handleLink = async () => {
    if (!selectedTradeId) return;
    setBusy(true);
    setError(null);
    try {
      await onLinkTrade(entry.id, selectedTradeId);
      setSelectedTradeId("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not link paper trade.");
    } finally {
      setBusy(false);
    }
  };

  const handleUnlink = async () => {
    setBusy(true);
    setError(null);
    try {
      await onUnlinkTrade(entry.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not unlink paper trade.");
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmDelete = async () => {
    setBusy(true);
    setError(null);
    try {
      await onDelete(entry.id);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete entry.");
    } finally {
      setBusy(false);
    }
  };

  const pnlNum = entry.actual_pnl !== null ? Number(entry.actual_pnl) : null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={`Journal entry detail for ${entry.symbol}`}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4"
    >
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-line bg-surface p-6 shadow-xl">
        <div className="flex items-start justify-between gap-3 border-b border-line pb-4">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="font-mono text-xl font-bold text-ink">{entry.symbol}</h2>
              <Badge variant="neutral">
                {entry.market} · {entry.currency} · {entry.direction}
              </Badge>
              <Badge variant={entry.status === "COMPLETED" ? "bull" : "warning"}>
                {entry.status}
              </Badge>
              <Badge variant={entry.source_type === "PAPER_TRADE" ? "brand" : "neutral"}>
                {entry.source_label}
              </Badge>
            </div>
            <p className="text-xs text-ink-muted">
              {entry.strategy_name ? `Strategy: ${entry.strategy_name}` : "Unclassified Setup"} ·
              Entry {new Date(entry.entry_date).toLocaleString()}
              {entry.exit_date ? ` → Exit ${new Date(entry.exit_date).toLocaleString()}` : ""}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close detail"
            className="rounded-lg border border-line p-1.5 text-ink-muted hover:text-ink"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {error && (
          <div className="mt-4">
            <Alert variant="error">{error}</Alert>
          </div>
        )}

        {/* Trade Metrics Grid */}
        <div className="mt-4 grid gap-3 sm:grid-cols-3">
          <div className="rounded-xl border border-line bg-surface-muted/60 p-3 font-mono text-xs">
            <span className="block text-[11px] text-ink-muted">Entry Price</span>
            <strong className="text-sm text-ink">
              {formatCurrency(entry.entry_price, entry.currency)}
            </strong>
          </div>
          <div className="rounded-xl border border-line bg-surface-muted/60 p-3 font-mono text-xs">
            <span className="block text-[11px] text-ink-muted">Exit Price</span>
            <strong className="text-sm text-ink">
              {entry.exit_price ? formatCurrency(entry.exit_price, entry.currency) : "Open / —"}
            </strong>
          </div>
          <div className="rounded-xl border border-line bg-surface-muted/60 p-3 font-mono text-xs">
            <span className="block text-[11px] text-ink-muted">Quantity · Fees</span>
            <strong className="text-sm text-ink">
              {Number(entry.quantity)} sh · {formatCurrency(entry.fees, entry.currency)}
            </strong>
          </div>
          <div className="rounded-xl border border-line bg-surface-muted/60 p-3 font-mono text-xs">
            <span className="block text-[11px] text-ink-muted">Stop-Loss / Target</span>
            <strong className="text-ink">
              {entry.stop_loss ? formatCurrency(entry.stop_loss, entry.currency) : "—"} /{" "}
              {entry.target_price ? formatCurrency(entry.target_price, entry.currency) : "—"}
            </strong>
          </div>
          <div className="rounded-xl border border-line bg-surface-muted/60 p-3 font-mono text-xs">
            <span className="block text-[11px] text-ink-muted">Expected R:R</span>
            <strong className="text-sm text-ink">
              {entry.expected_rr ? `1 : ${entry.expected_rr}` : "Not set"}
            </strong>
          </div>
          <div className="rounded-xl border border-line bg-surface-muted/60 p-3 font-mono text-xs">
            <span className="block text-[11px] text-ink-muted">Recorded Result</span>
            <strong
              className={cn(
                "text-sm",
                pnlNum === null
                  ? "text-ink-muted"
                  : pnlNum > 0
                    ? "text-bull"
                    : pnlNum < 0
                      ? "text-bear"
                      : "text-ink",
              )}
            >
              {pnlNum !== null
                ? `${pnlNum > 0 ? "+" : ""}${formatCurrency(pnlNum, entry.currency)}`
                : entry.status === "OPEN"
                  ? "Open trade"
                  : "Not recorded"}
            </strong>
          </div>
        </div>

        {/* Linked Paper Execution Metadata / Link-Unlink Controls */}
        <div className="mt-4 space-y-2 rounded-xl border border-line bg-surface-muted/40 p-3.5 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-semibold text-ink">Execution Provenance</span>
            {entry.linked_trade_id && (
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleUnlink()}
                className="inline-flex items-center gap-1 rounded-lg border border-line bg-surface px-2.5 py-1 text-[11px] font-semibold text-ink-muted hover:text-ink"
              >
                <Unlink className="h-3 w-3" aria-hidden="true" />
                Unlink Paper Trade
              </button>
            )}
          </div>

          {entry.linked_trade ? (
            <p className="font-mono text-[11px] text-ink-muted">
              Linked Simulated {entry.linked_trade.side} · {Number(entry.linked_trade.executed_qty)}{" "}
              {entry.linked_trade.symbol} ({entry.linked_trade.exchange}) @{" "}
              {formatCurrency(entry.linked_trade.executed_price, entry.linked_trade.currency)} ·
              Simulated Fee:{" "}
              {formatCurrency(entry.linked_trade.simulated_fee, entry.linked_trade.currency)} ·{" "}
              {new Date(entry.linked_trade.executed_at).toLocaleString()}
            </p>
          ) : entry.source_type === "MANUAL" ? (
            <div className="space-y-2">
              <p className="text-[11px] text-ink-muted">
                Manual observation record — not verified as an executed trade. You can optionally
                attach an eligible {entry.market} simulated paper execution below.
              </p>
              {linkableTrades.length > 0 && (
                <div className="flex flex-wrap gap-2">
                  <select
                    aria-label="Select paper execution to link"
                    value={selectedTradeId}
                    onChange={(e) => setSelectedTradeId(e.target.value)}
                    className="flex-1 rounded-lg border border-line bg-canvas px-2.5 py-1.5 font-mono text-[11px] text-ink"
                  >
                    <option value="">Choose eligible {entry.market} paper trade…</option>
                    {linkableTrades.map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.symbol} · {t.side} {Number(t.executed_qty)} @{" "}
                        {formatCurrency(t.executed_price, t.currency)} (
                        {new Date(t.executed_at).toLocaleDateString()})
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    disabled={!selectedTradeId || busy}
                    onClick={() => void handleLink()}
                    className="inline-flex items-center gap-1 rounded-lg bg-brand px-3 py-1.5 text-[11px] font-semibold text-brand-foreground disabled:opacity-50"
                  >
                    <Link2 className="h-3 w-3" aria-hidden="true" />
                    Link Execution
                  </button>
                </div>
              )}
            </div>
          ) : (
            <p className="text-[11px] text-ink-muted">
              Originally linked to a simulated paper execution that was cleared during a paper
              account reset.
            </p>
          )}
        </div>

        {/* Qualitative Reflection Sections */}
        <div className="mt-4 space-y-3 text-xs">
          {entry.entry_reason && (
            <div>
              <p className="font-semibold text-ink">Reason for Entering</p>
              <p className="mt-0.5 leading-relaxed text-ink-muted">{entry.entry_reason}</p>
            </div>
          )}
          {entry.exit_reason && (
            <div>
              <p className="font-semibold text-ink">Reason for Exiting</p>
              <p className="mt-0.5 leading-relaxed text-ink-muted">{entry.exit_reason}</p>
            </div>
          )}
          {entry.emotional_state && (
            <div>
              <p className="font-semibold text-ink">Emotional State</p>
              <p className="mt-0.5 text-ink-muted">{entry.emotional_state}</p>
            </div>
          )}
          {entry.lessons_learned && (
            <div>
              <p className="font-semibold text-ink">Lessons Learned</p>
              <p className="mt-0.5 leading-relaxed text-ink-muted">{entry.lessons_learned}</p>
            </div>
          )}
          {entry.notes && (
            <div>
              <p className="font-semibold text-ink">Additional Notes</p>
              <p className="mt-0.5 leading-relaxed text-ink-muted">{entry.notes}</p>
            </div>
          )}

          {entry.tags.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="font-semibold text-ink">Tags:</span>
              {entry.tags.map((tag) => (
                <Badge key={tag} variant="neutral">
                  #{tag}
                </Badge>
              ))}
            </div>
          )}

          {entry.mistakes.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="font-semibold text-ink">Mistakes:</span>
              {entry.mistakes.map((m) => (
                <Badge key={m} variant="warning">
                  {m}
                </Badge>
              ))}
            </div>
          )}
        </div>

        {/* Footer Actions */}
        <div className="mt-6 flex flex-wrap items-center justify-between gap-2 border-t border-line pt-4">
          {!confirmDelete ? (
            <button
              type="button"
              onClick={() => setConfirmDelete(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-bear/40 bg-bear/10 px-3 py-2 text-xs font-semibold text-bear hover:bg-bear/15"
            >
              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
              Delete Entry
            </button>
          ) : (
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold text-bear">Confirm delete?</span>
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleConfirmDelete()}
                className="rounded-lg bg-bear px-3 py-1.5 text-xs font-semibold text-white"
              >
                Yes, Delete
              </button>
              <button
                type="button"
                onClick={() => setConfirmDelete(false)}
                className="rounded-lg border border-line px-3 py-1.5 text-xs font-semibold text-ink"
              >
                Cancel
              </button>
            </div>
          )}

          <button
            type="button"
            onClick={() => onEdit(entry)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-brand px-4 py-2 text-xs font-semibold text-brand-foreground hover:opacity-90"
          >
            <Edit3 className="h-3.5 w-3.5" aria-hidden="true" />
            Edit Entry
          </button>
        </div>
      </div>
    </div>
  );
}
