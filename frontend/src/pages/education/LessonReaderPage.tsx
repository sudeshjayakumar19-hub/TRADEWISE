import { useEffect, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  CandlestickChart,
  CheckCircle2,
  Clock,
  HelpCircle,
  Lightbulb,
  Sparkles,
} from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { ROUTES } from "@/config/routes";
import { useAuth } from "@/context/AuthContext";
import {
  ApiRequestError,
  fetchAcademyLesson,
  fetchInstrumentCandles,
  fetchInstrumentIndicators,
  submitLessonKnowledgeCheck,
  updateAcademyLessonProgress,
} from "@/lib/api-client";
import { cn } from "@/lib/cn";
import type { KnowledgeCheckFeedback, LessonDetail } from "@/types/education";
import type {
  CandleInterval,
  CandleRange,
  CandleSeriesResponse,
  IndicatorKey,
  IndicatorSeries,
} from "@/types/market";
import { InteractiveChart } from "@/components/charts/InteractiveChart";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

export function LessonReaderPage() {
  const { lessonSlug } = useParams<{ lessonSlug: string }>();
  const { isAuthenticated } = useAuth();

  const [lesson, setLesson] = useState<LessonDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Embedded interactive sample chart state
  const [interval, setInterval] = useState<CandleInterval>("1d");
  const [range, setRange] = useState<CandleRange>("6m");
  const [enabledIndicators, setEnabledIndicators] = useState<IndicatorKey[]>([]);
  const [candleData, setCandleData] = useState<CandleSeriesResponse | null>(null);
  const [indicatorSeries, setIndicatorSeries] = useState<IndicatorSeries[]>([]);
  const [chartLoading, setChartLoading] = useState(false);

  // Short knowledge check state
  const [selectedChoice, setSelectedChoice] = useState<string>("");
  const [checkFeedback, setCheckFeedback] = useState<KnowledgeCheckFeedback | null>(null);
  const [checking, setChecking] = useState(false);

  // Progress completion state
  const [savingProgress, setSavingProgress] = useState(false);
  const [progressNotice, setProgressNotice] = useState<string | null>(null);

  useEffect(() => {
    if (!lessonSlug) return;
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    setSelectedChoice("");
    setCheckFeedback(null);
    setProgressNotice(null);

    fetchAcademyLesson(lessonSlug, controller.signal)
      .then((data) => {
        setLesson(data);
        setEnabledIndicators(data.chart_config?.indicators ?? []);
        if (isAuthenticated && data.status === "NOT_STARTED") {
          void updateAcademyLessonProgress(lessonSlug, "IN_PROGRESS")
            .then((res) => {
              setLesson((prev) => (prev ? { ...prev, status: res.status } : prev));
            })
            .catch(() => {});
        }
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        setError(err instanceof ApiRequestError ? err.message : "Could not load lesson.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [lessonSlug, isAuthenticated]);

  // Fetch interactive sample chart data when lesson includes chart_config
  useEffect(() => {
    const instId = lesson?.chart_config?.instrument_id;
    if (!instId) {
      setCandleData(null);
      setIndicatorSeries([]);
      return;
    }

    const controller = new AbortController();
    setChartLoading(true);
    const candlesReq = fetchInstrumentCandles(instId, { interval, range }, controller.signal);
    const indicatorsReq =
      enabledIndicators.length > 0
        ? fetchInstrumentIndicators(
            instId,
            { indicators: enabledIndicators, interval, range },
            controller.signal,
          )
        : Promise.resolve(null);

    Promise.all([candlesReq, indicatorsReq])
      .then(([cRes, iRes]) => {
        setCandleData(cRes);
        setIndicatorSeries(iRes ? iRes.indicators : []);
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setCandleData(null);
          setIndicatorSeries([]);
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setChartLoading(false);
      });

    return () => controller.abort();
  }, [lesson?.chart_config?.instrument_id, interval, range, enabledIndicators]);

  const handleSubmitKnowledgeCheck = async () => {
    if (!lesson || !selectedChoice) return;
    setChecking(true);
    try {
      const feedback = await submitLessonKnowledgeCheck(lesson.slug, selectedChoice);
      setCheckFeedback(feedback);
    } finally {
      setChecking(false);
    }
  };

  const handleMarkCompleted = async () => {
    if (!lesson || !isAuthenticated) return;
    setSavingProgress(true);
    try {
      const updated = await updateAcademyLessonProgress(lesson.slug, "COMPLETED");
      setLesson((prev) => (prev ? { ...prev, status: updated.status } : prev));
      setProgressNotice(
        `Lesson marked completed! Current learning streak: ${updated.current_streak_days} day${updated.current_streak_days === 1 ? "" : "s"}.`,
      );
    } finally {
      setSavingProgress(false);
    }
  };

  if (loading) {
    return <Card className="p-8 text-center text-sm text-ink-muted">Loading lesson…</Card>;
  }

  if (error || !lesson) {
    return (
      <div className="space-y-4">
        <Link
          to={ROUTES.EDUCATION}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-ink-muted hover:text-ink"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Trading Academy
        </Link>
        <Alert variant="error">{error ?? "Lesson not found."}</Alert>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      {/* Breadcrumb */}
      <nav aria-label="Breadcrumb" className="flex flex-wrap items-center gap-2 text-xs text-ink-muted">
        <Link to={ROUTES.EDUCATION} className="hover:text-ink">
          Academy
        </Link>
        <span>/</span>
        <Link to={`/education/courses/${lesson.course_slug}`} className="hover:text-ink">
          {lesson.course_level}
        </Link>
        <span>/</span>
        <span className="font-medium text-ink">{lesson.module_title}</span>
      </nav>

      {/* Lesson Header */}
      <Card className="space-y-4 p-6 sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="brand">{lesson.course_level}</Badge>
            <Badge variant="neutral">
              <Clock className="h-3 w-3" aria-hidden="true" />
              {lesson.estimated_minutes} min read
            </Badge>
            {lesson.chart_config && (
              <Badge variant="warning">
                <CandlestickChart className="h-3 w-3" aria-hidden="true" />
                Includes Interactive Sample Chart
              </Badge>
            )}
          </div>
          {lesson.status === "COMPLETED" && (
            <Badge variant="bull">
              <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
              Completed
            </Badge>
          )}
        </div>

        <h1 className="text-2xl font-bold tracking-tight text-ink sm:text-3xl">{lesson.title}</h1>
        <p className="text-sm leading-relaxed text-ink-muted">{lesson.introduction}</p>

        {/* Definition callout */}
        <div className="rounded-xl border border-brand/30 bg-brand/10 p-4">
          <p className="text-xs font-bold uppercase tracking-wider text-brand">Definition</p>
          <p className="mt-1 text-sm font-medium leading-relaxed text-ink">{lesson.definition}</p>
        </div>
      </Card>

      {/* Core Explanation + Visual Guide */}
      <Card className="space-y-5 p-6 sm:p-8">
        <div className="space-y-2">
          <h2 className="flex items-center gap-2 text-base font-bold text-ink">
            <BookOpen className="h-4 w-4 text-brand" aria-hidden="true" />
            Detailed Explanation
          </h2>
          <p className="text-sm leading-relaxed text-ink-muted">{lesson.explanation}</p>
        </div>

        {lesson.visual_guide && (
          <div className="space-y-3 rounded-xl border border-line bg-surface-muted/60 p-4">
            <h3 className="text-xs font-bold uppercase tracking-wider text-ink">
              Visual Breakdown: {lesson.visual_guide.title}
            </h3>
            <div className="grid gap-3 sm:grid-cols-2">
              {lesson.visual_guide.items.map((item) => (
                <div key={item.label} className="rounded-lg border border-line bg-surface p-3">
                  <p className="text-xs font-bold text-brand">{item.label}</p>
                  <p className="mt-1 text-xs leading-relaxed text-ink-muted">{item.detail}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="grid gap-4 md:grid-cols-2">
          <div className="space-y-1.5 rounded-xl border border-line bg-surface-muted/50 p-4">
            <h3 className="text-xs font-bold uppercase tracking-wider text-ink">
              Practical Example
            </h3>
            <p className="text-xs leading-relaxed text-ink-muted">{lesson.practical_example}</p>
          </div>
          <div className="space-y-1.5 rounded-xl border border-line bg-surface-muted/50 p-4">
            <h3 className="text-xs font-bold uppercase tracking-wider text-ink">
              Realistic Scenario
            </h3>
            <p className="text-xs leading-relaxed text-ink-muted">{lesson.realistic_scenario}</p>
          </div>
        </div>
      </Card>

      {/* Interactive Chart Learning Section */}
      {lesson.chart_config && lesson.chart_config.instrument_id && (
        <div className="space-y-3">
          <Alert variant="info" title={`Interactive Chart Lab — ${lesson.chart_config.symbol}`}>
            {lesson.chart_config.focus_caption}
          </Alert>
          <InteractiveChart
            instrumentName={`${lesson.chart_config.symbol} (${lesson.chart_config.market} Historical Sample)`}
            candleData={candleData}
            indicators={indicatorSeries}
            enabledIndicators={enabledIndicators}
            onToggleIndicator={(key) =>
              setEnabledIndicators((prev) =>
                prev.includes(key) ? prev.filter((item) => item !== key) : [...prev, key],
              )
            }
            interval={interval}
            onIntervalChange={setInterval}
            range={range}
            onRangeChange={setRange}
            loading={chartLoading}
          />
        </div>
      )}

      {/* Key Takeaways */}
      <Card className="space-y-3 p-6">
        <h2 className="flex items-center gap-2 text-base font-bold text-ink">
          <Lightbulb className="h-4 w-4 text-warning" aria-hidden="true" />
          Key Takeaways
        </h2>
        <ul className="space-y-2 text-sm text-ink">
          {lesson.key_takeaways.map((point) => (
            <li key={point} className="flex items-start gap-2">
              <Sparkles className="mt-0.5 h-3.5 w-3.5 shrink-0 text-brand" aria-hidden="true" />
              <span>{point}</span>
            </li>
          ))}
        </ul>
      </Card>

      {/* Short Knowledge Check (never reveals answer prior to submit) */}
      <Card className="space-y-4 p-6">
        <div className="flex items-center gap-2">
          <HelpCircle className="h-4 w-4 text-brand" aria-hidden="true" />
          <h2 className="text-base font-bold text-ink">Quick Knowledge Check</h2>
        </div>

        <p className="text-sm font-medium text-ink">{lesson.knowledge_check.prompt}</p>

        <div className="space-y-2">
          {lesson.knowledge_check.options.map((opt) => {
            const active = selectedChoice === opt.key;
            return (
              <label
                key={opt.key}
                className={cn(
                  "flex cursor-pointer items-start gap-2.5 rounded-xl border p-3 text-sm transition-colors",
                  active
                    ? "border-brand bg-brand/10 text-ink"
                    : "border-line bg-surface-muted/40 text-ink hover:bg-surface-muted",
                )}
              >
                <input
                  type="radio"
                  name="knowledge-check"
                  value={opt.key}
                  checked={active}
                  onChange={() => {
                    setSelectedChoice(opt.key);
                    setCheckFeedback(null);
                  }}
                  className="mt-0.5"
                />
                <span>
                  <strong className="font-mono">{opt.key}.</strong> {opt.label}
                </span>
              </label>
            );
          })}
        </div>

        <button
          type="button"
          disabled={!selectedChoice || checking}
          onClick={() => void handleSubmitKnowledgeCheck()}
          className="rounded-lg bg-brand px-4 py-2 text-xs font-semibold text-brand-foreground hover:opacity-90 disabled:opacity-50"
        >
          {checking ? "Checking answer…" : "Check Answer"}
        </button>

        {checkFeedback && (
          <Alert
            variant={checkFeedback.is_correct ? "success" : "warning"}
            title={
              checkFeedback.is_correct
                ? "Correct!"
                : `Not quite — Correct answer is ${checkFeedback.correct_key}`
            }
          >
            {checkFeedback.explanation}
          </Alert>
        )}
      </Card>

      {/* Mark Completed & Next/Prev Navigation */}
      {progressNotice && <Alert variant="success">{progressNotice}</Alert>}

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface p-4">
        <div className="flex items-center gap-2">
          {lesson.prev_lesson_slug && (
            <Link
              to={`/education/lessons/${lesson.prev_lesson_slug}`}
              className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface-muted px-3 py-2 text-xs font-semibold text-ink hover:bg-line/40"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Previous Lesson
            </Link>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {isAuthenticated ? (
            <button
              type="button"
              disabled={savingProgress || lesson.status === "COMPLETED"}
              onClick={() => void handleMarkCompleted()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-bull px-4 py-2 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-60"
            >
              <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
              {lesson.status === "COMPLETED"
                ? "Lesson Completed"
                : savingProgress
                  ? "Saving…"
                  : "Mark Lesson Completed"}
            </button>
          ) : (
            <Link
              to={ROUTES.LOGIN}
              className="rounded-lg border border-line bg-surface-muted px-3 py-2 text-xs font-semibold text-ink"
            >
              Sign in to save progress
            </Link>
          )}

          {lesson.next_lesson_slug ? (
            <Link
              to={`/education/lessons/${lesson.next_lesson_slug}`}
              className="inline-flex items-center gap-1.5 rounded-lg bg-brand px-4 py-2 text-xs font-semibold text-brand-foreground hover:opacity-90"
            >
              Next Lesson
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          ) : (
            <Link
              to={`/education/modules/${lesson.module_slug}/quiz?type=MODULE_QUIZ`}
              className="inline-flex items-center gap-1.5 rounded-lg bg-brand px-4 py-2 text-xs font-semibold text-brand-foreground hover:opacity-90"
            >
              Take Module Quiz
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          )}
        </div>
      </div>
    </div>
  );
}
