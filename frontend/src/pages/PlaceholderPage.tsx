import { ArrowLeft, Construction } from "lucide-react";
import { Link } from "react-router-dom";
import { ROUTES } from "@/config/routes";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

interface PlaceholderPageProps {
  title: string;
  milestone: string;
  description: string;
  highlights: readonly string[];
}

export function PlaceholderPage({
  title,
  milestone,
  description,
  highlights,
}: PlaceholderPageProps) {
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <Link
        to={ROUTES.HOME}
        className="inline-flex items-center gap-1.5 text-sm font-medium text-ink-muted hover:text-ink"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        Back to Overview
      </Link>

      <Card className="space-y-4 p-6 sm:p-8">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="brand">{milestone}</Badge>
          <Badge variant="neutral">Placeholder View</Badge>
        </div>

        <div className="flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-brand/10 text-brand">
            <Construction className="h-5 w-5" aria-hidden="true" />
          </span>
          <h1 className="text-2xl font-bold tracking-tight text-ink">{title}</h1>
        </div>

        <p className="text-sm leading-relaxed text-ink-muted">{description}</p>

        <div className="rounded-xl border border-line bg-surface-muted p-4">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
            Planned in {milestone}
          </h2>
          <ul className="mt-2.5 list-disc space-y-1.5 pl-5 text-sm text-ink">
            {highlights.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      </Card>
    </div>
  );
}
