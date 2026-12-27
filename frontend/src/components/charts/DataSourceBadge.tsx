import { AlertTriangle, Clock, Database, Radio } from "lucide-react";
import { formatHistoricalDate } from "@/lib/formatters";
import type { DataProvenance, MarketSessionStatus } from "@/types/market";
import { Badge } from "@/components/ui/Badge";

interface DataSourceBadgeProps {
  provenance: DataProvenance;
  compact?: boolean;
  showMarketStatus?: boolean;
}

function formatUpdatedTimestamp(iso: string, isSample: boolean): string {
  if (isSample) {
    return formatHistoricalDate(iso);
  }
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return iso;
  }
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
    timeZoneName: "short",
  }).format(date);
}

function marketStatusLabel(status: MarketSessionStatus): string {
  switch (status) {
    case "OPEN":
      return "Market Open";
    case "PRE_MARKET":
      return "Pre-Market";
    case "POST_MARKET":
      return "Post-Market";
    case "HOLIDAY":
      return "Holiday";
    default:
      return "Market Closed";
  }
}

export function DataSourceBadge({
  provenance,
  compact = false,
  showMarketStatus = false,
}: DataSourceBadgeProps) {
  const effectiveTs = provenance.last_updated_at ?? provenance.as_of;
  const formattedTs = formatUpdatedTimestamp(effectiveTs, provenance.is_sample);

  const isSample = provenance.is_sample || provenance.data_mode === "SAMPLE";
  const isStale = Boolean(provenance.is_stale);
  const isUnavailable = provenance.data_mode === "UNAVAILABLE";
  const isLive = !isSample && !isStale && provenance.data_mode === "REALTIME";
  const isDelayed = !isSample && provenance.data_mode === "DELAYED";

  let label = "HISTORICAL SAMPLE DATA";
  let variant: "warning" | "bull" | "bear" | "brand" | "neutral" = "warning";

  if (isUnavailable) {
    label = "DATA UNAVAILABLE";
    variant = "bear";
  } else if (isSample) {
    label = "HISTORICAL SAMPLE DATA";
    variant = "warning";
  } else if (isStale) {
    label = `STALE ${provenance.data_mode} DATA`;
    variant = "bear";
  } else if (isLive) {
    label = "LIVE DATA";
    variant = "bull";
  } else if (isDelayed) {
    label =
      provenance.delay_minutes && provenance.delay_minutes > 0
        ? `DELAYED (${provenance.delay_minutes}m)`
        : "DELAYED DATA";
    variant = "brand";
  } else {
    label = `${provenance.data_mode} DATA`;
    variant = "neutral";
  }

  return (
    <span className="inline-flex flex-wrap items-center gap-1.5">
      <Badge variant={variant} title={provenance.stale_reason ?? provenance.disclaimer}>
        {isUnavailable || isStale ? (
          <AlertTriangle className="h-3 w-3 shrink-0" aria-hidden="true" />
        ) : isLive ? (
          <Radio className="h-3 w-3 shrink-0" aria-hidden="true" />
        ) : (
          <Database className="h-3 w-3 shrink-0" aria-hidden="true" />
        )}
        <span>
          {label}
          {!compact && ` · Updated ${formattedTs}`}
        </span>
      </Badge>

      {provenance.is_cached && !isUnavailable && (
        <Badge
          variant="neutral"
          title={
            provenance.cache_expires_at
              ? `Served from cache; expires ${provenance.cache_expires_at}`
              : "Served from backend TTL quote cache"
          }
        >
          <Clock className="h-3 w-3 shrink-0" aria-hidden="true" />
          <span>
            CACHED
            {typeof provenance.cache_age_seconds === "number"
              ? ` · ${provenance.cache_age_seconds}s ago`
              : ""}
          </span>
        </Badge>
      )}

      {showMarketStatus && provenance.market_status && (
        <Badge variant={provenance.market_status === "OPEN" ? "bull" : "neutral"}>
          {marketStatusLabel(provenance.market_status)}
        </Badge>
      )}
    </span>
  );
}
