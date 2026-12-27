from __future__ import annotations

import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.education import (
    EducationCourse,
    EducationLesson,
    EducationModule,
    EducationQuizQuestion,
    GlossaryEntry,
    UserLearningStreak,
    UserLessonProgress,
    UserQuizAttempt,
)
from app.models.market import Instrument


class EducationRepository:
    """Data access layer for Academy curriculum, glossary, and user-isolated progress."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def list_courses(self) -> list[EducationCourse]:
        stmt = (
            select(EducationCourse)
            .where(EducationCourse.is_published.is_(True))
            .order_by(EducationCourse.level_order.asc())
        )
        return list((await self._db.execute(stmt)).scalars().all())

    async def get_course_by_slug(self, slug: str) -> EducationCourse | None:
        stmt = select(EducationCourse).where(
            EducationCourse.slug == slug,
            EducationCourse.is_published.is_(True),
        )
        return (await self._db.execute(stmt)).scalar_one_or_none()

    async def get_module_by_slug(self, slug: str) -> EducationModule | None:
        stmt = select(EducationModule).where(EducationModule.slug == slug)
        return (await self._db.execute(stmt)).scalar_one_or_none()

    async def get_lesson_by_slug(self, slug: str) -> EducationLesson | None:
        stmt = select(EducationLesson).where(EducationLesson.slug == slug)
        return (await self._db.execute(stmt)).scalar_one_or_none()

    async def list_quiz_questions(
        self,
        *,
        module_id: uuid.UUID,
        assessment_type: str,
    ) -> list[EducationQuizQuestion]:
        stmt = (
            select(EducationQuizQuestion)
            .where(
                EducationQuizQuestion.module_id == module_id,
                EducationQuizQuestion.assessment_type == assessment_type,
            )
            .order_by(EducationQuizQuestion.order_index.asc())
        )
        return list((await self._db.execute(stmt)).scalars().all())

    async def get_instrument_by_symbol_and_market(
        self,
        *,
        symbol: str,
        market: str,
    ) -> Instrument | None:
        stmt = (
            select(Instrument)
            .where(
                Instrument.symbol == symbol.upper(),
                Instrument.market == market.upper(),
                Instrument.is_active.is_(True),
            )
            .limit(1)
        )
        return (await self._db.execute(stmt)).scalar_one_or_none()

    # --- Strictly user_id-scoped progress & attempts ---

    async def list_lesson_progress_for_user(
        self,
        *,
        user_id: uuid.UUID,
    ) -> list[UserLessonProgress]:
        stmt = select(UserLessonProgress).where(UserLessonProgress.user_id == user_id)
        return list((await self._db.execute(stmt)).scalars().all())

    async def get_lesson_progress(
        self,
        *,
        user_id: uuid.UUID,
        lesson_id: uuid.UUID,
    ) -> UserLessonProgress | None:
        stmt = select(UserLessonProgress).where(
            UserLessonProgress.user_id == user_id,
            UserLessonProgress.lesson_id == lesson_id,
        )
        return (await self._db.execute(stmt)).scalar_one_or_none()

    async def list_quiz_attempts_for_user(
        self,
        *,
        user_id: uuid.UUID,
        module_id: uuid.UUID | None = None,
        assessment_type: str | None = None,
    ) -> list[UserQuizAttempt]:
        stmt = select(UserQuizAttempt).where(UserQuizAttempt.user_id == user_id)
        if module_id is not None:
            stmt = stmt.where(UserQuizAttempt.module_id == module_id)
        if assessment_type is not None:
            stmt = stmt.where(UserQuizAttempt.assessment_type == assessment_type)
        stmt = stmt.order_by(UserQuizAttempt.submitted_at.desc())
        return list((await self._db.execute(stmt)).scalars().all())

    async def get_streak_for_user(self, *, user_id: uuid.UUID) -> UserLearningStreak | None:
        stmt = select(UserLearningStreak).where(UserLearningStreak.user_id == user_id)
        return (await self._db.execute(stmt)).scalar_one_or_none()

    # --- Glossary ---

    async def search_glossary(
        self,
        *,
        query: str | None = None,
        category: str | None = None,
    ) -> list[GlossaryEntry]:
        stmt = select(GlossaryEntry)
        if category:
            stmt = stmt.where(GlossaryEntry.category == category)
        if query:
            pattern = f"%{query.strip()}%"
            stmt = stmt.where(
                or_(
                    GlossaryEntry.term.ilike(pattern),
                    GlossaryEntry.simple_definition.ilike(pattern),
                    GlossaryEntry.detailed_explanation.ilike(pattern),
                    GlossaryEntry.category.ilike(pattern),
                )
            )
        stmt = stmt.order_by(GlossaryEntry.term.asc())
        return list((await self._db.execute(stmt)).scalars().all())

    async def list_glossary_categories(self) -> list[str]:
        stmt = select(GlossaryEntry.category).distinct().order_by(GlossaryEntry.category.asc())
        return list((await self._db.execute(stmt)).scalars().all())
