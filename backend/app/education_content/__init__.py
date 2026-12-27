"""Structured 3-level Trading Academy curriculum and glossary content."""

from app.education_content.advanced import ADVANCED_COURSE
from app.education_content.beginner import BEGINNER_COURSE
from app.education_content.glossary import GLOSSARY_ENTRIES
from app.education_content.intermediate import INTERMEDIATE_COURSE
from app.education_content.types import (
    CourseSeed,
    GlossarySeed,
    KnowledgeCheckSeed,
    LessonSeed,
    ModuleSeed,
    QuestionSeed,
)

ALL_COURSES: tuple[CourseSeed, ...] = (
    BEGINNER_COURSE,
    INTERMEDIATE_COURSE,
    ADVANCED_COURSE,
)

__all__ = [
    "ALL_COURSES",
    "ADVANCED_COURSE",
    "BEGINNER_COURSE",
    "GLOSSARY_ENTRIES",
    "INTERMEDIATE_COURSE",
    "CourseSeed",
    "GlossarySeed",
    "KnowledgeCheckSeed",
    "LessonSeed",
    "ModuleSeed",
    "QuestionSeed",
]
