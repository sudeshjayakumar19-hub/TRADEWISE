import { useEffect, useState, type FormEvent } from "react";
import { MailCheck } from "lucide-react";
import { Link, useLocation, useSearchParams } from "react-router-dom";
import { ROUTES } from "@/config/routes";
import { useAuth } from "@/context/AuthContext";
import { ApiRequestError, resendVerificationEmail, verifyEmailToken } from "@/lib/api-client";
import type { EmailDeliveryMode } from "@/types/auth";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

interface VerificationRouteState {
  deliveryNotice?: string | null;
  deliveryMode?: EmailDeliveryMode | null;
  emailSent?: boolean | null;
}

export function VerifyEmailPage() {
  const { user, refreshUser } = useAuth();
  const [searchParams] = useSearchParams();
  const location = useLocation();
  const routeState = (location.state as VerificationRouteState | null) ?? null;

  const queryToken = searchParams.get("token") ?? "";

  const [manualToken, setManualToken] = useState(queryToken);
  const [resendEmail, setResendEmail] = useState(user?.email ?? "");
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [deliveryNotice, setDeliveryNotice] = useState<string | null>(
    routeState?.deliveryNotice ?? null,
  );
  const [error, setError] = useState<string | null>(null);
  const [verifying, setVerifying] = useState(false);
  const [resending, setResending] = useState(false);

  useEffect(() => {
    if (!queryToken) {
      return;
    }

    let cancelled = false;
    setVerifying(true);
    setError(null);

    verifyEmailToken(queryToken)
      .then(async (res) => {
        if (cancelled) return;
        setStatusMessage(res.message);
        await refreshUser();
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(
          err instanceof ApiRequestError
            ? err.message
            : "Verification failed. Please request a fresh token.",
        );
      })
      .finally(() => {
        if (!cancelled) setVerifying(false);
      });

    return () => {
      cancelled = true;
    };
  }, [queryToken, refreshUser]);

  const handleManualVerify = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!manualToken.trim()) return;

    setVerifying(true);
    setError(null);
    setStatusMessage(null);

    try {
      const res = await verifyEmailToken(manualToken.trim());
      setStatusMessage(res.message);
      await refreshUser();
    } catch (err) {
      setError(
        err instanceof ApiRequestError ? err.message : "Verification token is invalid or expired.",
      );
    } finally {
      setVerifying(false);
    }
  };

  const handleResend = async () => {
    setResending(true);
    setError(null);
    setDeliveryNotice(null);

    try {
      const res = await resendVerificationEmail(user ? undefined : resendEmail.trim() || undefined);
      setDeliveryNotice(res.delivery_notice);
    } catch (err) {
      setError(
        err instanceof ApiRequestError ? err.message : "Could not process verification request.",
      );
    } finally {
      setResending(false);
    }
  };

  return (
    <div className="mx-auto max-w-lg py-4">
      <Card className="space-y-6 p-6 sm:p-8">
        <div className="flex items-start justify-between gap-3">
          <div className="space-y-1.5">
            <div className="inline-flex h-10 w-10 items-center justify-center rounded-lg bg-brand/10 text-brand">
              <MailCheck className="h-5 w-5" aria-hidden="true" />
            </div>
            <h1 className="text-2xl font-bold tracking-tight text-ink">Email Verification</h1>
            <p className="text-sm text-ink-muted">
              Confirm ownership of your email address to complete account verification.
            </p>
          </div>
          {user && (
            <Badge variant={user.is_email_verified ? "bull" : "warning"}>
              {user.is_email_verified ? "Verified" : "Unverified"}
            </Badge>
          )}
        </div>

        {verifying && <Alert variant="info">Verifying your token…</Alert>}
        {statusMessage && <Alert variant="success">{statusMessage}</Alert>}
        {deliveryNotice && (
          <Alert variant="warning" title="Email delivery status">
            {deliveryNotice}
          </Alert>
        )}
        {error && <Alert variant="error">{error}</Alert>}

        {user?.is_email_verified ? (
          <div className="space-y-4">
            <Alert variant="success" title="Your email is verified">
              <span className="font-mono">{user.email}</span> has been confirmed.
            </Alert>
            <Link
              to={ROUTES.SETTINGS}
              className="inline-flex rounded-lg bg-brand px-4 py-2 text-sm font-semibold text-brand-foreground hover:opacity-90"
            >
              Go to Profile &amp; Settings
            </Link>
          </div>
        ) : (
          <div className="space-y-6">
            <form onSubmit={handleManualVerify} className="space-y-3">
              <label htmlFor="verify-token" className="block text-sm font-medium text-ink">
                Verification token
              </label>
              <input
                id="verify-token"
                type="text"
                required
                value={manualToken}
                onChange={(e) => setManualToken(e.target.value)}
                placeholder="Paste your verification token"
                className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-sm text-ink placeholder:text-ink-muted focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/30"
              />
              <button
                type="submit"
                disabled={verifying}
                className="w-full rounded-lg bg-brand px-4 py-2.5 text-sm font-semibold text-brand-foreground transition-opacity hover:opacity-90 disabled:opacity-60"
              >
                {verifying ? "Verifying…" : "Verify email"}
              </button>
            </form>

            <div className="space-y-3 border-t border-line pt-5">
              <h2 className="text-sm font-semibold text-ink">Need a fresh verification token?</h2>
              {!user && (
                <input
                  aria-label="Email address for verification resend"
                  type="email"
                  value={resendEmail}
                  onChange={(e) => setResendEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/30"
                />
              )}
              <button
                type="button"
                onClick={handleResend}
                disabled={resending}
                className="rounded-lg border border-line bg-surface-muted px-4 py-2 text-sm font-semibold text-ink hover:bg-line/40 disabled:opacity-60"
              >
                {resending ? "Requesting…" : "Request new verification token"}
              </button>
            </div>
          </div>
        )}
      </Card>
    </div>
  );
}
