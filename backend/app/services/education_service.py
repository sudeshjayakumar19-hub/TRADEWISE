from __future__ import annotations

import json
import uuid
from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import utc_now
from app.models.education import (
    EducationCourse,
    EducationModule,
    UserLearningStreak,
    UserLessonProgress,
    UserQuizAttempt,
)
from app.repositories.education_repo import EducationRepository
from app.schemas.education import (
    AssessmentTypeValue,
    CourseDetailResponse,
    CourseSummaryResponse,
    GlossaryEntryResponse,
    GlossaryListResponse,
    GradedQuestionFeedback,
    KnowledgeCheckFeedbackResponse,
    KnowledgeCheckPublicSchema,
    KnowledgeCheckSubmitRequest,
    LearningProgressDashboardResponse,
    LessonChartConfigSchema,
    LessonDetailResponse,
    LessonProgressResponse,
    LessonProgressStatus,
    LessonSummaryResponse,
    LevelProgressSummary,
    ModuleQuizResponse,
    ModuleSummaryResponse,
    QuizAttemptSummaryResponse,
    QuizOptionSchema,
    QuizQuestionPublicResponse,
    QuizSubmissionResultResponse,
    SubmitModuleQuizRequest,
    UpdateLessonProgressRequest,
)


def _compute_percent(done: int, total: int) -> int:
    if total <= 0:
        return 0
    return round((done / total) * 100)


def _derive_level_status(completed: int, in_progress: int, total: int) -> LessonProgressStatus:
    if total > 0 and completed >= total:
        return "COMPLETED"
    if completed > 0 or in_progress > 0:
        return "IN_PROGRESS"
    return "NOT_STARTED"


class EducationService:
    """Trading Academy curriculum, quiz grading, glossary, and user-isolated progress service."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._repo = EducationRepository(db)

    async def _touch_learning_streak(self, *, user_id: uuid.UUID) -> UserLearningStreak:
        today = utc_now().date()
        streak = await self._repo.get_streak_for_user(user_id=user_id)
        if streak is None:
            streak = UserLearningStreak(
                user_id=user_id,
                current_streak_days=1,
                longest_streak_days=1,
                last_activity_date=today,
            )
            self._db.add(streak)
            await self._db.flush()
            return streak

        if streak.last_activity_date == today:
            return streak
        if streak.last_activity_date == today - timedelta(days=1):
            streak.current_streak_days += 1
        else:
            streak.current_streak_days = 1

        if streak.current_streak_days > streak.longest_streak_days:
            streak.longest_streak_days = streak.current_streak_days
        streak.last_activity_date = today
        await self._db.flush()
        return streak

    def _course_stats(
        self,
        course: EducationCourse,
        progress_by_lesson: dict[uuid.UUID, str],
    ) -> tuple[int, int, int, int, LessonProgressStatus]:
        all_lessons = [lesson for mod in course.modules for lesson in mod.lessons]
        total = len(all_lessons)
        completed = sum(1 for lsn in all_lessons if progress_by_lesson.get(lsn.id) == "COMPLETED")
        in_progress = sum(
            1 for lsn in all_lessons if progress_by_lesson.get(lsn.id) == "IN_PROGRESS"
        )
        pct = _compute_percent(completed, total)
        lvl_status = _derive_level_status(completed, in_progress, total)
        return total, completed, in_progress, pct, lvl_status

    async def list_courses(self, *, user_id: uuid.UUID | None) -> list[CourseSummaryResponse]:
        courses = await self._repo.list_courses()
        progress_map: dict[uuid.UUID, str] = {}
        if user_id is not None:
            rows = await self._repo.list_lesson_progress_for_user(user_id=user_id)
            progress_map = {row.lesson_id: row.status for row in rows}

        results: list[CourseSummaryResponse] = []
        for course in courses:
            total, completed, in_progress, pct, lvl_status = self._course_stats(
                course, progress_map
            )
            results.append(
                CourseSummaryResponse(
                    id=course.id,
                    slug=course.slug,
                    title=course.title,
                    level=course.level,  # type: ignore[arg-type]
                    level_order=course.level_order,
                    summary=course.summary,
                    estimated_hours=course.estimated_hours,
                    module_count=len(course.modules),
                    lesson_count=total,
                    completed_lessons=completed,
                    in_progress_lessons=in_progress,
                    completion_percent=pct,
                    level_status=lvl_status,
                )
            )
        return results

    async def get_course_detail(
        self,
        *,
        course_slug: str,
        user_id: uuid.UUID | None,
    ) -> CourseDetailResponse:
        course = await self._repo.get_course_by_slug(course_slug)
        if course is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Course not found.",
            )

        progress_map: dict[uuid.UUID, str] = {}
        attempts_by_key: dict[tuple[uuid.UUID, str], int] = {}
        if user_id is not None:
            rows = await self._repo.list_lesson_progress_for_user(user_id=user_id)
            progress_map = {row.lesson_id: row.status for row in rows}
            attempts = await self._repo.list_quiz_attempts_for_user(user_id=user_id)
            for att in attempts:
                key = (att.module_id, att.assessment_type)
                prev_best = attempts_by_key.get(key)
                if prev_best is None or att.score_percent > prev_best:
                    attempts_by_key[key] = att.score_percent

        total, completed, in_progress, pct, lvl_status = self._course_stats(course, progress_map)
        modules_out: list[ModuleSummaryResponse] = []
        for mod in course.modules:
            mq_count = len(
                await self._repo.list_quiz_questions(
                    module_id=mod.id, assessment_type="MODULE_QUIZ"
                )
            )
            fa_count = len(
                await self._repo.list_quiz_questions(
                    module_id=mod.id, assessment_type="FINAL_ASSESSMENT"
                )
            )
            mod_completed = sum(
                1 for lsn in mod.lessons if progress_map.get(lsn.id) == "COMPLETED"
            )
            modules_out.append(
                ModuleSummaryResponse(
                    id=mod.id,
                    slug=mod.slug,
                    title=mod.title,
                    description=mod.description,
                    order_index=mod.order_index,
                    market_scope=mod.market_scope,
                    pass_percentage=mod.pass_percentage,
                    lesson_count=len(mod.lessons),
                    completed_lessons=mod_completed,
                    module_quiz_question_count=mq_count,
                    final_assessment_question_count=fa_count,
                    module_quiz_best_score=attempts_by_key.get((mod.id, "MODULE_QUIZ")),
                    final_assessment_best_score=attempts_by_key.get((mod.id, "FINAL_ASSESSMENT")),
                    lessons=[
                        LessonSummaryResponse(
                            id=lsn.id,
                            slug=lsn.slug,
                            title=lsn.title,
                            order_index=lsn.order_index,
                            estimated_minutes=lsn.estimated_minutes,
                            has_interactive_chart=bool(lsn.chart_config_json),
                            status=progress_map.get(lsn.id, "NOT_STARTED"),  # type: ignore[arg-type]
                        )
                        for lsn in mod.lessons
                    ],
                )
            )

        return CourseDetailResponse(
            id=course.id,
            slug=course.slug,
            title=course.title,
            level=course.level,  # type: ignore[arg-type]
            level_order=course.level_order,
            summary=course.summary,
            estimated_hours=course.estimated_hours,
            module_count=len(course.modules),
            lesson_count=total,
            completed_lessons=completed,
            in_progress_lessons=in_progress,
            completion_percent=pct,
            level_status=lvl_status,
            modules=modules_out,
        )

    async def get_lesson_detail(
        self,
        *,
        lesson_slug: str,
        user_id: uuid.UUID | None,
    ) -> LessonDetailResponse:
        lesson = await self._repo.get_lesson_by_slug(lesson_slug)
        if lesson is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Lesson not found.",
            )

        courses = await self._repo.list_courses()
        ordered_lessons: list[tuple[EducationCourse, EducationModule, uuid.UUID, str]] = []
        target_course: EducationCourse | None = None
        target_module: EducationModule | None = None
        for course in courses:
            for mod in course.modules:
                for lsn in mod.lessons:
                    ordered_lessons.append((course, mod, lsn.id, lsn.slug))
                    if lsn.id == lesson.id:
                        target_course = course
                        target_module = mod

        assert target_course is not None and target_module is not None

        idx = next(i for i, item in enumerate(ordered_lessons) if item[2] == lesson.id)
        prev_slug = ordered_lessons[idx - 1][3] if idx > 0 else None
        next_slug = ordered_lessons[idx + 1][3] if idx + 1 < len(ordered_lessons) else None

        lesson_status: LessonProgressStatus = "NOT_STARTED"
        if user_id is not None:
            prog = await self._repo.get_lesson_progress(user_id=user_id, lesson_id=lesson.id)
            if prog is not None:
                lesson_status = prog.status  # type: ignore[assignment]

        kc_raw = json.loads(lesson.knowledge_check_json)
        # Never leak correct_key or explanation before learner submits.
        kc_public = KnowledgeCheckPublicSchema(
            prompt=kc_raw["prompt"],
            options=[QuizOptionSchema(**opt) for opt in kc_raw["options"]],
        )

        chart_cfg: LessonChartConfigSchema | None = None
        if lesson.chart_config_json:
            cfg_raw = json.loads(lesson.chart_config_json)
            inst = await self._repo.get_instrument_by_symbol_and_market(
                symbol=cfg_raw["symbol"],
                market=cfg_raw["market"],
            )
            chart_cfg = LessonChartConfigSchema(
                symbol=cfg_raw["symbol"],
                market=cfg_raw["market"],
                instrument_id=inst.id if inst else None,
                indicators=list(cfg_raw.get("indicators", [])),
                focus_caption=cfg_raw["focus_caption"],
            )

        return LessonDetailResponse(
            id=lesson.id,
            slug=lesson.slug,
            title=lesson.title,
            order_index=lesson.order_index,
            estimated_minutes=lesson.estimated_minutes,
            course_slug=target_course.slug,
            course_title=target_course.title,
            course_level=target_course.level,  # type: ignore[arg-type]
            module_slug=target_module.slug,
            module_title=target_module.title,
            introduction=lesson.introduction,
            definition=lesson.definition,
            explanation=lesson.explanation,
            practical_example=lesson.practical_example,
            realistic_scenario=lesson.realistic_scenario,
            visual_guide=json.loads(lesson.visual_guide_json) if lesson.visual_guide_json else None,
            key_takeaways=list(json.loads(lesson.key_takeaways_json)),
            knowledge_check=kc_public,
            chart_config=chart_cfg,
            status=lesson_status,
            prev_lesson_slug=prev_slug,
            next_lesson_slug=next_slug,
        )

    async def check_lesson_knowledge(
        self,
        *,
        lesson_slug: str,
        payload: KnowledgeCheckSubmitRequest,
    ) -> KnowledgeCheckFeedbackResponse:
        lesson = await self._repo.get_lesson_by_slug(lesson_slug)
        if lesson is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Lesson not found.",
            )
        kc_raw = json.loads(lesson.knowledge_check_json)
        valid_keys = {opt["key"].upper() for opt in kc_raw["options"]}
        selected = payload.selected_key.strip().upper()
        if selected not in valid_keys:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Selected option key is not valid for this knowledge check.",
            )
        correct = str(kc_raw["correct_key"]).upper()
        return KnowledgeCheckFeedbackResponse(
            is_correct=(selected == correct),
            selected_key=selected,
            correct_key=correct,
            explanation=str(kc_raw["explanation"]),
        )

    async def update_lesson_progress(
        self,
        *,
        user_id: uuid.UUID,
        lesson_slug: str,
        payload: UpdateLessonProgressRequest,
    ) -> LessonProgressResponse:
        lesson = await self._repo.get_lesson_by_slug(lesson_slug)
        if lesson is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Lesson not found.",
            )

        now = utc_now()
        progress = await self._repo.get_lesson_progress(user_id=user_id, lesson_id=lesson.id)
        if progress is None:
            progress = UserLessonProgress(
                user_id=user_id,
                lesson_id=lesson.id,
                status=payload.status,
                started_at=now,
                completed_at=now if payload.status == "COMPLETED" else None,
                last_accessed_at=now,
            )
            self._db.add(progress)
        else:
            # Never downgrade COMPLETED back to IN_PROGRESS on routine visits.
            if progress.status != "COMPLETED" or payload.status == "COMPLETED":
                progress.status = payload.status
            if payload.status == "COMPLETED" and progress.completed_at is None:
                progress.completed_at = now
            progress.last_accessed_at = now

        streak = await self._touch_learning_streak(user_id=user_id)
        await self._db.commit()
        await self._db.refresh(progress)
        await self._db.refresh(streak)

        return LessonProgressResponse(
            lesson_id=lesson.id,
            lesson_slug=lesson.slug,
            status=progress.status,  # type: ignore[arg-type]
            started_at=progress.started_at,
            completed_at=progress.completed_at,
            last_accessed_at=progress.last_accessed_at,
            current_streak_days=streak.current_streak_days,
            longest_streak_days=streak.longest_streak_days,
        )

    async def get_module_quiz(
        self,
        *,
        module_slug: str,
        assessment_type: AssessmentTypeValue,
        user_id: uuid.UUID | None,
    ) -> ModuleQuizResponse:
        module = await self._repo.get_module_by_slug(module_slug)
        if module is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Module not found.",
            )

        courses = await self._repo.list_courses()
        course_slug = next(
            (c.slug for c in courses if any(m.id == module.id for m in c.modules)),
            "",
        )

        questions = await self._repo.list_quiz_questions(
            module_id=module.id,
            assessment_type=assessment_type,
        )
        recent: list[QuizAttemptSummaryResponse] = []
        if user_id is not None:
            attempts = await self._repo.list_quiz_attempts_for_user(
                user_id=user_id,
                module_id=module.id,
                assessment_type=assessment_type,
            )
            recent = [
                QuizAttemptSummaryResponse(
                    id=att.id,
                    module_id=att.module_id,
                    module_slug=module.slug,
                    module_title=module.title,
                    assessment_type=att.assessment_type,  # type: ignore[arg-type]
                    total_questions=att.total_questions,
                    correct_answers=att.correct_answers,
                    score_percent=att.score_percent,
                    passed=att.passed,
                    submitted_at=att.submitted_at,
                )
                for att in attempts[:10]
            ]

        # Strictly omit correct_option_key and explanation from GET quiz response.
        return ModuleQuizResponse(
            module_id=module.id,
            module_slug=module.slug,
            module_title=module.title,
            course_slug=course_slug,
            assessment_type=assessment_type,
            pass_percentage=module.pass_percentage,
            questions=[
                QuizQuestionPublicResponse(
                    id=q.id,
                    order_index=q.order_index,
                    question_type=q.question_type,  # type: ignore[arg-type]
                    scenario_context=q.scenario_context,
                    prompt=q.prompt,
                    options=[QuizOptionSchema(**opt) for opt in json.loads(q.options_json)],
                )
                for q in questions
            ],
            recent_attempts=recent,
        )

    async def submit_module_quiz(
        self,
        *,
        user_id: uuid.UUID,
        module_slug: str,
        payload: SubmitModuleQuizRequest,
    ) -> QuizSubmissionResultResponse:
        module = await self._repo.get_module_by_slug(module_slug)
        if module is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Module not found.",
            )

        questions = await self._repo.list_quiz_questions(
            module_id=module.id,
            assessment_type=payload.assessment_type,
        )
        if not questions:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No questions configured for this assessment.",
            )

        answer_by_qid: dict[uuid.UUID, str] = {}
        for ans in payload.answers:
            answer_by_qid[ans.question_id] = ans.selected_key.strip().upper()

        expected_qids = {q.id for q in questions}
        if set(answer_by_qid.keys()) != expected_qids:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Please answer every question in this assessment before submitting.",
            )

        feedback: list[GradedQuestionFeedback] = []
        correct_count = 0
        for q in questions:
            selected = answer_by_qid[q.id]
            correct_key = q.correct_option_key.upper()
            is_correct = selected == correct_key
            if is_correct:
                correct_count += 1
            feedback.append(
                GradedQuestionFeedback(
                    question_id=q.id,
                    prompt=q.prompt,
                    selected_key=selected,
                    correct_key=correct_key,
                    is_correct=is_correct,
                    explanation=q.explanation,
                )
            )

        total_q = len(questions)
        score_percent = _compute_percent(correct_count, total_q)
        passed = score_percent >= module.pass_percentage

        attempt = UserQuizAttempt(
            user_id=user_id,
            module_id=module.id,
            assessment_type=payload.assessment_type,
            total_questions=total_q,
            correct_answers=correct_count,
            score_percent=score_percent,
            passed=passed,
            answers_json=json.dumps({str(k): v for k, v in answer_by_qid.items()}),
            submitted_at=utc_now(),
        )
        self._db.add(attempt)
        streak = await self._touch_learning_streak(user_id=user_id)
        await self._db.commit()
        await self._db.refresh(attempt)
        await self._db.refresh(streak)

        return QuizSubmissionResultResponse(
            attempt=QuizAttemptSummaryResponse(
                id=attempt.id,
                module_id=module.id,
                module_slug=module.slug,
                module_title=module.title,
                assessment_type=attempt.assessment_type,  # type: ignore[arg-type]
                total_questions=attempt.total_questions,
                correct_answers=attempt.correct_answers,
                score_percent=attempt.score_percent,
                passed=attempt.passed,
                submitted_at=attempt.submitted_at,
            ),
            pass_percentage=module.pass_percentage,
            current_streak_days=streak.current_streak_days,
            feedback=feedback,
        )

    async def get_progress_dashboard(
        self,
        *,
        user_id: uuid.UUID,
    ) -> LearningProgressDashboardResponse:
        courses = await self._repo.list_courses()
        progress_rows = await self._repo.list_lesson_progress_for_user(user_id=user_id)
        progress_map = {row.lesson_id: row.status for row in progress_rows}
        attempts = await self._repo.list_quiz_attempts_for_user(user_id=user_id)
        streak = await self._repo.get_streak_for_user(user_id=user_id)

        total_lessons = 0
        completed_lessons = 0
        in_progress_lessons = 0
        levels: list[LevelProgressSummary] = []

        for course in courses:
            c_total, c_done, c_prog, c_pct, c_status = self._course_stats(course, progress_map)
            total_lessons += c_total
            completed_lessons += c_done
            in_progress_lessons += c_prog
            levels.append(
                LevelProgressSummary(
                    course_slug=course.slug,
                    title=course.title,
                    level=course.level,  # type: ignore[arg-type]
                    total_lessons=c_total,
                    completed_lessons=c_done,
                    in_progress_lessons=c_prog,
                    completion_percent=c_pct,
                    status=c_status,
                )
            )

        passed_keys = {(a.module_id, a.assessment_type) for a in attempts if a.passed}

        return LearningProgressDashboardResponse(
            total_lessons=total_lessons,
            completed_lessons=completed_lessons,
            in_progress_lessons=in_progress_lessons,
            overall_completion_percent=_compute_percent(completed_lessons, total_lessons),
            current_streak_days=streak.current_streak_days if streak else 0,
            longest_streak_days=streak.longest_streak_days if streak else 0,
            last_activity_date=streak.last_activity_date if streak else None,
            total_quiz_attempts=len(attempts),
            passed_assessments_count=len(passed_keys),
            levels=levels,
            recent_attempts=[
                QuizAttemptSummaryResponse(
                    id=att.id,
                    module_id=att.module_id,
                    module_slug=att.module.slug if att.module else "",
                    module_title=att.module.title if att.module else "Module",
                    assessment_type=att.assessment_type,  # type: ignore[arg-type]
                    total_questions=att.total_questions,
                    correct_answers=att.correct_answers,
                    score_percent=att.score_percent,
                    passed=att.passed,
                    submitted_at=att.submitted_at,
                )
                for att in attempts[:15]
            ],
        )

    async def list_glossary(
        self,
        *,
        query: str | None = None,
        category: str | None = None,
    ) -> GlossaryListResponse:
        entries = await self._repo.search_glossary(query=query, category=category)
        categories = await self._repo.list_glossary_categories()
        return GlossaryListResponse(
            total=len(entries),
            categories=categories,
            entries=[
                GlossaryEntryResponse(
                    id=entry.id,
                    slug=entry.slug,
                    term=entry.term,
                    category=entry.category,
                    simple_definition=entry.simple_definition,
                    detailed_explanation=entry.detailed_explanation,
                    practical_example=entry.practical_example,
                    related_terms=list(json.loads(entry.related_terms_json)),
                )
                for entry in entries
            ],
        )
