import { Database } from "lucide-react";
import { formatHistoricalDate } from "@/lib/formatters";
import type { DataProvenance } from "@/types/market";
import { Badge } from "@/components/ui/Badge";

interface DataSourceBadgeProps {
  provenance: DataProvenance;
  compact?: boolean;
}

export function DataSourceBadge({ provenance, compact = false }: DataSourceBadgeProps) {
  const formattedDate = formatHistoricalDate(provenance.as_of);

  return (
    <Badge variant={provenance.is_sample ? "warning" : "brand"}>
      <Database className="h-3 w-3 shrink-0" aria-hidden="true" />
      <span>
        {provenance.is_sample ? "HISTORICAL SAMPLE DATA" : `${provenance.data_mode} DATA`}
        {!compact && ` · As of ${formattedDate}`}
      </span>
    </Badge>
  );
}
