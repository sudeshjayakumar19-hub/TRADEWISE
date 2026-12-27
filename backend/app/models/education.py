from __future__ import annotations

import uuid
from datetime import UTC, date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UTCDateTime, UUIDMixin


class EducationCourse(UUIDMixin, TimestampMixin, Base):
    """Top-level Academy learning level (Beginner, Intermediate, Advanced)."""

    __tablename__ = "education_courses"
    __table_args__ = (
        CheckConstraint(
            "level IN ('BEGINNER', 'INTERMEDIATE', 'ADVANCED')",
            name="level_valid",
        ),
        CheckConstraint("level_order >= 1", name="level_order_positive"),
        CheckConstraint("estimated_hours >= 1", name="estimated_hours_positive"),
    )

    slug: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    level: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    level_order: Mapped[int] = mapped_column(Integer, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    estimated_hours: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    is_published: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    modules: Mapped[list[EducationModule]] = relationship(
        back_populates="course",
        cascade="all, delete-orphan",
        order_by="EducationModule.order_index.asc()",
        lazy="selectin",
    )


class EducationModule(UUIDMixin, TimestampMixin, Base):
    """Cohesive topic grouping within a course level, with module quiz & final assessment."""

    __tablename__ = "education_modules"
    __table_args__ = (
        CheckConstraint("market_scope IN ('GLOBAL', 'IN', 'US')", name="market_scope_valid"),
        CheckConstraint("order_index >= 1", name="order_index_positive"),
        CheckConstraint(
            "pass_percentage >= 1 AND pass_percentage <= 100",
            name="pass_percentage_bounds",
        ),
        Index("ix_education_modules_course_order", "course_id", "order_index"),
    )

    course_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("education_courses.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    slug: Mapped[str] = mapped_column(String(96), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    market_scope: Mapped[str] = mapped_column(String(16), default="GLOBAL", nullable=False)
    pass_percentage: Mapped[int] = mapped_column(Integer, default=70, nullable=False)

    course: Mapped[EducationCourse] = relationship(back_populates="modules")
    lessons: Mapped[list[EducationLesson]] = relationship(
        back_populates="module",
        cascade="all, delete-orphan",
        order_by="EducationLesson.order_index.asc()",
        lazy="selectin",
    )
    quiz_questions: Mapped[list[EducationQuizQuestion]] = relationship(
        back_populates="module",
        cascade="all, delete-orphan",
        order_by="EducationQuizQuestion.order_index.asc()",
    )


class EducationLesson(UUIDMixin, TimestampMixin, Base):
    """Structured interactive lesson with examples, scenarios, takeaways, and optional chart lab."""

    __tablename__ = "education_lessons"
    __table_args__ = (
        CheckConstraint("order_index >= 1", name="order_index_positive"),
        CheckConstraint("estimated_minutes >= 1", name="estimated_minutes_positive"),
        Index("ix_education_lessons_module_order", "module_id", "order_index"),
    )

    module_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("education_modules.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    estimated_minutes: Mapped[int] = mapped_column(Integer, default=8, nullable=False)
    introduction: Mapped[str] = mapped_column(Text, nullable=False)
    definition: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    practical_example: Mapped[str] = mapped_column(Text, nullable=False)
    realistic_scenario: Mapped[str] = mapped_column(Text, nullable=False)
    visual_guide_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    key_takeaways_json: Mapped[str] = mapped_column(Text, nullable=False)
    knowledge_check_json: Mapped[str] = mapped_column(Text, nullable=False)
    chart_config_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    module: Mapped[EducationModule] = relationship(back_populates="lessons")


class EducationQuizQuestion(UUIDMixin, Base):
    """Multiple-choice or scenario question for module quizzes and final assessments."""

    __tablename__ = "education_quiz_questions"
    __table_args__ = (
        CheckConstraint(
            "assessment_type IN ('MODULE_QUIZ', 'FINAL_ASSESSMENT')",
            name="assessment_type_valid",
        ),
        CheckConstraint(
            "question_type IN ('MULTIPLE_CHOICE', 'SCENARIO')",
            name="question_type_valid",
        ),
        CheckConstraint("order_index >= 1", name="order_index_positive"),
        Index(
            "ix_education_quiz_module_type_order",
            "module_id",
            "assessment_type",
            "order_index",
        ),
    )

    module_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("education_modules.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    lesson_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("education_lessons.id", ondelete="SET NULL"),
        nullable=True,
    )
    assessment_type: Mapped[str] = mapped_column(String(16), nullable=False)
    question_type: Mapped[str] = mapped_column(String(24), nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    scenario_context: Mapped[str | None] = mapped_column(Text, nullable=True)
    options_json: Mapped[str] = mapped_column(Text, nullable=False)
    correct_option_key: Mapped[str] = mapped_column(String(8), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    module: Mapped[EducationModule] = relationship(back_populates="quiz_questions")


class UserLessonProgress(UUIDMixin, TimestampMixin, Base):
    """Strictly user-isolated lesson reading & completion state."""

    __tablename__ = "user_lesson_progress"
    __table_args__ = (
        CheckConstraint(
            "status IN ('NOT_STARTED', 'IN_PROGRESS', 'COMPLETED')",
            name="status_valid",
        ),
        UniqueConstraint("user_id", "lesson_id", name="uq_user_lesson_progress_user_lesson"),
        Index("ix_user_lesson_progress_user_status", "user_id", "status"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    lesson_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("education_lessons.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(16), default="IN_PROGRESS", nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    last_accessed_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )


class UserQuizAttempt(UUIDMixin, Base):
    """Strictly user-isolated quiz and final module assessment history."""

    __tablename__ = "user_quiz_attempts"
    __table_args__ = (
        CheckConstraint(
            "assessment_type IN ('MODULE_QUIZ', 'FINAL_ASSESSMENT')",
            name="assessment_type_valid",
        ),
        CheckConstraint("total_questions >= 1", name="total_questions_positive"),
        CheckConstraint(
            "correct_answers >= 0 AND correct_answers <= total_questions",
            name="correct_answers_bounds",
        ),
        CheckConstraint("score_percent >= 0 AND score_percent <= 100", name="score_bounds"),
        Index("ix_user_quiz_attempts_user_module", "user_id", "module_id", "submitted_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    module_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("education_modules.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    assessment_type: Mapped[str] = mapped_column(String(16), nullable=False)
    total_questions: Mapped[int] = mapped_column(Integer, nullable=False)
    correct_answers: Mapped[int] = mapped_column(Integer, nullable=False)
    score_percent: Mapped[int] = mapped_column(Integer, nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    answers_json: Mapped[str] = mapped_column(Text, nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
        index=True,
        nullable=False,
    )

    module: Mapped[EducationModule] = relationship(lazy="selectin", viewonly=True)


class UserLearningStreak(UUIDMixin, Base):
    """Deterministic UTC daily learning activity streak per user."""

    __tablename__ = "user_learning_streaks"
    __table_args__ = (
        CheckConstraint("current_streak_days >= 0", name="current_streak_non_negative"),
        CheckConstraint("longest_streak_days >= 0", name="longest_streak_non_negative"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    current_streak_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    longest_streak_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_activity_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )


class GlossaryEntry(UUIDMixin, TimestampMixin, Base):
    """Searchable educational trading glossary term."""

    __tablename__ = "glossary_entries"

    slug: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    term: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    simple_definition: Mapped[str] = mapped_column(Text, nullable=False)
    detailed_explanation: Mapped[str] = mapped_column(Text, nullable=False)
    practical_example: Mapped[str] = mapped_column(Text, nullable=False)
    related_terms_json: Mapped[str] = mapped_column(Text, nullable=False)
