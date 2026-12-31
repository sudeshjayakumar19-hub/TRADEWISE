import { useEffect, useState } from "react";
import { Calendar, ExternalLink, FileText, Newspaper, ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { ROUTES } from "@/config/routes";
import { fetchCorporateEvents, fetchMarketNews } from "@/lib/api-client";
import { formatHistoricalDate } from "@/lib/formatters";
import type { CorporateEventItem, NewsArticleItem } from "@/types/news";
import type { FilingReference, StockWorkstationOverview } from "@/types/stocks";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

interface StockNewsFilingsTabProps {
  overview: StockWorkstationOverview;
  filings: FilingReference[];
  newsFeedStatus: "PLANNED_PHASE_4" | "ACTIVE";
}

export function StockNewsFilingsTab({
  overview,
  filings,
  newsFeedStatus,
}: StockNewsFilingsTabProps) {
  const [articles, setArticles] = useState<NewsArticleItem[]>([]);
  const [events, setEvents] = useState<CorporateEventItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    Promise.all([
      fetchMarketNews({ symbol: overview.symbol, limit: 10 }, controller.signal).catch(() => null),
      fetchCorporateEvents({ symbol: overview.symbol }, controller.signal).catch(() => []),
    ])
      .then(([newsRes, evRes]) => {
        setArticles(newsRes?.articles ?? []);
        setEvents(evRes ?? []);
      })
      .finally(() => setLoading(false));
    return () => controller.abort();
  }, [overview.symbol]);

  return (
    <div className="space-y-5">
      {/* Official Filing References synced from Fundamentals/SEC/Ind-AS */}
      <Card className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <FileText className="h-4 w-4 text-brand" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-ink">
              Synced Financial Filing References ({overview.exchange}:{overview.symbol})
            </h2>
          </div>
          <Badge variant="neutral">{filings.length} records</Badge>
        </div>

        {filings.length === 0 ? (
          <p className="text-xs text-ink-muted">
            No financial filing references are stored for {overview.symbol}.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-line text-[11px] text-ink-muted">
                  <th className="py-2 pr-3 font-semibold text-ink">Period</th>
                  <th className="px-2.5 py-2 font-semibold">Form</th>
                  <th className="px-2.5 py-2 font-semibold">Period End</th>
                  <th className="px-2.5 py-2 font-semibold">Filed Date</th>
                  <th className="px-2.5 py-2 font-semibold">Accession / Ref</th>
                  <th className="pl-2.5 py-2 text-right font-semibold">Source</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line/60 font-mono">
                {filings.map((ref) => (
                  <tr key={`${ref.period_label}-${ref.source_accession_id ?? ref.period_end_date}`}>
                    <td className="py-2 pr-3 font-semibold text-ink">{ref.period_label}</td>
                    <td className="px-2.5 py-2">
                      {ref.form_type ?? "—"}
                      {ref.is_restated && (
                        <span className="ml-1.5 rounded bg-amber-500/20 px-1 py-0.5 text-[9px] text-amber-500">
                          AMENDED
                        </span>
                      )}
                    </td>
                    <td className="px-2.5 py-2 text-ink-muted">
                      {formatHistoricalDate(ref.period_end_date)}
                    </td>
                    <td className="px-2.5 py-2 text-ink-muted">
                      {ref.filing_date ? formatHistoricalDate(ref.filing_date) : "—"}
                    </td>
                    <td className="px-2.5 py-2 text-[11px] text-ink-muted">
                      {ref.source_accession_id ?? "—"}
                    </td>
                    <td className="pl-2.5 py-2 text-right">
                      <Badge variant={ref.is_sample ? "warning" : "bull"}>
                        {ref.is_sample ? "SAMPLE" : "FILING"}
                      </Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Company-Linked News & Official Exchange Announcements */}
      <Card className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Newspaper className="h-4 w-4 text-brand" aria-hidden="true" />
            <h3 className="text-sm font-semibold text-ink">
              Attributed Company News &amp; Exchange Announcements
            </h3>
          </div>
          <div className="flex items-center gap-2">
            <Badge variant={newsFeedStatus === "ACTIVE" ? "bull" : "brand"}>
              {newsFeedStatus === "ACTIVE" ? "News Wire Active" : "Phase 4 Ready"}
            </Badge>
            <Link
              to={`${ROUTES.NEWS}?symbol=${encodeURIComponent(overview.symbol)}`}
              className="text-xs font-semibold text-brand hover:underline"
            >
              Open Full News Wire →
            </Link>
          </div>
        </div>

        {loading ? (
          <p className="text-xs text-ink-muted">Loading company news &amp; corporate events…</p>
        ) : articles.length === 0 ? (
          <p className="text-xs text-ink-muted">
            No attributed news records currently match {overview.symbol}. Check the full Market News
            wire for broader sector and macro coverage.
          </p>
        ) : (
          <div className="space-y-2.5">
            {articles.map((art) => (
              <article
                key={art.id}
                className="rounded-xl border border-line bg-surface-muted/35 p-3"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge variant={art.is_official_filing ? "brand" : "neutral"}>
                      {art.is_official_filing ? "OFFICIAL FILING" : art.category.replace("_", " ")}
                    </Badge>
                    <Badge variant={art.is_sample ? "warning" : "bull"}>
                      {art.is_sample ? "SAMPLE" : "ATTRIBUTED FEED"}
                    </Badge>
                  </div>
                  <span className="font-mono text-[11px] text-ink-muted">
                    {formatHistoricalDate(art.published_at)}
                  </span>
                </div>
                <h4 className="mt-1.5 text-sm font-semibold text-ink">{art.headline}</h4>
                {art.summary && (
                  <p className="mt-1 text-xs leading-relaxed text-ink-muted">{art.summary}</p>
                )}
                <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px] text-ink-muted">
                  <span>Source: {art.publisher}</span>
                  <a
                    href={art.source_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 font-medium text-brand hover:underline"
                  >
                    Original source <ExternalLink className="h-3 w-3" aria-hidden="true" />
                  </a>
                </div>
              </article>
            ))}
          </div>
        )}
      </Card>

      {/* Company Earnings & Corporate Actions */}
      <Card className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Calendar className="h-4 w-4 text-brand" aria-hidden="true" />
            <h3 className="text-sm font-semibold text-ink">
              Earnings, Dividends &amp; Corporate Events ({overview.symbol})
            </h3>
          </div>
          <Badge variant="neutral">{events.length} scheduled</Badge>
        </div>

        {events.length === 0 ? (
          <p className="text-xs text-ink-muted">
            No scheduled corporate events recorded for {overview.symbol}.
          </p>
        ) : (
          <div className="space-y-2">
            {events.map((ev) => (
              <div
                key={ev.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line bg-surface-muted/35 px-3 py-2.5 text-xs"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <Badge variant="brand">{ev.event_type}</Badge>
                    <span className="font-semibold text-ink">{ev.title}</span>
                  </div>
                  {ev.details && <p className="mt-1 text-[11px] text-ink-muted">{ev.details}</p>}
                </div>
                <div className="text-right font-mono">
                  <div className="font-semibold text-ink">{formatHistoricalDate(ev.event_date)}</div>
                  <div className="text-[10px] text-ink-muted">
                    {ev.is_sample ? "SAMPLE CALENDAR" : ev.source}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}

        <div className="flex items-center gap-2 rounded-xl border border-line bg-surface-muted/40 px-3.5 py-2.5 text-xs text-ink-muted">
          <ShieldCheck className="h-4 w-4 shrink-0 text-brand" aria-hidden="true" />
          <span>
            TRADEWISE strictly attributes every headline and calendar entry to its source and never
            fabricates news or corporate actions.
          </span>
        </div>
      </Card>
    </div>
  );
}
