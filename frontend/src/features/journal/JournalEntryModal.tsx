import { useState, type FormEvent } from "react";
import { Link2, X } from "lucide-react";
import { MARKETS, type MarketCode } from "@/config/markets";
import { cn } from "@/lib/cn";
import { formatCurrency } from "@/lib/formatters";
import type {
  CreateJournalEntryPayload,
  EligiblePaperTrade,
  JournalEntry,
  JournalStatus,
  UpdateJournalEntryPayload,
} from "@/types/journal";
import { Alert } from "@/components/ui/Alert";

const EMOTION_OPTIONS = [
  "Calm & Disciplined",
  "Focused",
  "Confident",
  "Hesitant",
  "Anxious",
  "FOMO",
  "Overconfident",
  "Frustrated",
];

const COMMON_MISTAKES = [
  "Chased Extended Entry",
  "Moved Stop-Loss",
  "Oversized Position",
  "Exited Too Early",
  "Ignored Trading Plan",
  "Entered Without Stop-Loss",
  "Revenge Trading",
  "Overtrading",
];

function toDatetimeLocal(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function nowDatetimeLocal(): string {
  return toDatetimeLocal(new Date().toISOString());
}

interface JournalEntryModalProps {
  initialEntry?: JournalEntry | null;
  eligibleTrades: EligiblePaperTrade[];
  defaultMarket: MarketCode;
  onClose: () => void;
  onCreate: (payload: CreateJournalEntryPayload) => Promise<void>;
  onUpdate: (entryId: string, payload: UpdateJournalEntryPayload) => Promise<void>;
}

export function JournalEntryModal({
  initialEntry,
  eligibleTrades,
  defaultMarket,
  onClose,
  onCreate,
  onUpdate,
}: JournalEntryModalProps) {
  const isEditing = Boolean(initialEntry);
  const unlinkedTrades = eligibleTrades.filter((t) => !t.already_linked);

  const [linkedTradeId, setLinkedTradeId] = useState<string>(initialEntry?.linked_trade_id ?? "");
  const [market, setMarket] = useState<MarketCode>(initialEntry?.market ?? defaultMarket);
  const [symbol, setSymbol] = useState(initialEntry?.symbol ?? "");
  const [strategyName, setStrategyName] = useState(initialEntry?.strategy_name ?? "");
  const [status, setStatus] = useState<JournalStatus>(initialEntry?.status ?? "OPEN");
  const [entryDate, setEntryDate] = useState(
    initialEntry ? toDatetimeLocal(initialEntry.entry_date) : nowDatetimeLocal(),
  );
  const [exitDate, setExitDate] = useState(toDatetimeLocal(initialEntry?.exit_date));
  const [entryPrice, setEntryPrice] = useState(initialEntry?.entry_price ?? "");
  const [exitPrice, setExitPrice] = useState(initialEntry?.exit_price ?? "");
  const [quantity, setQuantity] = useState(
    initialEntry ? String(Number(initialEntry.quantity)) : "",
  );
  const [stopLoss, setStopLoss] = useState(initialEntry?.stop_loss ?? "");
  const [targetPrice, setTargetPrice] = useState(initialEntry?.target_price ?? "");
  const [fees, setFees] = useState(initialEntry?.fees ?? "0");
  const [actualPnl, setActualPnl] = useState(initialEntry?.actual_pnl ?? "");
  const [entryReason, setEntryReason] = useState(initialEntry?.entry_reason ?? "");
  const [exitReason, setExitReason] = useState(initialEntry?.exit_reason ?? "");
  const [notes, setNotes] = useState(initialEntry?.notes ?? "");
  const [emotionalState, setEmotionalState] = useState(initialEntry?.emotional_state ?? "");
  const [lessonsLearned, setLessonsLearned] = useState(initialEntry?.lessons_learned ?? "");
  const [tagsText, setTagsText] = useState((initialEntry?.tags ?? []).join(", "));
  const [mistakes, setMistakes] = useState<string[]>(initialEntry?.mistakes ?? []);

  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const currency = MARKETS[market].currency;

  const handleSelectEligibleTrade = (tradeId: string) => {
    setLinkedTradeId(tradeId);
    if (!tradeId) return;
    const match = unlinkedTrades.find((t) => t.id === tradeId);
    if (!match) return;
    setMarket(match.market);
    setSymbol(match.symbol);
    setQuantity(String(Number(match.executed_qty)));
    setFees(match.simulated_fee);
    if (match.side === "BUY") {
      setEntryPrice(match.executed_price);
      setEntryDate(toDatetimeLocal(match.executed_at));
      setStatus("OPEN");
      setActualPnl("");
    } else {
      setExitPrice(match.executed_price);
      setExitDate(toDatetimeLocal(match.executed_at));
      setStatus("COMPLETED");
      if (!entryPrice) {
        setEntryPrice(match.executed_price);
      }
      if (match.simulated_realized_pnl !== null) {
        setActualPnl(match.simulated_realized_pnl);
      }
    }
  };

  const toggleMistake = (label: string) => {
    setMistakes((prev) =>
      prev.includes(label) ? prev.filter((item) => item !== label) : [...prev, label],
    );
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);

    const parsedTags = tagsText
      .split(",")
      .map((t) => t.trim())
      .filter(Boolean);

    const isoEntry = new Date(entryDate).toISOString();
    const isoExit = exitDate ? new Date(exitDate).toISOString() : null;

    setSaving(true);
    try {
      if (isEditing && initialEntry) {
        await onUpdate(initialEntry.id, {
          symbol: symbol.trim().toUpperCase(),
          market,
          strategy_name: strategyName.trim() || null,
          status,
          entry_date: isoEntry,
          exit_date: status === "COMPLETED" ? isoExit : null,
          entry_price: entryPrice,
          exit_price: status === "COMPLETED" && exitPrice ? exitPrice : null,
          clear_exit_fields: status === "OPEN" || (!exitDate && !exitPrice),
          quantity,
          stop_loss: stopLoss || null,
          target_price: targetPrice || null,
          fees: fees || "0",
          actual_pnl: status === "COMPLETED" && actualPnl !== "" ? actualPnl : null,
          clear_actual_pnl: status === "OPEN" || actualPnl === "",
          entry_reason: entryReason.trim() || null,
          exit_reason: exitReason.trim() || null,
          notes: notes.trim() || null,
          emotional_state: emotionalState || null,
          lessons_learned: lessonsLearned.trim() || null,
          tags: parsedTags,
          mistakes,
        });
      } else {
        await onCreate({
          symbol: symbol.trim().toUpperCase(),
          market,
          strategy_name: strategyName.trim() || null,
          status,
          entry_date: isoEntry,
          exit_date: status === "COMPLETED" ? isoExit : null,
          entry_price: entryPrice,
          exit_price: status === "COMPLETED" && exitPrice ? exitPrice : null,
          quantity,
          stop_loss: stopLoss || null,
          target_price: targetPrice || null,
          fees: fees || "0",
          actual_pnl: status === "COMPLETED" && actualPnl !== "" ? actualPnl : null,
          entry_reason: entryReason.trim() || null,
          exit_reason: exitReason.trim() || null,
          notes: notes.trim() || null,
          emotional_state: emotionalState || null,
          lessons_learned: lessonsLearned.trim() || null,
          tags: parsedTags,
          mistakes,
          linked_trade_id: linkedTradeId || null,
        });
      }
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save journal entry.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={isEditing ? "Edit journal entry" : "New journal entry"}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4"
    >
      <div className="max-h-[92vh] w-full max-w-3xl overflow-y-auto rounded-2xl border border-line bg-surface p-6 shadow-xl">
        <div className="mb-4 flex items-center justify-between gap-2 border-b border-line pb-3">
          <div>
            <h2 className="text-lg font-bold text-ink">
              {isEditing ? `Edit Journal Entry — ${initialEntry?.symbol}` : "New Journal Entry"}
            </h2>
            <p className="text-xs text-ink-muted">
              Long-only equity journal · Explicitly tracks manual logs vs. linked paper executions
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="rounded-lg border border-line p-1.5 text-ink-muted hover:text-ink"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {error && (
          <div className="mb-4">
            <Alert variant="error">{error}</Alert>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          {/* Optional Link to Paper Trade Execution (on Create) */}
          {!isEditing && (
            <div className="space-y-1.5 rounded-xl border border-brand/30 bg-brand/5 p-3.5">
              <label
                htmlFor="journal-link-trade"
                className="flex items-center gap-1.5 text-xs font-semibold text-ink"
              >
                <Link2 className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
                Optionally Link a Simulated Paper Execution
              </label>
              <select
                id="journal-link-trade"
                value={linkedTradeId}
                onChange={(e) => handleSelectEligibleTrade(e.target.value)}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-xs text-ink"
              >
                <option value="">Manual entry (not linked to any simulated execution)</option>
                {unlinkedTrades.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.symbol} ({t.market}) · {t.side} {Number(t.executed_qty)} @{" "}
                    {formatCurrency(t.executed_price, t.currency)} ·{" "}
                    {new Date(t.executed_at).toLocaleDateString()}
                  </option>
                ))}
              </select>
              <p className="text-[11px] text-ink-muted">
                Manual entries are clearly labelled as unexecuted personal notes; linked trades
                attach your verified paper execution metadata.
              </p>
            </div>
          )}

          {/* Market, Symbol, Status, Strategy */}
          <div className="grid gap-3 sm:grid-cols-4">
            <div className="space-y-1">
              <label htmlFor="je-market" className="block text-xs font-medium text-ink">
                Market
              </label>
              <select
                id="je-market"
                value={market}
                disabled={Boolean(linkedTradeId)}
                onChange={(e) => setMarket(e.target.value as MarketCode)}
                className="w-full rounded-lg border border-line bg-canvas px-2.5 py-2 text-xs font-semibold text-ink disabled:opacity-60"
              >
                <option value="IN">India (INR ₹)</option>
                <option value="US">US (USD $)</option>
              </select>
            </div>
            <div className="space-y-1">
              <label htmlFor="je-symbol" className="block text-xs font-medium text-ink">
                Instrument Symbol *
              </label>
              <input
                id="je-symbol"
                type="text"
                required
                maxLength={24}
                value={symbol}
                onChange={(e) => setSymbol(e.target.value.toUpperCase())}
                placeholder={market === "IN" ? "RELIANCE" : "AAPL"}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-xs text-ink"
              />
            </div>
            <div className="space-y-1">
              <label htmlFor="je-status" className="block text-xs font-medium text-ink">
                Record Status
              </label>
              <select
                id="je-status"
                value={status}
                onChange={(e) => {
                  const next = e.target.value as JournalStatus;
                  setStatus(next);
                  if (next === "OPEN") {
                    setActualPnl("");
                  }
                }}
                className="w-full rounded-lg border border-line bg-canvas px-2.5 py-2 text-xs font-semibold text-ink"
              >
                <option value="OPEN">Open (In Progress)</option>
                <option value="COMPLETED">Completed (Closed)</option>
              </select>
            </div>
            <div className="space-y-1">
              <label htmlFor="je-strategy" className="block text-xs font-medium text-ink">
                Strategy / Setup
              </label>
              <input
                id="je-strategy"
                type="text"
                maxLength={80}
                value={strategyName}
                onChange={(e) => setStrategyName(e.target.value)}
                placeholder="e.g. Breakout Pullback"
                className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-xs text-ink"
              />
            </div>
          </div>

          {/* Dates & Core Prices */}
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="space-y-1">
              <label htmlFor="je-entry-date" className="block text-xs font-medium text-ink">
                Entry Date &amp; Time *
              </label>
              <input
                id="je-entry-date"
                type="datetime-local"
                required
                value={entryDate}
                onChange={(e) => setEntryDate(e.target.value)}
                className="w-full rounded-lg border border-line bg-canvas px-2.5 py-2 font-mono text-xs text-ink"
              />
            </div>
            <div className="space-y-1">
              <label htmlFor="je-entry-price" className="block text-xs font-medium text-ink">
                Entry Price ({currency}) *
              </label>
              <input
                id="je-entry-price"
                type="number"
                min="0.0001"
                step="any"
                required
                value={entryPrice}
                onChange={(e) => setEntryPrice(e.target.value)}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-xs text-ink"
              />
            </div>
            <div className="space-y-1">
              <label htmlFor="je-quantity" className="block text-xs font-medium text-ink">
                Quantity (shares) *
              </label>
              <input
                id="je-quantity"
                type="number"
                min="0.0001"
                step="any"
                required
                value={quantity}
                onChange={(e) => setQuantity(e.target.value)}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-xs text-ink"
              />
            </div>
          </div>

          {/* Stop-Loss, Target, Fees */}
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="space-y-1">
              <label htmlFor="je-stop-loss" className="block text-xs font-medium text-ink">
                Stop-Loss ({currency})
              </label>
              <input
                id="je-stop-loss"
                type="number"
                min="0.0001"
                step="any"
                value={stopLoss}
                onChange={(e) => setStopLoss(e.target.value)}
                placeholder="Below entry"
                className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-xs text-ink"
              />
            </div>
            <div className="space-y-1">
              <label htmlFor="je-target" className="block text-xs font-medium text-ink">
                Target Price ({currency})
              </label>
              <input
                id="je-target"
                type="number"
                min="0.0001"
                step="any"
                value={targetPrice}
                onChange={(e) => setTargetPrice(e.target.value)}
                placeholder="Above entry"
                className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-xs text-ink"
              />
            </div>
            <div className="space-y-1">
              <label htmlFor="je-fees" className="block text-xs font-medium text-ink">
                Fees ({currency})
              </label>
              <input
                id="je-fees"
                type="number"
                min="0"
                step="any"
                value={fees}
                onChange={(e) => setFees(e.target.value)}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-xs text-ink"
              />
            </div>
          </div>

          {/* Exit & Recorded Result (only for COMPLETED entries) */}
          {status === "COMPLETED" && (
            <div className="grid gap-3 rounded-xl border border-line bg-surface-muted/50 p-3 sm:grid-cols-3">
              <div className="space-y-1">
                <label htmlFor="je-exit-date" className="block text-xs font-medium text-ink">
                  Exit Date &amp; Time
                </label>
                <input
                  id="je-exit-date"
                  type="datetime-local"
                  value={exitDate}
                  onChange={(e) => setExitDate(e.target.value)}
                  className="w-full rounded-lg border border-line bg-canvas px-2.5 py-2 font-mono text-xs text-ink"
                />
              </div>
              <div className="space-y-1">
                <label htmlFor="je-exit-price" className="block text-xs font-medium text-ink">
                  Exit Price ({currency})
                </label>
                <input
                  id="je-exit-price"
                  type="number"
                  min="0.0001"
                  step="any"
                  value={exitPrice}
                  onChange={(e) => setExitPrice(e.target.value)}
                  className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-xs text-ink"
                />
              </div>
              <div className="space-y-1">
                <label htmlFor="je-actual-pnl" className="block text-xs font-medium text-ink">
                  Recorded P&amp;L ({currency})
                </label>
                <input
                  id="je-actual-pnl"
                  type="number"
                  step="any"
                  value={actualPnl}
                  onChange={(e) => setActualPnl(e.target.value)}
                  placeholder="Auto from exit if blank"
                  className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-xs text-ink"
                />
              </div>
            </div>
          )}

          {/* Reasons & Psychology */}
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1">
              <label htmlFor="je-entry-reason" className="block text-xs font-medium text-ink">
                Reason for Entering
              </label>
              <textarea
                id="je-entry-reason"
                rows={2}
                value={entryReason}
                onChange={(e) => setEntryReason(e.target.value)}
                placeholder="Setup criteria, support level, volume confirmation…"
                className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-xs text-ink"
              />
            </div>
            <div className="space-y-1">
              <label htmlFor="je-exit-reason" className="block text-xs font-medium text-ink">
                Reason for Exiting
              </label>
              <textarea
                id="je-exit-reason"
                rows={2}
                value={exitReason}
                onChange={(e) => setExitReason(e.target.value)}
                placeholder="Target hit, stop triggered, or thesis invalidated…"
                className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-xs text-ink"
              />
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1">
              <label htmlFor="je-emotion" className="block text-xs font-medium text-ink">
                Emotional State
              </label>
              <select
                id="je-emotion"
                value={emotionalState}
                onChange={(e) => setEmotionalState(e.target.value)}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-xs text-ink"
              >
                <option value="">Select mindset…</option>
                {EMOTION_OPTIONS.map((em) => (
                  <option key={em} value={em}>
                    {em}
                  </option>
                ))}
              </select>
            </div>
            <div className="space-y-1">
              <label htmlFor="je-tags" className="block text-xs font-medium text-ink">
                Tags (comma-separated)
              </label>
              <input
                id="je-tags"
                type="text"
                value={tagsText}
                onChange={(e) => setTagsText(e.target.value)}
                placeholder="swing, earnings, pullback"
                className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-xs text-ink"
              />
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1">
              <label htmlFor="je-lessons" className="block text-xs font-medium text-ink">
                Lessons Learned
              </label>
              <textarea
                id="je-lessons"
                rows={2}
                value={lessonsLearned}
                onChange={(e) => setLessonsLearned(e.target.value)}
                placeholder="What will you repeat or improve next time?"
                className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-xs text-ink"
              />
            </div>
            <div className="space-y-1">
              <label htmlFor="je-notes" className="block text-xs font-medium text-ink">
                Additional Notes
              </label>
              <textarea
                id="je-notes"
                rows={2}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Chart context, market regime, observations…"
                className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-xs text-ink"
              />
            </div>
          </div>

          {/* Mistakes Identified */}
          <div className="space-y-2">
            <p className="text-xs font-medium text-ink">Mistakes Identified (optional)</p>
            <div className="flex flex-wrap gap-1.5">
              {COMMON_MISTAKES.map((m) => {
                const active = mistakes.includes(m);
                return (
                  <button
                    key={m}
                    type="button"
                    aria-pressed={active}
                    onClick={() => toggleMistake(m)}
                    className={cn(
                      "rounded-full border px-2.5 py-1 text-[11px] font-medium transition-colors",
                      active
                        ? "border-bear/50 bg-bear/15 text-bear"
                        : "border-line bg-surface-muted text-ink-muted hover:text-ink",
                    )}
                  >
                    {m}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="flex justify-end gap-2 border-t border-line pt-4">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-line bg-surface-muted px-4 py-2 text-xs font-semibold text-ink hover:bg-line/40"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="rounded-lg bg-brand px-5 py-2 text-xs font-semibold text-brand-foreground hover:opacity-90 disabled:opacity-60"
            >
              {saving ? "Saving…" : isEditing ? "Save Changes" : "Create Journal Entry"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
