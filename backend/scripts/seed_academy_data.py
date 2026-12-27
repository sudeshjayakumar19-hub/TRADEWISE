from __future__ import annotations

import asyncio
import json
import logging

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.education_content import ALL_COURSES, GLOSSARY_ENTRIES
from app.models.education import (
    EducationCourse,
    EducationLesson,
    EducationModule,
    EducationQuizQuestion,
    GlossaryEntry,
)

logger = logging.getLogger(__name__)


async def seed_academy_data(db: AsyncSession) -> dict[str, int]:
    """Idempotently seed all 3 Academy levels, modules, 36 lessons, quizzes, and glossary."""
    counts = {"courses": 0, "modules": 0, "lessons": 0, "questions": 0, "glossary": 0}

    for course_seed in ALL_COURSES:
        course = (
            await db.execute(
                select(EducationCourse).where(EducationCourse.slug == course_seed.slug)
            )
        ).scalar_one_or_none()
        if course is None:
            course = EducationCourse(
                slug=course_seed.slug,
                title=course_seed.title,
                level=course_seed.level,
                level_order=course_seed.level_order,
                summary=course_seed.summary,
                estimated_hours=course_seed.estimated_hours,
                is_published=True,
            )
            db.add(course)
            await db.flush()
            counts["courses"] += 1

        for mod_idx, mod_seed in enumerate(course_seed.modules, start=1):
            module = (
                await db.execute(
                    select(EducationModule).where(EducationModule.slug == mod_seed.slug)
                )
            ).scalar_one_or_none()
            if module is None:
                module = EducationModule(
                    course_id=course.id,
                    slug=mod_seed.slug,
                    title=mod_seed.title,
                    description=mod_seed.description,
                    order_index=mod_idx,
                    market_scope=mod_seed.market_scope,
                    pass_percentage=mod_seed.pass_percentage,
                )
                db.add(module)
                await db.flush()
                counts["modules"] += 1

            for lesson_idx, lesson_seed in enumerate(mod_seed.lessons, start=1):
                lesson = (
                    await db.execute(
                        select(EducationLesson).where(EducationLesson.slug == lesson_seed.slug)
                    )
                ).scalar_one_or_none()
                if lesson is None:
                    kc_payload = {
                        "prompt": lesson_seed.knowledge_check.prompt,
                        "options": lesson_seed.knowledge_check.options,
                        "correct_key": lesson_seed.knowledge_check.correct_key,
                        "explanation": lesson_seed.knowledge_check.explanation,
                    }
                    lesson = EducationLesson(
                        module_id=module.id,
                        slug=lesson_seed.slug,
                        title=lesson_seed.title,
                        order_index=lesson_idx,
                        estimated_minutes=lesson_seed.estimated_minutes,
                        introduction=lesson_seed.introduction,
                        definition=lesson_seed.definition,
                        explanation=lesson_seed.explanation,
                        practical_example=lesson_seed.practical_example,
                        realistic_scenario=lesson_seed.realistic_scenario,
                        visual_guide_json=(
                            json.dumps(lesson_seed.visual_guide)
                            if lesson_seed.visual_guide is not None
                            else None
                        ),
                        key_takeaways_json=json.dumps(lesson_seed.key_takeaways),
                        knowledge_check_json=json.dumps(kc_payload),
                        chart_config_json=(
                            json.dumps(lesson_seed.chart_config)
                            if lesson_seed.chart_config is not None
                            else None
                        ),
                    )
                    db.add(lesson)
                    await db.flush()
                    counts["lessons"] += 1

            existing_q_count = int(
                (
                    await db.execute(
                        select(func.count(EducationQuizQuestion.id)).where(
                            EducationQuizQuestion.module_id == module.id
                        )
                    )
                ).scalar_one()
                or 0
            )
            if existing_q_count == 0:
                for q_idx, q_seed in enumerate(mod_seed.questions, start=1):
                    db.add(
                        EducationQuizQuestion(
                            module_id=module.id,
                            assessment_type=q_seed.assessment_type,
                            question_type=q_seed.question_type,
                            order_index=q_idx,
                            prompt=q_seed.prompt,
                            scenario_context=q_seed.scenario_context,
                            options_json=json.dumps(q_seed.options),
                            correct_option_key=q_seed.correct_key,
                            explanation=q_seed.explanation,
                        )
                    )
                    counts["questions"] += 1

    for entry_seed in GLOSSARY_ENTRIES:
        existing_term = (
            await db.execute(
                select(GlossaryEntry).where(GlossaryEntry.slug == entry_seed.slug)
            )
        ).scalar_one_or_none()
        if existing_term is None:
            db.add(
                GlossaryEntry(
                    slug=entry_seed.slug,
                    term=entry_seed.term,
                    category=entry_seed.category,
                    simple_definition=entry_seed.simple_definition,
                    detailed_explanation=entry_seed.detailed_explanation,
                    practical_example=entry_seed.practical_example,
                    related_terms_json=json.dumps(entry_seed.related_terms),
                )
            )
            counts["glossary"] += 1

    if any(counts.values()):
        await db.commit()
        logger.info("Seeded Trading Academy content: %s", counts)
    return counts


async def _main() -> None:
    async with AsyncSessionLocal() as session:
        counts = await seed_academy_data(session)
        print(f"Academy seed complete: {counts}")


if __name__ == "__main__":
    asyncio.run(_main())
