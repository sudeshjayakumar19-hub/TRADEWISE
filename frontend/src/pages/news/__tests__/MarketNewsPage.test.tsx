import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "@/context/AuthContext";
import { ThemeProvider } from "@/context/ThemeContext";
import { MarketNewsPage } from "@/pages/news/MarketNewsPage";

const MOCK_NEWS = {
  articles: [
    {
      id: "news-1",
      provider_key: "sample_news",
      headline: "Reliance Industries outlines renewable energy & retail capex schedule",
      summary: "Educational demonstration exchange filing summary.",
      publisher: "TRADEWISE Sample Exchange Archive (NSE/BSE Demo)",
      source_url: "https://www.nseindia.com",
      published_at: "2025-12-19T09:15:00Z",
      fetched_at: "2025-12-19T09:16:00Z",
      market: "IN",
      category: "EXCHANGE_FILING",
      is_official_filing: true,
      is_sample: true,
      redistribution_scope: "SAMPLE_ONLY",
      provenance_source: "tradewise_sample_news_v1",
      related_symbols: ["RELIANCE"],
      relevance_note: "Capital expenditure directly influences Free Cash Flow.",
    },
  ],
  total_count: 1,
  trending_symbols: [{ symbol: "RELIANCE", market: "IN", mentions: 1 }],
  data_mode: "SAMPLE",
  is_sample: true,
  last_refreshed_at: "2025-12-19T09:16:00Z",
  auto_refresh_enabled: false,
  refresh_interval_minutes: 30,
  disclaimer: "Sample news archive for educational research only.",
};

const MOCK_CORP = [
  {
    id: "corp-1",
    instrument_id: null,
    symbol: "TCS",
    exchange: "NSE",
    market: "IN",
    event_type: "EARNINGS",
    event_date: "2026-01-12",
    title: "Q3 FY2026 Quarterly Results (Sample Calendar)",
    details: "Quarterly results review.",
    source: "tradewise_sample_events_v1",
    source_url: "https://www.nseindia.com",
    is_sample: true,
  },
];

const MOCK_MACRO = [
  {
    id: "macro-1",
    region: "IN",
    event_name: "RBI Monetary Policy Committee Rate Decision",
    category: "CENTRAL_BANK",
    scheduled_at: "2026-02-06T04:30:00Z",
    importance: "HIGH",
    previous_value: "6.50%",
    consensus_value: "6.25%",
    actual_value: null,
    source: "tradewise_sample_events_v1",
    source_url: "https://www.rbi.org.in",
    is_sample: true,
  },
];

describe("Phase 4 MarketNewsPage", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders attributed news wire, official filing badges, earnings & macro calendars", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.includes("/api/v1/auth/me")) {
        return Promise.resolve(
          new Response(JSON.stringify({ detail: "Auth required" }), { status: 401 }),
        );
      }
      if (url.includes("/api/v1/news")) {
        return Promise.resolve(
          new Response(JSON.stringify(MOCK_NEWS), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.includes("/api/v1/events/corporate")) {
        return Promise.resolve(
          new Response(JSON.stringify(MOCK_CORP), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.includes("/api/v1/events/macro")) {
        return Promise.resolve(
          new Response(JSON.stringify(MOCK_MACRO), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      return Promise.resolve(new Response(JSON.stringify({}), { status: 200 }));
    });

    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <ThemeProvider>
          <AuthProvider>
            <MarketNewsPage />
          </AuthProvider>
        </ThemeProvider>
      </MemoryRouter>,
    );

    expect(
      await screen.findByText(/Reliance Industries outlines renewable energy/i),
    ).toBeInTheDocument();
    expect(screen.getAllByText(/SAMPLE NEWS ARCHIVE/i).length).toBeGreaterThan(0);

    await user.click(screen.getByRole("tab", { name: /Earnings & Corporate Actions/i }));
    expect(
      await screen.findByText(/Q3 FY2026 Quarterly Results \(Sample Calendar\)/i),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: /Macro Economic Calendar/i }));
    expect(
      await screen.findByText(/RBI Monetary Policy Committee Rate Decision/i),
    ).toBeInTheDocument();
  });
});
