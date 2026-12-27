import { useState, type FormEvent } from "react";
import { KeyRound } from "lucide-react";
import { Link } from "react-router-dom";
import { ROUTES } from "@/config/routes";
import { ApiRequestError, requestPasswordReset } from "@/lib/api-client";
import type { EmailActionResponse } from "@/types/auth";
import { Alert } from "@/components/ui/Alert";
import { Card } from "@/components/ui/Card";

export function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [result, setResult] = useState<EmailActionResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    setResult(null);
    setSubmitting(true);

    try {
      const response = await requestPasswordReset(email.trim());
      setResult(response);
    } catch (err) {
      setError(
        err instanceof ApiRequestError
          ? err.message
          : "Unable to process password reset request right now.",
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
            <KeyRound className="h-5 w-5" aria-hidden="true" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-ink">Forgot your password?</h1>
          <p className="text-sm text-ink-muted">
            Enter your account email to generate a single-use password reset token.
          </p>
        </div>

        {error && <Alert variant="error">{error}</Alert>}

        {result && (
          <Alert
            variant={result.email_sent ? "success" : "warning"}
            title={result.email_sent ? "Reset email dispatched" : "Reset request processed"}
          >
            <p>{result.delivery_notice}</p>
            <p className="mt-2">
              Already have your token?{" "}
              <Link to={ROUTES.RESET_PASSWORD} className="font-semibold text-brand hover:underline">
                Proceed to reset password
              </Link>
            </p>
          </Alert>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-1.5">
            <label htmlFor="forgot-email" className="block text-sm font-medium text-ink">
              Email address
            </label>
            <input
              id="forgot-email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/30"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-lg bg-brand px-4 py-2.5 text-sm font-semibold text-brand-foreground transition-opacity hover:opacity-90 disabled:opacity-60"
          >
            {submitting ? "Submitting…" : "Request password reset"}
          </button>
        </form>

        <p className="text-center text-sm text-ink-muted">
          Remembered your password?{" "}
          <Link to={ROUTES.LOGIN} className="font-semibold text-brand hover:underline">
            Back to sign in
          </Link>
        </p>
      </Card>
    </div>
  );
}
