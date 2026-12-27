import { useRef, useState, type FormEvent } from "react";
import { UserPlus } from "lucide-react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { MARKETS, type MarketCode } from "@/config/markets";
import { ROUTES } from "@/config/routes";
import { useAuth } from "@/context/AuthContext";
import { useTheme } from "@/context/ThemeContext";
import { ApiRequestError } from "@/lib/api-client";
import { Alert } from "@/components/ui/Alert";
import { Card } from "@/components/ui/Card";

export function RegisterPage() {
  const { register, isAuthenticated, isLoading } = useAuth();
  const { theme } = useTheme();
  const navigate = useNavigate();
  const submittedRef = useRef(false);

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [defaultMarket, setDefaultMarket] = useState<MarketCode>("IN");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (!isLoading && isAuthenticated && !submitting && !submittedRef.current) {
    return <Navigate to={ROUTES.SETTINGS} replace />;
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);

    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    setSubmitting(true);
    submittedRef.current = true;
    try {
      const response = await register({
        full_name: fullName.trim(),
        email: email.trim(),
        password,
        default_market: defaultMarket,
        theme,
      });
      navigate(ROUTES.VERIFY_EMAIL, {
        replace: true,
        state: {
          deliveryNotice: response.delivery_notice,
          deliveryMode: response.email_delivery_mode,
          emailSent: response.email_sent,
        },
      });
    } catch (err) {
      submittedRef.current = false;
      setError(
        err instanceof ApiRequestError
          ? err.message
          : "Unable to create your account right now. Please try again.",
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
            <UserPlus className="h-5 w-5" aria-hidden="true" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-ink">Create your account</h1>
          <p className="text-sm text-ink-muted">
            Get your own isolated workspace for Indian (INR) and US (USD) market learning.
          </p>
        </div>

        {error && <Alert variant="error">{error}</Alert>}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-1.5">
            <label htmlFor="register-full-name" className="block text-sm font-medium text-ink">
              Full name
            </label>
            <input
              id="register-full-name"
              type="text"
              required
              minLength={2}
              maxLength={120}
              autoComplete="name"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="Aarav Sharma"
              className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/30"
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="register-email" className="block text-sm font-medium text-ink">
              Email address
            </label>
            <input
              id="register-email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/30"
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="register-market" className="block text-sm font-medium text-ink">
              Default market
            </label>
            <select
              id="register-market"
              value={defaultMarket}
              onChange={(e) => setDefaultMarket(e.target.value as MarketCode)}
              className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/30"
            >
              <option value="IN">
                {MARKETS.IN.name} ({MARKETS.IN.exchanges.join("/")} · {MARKETS.IN.currency})
              </option>
              <option value="US">
                {MARKETS.US.name} ({MARKETS.US.exchanges.join("/")} · {MARKETS.US.currency})
              </option>
            </select>
          </div>

          <div className="space-y-1.5">
            <label htmlFor="register-password" className="block text-sm font-medium text-ink">
              Password
            </label>
            <input
              id="register-password"
              type="password"
              required
              minLength={10}
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Min. 10 characters (upper, lower, number)"
              className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/30"
            />
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="register-confirm-password"
              className="block text-sm font-medium text-ink"
            >
              Confirm password
            </label>
            <input
              id="register-confirm-password"
              type="password"
              required
              minLength={10}
              autoComplete="new-password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Re-enter your password"
              className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/30"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-lg bg-brand px-4 py-2.5 text-sm font-semibold text-brand-foreground transition-opacity hover:opacity-90 disabled:opacity-60"
          >
            {submitting ? "Creating account…" : "Create account"}
          </button>
        </form>

        <p className="text-center text-sm text-ink-muted">
          Already have an account?{" "}
          <Link to={ROUTES.LOGIN} className="font-semibold text-brand hover:underline">
            Sign in
          </Link>
        </p>
      </Card>
    </div>
  );
}
