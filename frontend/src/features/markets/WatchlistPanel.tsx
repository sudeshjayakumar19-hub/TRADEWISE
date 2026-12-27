import { useState, type FormEvent } from "react";
import { Bookmark, Check, Edit2, Plus, Trash2, X } from "lucide-react";
import { Link } from "react-router-dom";
import { MARKETS, type MarketCode } from "@/config/markets";
import { ROUTES } from "@/config/routes";
import { useAuth } from "@/context/AuthContext";
import { cn } from "@/lib/cn";
import { formatCurrency, formatSignedChange } from "@/lib/formatters";
import type { InstrumentSnapshot, Watchlist } from "@/types/market";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

interface WatchlistPanelProps {
  market: MarketCode;
  watchlists: Watchlist[];
  activeWatchlistId: string | null;
  onSelectWatchlist: (id: string) => void;
  selectedInstrumentId: string | null;
  onSelectInstrument: (instrument: InstrumentSnapshot) => void;
  onCreateWatchlist: (name: string) => Promise<void>;
  onRenameWatchlist: (id: string, name: string) => Promise<void>;
  onDeleteWatchlist: (id: string) => Promise<void>;
  onRemoveItem: (watchlistId: string, instrumentId: string) => Promise<void>;
  loading: boolean;
  error: string | null;
}

export function WatchlistPanel({
  market,
  watchlists,
  activeWatchlistId,
  onSelectWatchlist,
  selectedInstrumentId,
  onSelectInstrument,
  onCreateWatchlist,
  onRenameWatchlist,
  onDeleteWatchlist,
  onRemoveItem,
  loading,
  error,
}: WatchlistPanelProps) {
  const { isAuthenticated } = useAuth();
  const marketInfo = MARKETS[market];

  const [newName, setNewName] = useState("");
  const [creating, setCreating] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editName, setEditName] = useState("");

  const activeWatchlist =
    watchlists.find((w) => w.id === activeWatchlistId) ?? watchlists[0] ?? null;

  const handleCreate = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!newName.trim()) return;
    setCreating(true);
    try {
      await onCreateWatchlist(newName.trim());
      setNewName("");
    } finally {
      setCreating(false);
    }
  };

  const handleSaveRename = async (watchlistId: string) => {
    if (!editName.trim()) return;
    await onRenameWatchlist(watchlistId, editName.trim());
    setEditingId(null);
    setEditName("");
  };

  return (
    <Card className="flex flex-col gap-4">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Bookmark className="h-4 w-4 text-brand" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-ink">{marketInfo.name} Watchlist</h2>
        </div>
        <Badge variant="neutral">
          {marketInfo.code} · {marketInfo.currency}
        </Badge>
      </div>

      {!isAuthenticated ? (
        <div className="space-y-3 rounded-xl border border-line bg-surface-muted/70 p-4 text-sm">
          <p className="font-medium text-ink">Personal Watchlists Require Sign In</p>
          <p className="text-xs leading-relaxed text-ink-muted">
            Sign in to create isolated {marketInfo.name} ({marketInfo.currency}) watchlists saved
            to your account.
          </p>
          <div className="flex gap-2">
            <Link
              to={ROUTES.LOGIN}
              className="rounded-lg bg-brand px-3 py-1.5 text-xs font-semibold text-brand-foreground hover:opacity-90"
            >
              Sign in
            </Link>
            <Link
              to={ROUTES.REGISTER}
              className="rounded-lg border border-line bg-surface px-3 py-1.5 text-xs font-semibold text-ink hover:bg-surface-muted"
            >
              Create account
            </Link>
          </div>
        </div>
      ) : (
        <>
          {error && <Alert variant="error">{error}</Alert>}

          {/* Create watchlist form */}
          <form onSubmit={handleCreate} className="flex gap-2">
            <input
              aria-label={`New ${marketInfo.name} watchlist name`}
              type="text"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder={`New ${marketInfo.code} watchlist…`}
              maxLength={80}
              className="min-w-0 flex-1 rounded-lg border border-line bg-canvas px-3 py-1.5 text-xs text-ink placeholder:text-ink-muted focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/30"
            />
            <button
              type="submit"
              disabled={creating || !newName.trim()}
              aria-label="Create watchlist"
              className="inline-flex items-center gap-1 rounded-lg bg-brand px-3 py-1.5 text-xs font-semibold text-brand-foreground hover:opacity-90 disabled:opacity-50"
            >
              <Plus className="h-3.5 w-3.5" aria-hidden="true" />
              Add
            </button>
          </form>

          {/* Watchlist selector tabs */}
          {watchlists.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {watchlists.map((wl) => {
                const isActive = activeWatchlist?.id === wl.id;
                return (
                  <button
                    key={wl.id}
                    type="button"
                    onClick={() => onSelectWatchlist(wl.id)}
                    className={cn(
                      "rounded-lg border px-2.5 py-1 text-xs font-medium transition-colors",
                      isActive
                        ? "border-brand bg-brand/15 text-brand"
                        : "border-line bg-surface-muted text-ink-muted hover:text-ink",
                    )}
                  >
                    {wl.name} ({wl.items.length})
                  </button>
                );
              })}
            </div>
          )}

          {/* Active watchlist header actions */}
          {activeWatchlist && (
            <div className="flex items-center justify-between gap-2 border-y border-line py-2">
              {editingId === activeWatchlist.id ? (
                <div className="flex flex-1 items-center gap-1.5">
                  <input
                    aria-label="Rename watchlist"
                    type="text"
                    value={editName}
                    onChange={(e) => setEditName(e.target.value)}
                    className="min-w-0 flex-1 rounded-md border border-line bg-canvas px-2 py-1 text-xs text-ink"
                  />
                  <button
                    type="button"
                    onClick={() => void handleSaveRename(activeWatchlist.id)}
                    aria-label="Save watchlist name"
                    className="rounded-md bg-brand p-1 text-brand-foreground"
                  >
                    <Check className="h-3.5 w-3.5" />
                  </button>
                  <button
                    type="button"
                    onClick={() => setEditingId(null)}
                    aria-label="Cancel rename"
                    className="rounded-md border border-line p-1 text-ink-muted"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                </div>
              ) : (
                <>
                  <span className="truncate text-xs font-semibold text-ink">
                    {activeWatchlist.name}
                  </span>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => {
                        setEditingId(activeWatchlist.id);
                        setEditName(activeWatchlist.name);
                      }}
                      aria-label={`Rename ${activeWatchlist.name}`}
                      className="rounded-md p-1 text-ink-muted hover:bg-surface-muted hover:text-ink"
                    >
                      <Edit2 className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => void onDeleteWatchlist(activeWatchlist.id)}
                      aria-label={`Delete ${activeWatchlist.name}`}
                      className="rounded-md p-1 text-ink-muted hover:bg-bear/10 hover:text-bear"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </>
              )}
            </div>
          )}

          {/* Watchlist items */}
          {loading ? (
            <p className="text-xs text-ink-muted">Loading watchlists…</p>
          ) : !activeWatchlist ? (
            <p className="text-xs text-ink-muted">
              Create your first {marketInfo.name} ({marketInfo.currency}) watchlist above, then use
              the <span className="font-semibold text-ink">+ Watch</span> button next to any stock.
            </p>
          ) : activeWatchlist.items.length === 0 ? (
            <p className="text-xs text-ink-muted">
              No {marketInfo.code} instruments saved yet. Click{" "}
              <span className="font-semibold text-ink">+ Watch</span> on any {marketInfo.name} stock
              to track it here.
            </p>
          ) : (
            <ul className="divide-y divide-line rounded-xl border border-line">
              {activeWatchlist.items.map((item) => {
                const inst = item.instrument;
                const change = formatSignedChange(inst.change, inst.change_percent);
                const isSelected = inst.id === selectedInstrumentId;
                return (
                  <li
                    key={item.id}
                    className={cn(
                      "flex items-center justify-between gap-2 p-2.5 transition-colors",
                      isSelected ? "bg-brand/10" : "hover:bg-surface-muted/60",
                    )}
                  >
                    <button
                      type="button"
                      onClick={() => onSelectInstrument(inst)}
                      className="min-w-0 flex-1 text-left"
                    >
                      <div className="flex items-center gap-1.5">
                        <span className="font-mono text-xs font-bold text-ink">{inst.symbol}</span>
                        <span className="rounded bg-surface-muted px-1.5 py-0.5 font-mono text-[10px] text-ink-muted">
                          {inst.exchange} · {inst.currency}
                        </span>
                      </div>
                      <p className="truncate text-[11px] text-ink-muted">{inst.name}</p>
                    </button>

                    <div className="text-right font-mono tabular-nums">
                      <p className="text-xs font-semibold text-ink">
                        {formatCurrency(inst.latest_close, inst.currency)}
                      </p>
                      <p
                        className={cn(
                          "text-[10px]",
                          change.direction === "up"
                            ? "text-bull"
                            : change.direction === "down"
                              ? "text-bear"
                              : "text-ink-muted",
                        )}
                      >
                        {change.text}
                      </p>
                    </div>

                    <button
                      type="button"
                      onClick={() => void onRemoveItem(activeWatchlist.id, inst.id)}
                      aria-label={`Remove ${inst.symbol} from watchlist`}
                      className="rounded-md p-1 text-ink-muted hover:bg-bear/10 hover:text-bear"
                    >
                      <X className="h-3.5 w-3.5" />
                    </button>
                  </li>
                );
              })}
            </ul>
          )}

          <p className="text-[11px] text-ink-muted">
            Watchlist values reflect historical sample close prices — not live quotes.
          </p>
        </>
      )}
    </Card>
  );
}
