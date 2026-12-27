from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

CourseLevelValue = Literal["BEGINNER", "INTERMEDIATE", "ADVANCED"]
LessonProgressStatus = Literal["NOT_STARTED", "IN_PROGRESS", "COMPLETED"]
AssessmentTypeValue = Literal["MODULE_QUIZ", "FINAL_ASSESSMENT"]
QuestionTypeValue = Literal["MULTIPLE_CHOICE", "SCENARIO"]


class QuizOptionSchema(BaseModel):
    key: str
    label: str


class KnowledgeCheckPublicSchema(BaseModel):
    """Short inline knowledge check — omits correct_key and explanation prior to submission."""

    prompt: str
    options: list[QuizOptionSchema]


class KnowledgeCheckSubmitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    selected_key: str = Field(min_length=1, max_length=8)


class KnowledgeCheckFeedbackResponse(BaseModel):
    is_correct: bool
    selected_key: str
    correct_key: str
    explanation: str


class LessonChartConfigSchema(BaseModel):
    symbol: str
    market: Literal["IN", "US"]
    instrument_id: uuid.UUID | None = None
    indicators: list[str]
    focus_caption: str


class LessonSummaryResponse(BaseModel):
    id: uuid.UUID
    slug: str
    title: str
    order_index: int
    estimated_minutes: int
    has_interactive_chart: bool
    status: LessonProgressStatus = "NOT_STARTED"


class ModuleSummaryResponse(BaseModel):
    id: uuid.UUID
    slug: str
    title: str
    description: str
    order_index: int
    market_scope: str
    pass_percentage: int
    lesson_count: int
    completed_lessons: int
    module_quiz_question_count: int
    final_assessment_question_count: int
    module_quiz_best_score: int | None = None
    final_assessment_best_score: int | None = None
    lessons: list[LessonSummaryResponse]


class CourseSummaryResponse(BaseModel):
    id: uuid.UUID
    slug: str
    title: str
    level: CourseLevelValue
    level_order: int
    summary: str
    estimated_hours: int
    module_count: int
    lesson_count: int
    completed_lessons: int
    in_progress_lessons: int
    completion_percent: int
    level_status: LessonProgressStatus


class CourseDetailResponse(CourseSummaryResponse):
    modules: list[ModuleSummaryResponse]


class LessonDetailResponse(BaseModel):
    id: uuid.UUID
    slug: str
    title: str
    order_index: int
    estimated_minutes: int
    course_slug: str
    course_title: str
    course_level: CourseLevelValue
    module_slug: str
    module_title: str
    introduction: str
    definition: str
    explanation: str
    practical_example: str
    realistic_scenario: str
    visual_guide: dict[str, Any] | None = None
    key_takeaways: list[str]
    knowledge_check: KnowledgeCheckPublicSchema
    chart_config: LessonChartConfigSchema | None = None
    status: LessonProgressStatus = "NOT_STARTED"
    prev_lesson_slug: str | None = None
    next_lesson_slug: str | None = None


class UpdateLessonProgressRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["IN_PROGRESS", "COMPLETED"]


class LessonProgressResponse(BaseModel):
    lesson_id: uuid.UUID
    lesson_slug: str
    status: LessonProgressStatus
    started_at: datetime
    completed_at: datetime | None
    last_accessed_at: datetime
    current_streak_days: int
    longest_streak_days: int


class QuizQuestionPublicResponse(BaseModel):
    """Public quiz question — strictly omits correct_option_key and explanation prior to grading."""

    id: uuid.UUID
    order_index: int
    question_type: QuestionTypeValue
    scenario_context: str | None = None
    prompt: str
    options: list[QuizOptionSchema]


class QuizAttemptSummaryResponse(BaseModel):
    id: uuid.UUID
    module_id: uuid.UUID
    module_slug: str
    module_title: str
    assessment_type: AssessmentTypeValue
    total_questions: int
    correct_answers: int
    score_percent: int
    passed: bool
    submitted_at: datetime


class ModuleQuizResponse(BaseModel):
    module_id: uuid.UUID
    module_slug: str
    module_title: str
    course_slug: str
    assessment_type: AssessmentTypeValue
    pass_percentage: int
    questions: list[QuizQuestionPublicResponse]
    recent_attempts: list[QuizAttemptSummaryResponse]


class QuizAnswerInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: uuid.UUID
    selected_key: str = Field(min_length=1, max_length=8)


class SubmitModuleQuizRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assessment_type: AssessmentTypeValue
    answers: list[QuizAnswerInput] = Field(min_length=1)


class GradedQuestionFeedback(BaseModel):
    question_id: uuid.UUID
    prompt: str
    selected_key: str
    correct_key: str
    is_correct: bool
    explanation: str


class QuizSubmissionResultResponse(BaseModel):
    attempt: QuizAttemptSummaryResponse
    pass_percentage: int
    current_streak_days: int
    feedback: list[GradedQuestionFeedback]


class LevelProgressSummary(BaseModel):
    course_slug: str
    title: str
    level: CourseLevelValue
    total_lessons: int
    completed_lessons: int
    in_progress_lessons: int
    completion_percent: int
    status: LessonProgressStatus


class LearningProgressDashboardResponse(BaseModel):
    total_lessons: int
    completed_lessons: int
    in_progress_lessons: int
    overall_completion_percent: int
    current_streak_days: int
    longest_streak_days: int
    last_activity_date: date | None
    total_quiz_attempts: int
    passed_assessments_count: int
    levels: list[LevelProgressSummary]
    recent_attempts: list[QuizAttemptSummaryResponse]


class GlossaryEntryResponse(BaseModel):
    id: uuid.UUID
    slug: str
    term: str
    category: str
    simple_definition: str
    detailed_explanation: str
    practical_example: str
    related_terms: list[str]


class GlossaryListResponse(BaseModel):
    total: int
    categories: list[str]
    entries: list[GlossaryEntryResponse]
