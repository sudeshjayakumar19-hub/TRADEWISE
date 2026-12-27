import { useState, type FormEvent } from "react";
import { RotateCcw, X } from "lucide-react";
import { formatCurrency } from "@/lib/formatters";
import type { PaperAccount } from "@/types/trading";
import { Alert } from "@/components/ui/Alert";

interface ResetAccountModalProps {
  account: PaperAccount;
  onClose: () => void;
  onConfirmReset: (payload: {
    confirm_reset: true;
    new_initial_capital?: string;
    reason?: string;
  }) => Promise<void>;
}

export function ResetAccountModal({ account, onClose, onConfirmReset }: ResetAccountModalProps) {
  const [newCapital, setNewCapital] = useState(String(Number(account.initial_capital)));
  const [reason, setReason] = useState("");
  const [acknowledged, setAcknowledged] = useState(false);
  const [confirmWord, setConfirmWord] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const canSubmit = acknowledged && confirmWord.trim().toUpperCase() === "RESET" && !submitting;

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!canSubmit) return;
    setError(null);
    setSubmitting(true);
    try {
      await onConfirmReset({
        confirm_reset: true,
        new_initial_capital: newCapital,
        reason: reason.trim() || undefined,
      });
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not reset account.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="reset-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-sm"
    >
      <div className="w-full max-w-lg space-y-5 rounded-2xl border border-line bg-surface p-6 shadow-xl">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-bear/10 text-bear">
              <RotateCcw className="h-4 w-4" aria-hidden="true" />
            </span>
            <div>
              <h2 id="reset-modal-title" className="text-lg font-bold text-ink">
                Reset {account.name}
              </h2>
              <p className="text-xs text-ink-muted">
                {account.market} · {account.currency} virtual paper account
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close reset dialog"
            className="rounded-lg p-1 text-ink-muted hover:bg-surface-muted hover:text-ink"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <Alert variant="warning" title="This action clears active holdings and trading history">
          Resetting removes all open positions, orders, and trade history for this account and
          restores its starting virtual balance. An immutable audit record and ledger adjustment
          entry are preserved automatically.
        </Alert>

        {error && <Alert variant="error">{error}</Alert>}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-1.5">
            <label htmlFor="reset-new-capital" className="block text-sm font-medium text-ink">
              Starting virtual capital after reset ({account.currency})
            </label>
            <input
              id="reset-new-capital"
              type="number"
              min={1000}
              max={100000000}
              step="any"
              required
              value={newCapital}
              onChange={(e) => setNewCapital(e.target.value)}
              className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-sm text-ink"
            />
            <p className="text-xs text-ink-muted">
              Current configured starting capital:{" "}
              {formatCurrency(account.initial_capital, account.currency)}
            </p>
          </div>

          <div className="space-y-1.5">
            <label htmlFor="reset-reason" className="block text-sm font-medium text-ink">
              Audit note (optional)
            </label>
            <input
              id="reset-reason"
              type="text"
              maxLength={255}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="e.g., Starting a fresh practice cycle"
              className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink"
            />
          </div>

          <label className="flex items-start gap-2 text-xs text-ink">
            <input
              type="checkbox"
              checked={acknowledged}
              onChange={(e) => setAcknowledged(e.target.checked)}
              className="mt-0.5 rounded border-line"
            />
            <span>
              I understand that resetting removes this paper account&apos;s holdings, orders, and
              trade history and restores the virtual balance above.
            </span>
          </label>

          <div className="space-y-1">
            <label htmlFor="reset-confirm-word" className="block text-xs font-medium text-ink">
              Type <span className="font-mono font-bold text-bear">RESET</span> to confirm
            </label>
            <input
              id="reset-confirm-word"
              type="text"
              value={confirmWord}
              onChange={(e) => setConfirmWord(e.target.value)}
              placeholder="RESET"
              className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-sm text-ink"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-line bg-surface-muted px-4 py-2 text-xs font-semibold text-ink"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={!canSubmit}
              className="rounded-lg bg-bear px-4 py-2 text-xs font-semibold text-white hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-45"
            >
              {submitting ? "Resetting…" : "Confirm Account Reset"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
