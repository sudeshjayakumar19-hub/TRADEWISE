import { useEffect, useState } from "react";
import { ArrowLeft, BookMarked, Search } from "lucide-react";
import { Link } from "react-router-dom";
import { ROUTES } from "@/config/routes";
import { ApiRequestError, fetchGlossary } from "@/lib/api-client";
import { cn } from "@/lib/cn";
import type { GlossaryListResponse } from "@/types/education";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

export function GlossaryPage() {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<string>("");
  const [data, setData] = useState<GlossaryListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);

    fetchGlossary(
      { query: query.trim() || undefined, category: category || undefined },
      controller.signal,
    )
      .then((res) => setData(res))
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        setError(err instanceof ApiRequestError ? err.message : "Could not load glossary.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [query, category]);

  return (
    <div className="space-y-6">
      <Link
        to={ROUTES.EDUCATION}
        className="inline-flex items-center gap-1.5 text-sm font-medium text-ink-muted hover:text-ink"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        Back to Trading Academy
      </Link>

      <Card className="space-y-4 p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <BookMarked className="h-5 w-5 text-brand" aria-hidden="true" />
              <h1 className="text-2xl font-bold text-ink">Trading &amp; Financial Glossary</h1>
            </div>
            <p className="text-xs text-ink-muted">
              Search essential market, charting, indicator, execution, and risk-management terms
              with practical Indian and US market examples.
            </p>
          </div>
          {data && <Badge variant="brand">{data.total} Terms</Badge>}
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="relative min-w-[240px] flex-1">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
              aria-hidden="true"
            />
            <input
              type="search"
              aria-label="Search glossary terms"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search OHLC, liquidity, slippage, drawdown, VWAP…"
              className="w-full rounded-lg border border-line bg-canvas py-2 pl-9 pr-3 text-sm text-ink placeholder:text-ink-muted focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/30"
            />
          </div>

          <div className="flex flex-wrap gap-1.5">
            <button
              type="button"
              onClick={() => setCategory("")}
              className={cn(
                "rounded-lg border px-3 py-1.5 text-xs font-semibold transition-colors",
                category === ""
                  ? "border-brand bg-brand/15 text-brand"
                  : "border-line bg-surface-muted text-ink-muted hover:text-ink",
              )}
            >
              All
            </button>
            {(data?.categories ?? []).map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => setCategory(cat)}
                className={cn(
                  "rounded-lg border px-3 py-1.5 text-xs font-semibold transition-colors",
                  category === cat
                    ? "border-brand bg-brand/15 text-brand"
                    : "border-line bg-surface-muted text-ink-muted hover:text-ink",
                )}
              >
                {cat}
              </button>
            ))}
          </div>
        </div>
      </Card>

      {error && <Alert variant="error">{error}</Alert>}

      {loading ? (
        <Card className="p-8 text-center text-sm text-ink-muted">Searching glossary…</Card>
      ) : !data || data.entries.length === 0 ? (
        <Card className="p-8 text-center text-sm text-ink-muted">
          No glossary terms match &ldquo;{query}&rdquo;. Try another keyword.
        </Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {data.entries.map((entry) => (
            <Card key={entry.id} className="flex flex-col justify-between space-y-3 p-5">
              <div className="space-y-2">
                <div className="flex items-start justify-between gap-2">
                  <h2 className="text-base font-bold text-ink">{entry.term}</h2>
                  <Badge variant="neutral">{entry.category}</Badge>
                </div>
                <p className="text-xs font-semibold text-brand">{entry.simple_definition}</p>
                <p className="text-xs leading-relaxed text-ink-muted">
                  {entry.detailed_explanation}
                </p>
                <div className="rounded-lg border border-line bg-surface-muted/60 p-2.5 text-xs text-ink">
                  <strong className="text-ink-muted">Example: </strong>
                  {entry.practical_example}
                </div>
              </div>

              {entry.related_terms.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5 border-t border-line pt-2.5">
                  <span className="text-[11px] text-ink-muted">Related:</span>
                  {entry.related_terms.map((rel) => (
                    <button
                      key={rel}
                      type="button"
                      onClick={() => {
                        setCategory("");
                        setQuery(rel);
                      }}
                      className="rounded-md bg-surface-muted px-2 py-0.5 text-[11px] font-medium text-ink hover:text-brand"
                    >
                      {rel}
                    </button>
                  ))}
                </div>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
