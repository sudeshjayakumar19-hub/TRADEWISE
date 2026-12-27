import { useEffect, useState } from "react";
import {
  ArrowLeft,
  Award,
  CandlestickChart,
  CheckCircle2,
  Circle,
  ClipboardCheck,
  Clock,
} from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { ROUTES } from "@/config/routes";
import { ApiRequestError, fetchAcademyCourseDetail } from "@/lib/api-client";
import type { CourseDetail } from "@/types/education";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

export function CourseDetailPage() {
  const { courseSlug } = useParams<{ courseSlug: string }>();
  const [course, setCourse] = useState<CourseDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!courseSlug) return;
    const controller = new AbortController();
    setLoading(true);
    setError(null);

    fetchAcademyCourseDetail(courseSlug, controller.signal)
      .then((data) => setCourse(data))
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        setError(err instanceof ApiRequestError ? err.message : "Could not load course details.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [courseSlug]);

  if (loading) {
    return (
      <Card className="p-8 text-center text-sm text-ink-muted">Loading course modules…</Card>
    );
  }

  if (error || !course) {
    return (
      <div className="space-y-4">
        <Link
          to={ROUTES.EDUCATION}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-ink-muted hover:text-ink"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Trading Academy
        </Link>
        <Alert variant="error">{error ?? "Course not found."}</Alert>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <Link
        to={ROUTES.EDUCATION}
        className="inline-flex items-center gap-1.5 text-sm font-medium text-ink-muted hover:text-ink"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        Back to Trading Academy
      </Link>

      <Card className="space-y-4 p-6">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="brand">{course.level}</Badge>
          <Badge variant="neutral">
            {course.completed_lessons}/{course.lesson_count} lessons completed (
            {course.completion_percent}%)
          </Badge>
        </div>
        <h1 className="text-2xl font-bold text-ink">{course.title}</h1>
        <p className="max-w-3xl text-sm leading-relaxed text-ink-muted">{course.summary}</p>
        <div className="h-2.5 w-full overflow-hidden rounded-full bg-surface-muted">
          <div
            style={{ width: `${course.completion_percent}%` }}
            className="h-full bg-brand transition-all"
          />
        </div>
      </Card>

      <div className="space-y-5">
        {course.modules.map((mod) => (
          <Card key={mod.id} className="space-y-4 p-6">
            <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line pb-4">
              <div className="space-y-1">
                <p className="font-mono text-xs font-semibold uppercase tracking-wider text-brand">
                  Module {mod.order_index}
                </p>
                <h2 className="text-lg font-bold text-ink">{mod.title}</h2>
                <p className="text-xs text-ink-muted">{mod.description}</p>
              </div>
              <Badge variant="neutral">
                {mod.completed_lessons}/{mod.lesson_count} Completed
              </Badge>
            </div>

            <ul className="divide-y divide-line rounded-xl border border-line">
              {mod.lessons.map((lesson) => (
                <li
                  key={lesson.id}
                  className="flex flex-wrap items-center justify-between gap-3 p-3.5 transition-colors hover:bg-surface-muted/50"
                >
                  <div className="flex items-center gap-3">
                    {lesson.status === "COMPLETED" ? (
                      <CheckCircle2 className="h-4 w-4 shrink-0 text-bull" aria-hidden="true" />
                    ) : (
                      <Circle
                        className={
                          lesson.status === "IN_PROGRESS"
                            ? "h-4 w-4 shrink-0 text-brand"
                            : "h-4 w-4 shrink-0 text-ink-muted"
                        }
                        aria-hidden="true"
                      />
                    )}
                    <div>
                      <Link
                        to={`/education/lessons/${lesson.slug}`}
                        className="text-sm font-semibold text-ink hover:text-brand"
                      >
                        {lesson.order_index}. {lesson.title}
                      </Link>
                      <div className="mt-0.5 flex flex-wrap items-center gap-2 text-[11px] text-ink-muted">
                        <span className="inline-flex items-center gap-1">
                          <Clock className="h-3 w-3" aria-hidden="true" />
                          {lesson.estimated_minutes} min
                        </span>
                        {lesson.has_interactive_chart && (
                          <span className="inline-flex items-center gap-1 font-medium text-brand">
                            <CandlestickChart className="h-3 w-3" aria-hidden="true" />
                            Interactive Chart Lab
                          </span>
                        )}
                      </div>
                    </div>
                  </div>

                  <Link
                    to={`/education/lessons/${lesson.slug}`}
                    className="rounded-lg border border-line bg-surface-muted px-3 py-1.5 text-xs font-semibold text-ink hover:bg-line/40"
                  >
                    {lesson.status === "COMPLETED"
                      ? "Review"
                      : lesson.status === "IN_PROGRESS"
                        ? "Continue"
                        : "Start Lesson"}
                  </Link>
                </li>
              ))}
            </ul>

            {/* Module Quiz & Final Module Assessment */}
            <div className="flex flex-wrap items-center gap-3 pt-1">
              {mod.module_quiz_question_count > 0 && (
                <Link
                  to={`/education/modules/${mod.slug}/quiz?type=MODULE_QUIZ`}
                  className="inline-flex items-center gap-2 rounded-lg border border-brand/35 bg-brand/10 px-3.5 py-2 text-xs font-semibold text-brand hover:bg-brand/15"
                >
                  <ClipboardCheck className="h-3.5 w-3.5" aria-hidden="true" />
                  Module Quiz ({mod.module_quiz_question_count} Qs)
                  {mod.module_quiz_best_score !== null && (
                    <span className="font-mono">· Best {mod.module_quiz_best_score}%</span>
                  )}
                </Link>
              )}
              {mod.final_assessment_question_count > 0 && (
                <Link
                  to={`/education/modules/${mod.slug}/quiz?type=FINAL_ASSESSMENT`}
                  className="inline-flex items-center gap-2 rounded-lg bg-brand px-3.5 py-2 text-xs font-semibold text-brand-foreground hover:opacity-90"
                >
                  <Award className="h-3.5 w-3.5" aria-hidden="true" />
                  Final Module Assessment ({mod.final_assessment_question_count} Qs)
                  {mod.final_assessment_best_score !== null && (
                    <span className="font-mono">· Best {mod.final_assessment_best_score}%</span>
                  )}
                </Link>
              )}
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
