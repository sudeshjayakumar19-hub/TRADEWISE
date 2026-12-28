import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Activity,
  CheckCircle2,
  Database,
  ExternalLink,
  KeyRound,
  RefreshCw,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { useSearchParams } from "react-router-dom";
import {
  ApiRequestError,
  bootstrapProviderMappings,
  exchangeProviderOAuthToken,
  fetchHistoricalSyncJobs,
  fetchOwnerProviderDiagnostics,
  fetchProviderAccess,
  fetchProviderMappings,
  fetchProviderOAuthAuthorizeUrl,
  revokeProviderOAuthToken,
  triggerHistoricalSync,
  validateOwnerProviderConnection,
} from "@/lib/api-client";
import type {
  CandleInterval,
  CandleRange,
  HistoricalSyncJobItem,
  HistoricalSyncResponse,
  OAuthAuthorizeUrlResponse,
  OwnerDiagnosticsOverview,
  OwnerProviderDiagnosticCard,
  PersonalProviderKey,
  ProviderMappingEntry,
  ProviderValidationResult,
} from "@/types/market";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

const SYNC_INTERVALS: CandleInterval[] = ["1d", "1w", "1mo", "1h", "15m", "5m", "1m"];
const SYNC_RANGES: CandleRange[] = ["5d", "1m", "3m", "6m", "1y"];

function formatDateTime(iso: string | null): string {
  if (!iso) return "Never";
  const parsed = new Date(iso);
  return Number.isNaN(parsed.getTime()) ? iso : parsed.toLocaleString();
}

function providerShortSlug(key: PersonalProviderKey): "upstox" | "alpaca" {
  return key === "upstox_personal" ? "upstox" : "alpaca";
}

function statusVariant(
  status: string,
): "bull" | "bear" | "warning" | "neutral" | "brand" {
  if (status === "HEALTHY" || status === "COMPLETED") return "bull";
  if (status === "TOKEN_EXPIRED" || status === "CIRCUIT_OPEN" || status === "FAILED") return "bear";
  if (status === "DEGRADED" || status === "PARTIAL") return "warning";
  return "neutral";
}

export function OwnerProvidersPanel() {
  const [searchParams] = useSearchParams();
  const [isOwner, setIsOwner] = useState(false);
  const [checkingAccess, setCheckingAccess] = useState(true);

  const [overview, setOverview] = useState<OwnerDiagnosticsOverview | null>(null);
  const [mappings, setMappings] = useState<ProviderMappingEntry[]>([]);
  const [syncJobs, setSyncJobs] = useState<HistoricalSyncJobItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [panelError, setPanelError] = useState<string | null>(null);
  const [panelNotice, setPanelNotice] = useState<string | null>(null);

  const [validationResults, setValidationResults] = useState<
    Partial<Record<PersonalProviderKey, ProviderValidationResult>>
  >({});
  const [validatingKey, setValidatingKey] = useState<PersonalProviderKey | null>(null);

  const [oauthSessions, setOauthSessions] = useState<
    Partial<Record<PersonalProviderKey, OAuthAuthorizeUrlResponse>>
  >({});
  const [codeInputs, setCodeInputs] = useState<Record<PersonalProviderKey, string>>({
    upstox_personal: "",
    alpaca_personal: "",
  });
  const [oauthBusy, setOauthBusy] = useState<PersonalProviderKey | null>(null);

  const [bootstrapping, setBootstrapping] = useState(false);

  const [syncProvider, setSyncProvider] = useState<PersonalProviderKey>("upstox_personal");
  const [syncInstrumentId, setSyncInstrumentId] = useState("");
  const [syncInterval, setSyncInterval] = useState<CandleInterval>("1d");
  const [syncRange, setSyncRange] = useState<CandleRange>("3m");
  const [syncing, setSyncing] = useState(false);
  const [lastSyncReport, setLastSyncReport] = useState<HistoricalSyncResponse | null>(null);

  const oauthCallbackProvider = searchParams.get("provider");
  const oauthCallbackStatus = searchParams.get("oauth_status");
  const oauthCallbackDetail = searchParams.get("oauth_detail");

  const loadOwnerData = useCallback(async () => {
    setLoading(true);
    setPanelError(null);
    try {
      const [diag, mapList, jobs] = await Promise.all([
        fetchOwnerProviderDiagnostics(),
        fetchProviderMappings(),
        fetchHistoricalSyncJobs({ limit: 15 }),
      ]);
      setOverview(diag);
      setMappings(mapList);
      setSyncJobs(jobs);
    } catch (err) {
      setPanelError(
        err instanceof ApiRequestError
          ? err.message
          : "Could not load owner market-data diagnostics.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    void fetchProviderAccess()
      .then((res) => {
        if (!active) return;
        setIsOwner(Boolean(res?.is_personal_owner));
        if (res?.is_personal_owner) {
          void loadOwnerData();
        }
      })
      .catch(() => {
        if (active) setIsOwner(false);
      })
      .finally(() => {
        if (active) setCheckingAccess(false);
      });
    return () => {
      active = false;
    };
  }, [loadOwnerData]);

  // Keep selected instrument aligned with selected sync provider
  const syncableMappings = mappings.filter((m) => m.provider_key === syncProvider && m.is_active);
  useEffect(() => {
    if (syncableMappings.length === 0) {
      setSyncInstrumentId("");
      return;
    }
    if (!syncableMappings.some((m) => m.instrument_id === syncInstrumentId)) {
      setSyncInstrumentId(syncableMappings[0].instrument_id);
    }
  }, [syncProvider, syncableMappings, syncInstrumentId]);

  if (checkingAccess || !isOwner) {
    return null;
  }

  const handleStartOAuth = async (providerKey: PersonalProviderKey) => {
    setOauthBusy(providerKey);
    setPanelError(null);
    setPanelNotice(null);
    try {
      const info = await fetchProviderOAuthAuthorizeUrl(providerShortSlug(providerKey));
      setOauthSessions((prev) => ({ ...prev, [providerKey]: info }));
      setPanelNotice(
        `Session-bound OAuth state issued for ${providerKey}. Open the authorization link or submit the returned authorization code below.`,
      );
    } catch (err) {
      setPanelError(
        err instanceof ApiRequestError
          ? err.message
          : `Could not initialize OAuth for ${providerKey}.`,
      );
    } finally {
      setOauthBusy(null);
    }
  };

  const handleExchangeCode = async (e: FormEvent, providerKey: PersonalProviderKey) => {
    e.preventDefault();
    const pending = oauthSessions[providerKey];
    const code = codeInputs[providerKey].trim();
    if (!pending || !code) {
      setPanelError("Generate an OAuth state URL first and paste the returned authorization code.");
      return;
    }
    setOauthBusy(providerKey);
    setPanelError(null);
    setPanelNotice(null);
    try {
      await exchangeProviderOAuthToken(providerShortSlug(providerKey), {
        code,
        state: pending.state,
      });
      setCodeInputs((prev) => ({ ...prev, [providerKey]: "" }));
      setOauthSessions((prev) => {
        const next = { ...prev };
        delete next[providerKey];
        return next;
      });
      setPanelNotice(`Encrypted OAuth token stored securely for ${providerKey}.`);
      await loadOwnerData();
    } catch (err) {
      setPanelError(
        err instanceof ApiRequestError
          ? err.message
          : `Failed to exchange OAuth code for ${providerKey}.`,
      );
    } finally {
      setOauthBusy(null);
    }
  };

  const handleRevokeToken = async (providerKey: PersonalProviderKey) => {
    setOauthBusy(providerKey);
    setPanelError(null);
    setPanelNotice(null);
    try {
      await revokeProviderOAuthToken(providerShortSlug(providerKey));
      setPanelNotice(`Revoked and deleted stored OAuth token for ${providerKey}.`);
      await loadOwnerData();
    } catch (err) {
      setPanelError(
        err instanceof ApiRequestError ? err.message : `Could not revoke token for ${providerKey}.`,
      );
    } finally {
      setOauthBusy(null);
    }
  };

  const handleValidateConnection = async (providerKey: PersonalProviderKey) => {
    setValidatingKey(providerKey);
    setPanelError(null);
    try {
      const res = await validateOwnerProviderConnection(providerKey);
      setValidationResults((prev) => ({ ...prev, [providerKey]: res }));
      await loadOwnerData();
    } catch (err) {
      setPanelError(
        err instanceof ApiRequestError
          ? err.message
          : `Diagnostic probe failed for ${providerKey}.`,
      );
    } finally {
      setValidatingKey(null);
    }
  };

  const handleBootstrapMappings = async () => {
    setBootstrapping(true);
    setPanelError(null);
    setPanelNotice(null);
    try {
      const rep = await bootstrapProviderMappings();
      setPanelNotice(
        `Verified mappings synchronized: +${rep.mappings_created} created, ${rep.mappings_updated} updated, ${rep.isins_updated} ISINs backfilled (${rep.total_active_mappings} active total).`,
      );
      await loadOwnerData();
    } catch (err) {
      setPanelError(
        err instanceof ApiRequestError ? err.message : "Failed to bootstrap provider mappings.",
      );
    } finally {
      setBootstrapping(false);
    }
  };

  const handleRunSync = async (e: FormEvent) => {
    e.preventDefault();
    if (!syncInstrumentId) {
      setPanelError("Select a mapped instrument before triggering historical synchronization.");
      return;
    }
    setSyncing(true);
    setPanelError(null);
    setPanelNotice(null);
    try {
      const report = await triggerHistoricalSync(syncProvider, {
        instrument_id: syncInstrumentId,
        interval: syncInterval,
        range_code: syncRange,
      });
      setLastSyncReport(report);
      setPanelNotice(
        `Historical sync ${report.status.toLowerCase()} for ${report.symbol} (${report.interval}): +${report.inserted_count} inserted, ${report.updated_count} updated, ${report.skipped_duplicate_count} unchanged.`,
      );
      await loadOwnerData();
    } catch (err) {
      setPanelError(
        err instanceof ApiRequestError ? err.message : "Historical synchronization failed.",
      );
    } finally {
      setSyncing(false);
    }
  };

  const renderProviderCard = (card: OwnerProviderDiagnosticCard) => {
    const valRes = validationResults[card.provider_key];
    const pendingOAuth = oauthSessions[card.provider_key];
    const busyOAuth = oauthBusy === card.provider_key;
    const busyValidate = validatingKey === card.provider_key;

    return (
      <div
        key={card.provider_key}
        className="space-y-3 rounded-xl border border-line bg-surface-muted/40 p-4"
      >
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
              {card.market === "IN" ? "India · NSE / BSE · INR" : "US · NYSE / NASDAQ · USD"}
            </p>
            <h3 className="text-sm font-bold text-ink">{card.provider_name}</h3>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            <Badge variant={statusVariant(card.status)}>{card.status.replace("_", " ")}</Badge>
            <Badge variant={card.verified_live ? "bull" : "neutral"}>
              {card.verified_live ? "Verified Live" : "Not Live Verified"}
            </Badge>
          </div>
        </div>

        <dl className="grid grid-cols-2 gap-x-4 gap-y-2 rounded-lg border border-line/70 bg-surface p-3 text-xs sm:grid-cols-3">
          <div>
            <dt className="text-[11px] text-ink-muted">Auth Mode</dt>
            <dd className="font-mono font-semibold text-ink">{card.auth_mode}</dd>
          </div>
          <div>
            <dt className="text-[11px] text-ink-muted">Mapped Instruments</dt>
            <dd className="font-mono font-semibold text-ink">
              {card.mapped_instruments}/{card.eligible_instruments}
            </dd>
          </div>
          <div>
            <dt className="text-[11px] text-ink-muted">Upstream WS State</dt>
            <dd className="font-mono text-ink">
              {card.ws_state} ({card.ws_active_subscriptions} sub)
            </dd>
          </div>
          <div>
            <dt className="text-[11px] text-ink-muted">Last Verified Success</dt>
            <dd className="font-mono text-ink">
              {formatDateTime(card.last_success_at)}
              {typeof card.freshness_age_seconds === "number"
                ? ` (${card.freshness_age_seconds}s ago)`
                : ""}
            </dd>
          </div>
          <div>
            <dt className="text-[11px] text-ink-muted">Token Expiry</dt>
            <dd className="font-mono text-ink">{formatDateTime(card.token_expires_at)}</dd>
          </div>
          <div>
            <dt className="text-[11px] text-ink-muted">Avg Latency / Errors</dt>
            <dd className="font-mono text-ink">
              {card.avg_latency_ms !== null ? `${card.avg_latency_ms} ms` : "—"} ·{" "}
              {card.error_count_1h} err
            </dd>
          </div>
        </dl>

        {card.last_error_message && (
          <p className="rounded-lg border border-warning/35 bg-warning/10 px-3 py-2 text-xs text-ink">
            {card.last_error_message}
          </p>
        )}

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            disabled={busyValidate}
            onClick={() => handleValidateConnection(card.provider_key)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-brand px-3 py-1.5 text-xs font-semibold text-brand-foreground hover:opacity-90 disabled:opacity-50"
          >
            <Activity className="h-3.5 w-3.5" aria-hidden="true" />
            {busyValidate ? "Validating…" : "Run Connection Diagnostic"}
          </button>

          {card.oauth_configured && (
            <button
              type="button"
              disabled={busyOAuth}
              onClick={() => handleStartOAuth(card.provider_key)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-1.5 text-xs font-semibold text-ink hover:bg-surface-muted disabled:opacity-50"
            >
              <KeyRound className="h-3.5 w-3.5" aria-hidden="true" />
              Connect OAuth
            </button>
          )}

          {card.has_token && (
            <button
              type="button"
              disabled={busyOAuth}
              onClick={() => handleRevokeToken(card.provider_key)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-bear/40 bg-bear/10 px-3 py-1.5 text-xs font-semibold text-bear hover:bg-bear/15 disabled:opacity-50"
            >
              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
              Revoke Token
            </button>
          )}
        </div>

        {pendingOAuth && (
          <form
            onSubmit={(e) => handleExchangeCode(e, card.provider_key)}
            className="space-y-2 rounded-lg border border-brand/30 bg-surface p-3 text-xs"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-semibold text-ink">
                Step 1: Authorize in provider window (CSRF state expires{" "}
                {formatDateTime(pendingOAuth.expires_at)})
              </span>
              <a
                href={pendingOAuth.authorize_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 font-semibold text-brand hover:underline"
              >
                Open Provider OAuth
                <ExternalLink className="h-3 w-3" aria-hidden="true" />
              </a>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <input
                type="text"
                value={codeInputs[card.provider_key]}
                onChange={(e) =>
                  setCodeInputs((prev) => ({ ...prev, [card.provider_key]: e.target.value }))
                }
                placeholder="Step 2: Paste authorization code (if not redirected automatically)"
                className="min-w-[220px] flex-1 rounded-lg border border-line bg-canvas px-2.5 py-1.5 text-xs text-ink"
              />
              <button
                type="submit"
                disabled={busyOAuth}
                className="rounded-lg bg-brand px-3 py-1.5 text-xs font-semibold text-brand-foreground disabled:opacity-50"
              >
                Exchange Code
              </button>
            </div>
          </form>
        )}

        {valRes && (
          <div
            className={`rounded-lg border p-3 text-xs ${
              valRes.verified
                ? "border-bull/35 bg-bull/10 text-ink"
                : "border-bear/35 bg-bear/10 text-ink"
            }`}
          >
            <p className="font-semibold">
              Diagnostic Result:{" "}
              {valRes.verified ? "Verified Live Quote" : `Failed (${valRes.error_code ?? valRes.status})`}
            </p>
            <p className="mt-0.5 font-mono text-[11px] text-ink-muted">
              Symbol: {valRes.validated_symbol ?? "—"} · Token: {valRes.provider_token ?? "—"} ·
              Price: {valRes.reference_price ? `${valRes.currency} ${valRes.reference_price}` : "—"} ·
              Latency: {valRes.latency_ms !== null ? `${valRes.latency_ms} ms` : "—"}
            </p>
            {valRes.error_message && (
              <p className="mt-1 text-ink-muted">{valRes.error_message}</p>
            )}
          </div>
        )}
      </div>
    );
  };

  return (
    <div data-testid="owner-providers-panel">
      <Card className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-0.5">
          <div className="flex items-center gap-2 font-semibold text-ink">
            <ShieldCheck className="h-4 w-4 text-brand" aria-hidden="true" />
            Owner Market Data Connections &amp; Diagnostics
            <Badge variant="brand">Personal Owner Only</Badge>
          </div>
          <p className="text-xs text-ink-muted">
            Private owner diagnostics for Upstox (India · NSE/BSE) and Alpaca (US · NYSE/NASDAQ).
            Credentials and encrypted OAuth tokens never leave the backend and are never shared with
            other platform users.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadOwnerData()}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface-muted px-3 py-1.5 text-xs font-semibold text-ink hover:bg-line/40 disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} aria-hidden="true" />
          Refresh
        </button>
      </div>

      {oauthCallbackProvider && oauthCallbackStatus && (
        <Alert variant={oauthCallbackStatus === "connected" ? "success" : "error"}>
          {oauthCallbackStatus === "connected"
            ? `OAuth connection succeeded for ${oauthCallbackProvider}. Run a diagnostic probe to verify live quotes.`
            : `OAuth callback failed for ${oauthCallbackProvider}: ${oauthCallbackDetail ?? "Authentication rejected."}`}
        </Alert>
      )}

      {panelError && <Alert variant="error">{panelError}</Alert>}
      {panelNotice && <Alert variant="success">{panelNotice}</Alert>}

      {overview && (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-2 text-xs text-ink-muted">
            <Badge variant="neutral">License Mode: {overview.data_license_mode}</Badge>
            <Badge variant="neutral">IN Provider: {overview.in_market_provider}</Badge>
            <Badge variant="neutral">US Provider: {overview.us_market_provider}</Badge>
          </div>
          <div className="grid gap-4 lg:grid-cols-2">
            {overview.providers.map((card) => renderProviderCard(card))}
          </div>
        </div>
      )}

      {/* Verified ISIN & Instrument Mappings */}
      <div className="space-y-3 border-t border-line pt-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-sm font-semibold text-ink">
            <Database className="h-4 w-4 text-brand" aria-hidden="true" />
            Verified ISIN &amp; Provider Instrument Mappings ({mappings.length})
          </div>
          <button
            type="button"
            disabled={bootstrapping}
            onClick={handleBootstrapMappings}
            className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface-muted px-3 py-1.5 text-xs font-semibold text-ink hover:bg-line/40 disabled:opacity-50"
          >
            <CheckCircle2 className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
            {bootstrapping ? "Syncing Mappings…" : "Bootstrap Verified ISIN & Mappings"}
          </button>
        </div>

        {mappings.length > 0 && (
          <div className="max-h-56 overflow-auto rounded-xl border border-line">
            <table className="w-full text-left text-xs">
              <thead className="sticky top-0 border-b border-line bg-surface-muted text-[11px] uppercase text-ink-muted">
                <tr>
                  <th className="px-3 py-2">Symbol</th>
                  <th className="px-3 py-2">Market</th>
                  <th className="px-3 py-2">ISIN (ISO 6166)</th>
                  <th className="px-3 py-2">Provider</th>
                  <th className="px-3 py-2">Provider Token</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line font-mono">
                {mappings.map((m) => (
                  <tr key={`${m.provider_key}-${m.instrument_id}`} className="bg-surface">
                    <td className="px-3 py-1.5 font-semibold text-ink">
                      {m.exchange}:{m.symbol}
                    </td>
                    <td className="px-3 py-1.5 text-ink-muted">{m.market}</td>
                    <td className="px-3 py-1.5 text-ink">{m.isin ?? "Index"}</td>
                    <td className="px-3 py-1.5 text-ink-muted">{m.provider_key}</td>
                    <td className="px-3 py-1.5 text-ink">{m.provider_token}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Historical OHLCV Synchronization Controls & Status */}
      <div className="space-y-3 border-t border-line pt-4">
        <div className="space-y-0.5">
          <h3 className="text-sm font-semibold text-ink">
            Historical OHLCV Synchronization Controls
          </h3>
          <p className="text-xs text-ink-muted">
            Idempotently fetch, validate, and store real historical candles separately from
            historical sample datasets without inventing missing trading bars.
          </p>
        </div>

        <form onSubmit={handleRunSync} className="grid gap-3 sm:grid-cols-5">
          <label className="block space-y-1 text-xs">
            <span className="font-medium text-ink-muted">Provider</span>
            <select
              value={syncProvider}
              onChange={(e) => setSyncProvider(e.target.value as PersonalProviderKey)}
              className="w-full rounded-lg border border-line bg-canvas px-2.5 py-2 text-xs text-ink"
            >
              <option value="upstox_personal">Upstox (IN · INR)</option>
              <option value="alpaca_personal">Alpaca (US · USD)</option>
            </select>
          </label>

          <label className="block space-y-1 text-xs sm:col-span-2">
            <span className="font-medium text-ink-muted">Mapped Instrument</span>
            <select
              value={syncInstrumentId}
              onChange={(e) => setSyncInstrumentId(e.target.value)}
              className="w-full rounded-lg border border-line bg-canvas px-2.5 py-2 text-xs text-ink"
            >
              {syncableMappings.length === 0 ? (
                <option value="">No mappings (click Bootstrap above)</option>
              ) : (
                syncableMappings.map((m) => (
                  <option key={m.instrument_id} value={m.instrument_id}>
                    {m.exchange}:{m.symbol} ({m.provider_token})
                  </option>
                ))
              )}
            </select>
          </label>

          <label className="block space-y-1 text-xs">
            <span className="font-medium text-ink-muted">Interval / Range</span>
            <div className="flex gap-1.5">
              <select
                aria-label="Sync interval"
                value={syncInterval}
                onChange={(e) => setSyncInterval(e.target.value as CandleInterval)}
                className="w-1/2 rounded-lg border border-line bg-canvas px-2 py-2 text-xs text-ink"
              >
                {SYNC_INTERVALS.map((iv) => (
                  <option key={iv} value={iv}>
                    {iv}
                  </option>
                ))}
              </select>
              <select
                aria-label="Sync range"
                value={syncRange}
                onChange={(e) => setSyncRange(e.target.value as CandleRange)}
                className="w-1/2 rounded-lg border border-line bg-canvas px-2 py-2 text-xs text-ink"
              >
                {SYNC_RANGES.map((rng) => (
                  <option key={rng} value={rng}>
                    {rng}
                  </option>
                ))}
              </select>
            </div>
          </label>

          <div className="flex items-end">
            <button
              type="submit"
              disabled={syncing || !syncInstrumentId}
              className="w-full rounded-lg bg-brand px-3 py-2 text-xs font-semibold text-brand-foreground hover:opacity-90 disabled:opacity-50"
            >
              {syncing ? "Syncing…" : "Sync History"}
            </button>
          </div>
        </form>

        {lastSyncReport && (
          <div className="rounded-lg border border-line bg-surface-muted/50 p-3 text-xs">
            <p className="font-semibold text-ink">
              Latest Sync ({lastSyncReport.symbol} · {lastSyncReport.interval} ·{" "}
              {lastSyncReport.status})
            </p>
            <p className="mt-0.5 font-mono text-[11px] text-ink-muted">
              Inserted: {lastSyncReport.inserted_count} · Updated: {lastSyncReport.updated_count} ·
              Unchanged: {lastSyncReport.skipped_duplicate_count} · Rejected:{" "}
              {lastSyncReport.rejected_invalid_count} · Missing Trading Days:{" "}
              {lastSyncReport.missing_trading_days.length}
            </p>
          </div>
        )}

        {syncJobs.length > 0 && (
          <div className="overflow-auto rounded-xl border border-line">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-line bg-surface-muted text-[11px] uppercase text-ink-muted">
                <tr>
                  <th className="px-3 py-2">Symbol</th>
                  <th className="px-3 py-2">Provider</th>
                  <th className="px-3 py-2">Interval</th>
                  <th className="px-3 py-2">Status</th>
                  <th className="px-3 py-2">+Ins / Upd / Skip</th>
                  <th className="px-3 py-2">Started</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line font-mono">
                {syncJobs.map((job) => (
                  <tr key={job.id} className="bg-surface">
                    <td className="px-3 py-1.5 font-semibold text-ink">
                      {job.exchange}:{job.symbol}
                    </td>
                    <td className="px-3 py-1.5 text-ink-muted">{job.provider_key}</td>
                    <td className="px-3 py-1.5 text-ink">
                      {job.interval} ({job.range_code})
                    </td>
                    <td className="px-3 py-1.5">
                      <Badge variant={statusVariant(job.status)}>{job.status}</Badge>
                    </td>
                    <td className="px-3 py-1.5 text-ink">
                      +{job.inserted_count} / {job.updated_count} / {job.skipped_duplicate_count}
                    </td>
                    <td className="px-3 py-1.5 text-ink-muted">
                      {formatDateTime(job.started_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
      </Card>
    </div>
  );
}
