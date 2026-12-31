import { lazy, Suspense } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { GuestOnlyRoute } from "@/components/auth/GuestOnlyRoute";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { AppLayout } from "@/components/layout/AppLayout";
import { ROUTES } from "@/config/routes";
import { ForgotPasswordPage } from "@/pages/auth/ForgotPasswordPage";
import { LoginPage } from "@/pages/auth/LoginPage";
import { RegisterPage } from "@/pages/auth/RegisterPage";
import { ResetPasswordPage } from "@/pages/auth/ResetPasswordPage";
import { VerifyEmailPage } from "@/pages/auth/VerifyEmailPage";
import { HomePage } from "@/pages/HomePage";
import { NotFoundPage } from "@/pages/NotFoundPage";

// Route-level code splitting keeps the initial JS bundle lean while separating heavy chart & workspace chunks.
const MarketsDashboardPage = lazy(() =>
  import("@/pages/markets/MarketsDashboardPage").then((m) => ({ default: m.MarketsDashboardPage })),
);
const MarketNewsPage = lazy(() =>
  import("@/pages/news/MarketNewsPage").then((m) => ({ default: m.MarketNewsPage })),
);
const AIResearchStudioPage = lazy(() =>
  import("@/pages/research/AIResearchStudioPage").then((m) => ({
    default: m.AIResearchStudioPage,
  })),
);
const StockWorkstationPage = lazy(() =>
  import("@/pages/stocks/StockWorkstationPage").then((m) => ({ default: m.StockWorkstationPage })),
);
const PortfolioPage = lazy(() =>
  import("@/pages/portfolio/PortfolioPage").then((m) => ({ default: m.PortfolioPage })),
);
const AlertsPage = lazy(() =>
  import("@/pages/alerts/AlertsPage").then((m) => ({ default: m.AlertsPage })),
);
const PaperTradingPage = lazy(() =>
  import("@/pages/trading/PaperTradingPage").then((m) => ({ default: m.PaperTradingPage })),
);
const ProfileSettingsPage = lazy(() =>
  import("@/pages/settings/ProfileSettingsPage").then((m) => ({ default: m.ProfileSettingsPage })),
);
const AcademyHomePage = lazy(() =>
  import("@/pages/education/AcademyHomePage").then((m) => ({ default: m.AcademyHomePage })),
);
const CourseDetailPage = lazy(() =>
  import("@/pages/education/CourseDetailPage").then((m) => ({ default: m.CourseDetailPage })),
);
const LessonReaderPage = lazy(() =>
  import("@/pages/education/LessonReaderPage").then((m) => ({ default: m.LessonReaderPage })),
);
const ModuleQuizPage = lazy(() =>
  import("@/pages/education/ModuleQuizPage").then((m) => ({ default: m.ModuleQuizPage })),
);
const GlossaryPage = lazy(() =>
  import("@/pages/education/GlossaryPage").then((m) => ({ default: m.GlossaryPage })),
);
const RiskCalculatorPage = lazy(() =>
  import("@/pages/risk/RiskCalculatorPage").then((m) => ({ default: m.RiskCalculatorPage })),
);
const TradingJournalPage = lazy(() =>
  import("@/pages/journal/TradingJournalPage").then((m) => ({ default: m.TradingJournalPage })),
);
const BacktestPage = lazy(() =>
  import("@/pages/backtest/BacktestPage").then((m) => ({ default: m.BacktestPage })),
);

function RouteLoadingFallback() {
  return (
    <div className="flex min-h-[40vh] items-center justify-center">
      <p className="text-sm text-ink-muted">Loading workspace…</p>
    </div>
  );
}

export function AppRoutes() {
  return (
    <Suspense fallback={<RouteLoadingFallback />}>
      <Routes>
        <Route element={<AppLayout />}>
          <Route path={ROUTES.HOME} element={<HomePage />} />

          {/* Authentication routes */}
          <Route
            path={ROUTES.LOGIN}
            element={
              <GuestOnlyRoute>
                <LoginPage />
              </GuestOnlyRoute>
            }
          />
          <Route path={ROUTES.REGISTER} element={<RegisterPage />} />
          <Route path={ROUTES.VERIFY_EMAIL} element={<VerifyEmailPage />} />
          <Route path={ROUTES.FORGOT_PASSWORD} element={<ForgotPasswordPage />} />
          <Route path={ROUTES.RESET_PASSWORD} element={<ResetPasswordPage />} />

          {/* Markets Dashboard, Stock Workstation & Portfolio Analytics */}
          <Route path={ROUTES.MARKETS} element={<MarketsDashboardPage />} />
          <Route path={ROUTES.NEWS} element={<MarketNewsPage />} />
          <Route path={ROUTES.STOCK_DETAIL} element={<StockWorkstationPage />} />
          <Route path={ROUTES.PORTFOLIO} element={<PortfolioPage />} />

          {/* Protected User Settings & Paper Trading Simulator */}
          <Route
            path={ROUTES.SETTINGS}
            element={
              <ProtectedRoute>
                <ProfileSettingsPage />
              </ProtectedRoute>
            }
          />
          <Route
            path={ROUTES.PAPER_TRADING}
            element={
              <ProtectedRoute>
                <PaperTradingPage />
              </ProtectedRoute>
            }
          />
          <Route
            path={ROUTES.ALERTS}
            element={
              <ProtectedRoute>
                <AlertsPage />
              </ProtectedRoute>
            }
          />
          <Route
            path={ROUTES.RESEARCH}
            element={
              <ProtectedRoute>
                <AIResearchStudioPage />
              </ProtectedRoute>
            }
          />
          <Route path={ROUTES.RISK_CALCULATOR} element={<RiskCalculatorPage />} />
          <Route
            path={ROUTES.JOURNAL}
            element={
              <ProtectedRoute>
                <TradingJournalPage />
              </ProtectedRoute>
            }
          />
          <Route
            path={ROUTES.BACKTEST}
            element={
              <ProtectedRoute>
                <BacktestPage />
              </ProtectedRoute>
            }
          />

          {/* Interactive Trading Academy & Glossary */}
          <Route path={ROUTES.EDUCATION} element={<AcademyHomePage />} />
          <Route path={ROUTES.EDUCATION_COURSE} element={<CourseDetailPage />} />
          <Route path={ROUTES.EDUCATION_LESSON} element={<LessonReaderPage />} />
          <Route path={ROUTES.EDUCATION_QUIZ} element={<ModuleQuizPage />} />
          <Route path={ROUTES.EDUCATION_GLOSSARY} element={<GlossaryPage />} />

          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </Suspense>
  );
}

export function AppRouter() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}
