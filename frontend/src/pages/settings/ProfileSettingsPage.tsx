import { useCallback, useEffect, useState, type FormEvent } from "react";
import { KeyRound, Laptop, LogOut, ShieldAlert, Sliders, User } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { MARKETS, type MarketCode } from "@/config/markets";
import { ROUTES } from "@/config/routes";
import { useAuth } from "@/context/AuthContext";
import { useTheme, type ThemePreference } from "@/context/ThemeContext";
import {
  ApiRequestError,
  changeUserPassword,
  fetchActiveSessions,
  resendVerificationEmail,
  revokeUserSession,
  updateCurrentUserPreferences,
  updateCurrentUserProfile,
} from "@/lib/api-client";
import type { SessionInfo } from "@/types/auth";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { OwnerProvidersPanel } from "@/components/settings/OwnerProvidersPanel";

export function ProfileSettingsPage() {
  const { user, setUser, logoutAll } = useAuth();
  const { setTheme } = useTheme();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState(user?.full_name ?? "");
  const [profileNotice, setProfileNotice] = useState<string | null>(null);
  const [profileError, setProfileError] = useState<string | null>(null);
  const [savingProfile, setSavingProfile] = useState(false);

  const [prefTheme, setPrefTheme] = useState<ThemePreference>(
    user?.preferences?.theme ?? "system",
  );
  const [prefMarket, setPrefMarket] = useState<MarketCode>(
    user?.preferences?.default_market ?? "IN",
  );
  const [prefNotice, setPrefNotice] = useState<string | null>(null);
  const [prefError, setPrefError] = useState<string | null>(null);
  const [savingPrefs, setSavingPrefs] = useState(false);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmNewPassword, setConfirmNewPassword] = useState("");
  const [passwordNotice, setPasswordNotice] = useState<string | null>(null);
  const [passwordError, setPasswordError] = useState<string | null>(null);
  const [savingPassword, setSavingPassword] = useState(false);

  const [verifyNotice, setVerifyNotice] = useState<string | null>(null);
  const [resendingVerify, setResendingVerify] = useState(false);

  const [sessions, setSessions] = useState<SessionInfo[]>([]);
  const [sessionsError, setSessionsError] = useState<string | null>(null);
  const [loadingSessions, setLoadingSessions] = useState(true);

  const loadSessions = useCallback(async () => {
    setLoadingSessions(true);
    setSessionsError(null);
    try {
      const data = await fetchActiveSessions();
      setSessions(data);
    } catch (err) {
      setSessionsError(
        err instanceof ApiRequestError ? err.message : "Could not load active sessions.",
      );
    } finally {
      setLoadingSessions(false);
    }
  }, []);

  useEffect(() => {
    if (user) {
      setFullName(user.full_name);
      if (user.preferences) {
        setPrefTheme(user.preferences.theme);
        setPrefMarket(user.preferences.default_market);
      }
      void loadSessions();
    }
  }, [user, loadSessions]);

  if (!user) {
    return null;
  }

  const handleProfileSave = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setProfileNotice(null);
    setProfileError(null);
    setSavingProfile(true);
    try {
      const updated = await updateCurrentUserProfile(fullName.trim());
      setUser(updated);
      setProfileNotice("Profile updated.");
    } catch (err) {
      setProfileError(
        err instanceof ApiRequestError ? err.message : "Failed to update profile.",
      );
    } finally {
      setSavingProfile(false);
    }
  };

  const handlePreferencesSave = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setPrefNotice(null);
    setPrefError(null);
    setSavingPrefs(true);
    try {
      const updatedPrefs = await updateCurrentUserPreferences({
        theme: prefTheme,
        default_market: prefMarket,
      });
      setTheme(updatedPrefs.theme);
      setUser({ ...user, preferences: updatedPrefs });
      setPrefNotice(
        `Preferences saved (${updatedPrefs.default_market} · ${updatedPrefs.default_currency}).`,
      );
    } catch (err) {
      setPrefError(
        err instanceof ApiRequestError ? err.message : "Failed to update preferences.",
      );
    } finally {
      setSavingPrefs(false);
    }
  };

  const handlePasswordChange = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setPasswordNotice(null);
    setPasswordError(null);
    if (newPassword !== confirmNewPassword) {
      setPasswordError("New passwords do not match.");
      return;
    }
    setSavingPassword(true);
    try {
      const res = await changeUserPassword(currentPassword, newPassword);
      setPasswordNotice(res.message);
      setCurrentPassword("");
      setNewPassword("");
      setConfirmNewPassword("");
      await loadSessions();
    } catch (err) {
      setPasswordError(
        err instanceof ApiRequestError ? err.message : "Could not update password.",
      );
    } finally {
      setSavingPassword(false);
    }
  };

  const handleResendVerification = async () => {
    setResendingVerify(true);
    setVerifyNotice(null);
    try {
      const res = await resendVerificationEmail();
      setVerifyNotice(res.delivery_notice);
    } catch (err) {
      setVerifyNotice(
        err instanceof ApiRequestError ? err.message : "Unable to request verification token.",
      );
    } finally {
      setResendingVerify(false);
    }
  };

  const handleRevokeSession = async (session: SessionInfo) => {
    try {
      await revokeUserSession(session.id);
      if (session.is_current) {
        setUser(null);
        navigate(ROUTES.LOGIN, { replace: true });
      } else {
        await loadSessions();
      }
    } catch (err) {
      setSessionsError(
        err instanceof ApiRequestError ? err.message : "Could not revoke session.",
      );
    }
  };

  const handleLogoutAll = async () => {
    await logoutAll();
    navigate(ROUTES.LOGIN, {
      replace: true,
      state: { notice: "Signed out of all active sessions." },
    });
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-ink">Profile &amp; Settings</h1>
          <p className="text-sm text-ink-muted">
            Manage your isolated account details, preferences, password, and active sessions.
          </p>
        </div>
        <Badge variant={user.is_email_verified ? "bull" : "warning"}>
          {user.is_email_verified ? "Email Verified" : "Email Unverified"}
        </Badge>
      </div>

      {!user.is_email_verified && (
        <Alert variant="warning" title="Email address not verified yet">
          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <span>
              Verify <span className="font-mono text-ink">{user.email}</span> to prepare your
              account for upcoming paper trading milestones.
            </span>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={handleResendVerification}
                disabled={resendingVerify}
                className="rounded-lg border border-line bg-surface px-3 py-1.5 text-xs font-semibold text-ink hover:bg-surface-muted disabled:opacity-60"
              >
                {resendingVerify ? "Requesting…" : "Resend verification"}
              </button>
              <Link
                to={ROUTES.VERIFY_EMAIL}
                className="rounded-lg bg-brand px-3 py-1.5 text-xs font-semibold text-brand-foreground hover:opacity-90"
              >
                Enter token
              </Link>
            </div>
          </div>
          {verifyNotice && <p className="mt-2 text-xs text-ink">{verifyNotice}</p>}
        </Alert>
      )}

      <div className="grid gap-6 md:grid-cols-2">
        {/* Profile */}
        <Card className="space-y-4">
          <div className="flex items-center gap-2 font-semibold text-ink">
            <User className="h-4 w-4 text-brand" aria-hidden="true" />
            Account Profile
          </div>

          {profileNotice && <Alert variant="success">{profileNotice}</Alert>}
          {profileError && <Alert variant="error">{profileError}</Alert>}

          <form onSubmit={handleProfileSave} className="space-y-4">
            <div className="space-y-1.5">
              <label htmlFor="profile-email" className="block text-sm font-medium text-ink">
                Email
              </label>
              <input
                id="profile-email"
                type="email"
                disabled
                value={user.email}
                className="w-full rounded-lg border border-line bg-surface-muted px-3 py-2 text-sm text-ink-muted"
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="profile-full-name" className="block text-sm font-medium text-ink">
                Full name
              </label>
              <input
                id="profile-full-name"
                type="text"
                required
                minLength={2}
                maxLength={120}
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/30"
              />
            </div>

            <button
              type="submit"
              disabled={savingProfile}
              className="rounded-lg bg-brand px-4 py-2 text-sm font-semibold text-brand-foreground hover:opacity-90 disabled:opacity-60"
            >
              {savingProfile ? "Saving…" : "Save profile"}
            </button>
          </form>
        </Card>

        {/* Preferences */}
        <Card className="space-y-4">
          <div className="flex items-center gap-2 font-semibold text-ink">
            <Sliders className="h-4 w-4 text-brand" aria-hidden="true" />
            Preferences
          </div>

          {prefNotice && <Alert variant="success">{prefNotice}</Alert>}
          {prefError && <Alert variant="error">{prefError}</Alert>}

          <form onSubmit={handlePreferencesSave} className="space-y-4">
            <div className="space-y-1.5">
              <label htmlFor="pref-theme" className="block text-sm font-medium text-ink">
                Theme
              </label>
              <select
                id="pref-theme"
                value={prefTheme}
                onChange={(e) => setPrefTheme(e.target.value as ThemePreference)}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/30"
              >
                <option value="system">System</option>
                <option value="light">Light</option>
                <option value="dark">Dark</option>
              </select>
            </div>

            <div className="space-y-1.5">
              <label htmlFor="pref-market" className="block text-sm font-medium text-ink">
                Default market &amp; currency
              </label>
              <select
                id="pref-market"
                value={prefMarket}
                onChange={(e) => setPrefMarket(e.target.value as MarketCode)}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/30"
              >
                <option value="IN">
                  {MARKETS.IN.name} ({MARKETS.IN.currency} {MARKETS.IN.currencySymbol})
                </option>
                <option value="US">
                  {MARKETS.US.name} ({MARKETS.US.currency} {MARKETS.US.currencySymbol})
                </option>
              </select>
            </div>

            <button
              type="submit"
              disabled={savingPrefs}
              className="rounded-lg bg-brand px-4 py-2 text-sm font-semibold text-brand-foreground hover:opacity-90 disabled:opacity-60"
            >
              {savingPrefs ? "Saving…" : "Save preferences"}
            </button>
          </form>
        </Card>
      </div>

      {/* Change Password */}
      <Card className="space-y-4">
        <div className="flex items-center gap-2 font-semibold text-ink">
          <KeyRound className="h-4 w-4 text-brand" aria-hidden="true" />
          Change Password
        </div>

        {passwordNotice && <Alert variant="success">{passwordNotice}</Alert>}
        {passwordError && <Alert variant="error">{passwordError}</Alert>}

        <form onSubmit={handlePasswordChange} className="grid gap-4 sm:grid-cols-3">
          <div className="space-y-1.5">
            <label htmlFor="current-password" className="block text-sm font-medium text-ink">
              Current password
            </label>
            <input
              id="current-password"
              type="password"
              required
              autoComplete="current-password"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/30"
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="new-password" className="block text-sm font-medium text-ink">
              New password
            </label>
            <input
              id="new-password"
              type="password"
              required
              minLength={10}
              autoComplete="new-password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/30"
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="confirm-new-password" className="block text-sm font-medium text-ink">
              Confirm new password
            </label>
            <input
              id="confirm-new-password"
              type="password"
              required
              minLength={10}
              autoComplete="new-password"
              value={confirmNewPassword}
              onChange={(e) => setConfirmNewPassword(e.target.value)}
              className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/30"
            />
          </div>

          <div className="sm:col-span-3">
            <button
              type="submit"
              disabled={savingPassword}
              className="rounded-lg bg-brand px-4 py-2 text-sm font-semibold text-brand-foreground hover:opacity-90 disabled:opacity-60"
            >
              {savingPassword ? "Updating…" : "Update password"}
            </button>
          </div>
        </form>
      </Card>

      {/* Active Sessions */}
      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 font-semibold text-ink">
            <Laptop className="h-4 w-4 text-brand" aria-hidden="true" />
            Active Sessions
          </div>
          <button
            type="button"
            onClick={handleLogoutAll}
            className="inline-flex items-center gap-1.5 rounded-lg border border-bear/40 bg-bear/10 px-3 py-1.5 text-xs font-semibold text-bear hover:bg-bear/15"
          >
            <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
            Sign out all devices
          </button>
        </div>

        {sessionsError && <Alert variant="error">{sessionsError}</Alert>}

        {loadingSessions ? (
          <p className="text-sm text-ink-muted">Loading active sessions…</p>
        ) : sessions.length === 0 ? (
          <p className="text-sm text-ink-muted">No active sessions found.</p>
        ) : (
          <div className="divide-y divide-line rounded-xl border border-line">
            {sessions.map((session) => (
              <div
                key={session.id}
                className="flex flex-wrap items-center justify-between gap-3 p-3.5 text-sm"
              >
                <div className="space-y-0.5">
                  <div className="flex items-center gap-2">
                    <span className="font-medium text-ink">
                      {session.user_agent || "Browser session"}
                    </span>
                    {session.is_current && <Badge variant="bull">Current</Badge>}
                  </div>
                  <p className="font-mono text-xs text-ink-muted">
                    IP: {session.ip_address || "unknown"} · Last active:{" "}
                    {new Date(session.last_seen_at).toLocaleString()}
                  </p>
                </div>

                <button
                  type="button"
                  onClick={() => handleRevokeSession(session)}
                  className="inline-flex items-center gap-1 rounded-lg border border-line bg-surface-muted px-3 py-1.5 text-xs font-semibold text-ink hover:bg-line/40"
                >
                  <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
                  Revoke
                </button>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Owner-Only Personal Market Data Connections, Diagnostics & Sync Controls (M1.5a) */}
      <OwnerProvidersPanel />
    </div>
  );
}
