import { Link } from "react-router-dom";
import { ROUTES } from "@/config/routes";
import { Card } from "@/components/ui/Card";

export function NotFoundPage() {
  return (
    <div className="mx-auto max-w-lg py-12 text-center">
      <Card className="space-y-4 p-8">
        <p className="font-mono text-sm font-semibold text-brand">404</p>
        <h1 className="text-2xl font-bold text-ink">Page not found</h1>
        <p className="text-sm text-ink-muted">
          The route you requested does not exist in the Phase 1 Milestone 1 foundation.
        </p>
        <div>
          <Link
            to={ROUTES.HOME}
            className="inline-flex items-center rounded-lg bg-brand px-4 py-2 text-sm font-semibold text-brand-foreground hover:opacity-90"
          >
            Return to Overview
          </Link>
        </div>
      </Card>
    </div>
  );
}
