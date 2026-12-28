import { env } from "@/config/env";
import type { MarketCode } from "@/config/markets";
import type { ThemePreference } from "@/context/ThemeContext";
import type { HealthResponse } from "@/types/api";
import type {
  BacktestDetail,
  BacktestInstrumentOption,
  BacktestSummary,
  CompareStrategiesPayload,
  CompareStrategiesResponse,
  RunBacktestPayload,
  StrategyDefinition,
  StrategyKey,
} from "@/types/backtest";
import type {
  AssessmentType,
  CourseDetail,
  CourseSummary,
  GlossaryListResponse,
  KnowledgeCheckFeedback,
  LearningProgressDashboard,
  LessonDetail,
  LessonProgressUpdate,
  ModuleQuiz,
  QuizSubmissionResult,
} from "@/types/education";
import type {
  CreateJournalEntryPayload,
  EligiblePaperTrade,
  JournalEntry,
  JournalSourceType,
  JournalStats,
  JournalStatus,
  JournalTag,
  UpdateJournalEntryPayload,
} from "@/types/journal";
import type {
  RiskCalculationInput,
  RiskCalculationResult,
  RiskWorkedExample,
} from "@/types/risk";
import type {
  EvaluateOrdersResponse,
  OrderSide,
  OrderStatus,
  OrderType,
  PaperAccount,
  PaperLedgerResponse,
  PaperOrder,
  PaperTradeExecution,
  PortfolioSummary,
  ResetPaperAccountResponse,
} from "@/types/trading";
import type {
  BatchQuotesResponse,
  CandleInterval,
  CandleRange,
  CandleSeriesResponse,
  HistoricalSyncJobItem,
  HistoricalSyncResponse,
  IndicatorKey,
  IndicatorsResponse,
  InstrumentSnapshot,
  MarketOverviewResponse,
  MarketProvidersStatusResponse,
  OAuthAuthorizeUrlResponse,
  OwnerDiagnosticsOverview,
  PersonalProviderKey,
  ProviderAccessResponse,
  ProviderMappingBootstrapReport,
  ProviderMappingEntry,
  ProviderTokenStatusResponse,
  ProviderValidationResult,
  QuoteSnapshotResponse,
  Watchlist,
} from "@/types/market";
import type {
  AuthResponse,
  EmailActionResponse,
  LoginPayload,
  MessageResponse,
  RegisterPayload,
  SessionInfo,
  UserPreferences,
  UserProfile,
} from "@/types/auth";

const CSRF_COOKIE_NAME = "tradewise_csrf";
const STATE_CHANGING_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

export class ApiRequestError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiRequestError";
    this.status = status;
  }
}

function readCookie(name: string): string | null {
  if (typeof document === "undefined" || !document.cookie) {
    return null;
  }
  const encodedPrefix = `${encodeURIComponent(name)}=`;
  const parts = document.cookie.split(";");
  for (const part of parts) {
    const trimmed = part.trim();
    if (trimmed.startsWith(encodedPrefix)) {
      return decodeURIComponent(trimmed.slice(encodedPrefix.length));
    }
  }
  return null;
}

async function parseErrorMessage(response: Response): Promise<string> {
  try {
    const payload = (await response.json()) as {
      detail?: string | Array<{ msg?: string; loc?: Array<string | number> }>;
    };
    if (typeof payload.detail === "string" && payload.detail.trim()) {
      return payload.detail;
    }
    if (Array.isArray(payload.detail) && payload.detail.length > 0) {
      const first = payload.detail[0];
      if (first?.msg) {
        return first.msg.replace(/^Value error,\s*/i, "");
      }
    }
  } catch {
    // Fall back to HTTP status text.
  }
  return `Request failed with status ${response.status}`;
}

export async function apiRequest<T>(
  path: string,
  options: {
    method?: string;
    body?: unknown;
    signal?: AbortSignal;
  } = {},
): Promise<T> {
  const method = (options.method ?? "GET").toUpperCase();
  const headers: Record<string, string> = {
    Accept: "application/json",
  };

  if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
  }

  if (STATE_CHANGING_METHODS.has(method)) {
    const csrfToken = readCookie(CSRF_COOKIE_NAME);
    if (csrfToken) {
      headers["X-CSRF-Token"] = csrfToken;
    }
  }

  const response = await fetch(`${env.apiBaseUrl}${path}`, {
    method,
    headers,
    credentials: "include",
    body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    signal: options.signal,
  });

  if (!response.ok) {
    throw new ApiRequestError(response.status, await parseErrorMessage(response));
  }

  return (await response.json()) as T;
}

export async function fetchBackendHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return apiRequest<HealthResponse>("/health", { signal });
}

export async function registerUser(payload: RegisterPayload): Promise<AuthResponse> {
  return apiRequest<AuthResponse>("/auth/register", { method: "POST", body: payload });
}

export async function loginUser(payload: LoginPayload): Promise<AuthResponse> {
  return apiRequest<AuthResponse>("/auth/login", { method: "POST", body: payload });
}

export async function logoutUser(): Promise<MessageResponse> {
  return apiRequest<MessageResponse>("/auth/logout", { method: "POST" });
}

export async function logoutAllSessions(): Promise<MessageResponse> {
  return apiRequest<MessageResponse>("/auth/logout-all", { method: "POST" });
}

export async function verifyEmailToken(token: string): Promise<AuthResponse> {
  return apiRequest<AuthResponse>("/auth/verify-email", {
    method: "POST",
    body: { token },
  });
}

export async function resendVerificationEmail(email?: string): Promise<EmailActionResponse> {
  return apiRequest<EmailActionResponse>("/auth/resend-verification", {
    method: "POST",
    body: email ? { email } : {},
  });
}

export async function requestPasswordReset(email: string): Promise<EmailActionResponse> {
  return apiRequest<EmailActionResponse>("/auth/forgot-password", {
    method: "POST",
    body: { email },
  });
}

export async function resetPasswordWithToken(
  token: string,
  newPassword: string,
): Promise<MessageResponse> {
  return apiRequest<MessageResponse>("/auth/reset-password", {
    method: "POST",
    body: { token, new_password: newPassword },
  });
}

export async function changeUserPassword(
  currentPassword: string,
  newPassword: string,
): Promise<MessageResponse> {
  return apiRequest<MessageResponse>("/auth/change-password", {
    method: "POST",
    body: { current_password: currentPassword, new_password: newPassword },
  });
}

export async function fetchCurrentUser(signal?: AbortSignal): Promise<UserProfile> {
  return apiRequest<UserProfile>("/users/me", { signal });
}

export async function updateCurrentUserProfile(fullName: string): Promise<UserProfile> {
  return apiRequest<UserProfile>("/users/me", {
    method: "PATCH",
    body: { full_name: fullName },
  });
}

export async function updateCurrentUserPreferences(payload: {
  theme?: ThemePreference;
  default_market?: MarketCode;
}): Promise<UserPreferences> {
  return apiRequest<UserPreferences>("/users/me/preferences", {
    method: "PATCH",
    body: payload,
  });
}

export async function fetchActiveSessions(): Promise<SessionInfo[]> {
  return apiRequest<SessionInfo[]>("/auth/sessions");
}

export async function revokeUserSession(sessionId: string): Promise<MessageResponse> {
  return apiRequest<MessageResponse>(`/auth/sessions/${encodeURIComponent(sessionId)}`, {
    method: "DELETE",
  });
}

// --- Markets, Historical Sample OHLCV & Technical Indicators ---

export async function fetchMarketOverview(
  market: MarketCode,
  signal?: AbortSignal,
): Promise<MarketOverviewResponse> {
  return apiRequest<MarketOverviewResponse>(`/markets/${market}/overview`, { signal });
}

export async function fetchMarketProvidersStatus(
  signal?: AbortSignal,
): Promise<MarketProvidersStatusResponse> {
  return apiRequest<MarketProvidersStatusResponse>("/markets/providers/health", { signal });
}

export async function fetchInstrumentQuote(
  instrumentId: string,
  signal?: AbortSignal,
): Promise<QuoteSnapshotResponse> {
  return apiRequest<QuoteSnapshotResponse>(
    `/instruments/${encodeURIComponent(instrumentId)}/quote`,
    { signal },
  );
}

export async function fetchBatchQuotes(
  instrumentIds: string[],
  signal?: AbortSignal,
): Promise<BatchQuotesResponse> {
  const uniqueIds = Array.from(new Set(instrumentIds.filter(Boolean))).slice(0, 50);
  if (uniqueIds.length === 0) {
    return { quotes: [] };
  }
  const search = new URLSearchParams({ instrument_ids: uniqueIds.join(",") });
  return apiRequest<BatchQuotesResponse>(`/markets/quotes/batch?${search.toString()}`, {
    signal,
  });
}

export async function fetchMarketInstruments(
  market: MarketCode,
  params?: { exchange?: string; assetClass?: string; query?: string },
  signal?: AbortSignal,
): Promise<InstrumentSnapshot[]> {
  const search = new URLSearchParams();
  if (params?.exchange) search.set("exchange", params.exchange);
  if (params?.assetClass) search.set("asset_class", params.assetClass);
  if (params?.query) search.set("q", params.query);
  const qs = search.toString();
  return apiRequest<InstrumentSnapshot[]>(`/markets/${market}/instruments${qs ? `?${qs}` : ""}`, {
    signal,
  });
}

export async function fetchInstrumentCandles(
  instrumentId: string,
  params: { interval: CandleInterval; range: CandleRange },
  signal?: AbortSignal,
): Promise<CandleSeriesResponse> {
  const search = new URLSearchParams({
    interval: params.interval,
    range: params.range,
  });
  return apiRequest<CandleSeriesResponse>(
    `/instruments/${encodeURIComponent(instrumentId)}/candles?${search.toString()}`,
    { signal },
  );
}

export async function fetchInstrumentIndicators(
  instrumentId: string,
  params: {
    indicators: IndicatorKey[];
    interval: CandleInterval;
    range: CandleRange;
  },
  signal?: AbortSignal,
): Promise<IndicatorsResponse> {
  const search = new URLSearchParams({
    indicators: params.indicators.join(","),
    interval: params.interval,
    range: params.range,
  });
  return apiRequest<IndicatorsResponse>(
    `/instruments/${encodeURIComponent(instrumentId)}/indicators?${search.toString()}`,
    { signal },
  );
}

// --- User-Isolated Watchlists ---

export async function fetchWatchlists(
  market?: MarketCode,
  signal?: AbortSignal,
): Promise<Watchlist[]> {
  const qs = market ? `?market=${encodeURIComponent(market)}` : "";
  return apiRequest<Watchlist[]>(`/watchlists${qs}`, { signal });
}

export async function createWatchlist(payload: {
  name: string;
  market: MarketCode;
}): Promise<Watchlist> {
  return apiRequest<Watchlist>("/watchlists", { method: "POST", body: payload });
}

export async function updateWatchlist(
  watchlistId: string,
  payload: { name: string },
): Promise<Watchlist> {
  return apiRequest<Watchlist>(`/watchlists/${encodeURIComponent(watchlistId)}`, {
    method: "PATCH",
    body: payload,
  });
}

export async function deleteWatchlist(watchlistId: string): Promise<MessageResponse> {
  return apiRequest<MessageResponse>(`/watchlists/${encodeURIComponent(watchlistId)}`, {
    method: "DELETE",
  });
}

export async function addWatchlistItem(
  watchlistId: string,
  instrumentId: string,
): Promise<Watchlist> {
  return apiRequest<Watchlist>(`/watchlists/${encodeURIComponent(watchlistId)}/items`, {
    method: "POST",
    body: { instrument_id: instrumentId },
  });
}

export async function removeWatchlistItem(
  watchlistId: string,
  instrumentId: string,
): Promise<Watchlist> {
  return apiRequest<Watchlist>(
    `/watchlists/${encodeURIComponent(watchlistId)}/items/${encodeURIComponent(instrumentId)}`,
    { method: "DELETE" },
  );
}

// --- Paper Trading Accounts, Orders, Portfolio & Ledger ---

export async function fetchPaperAccounts(
  market?: MarketCode,
  signal?: AbortSignal,
): Promise<PaperAccount[]> {
  const qs = market ? `?market=${encodeURIComponent(market)}` : "";
  return apiRequest<PaperAccount[]>(`/paper/accounts${qs}`, { signal });
}

export async function createPaperAccount(payload: {
  market: MarketCode;
  name?: string;
  initial_capital: string;
  simulated_fee_bps?: string;
  simulated_flat_fee?: string;
  simulated_slippage_bps?: string;
}): Promise<PaperAccount> {
  return apiRequest<PaperAccount>("/paper/accounts", { method: "POST", body: payload });
}

export async function updatePaperAccountConfig(
  accountId: string,
  payload: {
    name?: string;
    simulated_fee_bps?: string;
    simulated_flat_fee?: string;
    simulated_slippage_bps?: string;
  },
): Promise<PaperAccount> {
  return apiRequest<PaperAccount>(`/paper/accounts/${encodeURIComponent(accountId)}/config`, {
    method: "PATCH",
    body: payload,
  });
}

export async function fetchPaperPortfolio(
  accountId: string,
  signal?: AbortSignal,
): Promise<PortfolioSummary> {
  return apiRequest<PortfolioSummary>(
    `/paper/accounts/${encodeURIComponent(accountId)}/portfolio`,
    { signal },
  );
}

export async function placePaperOrder(
  accountId: string,
  payload: {
    instrument_id: string;
    side: OrderSide;
    order_type: OrderType;
    quantity: string;
    limit_price?: string;
    client_order_id?: string;
    confirmed: true;
  },
): Promise<PaperOrder> {
  return apiRequest<PaperOrder>(`/paper/accounts/${encodeURIComponent(accountId)}/orders`, {
    method: "POST",
    body: payload,
  });
}

export async function fetchPaperOrders(
  accountId: string,
  params?: {
    status?: OrderStatus;
    instrumentId?: string;
    dateFrom?: string;
    dateTo?: string;
  },
  signal?: AbortSignal,
): Promise<PaperOrder[]> {
  const search = new URLSearchParams();
  if (params?.status) search.set("status", params.status);
  if (params?.instrumentId) search.set("instrument_id", params.instrumentId);
  if (params?.dateFrom) search.set("date_from", params.dateFrom);
  if (params?.dateTo) search.set("date_to", params.dateTo);
  const qs = search.toString();
  return apiRequest<PaperOrder[]>(
    `/paper/accounts/${encodeURIComponent(accountId)}/orders${qs ? `?${qs}` : ""}`,
    { signal },
  );
}

export async function cancelPaperOrder(accountId: string, orderId: string): Promise<PaperOrder> {
  return apiRequest<PaperOrder>(
    `/paper/accounts/${encodeURIComponent(accountId)}/orders/${encodeURIComponent(orderId)}/cancel`,
    { method: "POST" },
  );
}

export async function evaluatePendingPaperOrders(
  accountId: string,
): Promise<EvaluateOrdersResponse> {
  return apiRequest<EvaluateOrdersResponse>(
    `/paper/accounts/${encodeURIComponent(accountId)}/orders/evaluate`,
    { method: "POST" },
  );
}

export async function fetchPaperTrades(
  accountId: string,
  params?: { instrumentId?: string; dateFrom?: string; dateTo?: string },
  signal?: AbortSignal,
): Promise<PaperTradeExecution[]> {
  const search = new URLSearchParams();
  if (params?.instrumentId) search.set("instrument_id", params.instrumentId);
  if (params?.dateFrom) search.set("date_from", params.dateFrom);
  if (params?.dateTo) search.set("date_to", params.dateTo);
  const qs = search.toString();
  return apiRequest<PaperTradeExecution[]>(
    `/paper/accounts/${encodeURIComponent(accountId)}/trades${qs ? `?${qs}` : ""}`,
    { signal },
  );
}

export async function fetchPaperLedger(
  accountId: string,
  params?: { entryType?: string; dateFrom?: string; dateTo?: string },
  signal?: AbortSignal,
): Promise<PaperLedgerResponse> {
  const search = new URLSearchParams();
  if (params?.entryType) search.set("entry_type", params.entryType);
  if (params?.dateFrom) search.set("date_from", params.dateFrom);
  if (params?.dateTo) search.set("date_to", params.dateTo);
  const qs = search.toString();
  return apiRequest<PaperLedgerResponse>(
    `/paper/accounts/${encodeURIComponent(accountId)}/ledger${qs ? `?${qs}` : ""}`,
    { signal },
  );
}

export async function resetPaperAccount(
  accountId: string,
  payload: {
    confirm_reset: true;
    new_initial_capital?: string;
    reason?: string;
  },
): Promise<ResetPaperAccountResponse> {
  return apiRequest<ResetPaperAccountResponse>(
    `/paper/accounts/${encodeURIComponent(accountId)}/reset`,
    { method: "POST", body: payload },
  );
}

// --- Trading Academy & Educational Glossary ---

export async function fetchAcademyCourses(signal?: AbortSignal): Promise<CourseSummary[]> {
  return apiRequest<CourseSummary[]>("/academy/courses", { signal });
}

export async function fetchAcademyCourseDetail(
  courseSlug: string,
  signal?: AbortSignal,
): Promise<CourseDetail> {
  return apiRequest<CourseDetail>(`/academy/courses/${encodeURIComponent(courseSlug)}`, {
    signal,
  });
}

export async function fetchAcademyLesson(
  lessonSlug: string,
  signal?: AbortSignal,
): Promise<LessonDetail> {
  return apiRequest<LessonDetail>(`/academy/lessons/${encodeURIComponent(lessonSlug)}`, {
    signal,
  });
}

export async function submitLessonKnowledgeCheck(
  lessonSlug: string,
  selectedKey: string,
): Promise<KnowledgeCheckFeedback> {
  return apiRequest<KnowledgeCheckFeedback>(
    `/academy/lessons/${encodeURIComponent(lessonSlug)}/check`,
    { method: "POST", body: { selected_key: selectedKey } },
  );
}

export async function updateAcademyLessonProgress(
  lessonSlug: string,
  status: "IN_PROGRESS" | "COMPLETED",
): Promise<LessonProgressUpdate> {
  return apiRequest<LessonProgressUpdate>(
    `/academy/lessons/${encodeURIComponent(lessonSlug)}/progress`,
    { method: "POST", body: { status } },
  );
}

export async function fetchModuleQuiz(
  moduleSlug: string,
  assessmentType: AssessmentType = "MODULE_QUIZ",
  signal?: AbortSignal,
): Promise<ModuleQuiz> {
  return apiRequest<ModuleQuiz>(
    `/academy/modules/${encodeURIComponent(moduleSlug)}/quiz?assessment_type=${encodeURIComponent(assessmentType)}`,
    { signal },
  );
}

export async function submitModuleQuiz(
  moduleSlug: string,
  payload: {
    assessment_type: AssessmentType;
    answers: Array<{ question_id: string; selected_key: string }>;
  },
): Promise<QuizSubmissionResult> {
  return apiRequest<QuizSubmissionResult>(
    `/academy/modules/${encodeURIComponent(moduleSlug)}/quiz/submit`,
    { method: "POST", body: payload },
  );
}

export async function fetchLearningProgress(
  signal?: AbortSignal,
): Promise<LearningProgressDashboard> {
  return apiRequest<LearningProgressDashboard>("/academy/progress", { signal });
}

export async function fetchGlossary(
  params?: { query?: string; category?: string },
  signal?: AbortSignal,
): Promise<GlossaryListResponse> {
  const search = new URLSearchParams();
  if (params?.query) search.set("q", params.query);
  if (params?.category) search.set("category", params.category);
  const qs = search.toString();
  return apiRequest<GlossaryListResponse>(`/academy/glossary${qs ? `?${qs}` : ""}`, { signal });
}

// --- Risk Management Calculator ---

export async function calculateRiskPosition(
  payload: RiskCalculationInput,
  signal?: AbortSignal,
): Promise<RiskCalculationResult> {
  return apiRequest<RiskCalculationResult>("/risk-calculator/calculate", {
    method: "POST",
    body: payload,
    signal,
  });
}

export async function fetchRiskWorkedExamples(signal?: AbortSignal): Promise<RiskWorkedExample[]> {
  return apiRequest<RiskWorkedExample[]>("/risk-calculator/examples", { signal });
}

// --- Personal Trading Journal ---

export async function fetchJournalEntries(
  params?: {
    market?: MarketCode;
    status?: JournalStatus;
    source_type?: JournalSourceType;
    strategy?: string;
    tag?: string;
    q?: string;
    date_from?: string;
    date_to?: string;
  },
  signal?: AbortSignal,
): Promise<JournalEntry[]> {
  const search = new URLSearchParams();
  if (params?.market) search.set("market", params.market);
  if (params?.status) search.set("status", params.status);
  if (params?.source_type) search.set("source_type", params.source_type);
  if (params?.strategy) search.set("strategy", params.strategy);
  if (params?.tag) search.set("tag", params.tag);
  if (params?.q) search.set("q", params.q);
  if (params?.date_from) search.set("date_from", params.date_from);
  if (params?.date_to) search.set("date_to", params.date_to);
  const qs = search.toString();
  return apiRequest<JournalEntry[]>(`/journal/entries${qs ? `?${qs}` : ""}`, { signal });
}

export async function createJournalEntry(
  payload: CreateJournalEntryPayload,
): Promise<JournalEntry> {
  return apiRequest<JournalEntry>("/journal/entries", { method: "POST", body: payload });
}

export async function fetchJournalEntry(
  entryId: string,
  signal?: AbortSignal,
): Promise<JournalEntry> {
  return apiRequest<JournalEntry>(`/journal/entries/${encodeURIComponent(entryId)}`, { signal });
}

export async function updateJournalEntry(
  entryId: string,
  payload: UpdateJournalEntryPayload,
): Promise<JournalEntry> {
  return apiRequest<JournalEntry>(`/journal/entries/${encodeURIComponent(entryId)}`, {
    method: "PATCH",
    body: payload,
  });
}

export async function deleteJournalEntry(entryId: string): Promise<void> {
  await apiRequest<void>(`/journal/entries/${encodeURIComponent(entryId)}`, {
    method: "DELETE",
  });
}

export async function linkPaperTradeToJournal(
  entryId: string,
  paperTradeId: string,
  syncTradeFields = true,
): Promise<JournalEntry> {
  return apiRequest<JournalEntry>(`/journal/entries/${encodeURIComponent(entryId)}/link-trade`, {
    method: "POST",
    body: { paper_trade_id: paperTradeId, sync_trade_fields: syncTradeFields },
  });
}

export async function unlinkPaperTradeFromJournal(entryId: string): Promise<JournalEntry> {
  return apiRequest<JournalEntry>(`/journal/entries/${encodeURIComponent(entryId)}/link-trade`, {
    method: "DELETE",
  });
}

export async function fetchEligiblePaperTrades(
  market?: MarketCode,
  signal?: AbortSignal,
): Promise<EligiblePaperTrade[]> {
  const qs = market ? `?market=${encodeURIComponent(market)}` : "";
  return apiRequest<EligiblePaperTrade[]>(`/journal/eligible-trades${qs}`, { signal });
}

export async function fetchJournalStats(
  market: "ALL" | MarketCode = "ALL",
  signal?: AbortSignal,
): Promise<JournalStats> {
  return apiRequest<JournalStats>(`/journal/stats?market=${encodeURIComponent(market)}`, {
    signal,
  });
}

export async function fetchJournalTags(signal?: AbortSignal): Promise<JournalTag[]> {
  return apiRequest<JournalTag[]>("/journal/tags", { signal });
}

// --- Historical Strategy Backtesting ---

export async function fetchBacktestInstruments(
  market?: MarketCode,
  signal?: AbortSignal,
): Promise<BacktestInstrumentOption[]> {
  const qs = market ? `?market=${encodeURIComponent(market)}` : "";
  return apiRequest<BacktestInstrumentOption[]>(`/backtest/instruments${qs}`, { signal });
}

export async function fetchBacktestStrategies(signal?: AbortSignal): Promise<StrategyDefinition[]> {
  return apiRequest<StrategyDefinition[]>("/backtest/strategies", { signal });
}

export async function runHistoricalBacktest(
  payload: RunBacktestPayload,
): Promise<BacktestDetail> {
  return apiRequest<BacktestDetail>("/backtest/run", { method: "POST", body: payload });
}

export async function compareBacktestStrategies(
  payload: CompareStrategiesPayload,
): Promise<CompareStrategiesResponse> {
  return apiRequest<CompareStrategiesResponse>("/backtest/compare", {
    method: "POST",
    body: payload,
  });
}

export async function fetchSavedBacktestRuns(
  params?: { market?: MarketCode; instrument_id?: string; strategy_key?: StrategyKey },
  signal?: AbortSignal,
): Promise<BacktestSummary[]> {
  const search = new URLSearchParams();
  if (params?.market) search.set("market", params.market);
  if (params?.instrument_id) search.set("instrument_id", params.instrument_id);
  if (params?.strategy_key) search.set("strategy_key", params.strategy_key);
  const qs = search.toString();
  return apiRequest<BacktestSummary[]>(`/backtest/runs${qs ? `?${qs}` : ""}`, { signal });
}

export async function fetchSavedBacktestDetail(
  runId: string,
  signal?: AbortSignal,
): Promise<BacktestDetail> {
  return apiRequest<BacktestDetail>(`/backtest/runs/${encodeURIComponent(runId)}`, { signal });
}

export async function deleteSavedBacktestRun(runId: string): Promise<void> {
  await apiRequest<void>(`/backtest/runs/${encodeURIComponent(runId)}`, { method: "DELETE" });
}

// --- Owner-Only Personal Market Data Providers, OAuth, Diagnostics & Historical Sync (M1.5a) ---

export async function fetchProviderAccess(
  signal?: AbortSignal,
): Promise<ProviderAccessResponse> {
  return apiRequest<ProviderAccessResponse>("/providers/access", { signal });
}

export async function fetchOwnerProviderDiagnostics(
  signal?: AbortSignal,
): Promise<OwnerDiagnosticsOverview> {
  return apiRequest<OwnerDiagnosticsOverview>("/providers/diagnostics", { signal });
}

export async function validateOwnerProviderConnection(
  providerKey: PersonalProviderKey,
  symbol?: string,
): Promise<ProviderValidationResult> {
  return apiRequest<ProviderValidationResult>(
    `/providers/${encodeURIComponent(providerKey)}/validate`,
    {
      method: "POST",
      body: { symbol: symbol || null },
    },
  );
}

export async function fetchProviderMappings(
  params?: { providerKey?: PersonalProviderKey; market?: MarketCode },
  signal?: AbortSignal,
): Promise<ProviderMappingEntry[]> {
  const search = new URLSearchParams();
  if (params?.providerKey) search.set("provider_key", params.providerKey);
  if (params?.market) search.set("market", params.market);
  const qs = search.toString();
  return apiRequest<ProviderMappingEntry[]>(`/providers/mappings${qs ? `?${qs}` : ""}`, {
    signal,
  });
}

export async function bootstrapProviderMappings(): Promise<ProviderMappingBootstrapReport> {
  return apiRequest<ProviderMappingBootstrapReport>("/providers/mappings/bootstrap", {
    method: "POST",
  });
}

export async function triggerHistoricalSync(
  providerKey: PersonalProviderKey,
  payload: {
    instrument_id: string;
    interval: CandleInterval;
    range_code: CandleRange;
  },
): Promise<HistoricalSyncResponse> {
  return apiRequest<HistoricalSyncResponse>(
    `/providers/${encodeURIComponent(providerKey)}/sync-history`,
    {
      method: "POST",
      body: payload,
    },
  );
}

export async function fetchHistoricalSyncJobs(
  params?: { providerKey?: PersonalProviderKey; limit?: number },
  signal?: AbortSignal,
): Promise<HistoricalSyncJobItem[]> {
  const search = new URLSearchParams();
  if (params?.providerKey) search.set("provider_key", params.providerKey);
  if (params?.limit) search.set("limit", String(params.limit));
  const qs = search.toString();
  return apiRequest<HistoricalSyncJobItem[]>(`/providers/sync-jobs${qs ? `?${qs}` : ""}`, {
    signal,
  });
}

export async function fetchProviderOAuthAuthorizeUrl(
  provider: "upstox" | "alpaca",
): Promise<OAuthAuthorizeUrlResponse> {
  return apiRequest<OAuthAuthorizeUrlResponse>(`/providers/${provider}/authorize-url`);
}

export async function exchangeProviderOAuthToken(
  provider: "upstox" | "alpaca",
  payload: { code: string; state: string },
): Promise<ProviderTokenStatusResponse> {
  return apiRequest<ProviderTokenStatusResponse>(`/providers/${provider}/exchange-token`, {
    method: "POST",
    body: payload,
  });
}

export async function revokeProviderOAuthToken(
  provider: "upstox" | "alpaca",
): Promise<ProviderTokenStatusResponse> {
  return apiRequest<ProviderTokenStatusResponse>(`/providers/${provider}/token`, {
    method: "DELETE",
  });
}
