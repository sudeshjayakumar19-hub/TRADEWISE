import { useEffect, useState } from "react";
import {
  ArrowRight,
  Award,
  BookMarked,
  BookOpen,
  Clock,
  Flame,
  GraduationCap,
  Layers,
} from "lucide-react";
import { Link } from "react-router-dom";
import { ROUTES } from "@/config/routes";
import { useAuth } from "@/context/AuthContext";
import { ApiRequestError, fetchAcademyCourses, fetchLearningProgress } from "@/lib/api-client";
import type { CourseLevel, CourseSummary, LearningProgressDashboard } from "@/types/education";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

const LEVEL_BADGE: Record<CourseLevel, { label: string; variant: "bull" | "brand" | "warning" }> = {
  BEGINNER: { label: "Level 1 · Beginner", variant: "bull" },
  INTERMEDIATE: { label: "Level 2 · Intermediate", variant: "brand" },
  ADVANCED: { label: "Level 3 · Advanced", variant: "warning" },
};

export function AcademyHomePage() {
  const { isAuthenticated } = useAuth();
  const [courses, setCourses] = useState<CourseSummary[]>([]);
  const [progress, setProgress] = useState<LearningProgressDashboard | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);

    const coursesReq = fetchAcademyCourses(controller.signal);
    const progressReq = isAuthenticated
      ? fetchLearningProgress(controller.signal).catch(() => null)
      : Promise.resolve(null);

    Promise.all([coursesReq, progressReq])
      .then(([courseList, progData]) => {
        setCourses(courseList);
        setProgress(progData);
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        setError(
          err instanceof ApiRequestError
            ? err.message
            : "Unable to load Trading Academy courses.",
        );
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [isAuthenticated]);

  return (
    <div className="space-y-8">
      {/* Hero Banner */}
      <section className="rounded-2xl border border-line bg-surface p-6 shadow-sm sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="max-w-2xl space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="brand">
                <GraduationCap className="h-3.5 w-3.5" aria-hidden="true" />
                TRADEWISE Trading Academy
              </Badge>
              <Badge variant="neutral">3 Structured Levels · 36 Lessons</Badge>
            </div>
            <h1 className="text-3xl font-bold tracking-tight text-ink">
              Structured Financial Education from First Principles to Portfolio Risk
            </h1>
            <p className="text-sm leading-relaxed text-ink-muted">
              Progress step by step across Indian (NSE/BSE · INR) and US (NYSE/NASDAQ · USD) market
              concepts with interactive historical sample charts, scenario quizzes, and an
              educational glossary. No hype or profit promises—just disciplined fundamentals.
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            <Link
              to={ROUTES.EDUCATION_GLOSSARY}
              className="inline-flex items-center gap-2 rounded-lg border border-line bg-surface-muted px-4 py-2.5 text-sm font-semibold text-ink hover:bg-line/40"
            >
              <BookMarked className="h-4 w-4 text-brand" aria-hidden="true" />
              Trading Glossary
            </Link>
            <Link
              to={ROUTES.PAPER_TRADING}
              className="inline-flex items-center gap-2 rounded-lg bg-brand px-4 py-2.5 text-sm font-semibold text-brand-foreground hover:opacity-90"
            >
              Practice in Paper Simulator
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </div>
        </div>
      </section>

      {error && <Alert variant="error">{error}</Alert>}

      {/* Learning Progress Dashboard */}
      {isAuthenticated && progress ? (
        <section aria-label="Learning progress dashboard" className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card className="space-y-1 p-4">
              <p className="text-xs text-ink-muted">Overall Completion</p>
              <p className="font-mono text-2xl font-bold text-ink">
                {progress.overall_completion_percent}%
              </p>
              <p className="text-xs text-ink-muted">
                {progress.completed_lessons} of {progress.total_lessons} lessons completed
              </p>
            </Card>
            <Card className="space-y-1 p-4">
              <p className="text-xs text-ink-muted">Lessons In Progress</p>
              <p className="font-mono text-2xl font-bold text-brand">
                {progress.in_progress_lessons}
              </p>
              <p className="text-xs text-ink-muted">Active reading bookmarks</p>
            </Card>
            <Card className="space-y-1 p-4">
              <p className="flex items-center gap-1 text-xs text-ink-muted">
                <Flame className="h-3.5 w-3.5 text-warning" aria-hidden="true" />
                Learning Streak
              </p>
              <p className="font-mono text-2xl font-bold text-ink">
                {progress.current_streak_days} day{progress.current_streak_days === 1 ? "" : "s"}
              </p>
              <p className="text-xs text-ink-muted">
                Best streak: {progress.longest_streak_days} day
                {progress.longest_streak_days === 1 ? "" : "s"}
              </p>
            </Card>
            <Card className="space-y-1 p-4">
              <p className="flex items-center gap-1 text-xs text-ink-muted">
                <Award className="h-3.5 w-3.5 text-bull" aria-hidden="true" />
                Quizzes &amp; Assessments
              </p>
              <p className="font-mono text-2xl font-bold text-bull">
                {progress.passed_assessments_count}
              </p>
              <p className="text-xs text-ink-muted">
                Passed ({progress.total_quiz_attempts} total attempt
                {progress.total_quiz_attempts === 1 ? "" : "s"})
              </p>
            </Card>
          </div>
        </section>
      ) : (
        <Alert variant="info" title="Track Your Personal Learning Progress">
          All lessons, interactive sample charts, and the glossary are freely readable.{" "}
          <Link to={ROUTES.LOGIN} className="font-semibold text-brand hover:underline">
            Sign in
          </Link>{" "}
          or{" "}
          <Link to={ROUTES.REGISTER} className="font-semibold text-brand hover:underline">
            create an account
          </Link>{" "}
          to save completed lessons, track streaks, and record quiz &amp; assessment scores.
        </Alert>
      )}

      {/* Learning Level Cards */}
      <section aria-label="Learning levels" className="space-y-4">
        <div className="flex items-center gap-2">
          <Layers className="h-5 w-5 text-brand" aria-hidden="true" />
          <h2 className="text-lg font-bold text-ink">Choose Your Learning Level</h2>
        </div>

        {loading ? (
          <div className="grid gap-5 lg:grid-cols-3">
            {[1, 2, 3].map((n) => (
              <Card key={n} className="h-60 animate-pulse bg-surface-muted/50">
                <span className="sr-only">Loading level…</span>
              </Card>
            ))}
          </div>
        ) : (
          <div className="grid gap-5 lg:grid-cols-3">
            {courses.map((course) => {
              const badge = LEVEL_BADGE[course.level];
              return (
                <Card key={course.id} className="flex flex-col justify-between gap-5 p-6">
                  <div className="space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <Badge variant={badge.variant}>{badge.label}</Badge>
                      <Badge variant="neutral">
                        {course.level_status === "COMPLETED"
                          ? "Completed"
                          : course.level_status === "IN_PROGRESS"
                            ? "In Progress"
                            : "Not Started"}
                      </Badge>
                    </div>

                    <h3 className="text-lg font-bold text-ink">{course.title}</h3>
                    <p className="text-xs leading-relaxed text-ink-muted">{course.summary}</p>

                    <div className="flex flex-wrap items-center gap-4 text-xs text-ink-muted">
                      <span className="inline-flex items-center gap-1">
                        <BookOpen className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
                        {course.module_count} modules · {course.lesson_count} lessons
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <Clock className="h-3.5 w-3.5" aria-hidden="true" />~{course.estimated_hours}{" "}
                        hrs
                      </span>
                    </div>
                  </div>

                  <div className="space-y-3">
                    <div className="space-y-1">
                      <div className="flex justify-between font-mono text-xs">
                        <span className="text-ink-muted">Progress</span>
                        <span className="font-semibold text-ink">
                          {course.completed_lessons}/{course.lesson_count} ({course.completion_percent}
                          %)
                        </span>
                      </div>
                      <div className="h-2 w-full overflow-hidden rounded-full bg-surface-muted">
                        <div
                          style={{ width: `${course.completion_percent}%` }}
                          className="h-full bg-brand transition-all"
                        />
                      </div>
                    </div>

                    <Link
                      to={`/education/courses/${course.slug}`}
                      className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-brand px-4 py-2 text-xs font-semibold text-brand-foreground hover:opacity-90"
                    >
                      {course.completed_lessons > 0 ? "Continue Learning" : "Start Level"}
                      <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                    </Link>
                  </div>
                </Card>
              );
            })}
          </div>
        )}
      </section>

      {/* Recent Assessment History (Signed-in learners) */}
      {isAuthenticated && progress && progress.recent_attempts.length > 0 && (
        <Card className="space-y-3">
          <h2 className="text-sm font-bold text-ink">Recent Quiz &amp; Assessment History</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-line text-[11px] uppercase tracking-wider text-ink-muted">
                <tr>
                  <th className="py-2 pr-3 font-semibold">Module</th>
                  <th className="py-2 pr-3 font-semibold">Type</th>
                  <th className="py-2 pr-3 text-right font-semibold">Score</th>
                  <th className="py-2 pr-3 font-semibold">Result</th>
                  <th className="py-2 text-right font-semibold">Submitted</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {progress.recent_attempts.slice(0, 6).map((att) => (
                  <tr key={att.id}>
                    <td className="py-2 pr-3 font-medium text-ink">{att.module_title}</td>
                    <td className="py-2 pr-3 text-ink-muted">
                      {att.assessment_type === "FINAL_ASSESSMENT"
                        ? "Final Assessment"
                        : "Module Quiz"}
                    </td>
                    <td className="py-2 pr-3 text-right font-mono font-semibold text-ink">
                      {att.correct_answers}/{att.total_questions} ({att.score_percent}%)
                    </td>
                    <td className="py-2 pr-3">
                      <Badge variant={att.passed ? "bull" : "warning"}>
                        {att.passed ? "Passed" : "Review"}
                      </Badge>
                    </td>
                    <td className="py-2 text-right font-mono text-[11px] text-ink-muted">
                      {new Date(att.submitted_at).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
