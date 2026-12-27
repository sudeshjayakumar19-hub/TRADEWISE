import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { AuthProvider } from "@/context/AuthContext";
import { ThemeProvider } from "@/context/ThemeContext";
import { AppRoutes } from "@/routes/AppRouter";

vi.mock("lightweight-charts", () => ({
  ColorType: { Solid: "solid" },
  CrosshairMode: { Normal: 0 },
  LineStyle: { Solid: 0, Dotted: 1, Dashed: 2 },
  createChart: () => ({
    addCandlestickSeries: () => ({ setData: vi.fn() }),
    addLineSeries: () => ({ setData: vi.fn(), createPriceLine: vi.fn() }),
    addHistogramSeries: () => ({ setData: vi.fn() }),
    priceScale: () => ({ applyOptions: vi.fn() }),
    subscribeCrosshairMove: vi.fn(),
    timeScale: () => ({ fitContent: vi.fn() }),
    applyOptions: vi.fn(),
    remove: vi.fn(),
  }),
}));

const MOCK_USER = {
  id: "u-academy-1",
  email: "student@example.com",
  full_name: "Ananya Rao",
  is_active: true,
  is_email_verified: true,
  email_verified_at: "2026-01-01T00:00:00Z",
  role: "user",
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
  preferences: {
    id: "p-1",
    user_id: "u-academy-1",
    theme: "light" as const,
    default_market: "IN" as const,
    default_currency: "INR" as const,
    updated_at: "2026-01-01T00:00:00Z",
  },
};

const MOCK_COURSES = [
  {
    id: "c-1",
    slug: "level-1-beginner",
    title: "Level 1 — Market Foundations",
    level: "BEGINNER",
    level_order: 1,
    summary: "Learn how exchanges, orders, candlesticks, and risk work.",
    estimated_hours: 6,
    module_count: 3,
    lesson_count: 12,
    completed_lessons: 3,
    in_progress_lessons: 1,
    completion_percent: 25,
    level_status: "IN_PROGRESS",
  },
  {
    id: "c-2",
    slug: "level-2-intermediate",
    title: "Level 2 — Technical Analysis & Risk",
    level: "INTERMEDIATE",
    level_order: 2,
    summary: "Explore indicators, support/resistance, and position sizing.",
    estimated_hours: 8,
    module_count: 3,
    lesson_count: 13,
    completed_lessons: 0,
    in_progress_lessons: 0,
    completion_percent: 0,
    level_status: "NOT_STARTED",
  },
  {
    id: "c-3",
    slug: "level-3-advanced",
    title: "Level 3 — Strategy & Portfolio Systems",
    level: "ADVANCED",
    level_order: 3,
    summary: "Master multi-timeframe structure, expectancy, and biases.",
    estimated_hours: 8,
    module_count: 3,
    lesson_count: 11,
    completed_lessons: 0,
    in_progress_lessons: 0,
    completion_percent: 0,
    level_status: "NOT_STARTED",
  },
];

const MOCK_PROGRESS = {
  total_lessons: 36,
  completed_lessons: 3,
  in_progress_lessons: 1,
  overall_completion_percent: 8,
  current_streak_days: 2,
  longest_streak_days: 4,
  last_activity_date: "2026-12-26",
  total_quiz_attempts: 1,
  passed_assessments_count: 1,
  levels: [
    {
      course_slug: "level-1-beginner",
      title: "Level 1 — Market Foundations",
      level: "BEGINNER",
      total_lessons: 12,
      completed_lessons: 3,
      in_progress_lessons: 1,
      completion_percent: 25,
      status: "IN_PROGRESS",
    },
  ],
  recent_attempts: [],
};

const MOCK_LESSON = {
  id: "l-candle",
  slug: "candlestick-basics",
  title: "Candlestick Basics",
  order_index: 2,
  estimated_minutes: 10,
  course_slug: "level-1-beginner",
  course_title: "Level 1 — Market Foundations",
  course_level: "BEGINNER",
  module_slug: "reading-price-and-risk",
  module_title: "Reading Price Charts & Basic Risk",
  introduction: "Candlesticks summarize open, high, low, and close in one visual bar.",
  definition: "A candlestick displays four OHLC prices over a fixed time period.",
  explanation: "The real body shows open-to-close movement while wicks show session extremes.",
  practical_example: "If RELIANCE opens at ₹1,250 and closes at ₹1,275, the candle is bullish.",
  realistic_scenario: "A long upper wick warns buyers faced resistance near session highs.",
  visual_guide: {
    title: "Anatomy of a Candlestick",
    items: [{ label: "Real Body", detail: "Distance between open and close price." }],
  },
  key_takeaways: ["Every candle encodes Open, High, Low, and Close."],
  knowledge_check: {
    prompt: "What does a green/bullish candle body indicate?",
    options: [
      { key: "a", label: "Close was higher than Open." },
      { key: "b", label: "Close was lower than Open." },
    ],
  },
  chart_config: {
    symbol: "RELIANCE",
    market: "IN",
    instrument_id: "inst-rel",
    indicators: ["SMA_20"],
    focus_caption: "Inspect bullish and bearish candle bodies on historical RELIANCE data.",
  },
  status: "NOT_STARTED",
  prev_lesson_slug: null,
  next_lesson_slug: "ohlc-prices-and-volume",
};

const PROVENANCE = {
  provider: "tradewise_historical_sample_v1",
  data_mode: "SAMPLE",
  is_sample: true,
  as_of: "2025-12-19T10:00:00Z",
  dataset_version: "2025-H2-historical-demo-v1",
  disclaimer: "Sample historical data.",
};

describe("Trading Academy Flows", () => {
  it("renders Academy home with 3 learning levels and user progress metrics", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.endsWith("/users/me")) {
        return Promise.resolve(
          new Response(JSON.stringify(MOCK_USER), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.endsWith("/academy/courses")) {
        return Promise.resolve(
          new Response(JSON.stringify(MOCK_COURSES), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.endsWith("/academy/progress")) {
        return Promise.resolve(
          new Response(JSON.stringify(MOCK_PROGRESS), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      return Promise.resolve(new Response("{}", { status: 404 }));
    });

    render(
      <ThemeProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={["/education"]}>
            <AppRoutes />
          </MemoryRouter>
        </AuthProvider>
      </ThemeProvider>,
    );

    expect(
      await screen.findByRole("heading", { name: /Structured Financial Education/i }),
    ).toBeInTheDocument();
    expect(await screen.findByText(/Level 1 — Market Foundations/i)).toBeInTheDocument();
    expect(screen.getByText(/Level 2 — Technical Analysis & Risk/i)).toBeInTheDocument();
    expect(screen.getByText(/Level 3 — Strategy & Portfolio Systems/i)).toBeInTheDocument();
    expect(await screen.findByText(/3 of 36 lessons completed/i)).toBeInTheDocument();
    expect(screen.getByText(/2 days/i)).toBeInTheDocument();

    fetchSpy.mockRestore();
  });

  it("loads a structured lesson with interactive sample chart, knowledge check, and completion", async () => {
    const user = userEvent.setup();
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
      const url = typeof input === "string" ? input : input.toString();
      const method = (init?.method ?? "GET").toUpperCase();
      if (url.endsWith("/users/me")) {
        return Promise.resolve(
          new Response(JSON.stringify(MOCK_USER), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.endsWith("/academy/lessons/candlestick-basics") && method === "GET") {
        return Promise.resolve(
          new Response(JSON.stringify(MOCK_LESSON), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.endsWith("/academy/lessons/candlestick-basics/check") && method === "POST") {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              is_correct: true,
              selected_key: "a",
              correct_key: "a",
              explanation: "Bullish candles close above their opening price.",
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      if (url.endsWith("/academy/lessons/candlestick-basics/progress") && method === "POST") {
        const body = init?.body ? (JSON.parse(String(init.body)) as { status: string }) : { status: "IN_PROGRESS" };
        return Promise.resolve(
          new Response(
            JSON.stringify({
              lesson_id: "l-candle",
              lesson_slug: "candlestick-basics",
              status: body.status,
              started_at: "2026-12-26T10:00:00Z",
              completed_at: body.status === "COMPLETED" ? "2026-12-26T10:05:00Z" : null,
              last_accessed_at: "2026-12-26T10:05:00Z",
              current_streak_days: 2,
              longest_streak_days: 4,
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      if (url.includes("/candles")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              instrument_id: "inst-rel",
              symbol: "RELIANCE",
              exchange: "NSE",
              market: "IN",
              currency: "INR",
              interval: "1d",
              range: "6m",
              candles: [],
              provenance: PROVENANCE,
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      return Promise.resolve(
        new Response(
          JSON.stringify({
            instrument_id: "inst-rel",
            symbol: "RELIANCE",
            exchange: "NSE",
            market: "IN",
            currency: "INR",
            interval: "1d",
            range: "6m",
            indicators: [],
            provenance: PROVENANCE,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      );
    });

    render(
      <ThemeProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={["/education/lessons/candlestick-basics"]}>
            <AppRoutes />
          </MemoryRouter>
        </AuthProvider>
      </ThemeProvider>,
    );

    expect(await screen.findByRole("heading", { name: /Candlestick Basics/i })).toBeInTheDocument();
    expect(screen.getByText(/Interactive Chart Lab — RELIANCE/i)).toBeInTheDocument();

    // Answer knowledge check
    await user.click(screen.getByLabelText(/Close was higher than Open/i));
    await user.click(screen.getByRole("button", { name: /Check Answer/i }));
    expect(await screen.findByText(/Bullish candles close above their opening price/i)).toBeInTheDocument();

    // Mark lesson completed
    await user.click(screen.getByRole("button", { name: /Mark Lesson Completed/i }));
    expect(await screen.findByText(/Lesson marked completed!/i)).toBeInTheDocument();

    fetchSpy.mockRestore();
  });

  it("submits module quiz answers and displays explanations and score", async () => {
    const user = userEvent.setup();
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
      const url = typeof input === "string" ? input : input.toString();
      const method = (init?.method ?? "GET").toUpperCase();
      if (url.endsWith("/users/me")) {
        return Promise.resolve(
          new Response(JSON.stringify(MOCK_USER), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.includes("/modules/market-foundations-and-exchanges/quiz") && method === "GET") {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              module_id: "m-1",
              module_slug: "market-foundations-and-exchanges",
              module_title: "Market Foundations & Global Exchanges",
              course_slug: "level-1-beginner",
              assessment_type: "MODULE_QUIZ",
              pass_percentage: 70,
              questions: [
                {
                  id: "q-1",
                  order_index: 1,
                  question_type: "SCENARIO",
                  scenario_context: "You buy 5 shares on NSE.",
                  prompt: "Which currency settles an NSE equity trade?",
                  options: [
                    { key: "a", label: "INR" },
                    { key: "b", label: "USD" },
                  ],
                },
              ],
              recent_attempts: [],
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      if (url.includes("/quiz/submit") && method === "POST") {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              attempt: {
                id: "att-1",
                module_id: "m-1",
                module_slug: "market-foundations-and-exchanges",
                module_title: "Market Foundations & Global Exchanges",
                assessment_type: "MODULE_QUIZ",
                total_questions: 1,
                correct_answers: 1,
                score_percent: 100,
                passed: true,
                submitted_at: "2026-12-26T10:15:00Z",
              },
              pass_percentage: 70,
              current_streak_days: 2,
              feedback: [
                {
                  question_id: "q-1",
                  prompt: "Which currency settles an NSE equity trade?",
                  selected_key: "a",
                  correct_key: "a",
                  is_correct: true,
                  explanation: "NSE equities trade and settle exclusively in Indian Rupees (INR).",
                },
              ],
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      return Promise.resolve(new Response("{}", { status: 404 }));
    });

    render(
      <ThemeProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={["/education/modules/market-foundations-and-exchanges/quiz"]}>
            <AppRoutes />
          </MemoryRouter>
        </AuthProvider>
      </ThemeProvider>,
    );

    expect(await screen.findByText(/Which currency settles an NSE equity trade/i)).toBeInTheDocument();
    await user.click(screen.getByLabelText(/INR/i));
    await user.click(screen.getByRole("button", { name: /Submit Answers for Grading/i }));

    expect(await screen.findByText(/Passed! Score: 100% \(1\/1\)/i)).toBeInTheDocument();
    expect(
      screen.getByText(/NSE equities trade and settle exclusively in Indian Rupees/i),
    ).toBeInTheDocument();

    fetchSpy.mockRestore();
  });

  it("searches and displays educational glossary entries", async () => {
    const user = userEvent.setup();
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.endsWith("/users/me")) {
        return Promise.resolve(
          new Response(JSON.stringify({ detail: "Authentication required." }), { status: 401 }),
        );
      }
      if (url.includes("/academy/glossary")) {
        const isSlippage = url.includes("q=Slippage");
        return Promise.resolve(
          new Response(
            JSON.stringify({
              total: isSlippage ? 1 : 2,
              categories: ["Execution", "Market Basics"],
              entries: isSlippage
                ? [
                    {
                      id: "g-1",
                      slug: "slippage",
                      term: "Slippage",
                      category: "Execution",
                      simple_definition: "Difference between expected and executed fill price.",
                      detailed_explanation: "Occurs during fast markets or thin order books.",
                      practical_example: "Expected ₹100.00, filled at ₹100.15.",
                      related_terms: ["Spread", "Liquidity"],
                    },
                  ]
                : [
                    {
                      id: "g-1",
                      slug: "slippage",
                      term: "Slippage",
                      category: "Execution",
                      simple_definition: "Difference between expected and executed fill price.",
                      detailed_explanation: "Occurs during fast markets or thin order books.",
                      practical_example: "Expected ₹100.00, filled at ₹100.15.",
                      related_terms: ["Spread", "Liquidity"],
                    },
                    {
                      id: "g-2",
                      slug: "ohlc",
                      term: "OHLC",
                      category: "Market Basics",
                      simple_definition: "Open, High, Low, Close prices.",
                      detailed_explanation: "Standard four-price bar format.",
                      practical_example: "Daily candlestick for AAPL.",
                      related_terms: ["Volume"],
                    },
                  ],
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      return Promise.resolve(new Response("{}", { status: 404 }));
    });

    render(
      <ThemeProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={["/education/glossary"]}>
            <AppRoutes />
          </MemoryRouter>
        </AuthProvider>
      </ThemeProvider>,
    );

    expect(await screen.findByRole("heading", { name: /Trading & Financial Glossary/i })).toBeInTheDocument();
    expect(await screen.findByText("OHLC")).toBeInTheDocument();

    const searchInput = screen.getByLabelText(/Search glossary terms/i);
    await user.type(searchInput, "Slippage");

    await waitFor(() => {
      expect(screen.queryByText("OHLC")).not.toBeInTheDocument();
      expect(screen.getByText("Slippage")).toBeInTheDocument();
    });

    fetchSpy.mockRestore();
  });
});
