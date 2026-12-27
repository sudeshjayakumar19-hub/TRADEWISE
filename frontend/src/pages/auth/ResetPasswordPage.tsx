import { useState, type FormEvent } from "react";
import { ShieldCheck } from "lucide-react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ROUTES } from "@/config/routes";
import { ApiRequestError, resetPasswordWithToken } from "@/lib/api-client";
import { Alert } from "@/components/ui/Alert";
import { Card } from "@/components/ui/Card";

export function ResetPasswordPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const [token, setToken] = useState(searchParams.get("token") ?? "");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);

    if (newPassword !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    setSubmitting(true);
    try {
      const response = await resetPasswordWithToken(token.trim(), newPassword);
      navigate(ROUTES.LOGIN, {
        replace: true,
        state: { notice: response.message },
      });
    } catch (err) {
      setError(
        err instanceof ApiRequestError
          ? err.message
          : "Unable to reset password. The token may be invalid or expired.",
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-md py-4">
      <Card className="space-y-6 p-6 sm:p-8">
        <div className="space-y-1.5">
          <div className="inline-flex h-10 w-10 items-center justify-center rounded-lg bg-brand/10 text-brand">
            <ShieldCheck className="h-5 w-5" aria-hidden="true" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-ink">Set a new password</h1>
          <p className="text-sm text-ink-muted">
            Resetting your password immediately revokes all existing active sessions.
          </p>
        </div>

        {error && <Alert variant="error">{error}</Alert>}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-1.5">
            <label htmlFor="reset-token" className="block text-sm font-medium text-ink">
              Reset token
            </label>
            <input
              id="reset-token"
              type="text"
              required
              value={token}
              onChange={(e) => setToken(e.target.value)}
              placeholder="Paste your single-use reset token"
              className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-sm text-ink placeholder:text-ink-muted focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/30"
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="reset-password" className="block text-sm font-medium text-ink">
              New password
            </label>
            <input
              id="reset-password"
              type="password"
              required
              minLength={10}
              autoComplete="new-password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="Min. 10 characters (upper, lower, number)"
              className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/30"
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="reset-confirm-password" className="block text-sm font-medium text-ink">
              Confirm new password
            </label>
            <input
              id="reset-confirm-password"
              type="password"
              required
              minLength={10}
              autoComplete="new-password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Re-enter your new password"
              className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/30"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-lg bg-brand px-4 py-2.5 text-sm font-semibold text-brand-foreground transition-opacity hover:opacity-90 disabled:opacity-60"
          >
            {submitting ? "Updating password…" : "Reset password"}
          </button>
        </form>

        <p className="text-center text-sm text-ink-muted">
          <Link to={ROUTES.LOGIN} className="font-semibold text-brand hover:underline">
            Return to sign in
          </Link>
        </p>
      </Card>
    </div>
  );
}
