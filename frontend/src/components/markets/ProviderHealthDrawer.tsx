import { useEffect } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Database,
  Radio,
  RefreshCw,
  ShieldCheck,
  Wifi,
  WifiOff,
  X,
} from "lucide-react";
import { cn } from "@/lib/cn";
import type { StreamTransportMode, WebSocketLifecycleState } from "@/hooks/useMarketStream";
import type {
  DataMode,
  MarketProvidersStatusResponse,
  ProviderHealthItem,
  ProviderHealthStatus,
} from "@/types/market";
import { Badge } from "@/components/ui/Badge";

interface ProviderHealthDrawerProps {
  open: boolean;
  onClose: () => void;
  providersStatus: MarketProvidersStatusResponse | null;
  loading: boolean;
  onRefresh: () => void;
  wsConnectionState: WebSocketLifecycleState;
  transportMode: StreamTransportMode;
  reconnectAttempt: number;
  lastHeartbeatAt: string | null;
  streamError: string | null;
  selectedQuoteCached?: boolean;
  selectedQuoteCacheAgeSeconds?: number | null;
}

function formatTimestamp(iso: string | null): string {
  if (!iso) return "Never";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
    timeZoneName: "short",
  }).format(d);
}

function statusBadgeConfig(status: ProviderHealthStatus): {
  label: string;
  variant: "bull" | "warning" | "bear" | "neutral";
} {
  switch (status) {
    case "HEALTHY":
      return { label: "Healthy", variant: "bull" };
    case "SAMPLE_ONLY":
      return { label: "Sample Mode", variant: "warning" };
    case "DEGRADED":
      return { label: "Degraded", variant: "warning" };
    case "TOKEN_EXPIRED":
      return { label: "Auth Expired", variant: "bear" };
    case "CIRCUIT_OPEN":
      return { label: "Circuit Open", variant: "bear" };
    default:
      return { label: "Unconfigured", variant: "neutral" };
  }
}

function dataModeBadgeConfig(
  mode: DataMode,
  staleDetected: boolean,
): { label: string; variant: "bull" | "brand" | "warning" | "bear" | "neutral" } {
  if (mode === "SAMPLE") return { label: "Historical Sample", variant: "warning" };
  if (mode === "UNAVAILABLE") return { label: "Unavailable", variant: "bear" };
  if (staleDetected) return { label: `Stale (${mode})`, variant: "bear" };
  if (mode === "REALTIME") return { label: "Live", variant: "bull" };
  if (mode === "DELAYED") return { label: "Delayed", variant: "brand" };
  return { label: "EOD", variant: "neutral" };
}

function transportLabel(
  state: WebSocketLifecycleState,
  mode: StreamTransportMode,
  reconnectAttempt: number,
): { label: string; variant: "bull" | "brand" | "warning" | "neutral" } {
  if (state === "connected" && mode === "websocket") {
    return { label: "WebSocket Connected", variant: "bull" };
  }
  if (state === "connecting") {
    return { label: "WebSocket Connecting…", variant: "brand" };
  }
  if (state === "reconnecting") {
    return { label: `Reconnecting (attempt #${reconnectAttempt})`, variant: "warning" };
  }
  if (state === "polling_fallback" || mode === "polling") {
    return { label: "REST Polling Fallback", variant: "brand" };
  }
  if (mode === "sample") {
    return { label: "Sample REST Snapshot", variant: "warning" };
  }
  return { label: "Idle / Disconnected", variant: "neutral" };
}

function licenseModeLabel(
  mode: MarketProvidersStatusResponse["data_license_mode"] | undefined,
): string {
  if (mode === "personal_single_user") return "Personal Single-User (Owner Only)";
  if (mode === "commercial_licensed") return "Commercial Licensed Display";
  return "Sample Historical Default";
}

function ProviderCard({ provider }: { provider: ProviderHealthItem }) {
  const statusCfg = statusBadgeConfig(provider.status);
  const modeCfg = dataModeBadgeConfig(provider.data_mode, provider.stale_data_detected);
  const marketTitle =
    provider.market === "IN"
      ? "India Equities (NSE · BSE · INR)"
      : "US Equities (NYSE · NASDAQ · USD)";

  return (
    <div className="space-y-3 rounded-xl border border-line bg-surface p-4 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
            {marketTitle}
          </p>
          <h3 className="mt-0.5 text-sm font-bold text-ink">{provider.provider_name}</h3>
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          <Badge variant={statusCfg.variant}>{statusCfg.label}</Badge>
          <Badge variant={modeCfg.variant}>{modeCfg.label}</Badge>
          {provider.provider_key !== "sample" && (
            <Badge variant={provider.verified_live ? "bull" : "neutral"}>
              {provider.verified_live ? "Verified Live" : "Unverified"}
            </Badge>
          )}
        </div>
      </div>

      <dl className="grid grid-cols-2 gap-x-3 gap-y-2 rounded-lg bg-surface-muted/60 p-3 text-xs">
        <div>
          <dt className="text-[11px] text-ink-muted">Data Source Key</dt>
          <dd className="font-mono font-semibold text-ink">{provider.provider_key}</dd>
        </div>
        <div>
          <dt className="text-[11px] text-ink-muted">Market Session</dt>
          <dd className="font-semibold text-ink">{provider.market_status.replace("_", " ")}</dd>
        </div>
        <div>
          <dt className="text-[11px] text-ink-muted">Last Successful Update</dt>
          <dd className="font-mono text-ink">
            {formatTimestamp(provider.last_success_at)}
            {typeof provider.freshness_age_seconds === "number"
              ? ` (${provider.freshness_age_seconds}s ago)`
              : ""}
          </dd>
        </div>
        <div>
          <dt className="text-[11px] text-ink-muted">Avg Latency / Errors (1h)</dt>
          <dd className="font-mono text-ink">
            {provider.avg_latency_ms !== null ? `${provider.avg_latency_ms} ms` : "—"} ·{" "}
            <span className={provider.error_count_1h > 0 ? "font-bold text-bear" : "text-ink"}>
              {provider.error_count_1h} err
            </span>
          </dd>
        </div>
        <div>
          <dt className="text-[11px] text-ink-muted">Upstream WS State</dt>
          <dd className="font-mono text-ink">{provider.ws_state}</dd>
        </div>
        <div>
          <dt className="text-[11px] text-ink-muted">Intraday Timeframes</dt>
          <dd className="font-semibold text-ink">
            {provider.supports_intraday ? "Supported (1m–1h)" : "Daily+ Only (1D–1M)"}
          </dd>
        </div>
      </dl>

      {(provider.last_error_message || provider.stale_data_detected) && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-lg border border-bear/30 bg-bear/10 p-2.5 text-xs text-ink"
        >
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-bear" aria-hidden="true" />
          <div className="space-y-0.5">
            <p className="font-semibold text-ink">
              {provider.stale_data_detected
                ? "Freshness Warning: Stale Quotes Detected"
                : "Provider Error / Rate-Limit Notice"}
            </p>
            <p className="text-ink-muted">
              {provider.last_error_message ??
                "Provider connection reported degraded freshness. Paper orders will not execute on stale prices."}
            </p>
          </div>
        </div>
      )}
    </div>
  );
}

export function ProviderHealthDrawer({
  open,
  onClose,
  providersStatus,
  loading,
  onRefresh,
  wsConnectionState,
  transportMode,
  reconnectAttempt,
  lastHeartbeatAt,
  streamError,
  selectedQuoteCached = false,
  selectedQuoteCacheAgeSeconds = null,
}: ProviderHealthDrawerProps) {
  useEffect(() => {
    if (!open) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open) {
    return null;
  }

  const transport = transportLabel(wsConnectionState, transportMode, reconnectAttempt);

  return (
    <div className="fixed inset-0 z-50 flex justify-end" role="presentation">
      {/* Backdrop */}
      <button
        type="button"
        aria-label="Close provider health drawer"
        onClick={onClose}
        className="fixed inset-0 bg-slate-950/55 backdrop-blur-[1px] transition-opacity"
      />

      {/* Responsive Drawer Panel */}
      <aside
        role="dialog"
        aria-modal="true"
        aria-labelledby="provider-health-drawer-title"
        className="relative z-10 flex h-full w-full max-w-md flex-col border-l border-line bg-canvas shadow-2xl"
      >
        <div className="flex items-center justify-between gap-3 border-b border-line bg-surface px-5 py-4">
          <div className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand/15 text-brand">
              <Activity className="h-4 w-4" aria-hidden="true" />
            </span>
            <div>
              <h2 id="provider-health-drawer-title" className="text-sm font-bold text-ink">
                Market Data &amp; Provider Health
              </h2>
              <p className="text-[11px] text-ink-muted">
                Real-time connection, freshness &amp; license status
              </p>
            </div>
          </div>

          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={onRefresh}
              disabled={loading}
              aria-label="Refresh provider health"
              className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-line bg-surface-muted text-ink-muted hover:text-ink disabled:opacity-50"
            >
              <RefreshCw className={cn("h-3.5 w-3.5", loading && "animate-spin")} aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close drawer"
              className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-line bg-surface-muted text-ink-muted hover:text-ink"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto p-5">
          {/* Client Stream Transport & License Summary */}
          <div className="space-y-2.5 rounded-xl border border-line bg-surface p-4">
            <div className="flex items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-ink">
                {wsConnectionState === "connected" ? (
                  <Wifi className="h-3.5 w-3.5 text-bull" aria-hidden="true" />
                ) : (
                  <WifiOff className="h-3.5 w-3.5 text-ink-muted" aria-hidden="true" />
                )}
                Client Stream Transport
              </span>
              <Badge variant={transport.variant}>{transport.label}</Badge>
            </div>

            <div className="flex flex-wrap items-center gap-2 text-xs text-ink-muted">
              <span className="inline-flex items-center gap-1">
                <Database className="h-3 w-3" aria-hidden="true" />
                License Mode:{" "}
                <strong className="text-ink">
                  {licenseModeLabel(providersStatus?.data_license_mode)}
                </strong>
              </span>
            </div>

            <div className="flex flex-wrap items-center gap-2 text-xs text-ink-muted">
              <span className="inline-flex items-center gap-1">
                <Radio className="h-3 w-3" aria-hidden="true" />
                Last Heartbeat:{" "}
                <strong className="font-mono text-ink">{formatTimestamp(lastHeartbeatAt)}</strong>
              </span>
              {selectedQuoteCached && (
                <Badge variant="neutral">
                  <Clock className="h-3 w-3" aria-hidden="true" />
                  Active Quote Cached
                  {typeof selectedQuoteCacheAgeSeconds === "number"
                    ? ` · ${selectedQuoteCacheAgeSeconds}s ago`
                    : ""}
                </Badge>
              )}
            </div>

            {streamError && (
              <p className="rounded-lg border border-warning/35 bg-warning/10 px-2.5 py-1.5 text-xs text-ink">
                {streamError}
              </p>
            )}
          </div>

          {/* Per-Market Provider Cards */}
          {providersStatus?.providers?.length ? (
            <div className="space-y-3">
              {providersStatus.providers.map((provider) => (
                <ProviderCard key={`${provider.market}-${provider.provider_key}`} provider={provider} />
              ))}
            </div>
          ) : (
            <div className="rounded-xl border border-line bg-surface p-4 text-center text-xs text-ink-muted">
              {loading
                ? "Loading market data provider health…"
                : "Provider health telemetry is currently unavailable from the backend."}
            </div>
          )}

          {/* Security & Transparency Guarantee */}
          <div className="flex items-start gap-2.5 rounded-xl border border-brand/25 bg-brand/5 p-3.5 text-xs text-ink-muted">
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-brand" aria-hidden="true" />
            <div className="space-y-1">
              <p className="font-semibold text-ink">Credential &amp; Licensing Safeguards</p>
              <p>
                Provider API keys and OAuth tokens remain encrypted on the backend and are never
                exposed to browser code. Historical sample datasets are always labelled clearly and
                never presented as live prices.
              </p>
              {providersStatus?.personal_owner_session_active && (
                <p className="inline-flex items-center gap-1 font-medium text-brand">
                  <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                  Personal single-user owner session active (strictly isolated from other users).
                </p>
              )}
            </div>
          </div>
        </div>
      </aside>
    </div>
  );
}
