import { useEffect, useState } from "react";
import { Send, ShieldCheck, Sparkles, X } from "lucide-react";
import { Link } from "react-router-dom";
import type { MarketCode } from "@/config/markets";
import { ROUTES } from "@/config/routes";
import { useAuth } from "@/context/AuthContext";
import { sendAIChatPrompt } from "@/lib/api-client";
import type { AIMessage } from "@/types/ai";
import { Badge } from "@/components/ui/Badge";

interface AICopilotDrawerProps {
  open: boolean;
  onClose: () => void;
  defaultSymbol?: string | null;
  defaultMarket?: MarketCode;
}

export function AICopilotDrawer({
  open,
  onClose,
  defaultSymbol = null,
  defaultMarket = "IN",
}: AICopilotDrawerProps) {
  const { isAuthenticated } = useAuth();
  const [symbol, setSymbol] = useState(defaultSymbol ?? "");
  const [market, setMarket] = useState<MarketCode>(defaultMarket);
  const [prompt, setPrompt] = useState("");
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<AIMessage[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (defaultSymbol) setSymbol(defaultSymbol);
  }, [defaultSymbol]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!prompt.trim() || busy) return;
    setBusy(true);
    setError(null);
    try {
      const res = await sendAIChatPrompt({
        prompt: prompt.trim(),
        session_id: sessionId,
        context_symbol: symbol.trim().toUpperCase() || null,
        context_market: market,
      });
      setSessionId(res.session_id);
      setMessages((prev) => [...prev, res.user_message, res.assistant_message]);
      setPrompt("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to reach AI Research Companion.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-black/50 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-label="TRADEWISE AI Research Copilot"
    >
      <div className="flex h-full w-full max-w-md flex-col border-l border-line bg-surface shadow-2xl">
        <div className="flex items-center justify-between border-b border-line px-4 py-3">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-brand" aria-hidden="true" />
            <div>
              <h2 className="text-sm font-bold text-ink">AI Research Copilot</h2>
              <p className="text-[11px] text-ink-muted">Grounded in verified TRADEWISE records</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <Link
              to={ROUTES.RESEARCH}
              onClick={onClose}
              className="rounded-md border border-line px-2 py-1 text-[11px] font-semibold text-brand hover:border-brand/50"
            >
              Full Studio
            </Link>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close AI Copilot"
              className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-line text-ink-muted hover:text-ink"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </div>

        {!isAuthenticated ? (
          <div className="flex flex-1 flex-col items-center justify-center gap-3 p-6 text-center text-xs text-ink-muted">
            <Sparkles className="h-8 w-8 text-brand" aria-hidden="true" />
            <p className="font-semibold text-ink">Sign in to use the AI Research Copilot</p>
            <p>
              Chat sessions, citations, daily usage quotas, and personal journal reviews are
              strictly isolated per authenticated user.
            </p>
            <Link
              to={ROUTES.LOGIN}
              onClick={onClose}
              className="rounded-lg bg-brand px-4 py-2 font-semibold text-brand-foreground"
            >
              Sign in
            </Link>
          </div>
        ) : (
          <>
            <div className="flex items-center gap-2 border-b border-line bg-surface-muted/40 px-4 py-2 text-xs">
              <select
                aria-label="Copilot market"
                value={market}
                onChange={(e) => setMarket(e.target.value as MarketCode)}
                className="rounded-md border border-line bg-canvas px-2 py-1 text-ink"
              >
                <option value="IN">IN (INR)</option>
                <option value="US">US (USD)</option>
              </select>
              <input
                aria-label="Context stock symbol"
                value={symbol}
                onChange={(e) => setSymbol(e.target.value.toUpperCase())}
                placeholder="Symbol (optional, e.g. RELIANCE)"
                className="flex-1 rounded-md border border-line bg-canvas px-2 py-1 font-mono text-ink"
              />
            </div>

            <div className="flex-1 space-y-3 overflow-y-auto p-4 text-xs">
              {messages.length === 0 && (
                <div className="space-y-2 rounded-xl border border-line bg-surface-muted/35 p-3 text-ink-muted">
                  <p className="font-semibold text-ink">Ask grounded analytical questions:</p>
                  <button
                    type="button"
                    onClick={() =>
                      setPrompt(
                        symbol
                          ? `Summarize ${symbol} valuation, technicals, and key invalidation levels`
                          : `Summarize current ${market} market regime and sector breadth`,
                      )
                    }
                    className="block w-full rounded-lg border border-line bg-surface px-2.5 py-2 text-left text-ink hover:border-brand/50"
                  >
                    {symbol
                      ? `Summarize ${symbol} valuation, technicals & invalidation levels`
                      : `Summarize current ${market} market regime & sector breadth`}
                  </button>
                </div>
              )}

              {messages.map((m) => (
                <div
                  key={m.id}
                  className={`rounded-xl p-3 ${
                    m.role === "USER"
                      ? "ml-6 bg-brand/15 text-ink"
                      : "mr-2 border border-line bg-surface-muted/40 text-ink"
                  }`}
                >
                  <div className="mb-1 flex items-center justify-between text-[10px] text-ink-muted">
                    <span className="font-semibold">{m.role === "USER" ? "You" : "TRADEWISE AI"}</span>
                    <Badge variant="neutral">{m.data_mode}</Badge>
                  </div>
                  <p className="whitespace-pre-line leading-relaxed">{m.content}</p>
                  {m.citations.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-1 border-t border-line/60 pt-2">
                      {m.citations.slice(0, 4).map((c) => (
                        <span
                          key={`${c.metric_key}-${c.value}`}
                          className="rounded border border-line bg-surface px-1.5 py-0.5 font-mono text-[10px] text-ink-muted"
                        >
                          {c.label}: {c.value}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              ))}
              {error && <p className="text-bear">{error}</p>}
            </div>

            <form onSubmit={(e) => void handleSend(e)} className="border-t border-line p-3">
              <div className="flex gap-2">
                <input
                  value={prompt}
                  onChange={(e) => setPrompt(e.target.value)}
                  placeholder="Ask about fundamentals, scenarios, risks…"
                  className="flex-1 rounded-lg border border-line bg-canvas px-3 py-2 text-xs text-ink"
                />
                <button
                  type="submit"
                  disabled={busy || !prompt.trim()}
                  aria-label="Send prompt"
                  className="inline-flex items-center justify-center rounded-lg bg-brand px-3 py-2 text-brand-foreground disabled:opacity-50"
                >
                  <Send className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </div>
              <p className="mt-1.5 flex items-center gap-1 text-[10px] text-ink-muted">
                <ShieldCheck className="h-3 w-3 shrink-0 text-brand" aria-hidden="true" />
                Educational analysis only — never guaranteed buy/sell advice.
              </p>
            </form>
          </>
        )}
      </div>
    </div>
  );
}
