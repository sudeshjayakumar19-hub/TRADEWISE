import { useEffect, useState, type FormEvent } from "react";
import { ArrowLeft, Award, CheckCircle2, ClipboardCheck, RotateCcw, XCircle } from "lucide-react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { ROUTES } from "@/config/routes";
import { useAuth } from "@/context/AuthContext";
import { ApiRequestError, fetchModuleQuiz, submitModuleQuiz } from "@/lib/api-client";
import { cn } from "@/lib/cn";
import type { AssessmentType, ModuleQuiz, QuizSubmissionResult } from "@/types/education";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

export function ModuleQuizPage() {
  const { moduleSlug } = useParams<{ moduleSlug: string }>();
  const [searchParams, setSearchParams] = useSearchParams();
  const { isAuthenticated } = useAuth();

  const rawType = searchParams.get("type")?.toUpperCase();
  const assessmentType: AssessmentType =
    rawType === "FINAL_ASSESSMENT" ? "FINAL_ASSESSMENT" : "MODULE_QUIZ";

  const [quiz, setQuiz] = useState<ModuleQuiz | null>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [result, setResult] = useState<QuizSubmissionResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!moduleSlug) return;
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    setAnswers({});
    setResult(null);

    fetchModuleQuiz(moduleSlug, assessmentType, controller.signal)
      .then((data) => setQuiz(data))
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        setError(err instanceof ApiRequestError ? err.message : "Could not load quiz.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [moduleSlug, assessmentType]);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!moduleSlug || !quiz) return;
    setError(null);

    if (Object.keys(answers).length < quiz.questions.length) {
      setError("Please select an answer for every question before submitting.");
      return;
    }

    setSubmitting(true);
    try {
      const graded = await submitModuleQuiz(moduleSlug, {
        assessment_type: assessmentType,
        answers: quiz.questions.map((q) => ({
          question_id: q.id,
          selected_key: answers[q.id],
        })),
      });
      setResult(graded);
      setQuiz((prev) =>
        prev ? { ...prev, recent_attempts: [graded.attempt, ...prev.recent_attempts] } : prev,
      );
    } catch (err) {
      setError(
        err instanceof ApiRequestError ? err.message : "Unable to grade your submission right now.",
      );
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return <Card className="p-8 text-center text-sm text-ink-muted">Loading assessment…</Card>;
  }

  if (!quiz) {
    return (
      <div className="space-y-4">
        <Link
          to={ROUTES.EDUCATION}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-ink-muted hover:text-ink"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Trading Academy
        </Link>
        <Alert variant="error">{error ?? "Assessment not found."}</Alert>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Link
          to={quiz.course_slug ? `/education/courses/${quiz.course_slug}` : ROUTES.EDUCATION}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-ink-muted hover:text-ink"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back to Course
        </Link>

        <div className="inline-flex rounded-lg border border-line bg-surface-muted p-0.5 text-xs">
          {(["MODULE_QUIZ", "FINAL_ASSESSMENT"] as const).map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setSearchParams({ type: t })}
              className={cn(
                "rounded-md px-3 py-1 font-semibold",
                assessmentType === t ? "bg-surface text-ink shadow-sm" : "text-ink-muted",
              )}
            >
              {t === "MODULE_QUIZ" ? "Module Quiz" : "Final Assessment"}
            </button>
          ))}
        </div>
      </div>

      <Card className="space-y-2 p-6">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="brand">
            {assessmentType === "FINAL_ASSESSMENT" ? (
              <>
                <Award className="h-3 w-3" aria-hidden="true" />
                Final Module Assessment
              </>
            ) : (
              <>
                <ClipboardCheck className="h-3 w-3" aria-hidden="true" />
                Module Quiz
              </>
            )}
          </Badge>
          <Badge variant="neutral">Pass score: {quiz.pass_percentage}%</Badge>
        </div>
        <h1 className="text-2xl font-bold text-ink">{quiz.module_title}</h1>
        <p className="text-xs text-ink-muted">
          Answers and detailed explanations are revealed immediately after you submit.
        </p>
      </Card>

      {error && <Alert variant="error">{error}</Alert>}

      {!isAuthenticated && (
        <Alert variant="warning" title="Sign in required to submit and record quiz scores">
          You can preview the questions below, and{" "}
          <Link to={ROUTES.LOGIN} className="font-semibold text-brand hover:underline">
            sign in
          </Link>{" "}
          to submit for server-side grading and attempt history tracking.
        </Alert>
      )}

      {result ? (
        <div className="space-y-4">
          <Alert
            variant={result.attempt.passed ? "success" : "warning"}
            title={
              result.attempt.passed
                ? `Passed! Score: ${result.attempt.score_percent}% (${result.attempt.correct_answers}/${result.attempt.total_questions})`
                : `Score: ${result.attempt.score_percent}% (${result.attempt.correct_answers}/${result.attempt.total_questions}) — ${result.pass_percentage}% needed to pass`
            }
          >
            Your attempt has been saved. Current learning streak: {result.current_streak_days} day
            {result.current_streak_days === 1 ? "" : "s"}.
          </Alert>

          <div className="space-y-3">
            {result.feedback.map((item, idx) => (
              <Card key={item.question_id} className="space-y-2 p-5">
                <div className="flex items-start justify-between gap-2">
                  <p className="text-sm font-semibold text-ink">
                    {idx + 1}. {item.prompt}
                  </p>
                  {item.is_correct ? (
                    <Badge variant="bull">
                      <CheckCircle2 className="h-3 w-3" />
                      Correct
                    </Badge>
                  ) : (
                    <Badge variant="warning">
                      <XCircle className="h-3 w-3" />
                      Incorrect
                    </Badge>
                  )}
                </div>
                <p className="font-mono text-xs text-ink-muted">
                  Your answer: <strong className="text-ink">{item.selected_key}</strong> · Correct
                  answer: <strong className="text-bull">{item.correct_key}</strong>
                </p>
                <p className="rounded-lg bg-surface-muted/70 p-3 text-xs leading-relaxed text-ink">
                  {item.explanation}
                </p>
              </Card>
            ))}
          </div>

          <button
            type="button"
            onClick={() => {
              setResult(null);
              setAnswers({});
            }}
            className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface-muted px-4 py-2 text-xs font-semibold text-ink hover:bg-line/40"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            Retake Assessment
          </button>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-4">
          {quiz.questions.map((q) => (
            <Card key={q.id} className="space-y-3 p-5">
              <div className="flex items-center gap-2">
                <Badge variant="neutral">Question {q.order_index}</Badge>
                {q.question_type === "SCENARIO" && <Badge variant="brand">Scenario</Badge>}
              </div>

              {q.scenario_context && (
                <div className="rounded-xl border border-line bg-surface-muted/70 p-3 text-xs leading-relaxed text-ink">
                  {q.scenario_context}
                </div>
              )}

              <p className="text-sm font-semibold text-ink">{q.prompt}</p>

              <div className="space-y-2">
                {q.options.map((opt) => {
                  const chosen = answers[q.id] === opt.key;
                  return (
                    <label
                      key={opt.key}
                      className={cn(
                        "flex cursor-pointer items-start gap-2.5 rounded-xl border p-3 text-sm transition-colors",
                        chosen
                          ? "border-brand bg-brand/10 text-ink"
                          : "border-line bg-surface-muted/40 text-ink hover:bg-surface-muted",
                      )}
                    >
                      <input
                        type="radio"
                        name={`q-${q.id}`}
                        value={opt.key}
                        checked={chosen}
                        onChange={() => setAnswers((prev) => ({ ...prev, [q.id]: opt.key }))}
                        className="mt-0.5"
                      />
                      <span>
                        <strong className="font-mono">{opt.key}.</strong> {opt.label}
                      </span>
                    </label>
                  );
                })}
              </div>
            </Card>
          ))}

          <button
            type="submit"
            disabled={!isAuthenticated || submitting}
            className="w-full rounded-lg bg-brand px-4 py-2.5 text-sm font-semibold text-brand-foreground hover:opacity-90 disabled:opacity-50"
          >
            {submitting
              ? "Grading submission…"
              : isAuthenticated
                ? "Submit Answers for Grading"
                : "Sign in to Submit Answers"}
          </button>
        </form>
      )}

      {/* Attempt History */}
      {quiz.recent_attempts.length > 0 && (
        <Card className="space-y-3 p-5">
          <h2 className="text-sm font-bold text-ink">Your Attempt History</h2>
          <div className="divide-y divide-line text-xs">
            {quiz.recent_attempts.map((att) => (
              <div key={att.id} className="flex items-center justify-between py-2">
                <span className="font-mono text-ink-muted">
                  {new Date(att.submitted_at).toLocaleString()}
                </span>
                <div className="flex items-center gap-2">
                  <span className="font-mono font-semibold text-ink">
                    {att.correct_answers}/{att.total_questions} ({att.score_percent}%)
                  </span>
                  <Badge variant={att.passed ? "bull" : "warning"}>
                    {att.passed ? "Passed" : "Review"}
                  </Badge>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
