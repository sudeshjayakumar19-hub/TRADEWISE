import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { DataSourceBadge } from "@/components/charts/DataSourceBadge";
import type { DataProvenance } from "@/types/market";

const BASE_PROVENANCE: DataProvenance = {
  provider: "TRADEWISE Historical Sample",
  provider_key: "sample",
  data_mode: "SAMPLE",
  is_sample: true,
  as_of: "2026-04-15T10:00:00Z",
  last_updated_at: "2026-04-15T10:00:00Z",
  market_status: "CLOSED",
  dataset_version: "v1.0",
  disclaimer: "Sample data only.",
};

describe("DataSourceBadge transparency states", () => {
  it("renders HISTORICAL SAMPLE DATA and never claims live prices", () => {
    render(<DataSourceBadge provenance={BASE_PROVENANCE} showMarketStatus />);
    expect(screen.getByText(/HISTORICAL SAMPLE DATA/i)).toBeInTheDocument();
    expect(screen.queryByText(/LIVE DATA/i)).not.toBeInTheDocument();
    expect(screen.getByText(/Market Closed/i)).toBeInTheDocument();
  });

  it("renders LIVE DATA with CACHED age and Market Open badge when fresh realtime quote is cached", () => {
    render(
      <DataSourceBadge
        provenance={{
          ...BASE_PROVENANCE,
          provider: "Alpaca Personal",
          provider_key: "alpaca_personal",
          data_mode: "REALTIME",
          is_sample: false,
          is_stale: false,
          is_cached: true,
          cache_age_seconds: 8,
          market_status: "OPEN",
        }}
        showMarketStatus
      />,
    );
    expect(screen.getByText(/LIVE DATA/i)).toBeInTheDocument();
    expect(screen.getByText(/CACHED · 8s ago/i)).toBeInTheDocument();
    expect(screen.getByText(/Market Open/i)).toBeInTheDocument();
  });

  it("renders DELAYED (15m) label when delayed feed is active", () => {
    render(
      <DataSourceBadge
        provenance={{
          ...BASE_PROVENANCE,
          provider: "Alpaca SIP",
          provider_key: "alpaca_personal",
          data_mode: "DELAYED",
          is_sample: false,
          delay_minutes: 15,
        }}
      />,
    );
    expect(screen.getByText(/DELAYED \(15m\)/i)).toBeInTheDocument();
  });

  it("renders STALE warning instead of LIVE DATA when quote is stale", () => {
    render(
      <DataSourceBadge
        provenance={{
          ...BASE_PROVENANCE,
          provider: "Upstox Personal",
          provider_key: "upstox_personal",
          data_mode: "REALTIME",
          is_sample: false,
          is_stale: true,
          stale_reason: "Real-time quote is 600s old during open session.",
        }}
      />,
    );
    expect(screen.getByText(/STALE REALTIME DATA/i)).toBeInTheDocument();
    expect(screen.queryByText(/^LIVE DATA/i)).not.toBeInTheDocument();
  });

  it("renders DATA UNAVAILABLE when provider fails closed", () => {
    render(
      <DataSourceBadge
        provenance={{
          ...BASE_PROVENANCE,
          data_mode: "UNAVAILABLE",
          is_sample: false,
          is_cached: false,
        }}
      />,
    );
    expect(screen.getByText(/DATA UNAVAILABLE/i)).toBeInTheDocument();
  });
});
