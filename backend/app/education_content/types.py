from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


@dataclass(frozen=True, slots=True)
class KnowledgeCheckSeed:
    prompt: str
    options: list[dict[str, str]]
    correct_key: str
    explanation: str


@dataclass(frozen=True, slots=True)
class LessonSeed:
    slug: str
    title: str
    estimated_minutes: int
    introduction: str
    definition: str
    explanation: str
    practical_example: str
    realistic_scenario: str
    key_takeaways: list[str]
    knowledge_check: KnowledgeCheckSeed
    visual_guide: dict[str, Any] | None = None
    chart_config: dict[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class QuestionSeed:
    assessment_type: Literal["MODULE_QUIZ", "FINAL_ASSESSMENT"]
    question_type: Literal["MULTIPLE_CHOICE", "SCENARIO"]
    prompt: str
    options: list[dict[str, str]]
    correct_key: str
    explanation: str
    scenario_context: str | None = None


@dataclass(frozen=True, slots=True)
class ModuleSeed:
    slug: str
    title: str
    description: str
    market_scope: Literal["GLOBAL", "IN", "US"]
    pass_percentage: int
    lessons: list[LessonSeed]
    questions: list[QuestionSeed] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class CourseSeed:
    slug: str
    title: str
    level: Literal["BEGINNER", "INTERMEDIATE", "ADVANCED"]
    level_order: int
    summary: str
    estimated_hours: int
    modules: list[ModuleSeed]


@dataclass(frozen=True, slots=True)
class GlossarySeed:
    slug: str
    term: str
    category: str
    simple_definition: str
    detailed_explanation: str
    practical_example: str
    related_terms: list[str]
