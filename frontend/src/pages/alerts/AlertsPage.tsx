import { useCallback, useEffect, useState } from "react";
import {
  Bell,
  BellOff,
  CheckCheck,
  Play,
  Plus,
  Settings2,
  ShieldCheck,
  Smartphone,
  Trash2,
} from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import type { MarketCode } from "@/config/markets";
import {
  createAlertRule,
  deleteAlertRule,
  evaluateMyAlerts,
  fetchAlertRules,
  fetchNotificationPreferences,
  fetchNotifications,
  markAllNotificationsRead,
  markNotificationRead,
  updateAlertRule,
  updateNotificationPreferences,
} from "@/lib/api-client";
import { formatHistoricalDate } from "@/lib/formatters";
import type {
  AlertEvaluationSummary,
  AlertRule,
  AlertRuleType,
  NotificationInbox,
  NotificationPreferences,
} from "@/types/alerts";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

type AlertsTab = "rules" | "inbox" | "preferences";

const RULE_OPTIONS: Array<{ value: AlertRuleType; label: string; needsSymbol: boolean; needsThreshold: boolean; unit: string }> = [
  { value: "PRICE_ABOVE", label: "Price At or Above", needsSymbol: true, needsThreshold: true, unit: "Price" },
  { value: "PRICE_BELOW", label: "Price At or Below", needsSymbol: true, needsThreshold: true, unit: "Price" },
  { value: "PCT_CHANGE", label: "Daily % Move (>|=)", needsSymbol: true, needsThreshold: true, unit: "%" },
  { value: "VOLUME_SPIKE", label: "Volume Spike (x Avg)", needsSymbol: true, needsThreshold: true, unit: "x avg" },
  { value: "INDICATOR_RSI_ABOVE", label: "RSI (14) Above", needsSymbol: true, needsThreshold: true, unit: "0-100" },
  { value: "INDICATOR_RSI_BELOW", label: "RSI (14) Below", needsSymbol: true, needsThreshold: true, unit: "0-100" },
  { value: "INDICATOR_MA_CROSS", label: "EMA(20) vs SMA(20) Cross", needsSymbol: true, needsThreshold: false, unit: "" },
  { value: "WATCHLIST_MOVE", label: "Watchlist Big Mover (%)", needsSymbol: false, needsThreshold: true, unit: "%" },
  { value: "PORTFOLIO_DRAWDOWN", label: "Portfolio Realized Drawdown (%)", needsSymbol: false, needsThreshold: true, unit: "%" },
  { value: "EARNINGS_EVENT", label: "Upcoming Earnings / Corp Event", needsSymbol: true, needsThreshold: false, unit: "" },
  { value: "MARKET_NEWS", label: "Attributed News Mention", needsSymbol: true, needsThreshold: false, unit: "" },
];

export function AlertsPage() {
  const [searchParams] = useSearchParams();
  const initialSymbol = searchParams.get("symbol")?.toUpperCase() ?? "RELIANCE";
  const initialMarket: MarketCode = searchParams.get("market")?.toUpperCase() === "US" ? "US" : "IN";

  const [tab, setTab] = useState<AlertsTab>("rules");
  const [rules, setRules] = useState<AlertRule[]>([]);
  const [inbox, setInbox] = useState<NotificationInbox | null>(null);
  const [prefs, setPrefs] = useState<NotificationPreferences | null>(null);
  const [evalSummary, setEvalSummary] = useState<AlertEvaluationSummary | null>(null);

  const [market, setMarket] = useState<MarketCode>(initialMarket);
  const [symbol, setSymbol] = useState(initialSymbol);
  const [ruleType, setRuleType] = useState<AlertRuleType>("PRICE_ABOVE");
  const [threshold, setThreshold] = useState("1300");
  const [secondaryParam, setSecondaryParam] = useState("ABOVE");
  const [cooldown, setCooldown] = useState("60");
  const [notes, setNotes] = useState("");

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const loadAll = useCallback(async (signal?: AbortSignal) => {
    setError(null);
    try {
      const [r, n, p] = await Promise.all([
        fetchAlertRules(undefined, signal),
        fetchNotifications({ limit: 50 }, signal),
        fetchNotificationPreferences(signal),
      ]);
      setRules(r);
      setInbox(n);
      setPrefs(p);
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        setError(err instanceof Error ? err.message : "Failed to load smart alerts.");
      }
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void loadAll(controller.signal);
    return () => controller.abort();
  }, [loadAll]);

  const currentRuleMeta = RULE_OPTIONS.find((o) => o.value === ruleType) ?? RULE_OPTIONS[0];

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setSuccessMsg(null);
    try {
      await createAlertRule({
        market,
        symbol: currentRuleMeta.needsSymbol ? symbol.trim().toUpperCase() : null,
        rule_type: ruleType,
        threshold_value: currentRuleMeta.needsThreshold ? threshold : null,
        secondary_param: ruleType === "INDICATOR_MA_CROSS" ? secondaryParam : null,
        cooldown_minutes: Number(cooldown) || 60,
        notify_in_app: true,
        notify_push: Boolean(prefs?.push_enabled),
        notes: notes.trim() || null,
      });
      setNotes("");
      setSuccessMsg("Alert rule saved to your private account.");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create alert rule.");
    } finally {
      setBusy(false);
    }
  };

  const handleEvaluate = async () => {
    setBusy(true);
    setError(null);
    try {
      const summary = await evaluateMyAlerts();
      setEvalSummary(summary);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Evaluation failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleToggleRule = async (rule: AlertRule) => {
    await updateAlertRule(rule.id, { is_active: !rule.is_active });
    await loadAll();
  };

  const handleDeleteRule = async (ruleId: string) => {
    await deleteAlertRule(ruleId);
    await loadAll();
  };

  const handleMarkRead = async (id: string) => {
    await markNotificationRead(id);
    await loadAll();
  };

  const handleMarkAllRead = async () => {
    await markAllNotificationsRead();
    await loadAll();
  };

  const handleSavePrefs = async (patch: Parameters<typeof updateNotificationPreferences>[0]) => {
    setBusy(true);
    try {
      const updated = await updateNotificationPreferences(patch);
      setPrefs(updated);
      setSuccessMsg("Notification preferences updated.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save preferences.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-ink">
              Smart Alerts &amp; Notifications
            </h1>
            <Badge variant="brand">{rules.filter((r) => r.is_active).length} Active Rules</Badge>
            {(inbox?.unread_count ?? 0) > 0 && (
              <Badge variant="warning">{inbox?.unread_count} Unread</Badge>
            )}
          </div>
          <p className="mt-1 text-sm text-ink-muted">
            User-isolated price, technical indicator, watchlist, portfolio drawdown, and market-event
            alerts with cooldowns, stale-price suppression, and quiet hours.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void handleEvaluate()}
          disabled={busy}
          className="inline-flex items-center gap-1.5 rounded-lg bg-brand px-3.5 py-2 text-xs font-semibold text-brand-foreground shadow-sm hover:opacity-90 disabled:opacity-50"
        >
          <Play className="h-3.5 w-3.5" aria-hidden="true" />
          Evaluate Active Rules Now
        </button>
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-line pb-2" role="tablist">
        {(
          [
            { key: "rules", label: `Alert Rules (${rules.length})`, icon: Bell },
            {
              key: "inbox",
              label: `Notification Inbox (${inbox?.unread_count ?? 0} unread)`,
              icon: CheckCheck,
            },
            { key: "preferences", label: "Quiet Hours & Push", icon: Settings2 },
          ] as const
        ).map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.key}
              type="button"
              role="tab"
              aria-selected={tab === t.key}
              onClick={() => setTab(t.key)}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold ${
                tab === t.key
                  ? "bg-brand text-brand-foreground"
                  : "bg-surface-muted/60 text-ink-muted hover:text-ink"
              }`}
            >
              <Icon className="h-3.5 w-3.5" aria-hidden="true" />
              {t.label}
            </button>
          );
        })}
      </div>

      {error && <Alert variant="error">{error}</Alert>}
      {successMsg && <Alert variant="success">{successMsg}</Alert>}
      {evalSummary && (
        <Alert variant="info" title="Deterministic Alert Evaluation Complete">
          <p className="text-xs">
            Evaluated <strong>{evalSummary.rules_evaluated}</strong> active rules · Triggered{" "}
            <strong>{evalSummary.triggered_count}</strong> · Suppressed (stale/unavailable):{" "}
            <strong>{evalSummary.suppressed_stale_count}</strong> · Suppressed (cooldown/quiet/cap):{" "}
            <strong>{evalSummary.suppressed_cooldown_or_quiet_count}</strong>.
          </p>
        </Alert>
      )}

      {/* TAB 1: RULES BUILDER & LIST */}
      {tab === "rules" && (
        <div className="grid gap-6 lg:grid-cols-[360px_1fr]">
          <Card className="h-fit space-y-4">
            <div className="flex items-center gap-2">
              <Plus className="h-4 w-4 text-brand" aria-hidden="true" />
              <h2 className="text-sm font-semibold text-ink">Create Smart Alert</h2>
            </div>
            <form onSubmit={(e) => void handleCreate(e)} className="space-y-3 text-xs">
              <div className="grid grid-cols-2 gap-2">
                <label className="space-y-1">
                  <span className="font-medium text-ink-muted">Market</span>
                  <select
                    value={market}
                    onChange={(e) => setMarket(e.target.value as MarketCode)}
                    className="w-full rounded-lg border border-line bg-canvas px-2.5 py-2 text-ink"
                  >
                    <option value="IN">India (INR ₹)</option>
                    <option value="US">US (USD $)</option>
                  </select>
                </label>

                {currentRuleMeta.needsSymbol && (
                  <label className="space-y-1">
                    <span className="font-medium text-ink-muted">Symbol</span>
                    <input
                      value={symbol}
                      onChange={(e) => setSymbol(e.target.value.toUpperCase())}
                      placeholder="RELIANCE / AAPL"
                      required
                      className="w-full rounded-lg border border-line bg-canvas px-2.5 py-2 font-mono text-ink"
                    />
                  </label>
                )}
              </div>

              <label className="block space-y-1">
                <span className="font-medium text-ink-muted">Condition Type</span>
                <select
                  value={ruleType}
                  onChange={(e) => setRuleType(e.target.value as AlertRuleType)}
                  className="w-full rounded-lg border border-line bg-canvas px-2.5 py-2 text-ink"
                >
                  {RULE_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </label>

              {currentRuleMeta.needsThreshold && (
                <label className="block space-y-1">
                  <span className="font-medium text-ink-muted">
                    Threshold ({currentRuleMeta.unit})
                  </span>
                  <input
                    type="number"
                    step="any"
                    min="0"
                    required
                    value={threshold}
                    onChange={(e) => setThreshold(e.target.value)}
                    className="w-full rounded-lg border border-line bg-canvas px-2.5 py-2 font-mono text-ink"
                  />
                </label>
              )}

              {ruleType === "INDICATOR_MA_CROSS" && (
                <label className="block space-y-1">
                  <span className="font-medium text-ink-muted">Cross Direction</span>
                  <select
                    value={secondaryParam}
                    onChange={(e) => setSecondaryParam(e.target.value)}
                    className="w-full rounded-lg border border-line bg-canvas px-2.5 py-2 text-ink"
                  >
                    <option value="ABOVE">EMA(20) Above SMA(20)</option>
                    <option value="BELOW">EMA(20) Below SMA(20)</option>
                  </select>
                </label>
              )}

              <label className="block space-y-1">
                <span className="font-medium text-ink-muted">Cooldown (minutes)</span>
                <input
                  type="number"
                  min="1"
                  max="10080"
                  value={cooldown}
                  onChange={(e) => setCooldown(e.target.value)}
                  className="w-full rounded-lg border border-line bg-canvas px-2.5 py-2 font-mono text-ink"
                />
              </label>

              <label className="block space-y-1">
                <span className="font-medium text-ink-muted">Personal Note (optional)</span>
                <input
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="e.g. Watch support break before sizing"
                  className="w-full rounded-lg border border-line bg-canvas px-2.5 py-2 text-ink"
                />
              </label>

              <button
                type="submit"
                disabled={busy}
                className="w-full rounded-lg bg-brand px-4 py-2 text-xs font-semibold text-brand-foreground hover:opacity-90 disabled:opacity-50"
              >
                Save Alert Rule
              </button>
            </form>
          </Card>

          <Card className="space-y-3">
            <h2 className="text-sm font-semibold text-ink">Your Configured Alert Rules</h2>
            {rules.length === 0 ? (
              <p className="py-6 text-center text-xs text-ink-muted">
                No smart alert rules yet. Create your first price, RSI, watchlist, or earnings
                alert on the left.
              </p>
            ) : (
              <div className="space-y-2.5">
                {rules.map((rule) => (
                  <div
                    key={rule.id}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface-muted/35 p-3 text-xs"
                  >
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <Badge variant={rule.is_active ? "bull" : "neutral"}>
                          {rule.is_active ? "ACTIVE" : "PAUSED"}
                        </Badge>
                        <Badge variant="neutral">{rule.market}</Badge>
                        {rule.symbol && (
                          <span className="font-mono font-bold text-ink">{rule.symbol}</span>
                        )}
                        <span className="font-semibold text-brand">
                          {rule.rule_type.replaceAll("_", " ")}
                        </span>
                        {rule.threshold_value !== null && (
                          <span className="font-mono font-semibold text-ink">
                            @ {Number(rule.threshold_value).toLocaleString()}
                          </span>
                        )}
                      </div>
                      <p className="text-[11px] text-ink-muted">
                        Cooldown: {rule.cooldown_minutes}m · Triggered {rule.trigger_count}x
                        {rule.notes ? ` · ${rule.notes}` : ""}
                      </p>
                    </div>

                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => void handleToggleRule(rule)}
                        className="rounded-lg border border-line bg-surface px-2.5 py-1 text-[11px] font-semibold text-ink hover:border-brand/50"
                      >
                        {rule.is_active ? "Pause" : "Resume"}
                      </button>
                      <button
                        type="button"
                        aria-label={`Delete alert ${rule.symbol ?? rule.rule_type}`}
                        onClick={() => void handleDeleteRule(rule.id)}
                        className="inline-flex h-7 w-7 items-center justify-center rounded-lg border border-line bg-surface text-ink-muted hover:text-bear"
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}

      {/* TAB 2: NOTIFICATION INBOX */}
      {tab === "inbox" && (
        <Card className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-ink">Delivery History &amp; Inbox</h2>
            {(inbox?.unread_count ?? 0) > 0 && (
              <button
                type="button"
                onClick={() => void handleMarkAllRead()}
                className="inline-flex items-center gap-1 rounded-lg border border-line bg-surface-muted px-3 py-1.5 text-xs font-semibold text-ink hover:border-brand/50"
              >
                <CheckCheck className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
                Mark All Read
              </button>
            )}
          </div>
          {!inbox || inbox.notifications.length === 0 ? (
            <div className="flex flex-col items-center gap-2 py-10 text-center text-xs text-ink-muted">
              <BellOff className="h-6 w-6 opacity-50" aria-hidden="true" />
              <p>No notifications delivered yet. Click &ldquo;Evaluate Active Rules Now&rdquo; to test active alerts.</p>
            </div>
          ) : (
            <div className="space-y-2.5">
              {inbox.notifications.map((n) => (
                <div
                  key={n.id}
                  className={`rounded-xl border p-3 text-xs ${
                    n.is_read
                      ? "border-line bg-surface-muted/20"
                      : "border-brand/40 bg-brand/5"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <Badge
                        variant={
                          n.severity === "HIGH"
                            ? "bear"
                            : n.severity === "WARNING"
                              ? "warning"
                              : "brand"
                        }
                      >
                        {n.category.replace("_", " ")}
                      </Badge>
                      <Badge variant="neutral">{n.provenance_label}</Badge>
                      {!n.is_read && <Badge variant="brand">UNREAD</Badge>}
                    </div>
                    <span className="font-mono text-[11px] text-ink-muted">
                      {formatHistoricalDate(n.created_at)}
                    </span>
                  </div>
                  <h3 className="mt-1.5 text-sm font-semibold text-ink">{n.title}</h3>
                  <p className="mt-1 text-ink-muted">{n.body}</p>
                  <div className="mt-2 flex items-center justify-between gap-2">
                    {n.action_url ? (
                      <Link to={n.action_url} className="font-semibold text-brand hover:underline">
                        Open Destination →
                      </Link>
                    ) : (
                      <span />
                    )}
                    {!n.is_read && (
                      <button
                        type="button"
                        onClick={() => void handleMarkRead(n.id)}
                        className="rounded-md border border-line px-2 py-1 text-[11px] font-semibold text-ink hover:border-brand/50"
                      >
                        Mark read
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      )}

      {/* TAB 3: QUIET HOURS, RATE CAP & WEB PUSH */}
      {tab === "preferences" && prefs && (
        <div className="grid gap-5 lg:grid-cols-2">
          <Card className="space-y-4 text-xs">
            <h2 className="text-sm font-semibold text-ink">Quiet Hours &amp; Frequency Controls</h2>
            <label className="flex items-center justify-between rounded-lg border border-line bg-surface-muted/35 px-3 py-2.5">
              <span className="font-medium text-ink">In-App Notification Center</span>
              <input
                type="checkbox"
                checked={prefs.in_app_enabled}
                onChange={(e) => void handleSavePrefs({ in_app_enabled: e.target.checked })}
              />
            </label>
            <label className="flex items-center justify-between rounded-lg border border-line bg-surface-muted/35 px-3 py-2.5">
              <span className="font-medium text-ink">Enable Quiet Hours (UTC)</span>
              <input
                type="checkbox"
                checked={prefs.quiet_hours_enabled}
                onChange={(e) => void handleSavePrefs({ quiet_hours_enabled: e.target.checked })}
              />
            </label>
            <div className="grid grid-cols-3 gap-2">
              <label className="space-y-1">
                <span className="text-ink-muted">Start UTC Hour</span>
                <input
                  type="number"
                  min={0}
                  max={23}
                  value={prefs.quiet_start_hour_utc}
                  onChange={(e) =>
                    void handleSavePrefs({ quiet_start_hour_utc: Number(e.target.value) })
                  }
                  className="w-full rounded-lg border border-line bg-canvas px-2.5 py-1.5 font-mono text-ink"
                />
              </label>
              <label className="space-y-1">
                <span className="text-ink-muted">End UTC Hour</span>
                <input
                  type="number"
                  min={0}
                  max={23}
                  value={prefs.quiet_end_hour_utc}
                  onChange={(e) =>
                    void handleSavePrefs({ quiet_end_hour_utc: Number(e.target.value) })
                  }
                  className="w-full rounded-lg border border-line bg-canvas px-2.5 py-1.5 font-mono text-ink"
                />
              </label>
              <label className="space-y-1">
                <span className="text-ink-muted">Max / Hour</span>
                <input
                  type="number"
                  min={1}
                  max={100}
                  value={prefs.max_notifications_per_hour}
                  onChange={(e) =>
                    void handleSavePrefs({ max_notifications_per_hour: Number(e.target.value) })
                  }
                  className="w-full rounded-lg border border-line bg-canvas px-2.5 py-1.5 font-mono text-ink"
                />
              </label>
            </div>
          </Card>

          <Card className="space-y-3 text-xs">
            <div className="flex items-center gap-2">
              <Smartphone className="h-4 w-4 text-brand" aria-hidden="true" />
              <h2 className="text-sm font-semibold text-ink">Opt-In Mobile &amp; Browser Web Push</h2>
            </div>
            <p className="leading-relaxed text-ink-muted">
              TRADEWISE supports standards-based VAPID Web Push when VAPID keys are configured on
              the backend. Push subscription secrets are encrypted at rest with Fernet AES+HMAC and
              never shared across accounts.
            </p>
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant={prefs.vapid_configured ? "bull" : "warning"}>
                {prefs.vapid_configured ? "VAPID Server Configured" : "VAPID Not Configured (In-App Active)"}
              </Badge>
              <Badge variant="neutral">
                {prefs.push_subscriptions_count} Registered Devices
              </Badge>
            </div>
            <div className="flex items-start gap-2 rounded-lg border border-line bg-surface-muted/40 p-2.5 text-[11px] text-ink-muted">
              <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-brand" aria-hidden="true" />
              <span>
                Alerts strictly suppress firing on stale or unavailable quotes and never auto-place
                orders.
              </span>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
