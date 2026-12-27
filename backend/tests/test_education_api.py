from __future__ import annotations

import json
import uuid

from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.api.deps import get_db
from app.main import create_app
from app.models.education import EducationLesson, EducationQuizQuestion
from scripts.seed_academy_data import seed_academy_data
from scripts.seed_sample_data import seed_sample_market_data
from tests.conftest import csrf_headers


async def _make_client(test_engine: AsyncEngine) -> AsyncClient:
    session_factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    app = create_app()

    async def _override_get_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://localhost:5173")


async def _register_and_login(
    client: AsyncClient,
    *,
    email: str,
    full_name: str,
    password: str = "AcademyPass123",
) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": full_name, "password": password},
    )
    assert reg.status_code == 201, reg.text
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200, login.text


async def test_academy_seed_courses_lessons_and_chart_resolution(
    test_engine: AsyncEngine,
    db_session: AsyncSession,
) -> None:
    await seed_sample_market_data(db_session)
    first_counts = await seed_academy_data(db_session)
    assert first_counts["courses"] == 3
    assert first_counts["modules"] == 9
    assert first_counts["lessons"] == 36
    assert first_counts["questions"] >= 27
    assert first_counts["glossary"] >= 20

    # Idempotency check
    second_counts = await seed_academy_data(db_session)
    assert all(v == 0 for v in second_counts.values())

    async with await _make_client(test_engine) as client:
        courses_res = await client.get("/api/v1/academy/courses")
        assert courses_res.status_code == 200
        courses = courses_res.json()
        assert len(courses) == 3
        assert [c["level"] for c in courses] == ["BEGINNER", "INTERMEDIATE", "ADVANCED"]
        assert [c["lesson_count"] for c in courses] == [12, 13, 11]

        # Inspect Level 1 course detail using slug returned by API
        beg_slug = courses[0]["slug"]
        beg_res = await client.get(f"/api/v1/academy/courses/{beg_slug}")
        assert beg_res.status_code == 200
        beg = beg_res.json()
        assert len(beg["modules"]) == 3
        assert sum(m["lesson_count"] for m in beg["modules"]) == 12

        # Inspect interactive chart lesson and confirm no answer leakage before submit
        lesson_res = await client.get("/api/v1/academy/lessons/candlestick-basics")
        assert lesson_res.status_code == 200
        lesson = lesson_res.json()
        assert lesson["title"] == "Candlestick Basics"
        assert lesson["introduction"]
        assert lesson["definition"]
        assert lesson["explanation"]
        assert lesson["practical_example"]
        assert lesson["realistic_scenario"]
        assert len(lesson["key_takeaways"]) >= 3
        assert lesson["chart_config"] is not None
        assert lesson["chart_config"]["symbol"] == "RELIANCE"
        assert lesson["chart_config"]["instrument_id"] is not None
        # Ensure answers/explanations are NOT leaked in knowledge_check before submission
        assert "correct_key" not in lesson["knowledge_check"]
        assert "explanation" not in lesson["knowledge_check"]

        # Verify knowledge check submission evaluates right vs wrong answers
        db_lesson = (
            await db_session.execute(
                select(EducationLesson).where(EducationLesson.slug == "candlestick-basics")
            )
        ).scalar_one()
        kc_data = json.loads(db_lesson.knowledge_check_json)
        correct_key = kc_data["correct_key"]
        wrong_key = next(opt["key"] for opt in kc_data["options"] if opt["key"] != correct_key)

        wrong_res = await client.post(
            "/api/v1/academy/lessons/candlestick-basics/check",
            json={"selected_key": wrong_key},
        )
        assert wrong_res.status_code == 200
        assert wrong_res.json()["is_correct"] is False
        assert wrong_res.json()["correct_key"] == correct_key
        assert wrong_res.json()["explanation"]

        right_res = await client.post(
            "/api/v1/academy/lessons/candlestick-basics/check",
            json={"selected_key": correct_key},
        )
        assert right_res.status_code == 200
        assert right_res.json()["is_correct"] is True


async def test_quiz_no_answer_leak_scoring_progress_streaks_and_user_isolation(
    test_engine: AsyncEngine,
    db_session: AsyncSession,
) -> None:
    await seed_sample_market_data(db_session)
    await seed_academy_data(db_session)

    async with (
        await _make_client(test_engine) as user_a,
        await _make_client(test_engine) as user_b,
    ):
        # Unauthenticated progress & submission blocked
        assert (await user_a.get("/api/v1/academy/progress")).status_code == 401
        assert (
            await user_a.post(
                "/api/v1/academy/lessons/what-is-the-stock-market/progress",
                json={"status": "COMPLETED"},
            )
        ).status_code == 401

        await _register_and_login(user_a, email="learner_a@example.com", full_name="Learner A")
        await _register_and_login(user_b, email="learner_b@example.com", full_name="Learner B")

        # User A marks one lesson IN_PROGRESS and two lessons COMPLETED
        p1 = await user_a.post(
            "/api/v1/academy/lessons/what-is-the-stock-market/progress",
            json={"status": "IN_PROGRESS"},
            headers=csrf_headers(user_a),
        )
        assert p1.status_code == 200
        assert p1.json()["status"] == "IN_PROGRESS"
        assert p1.json()["current_streak_days"] == 1

        p2 = await user_a.post(
            "/api/v1/academy/lessons/what-is-the-stock-market/progress",
            json={"status": "COMPLETED"},
            headers=csrf_headers(user_a),
        )
        assert p2.status_code == 200
        assert p2.json()["status"] == "COMPLETED"
        assert p2.json()["completed_at"] is not None

        p3 = await user_a.post(
            "/api/v1/academy/lessons/how-stock-exchanges-work/progress",
            json={"status": "COMPLETED"},
            headers=csrf_headers(user_a),
        )
        assert p3.status_code == 200

        # Fetch Level 1 first module slug dynamically
        courses_a = (await user_a.get("/api/v1/academy/courses")).json()
        level1_detail = (
            await user_a.get(f"/api/v1/academy/courses/{courses_a[0]['slug']}")
        ).json()
        first_module_slug = level1_detail["modules"][0]["slug"]

        # Fetch module quiz and verify answers are never leaked before submission
        quiz_res = await user_a.get(
            f"/api/v1/academy/modules/{first_module_slug}/quiz",
            params={"assessment_type": "MODULE_QUIZ"},
        )
        assert quiz_res.status_code == 200
        quiz = quiz_res.json()
        assert len(quiz["questions"]) >= 2
        for q in quiz["questions"]:
            assert "correct_option_key" not in q
            assert "correct_key" not in q
            assert "explanation" not in q

        # Incomplete quiz submission returns 422
        incomplete = await user_a.post(
            f"/api/v1/academy/modules/{first_module_slug}/quiz/submit",
            json={
                "assessment_type": "MODULE_QUIZ",
                "answers": [{"question_id": quiz["questions"][0]["id"], "selected_key": "a"}],
            },
            headers=csrf_headers(user_a),
        )
        assert incomplete.status_code == 422

        # Fetch true answer keys from DB to test deterministic server-side grading
        db_questions = (
            await db_session.execute(
                select(EducationQuizQuestion).where(
                    EducationQuizQuestion.id.in_([uuid.UUID(q["id"]) for q in quiz["questions"]])
                )
            )
        ).scalars().all()
        answer_map = {str(q.id): q.correct_option_key for q in db_questions}

        perfect_submit = await user_a.post(
            f"/api/v1/academy/modules/{first_module_slug}/quiz/submit",
            json={
                "assessment_type": "MODULE_QUIZ",
                "answers": [
                    {"question_id": q["id"], "selected_key": answer_map[q["id"]]}
                    for q in quiz["questions"]
                ],
            },
            headers=csrf_headers(user_a),
        )
        assert perfect_submit.status_code == 200, perfect_submit.text
        graded = perfect_submit.json()
        assert graded["attempt"]["score_percent"] == 100
        assert graded["attempt"]["passed"] is True
        assert all(item["is_correct"] and item["explanation"] for item in graded["feedback"])

        # Also test FINAL_ASSESSMENT submission with wrong answers (fail case)
        final_res = await user_a.get(
            f"/api/v1/academy/modules/{first_module_slug}/quiz",
            params={"assessment_type": "FINAL_ASSESSMENT"},
        )
        assert final_res.status_code == 200
        final_quiz = final_res.json()
        assert len(final_quiz["questions"]) >= 1
        final_db_qs = (
            await db_session.execute(
                select(EducationQuizQuestion).where(
                    EducationQuizQuestion.id.in_(
                        [uuid.UUID(q["id"]) for q in final_quiz["questions"]]
                    )
                )
            )
        ).scalars().all()
        wrong_answers = []
        for q in final_db_qs:
            opts = json.loads(q.options_json)
            wrong_k = next(o["key"] for o in opts if o["key"] != q.correct_option_key)
            wrong_answers.append({"question_id": str(q.id), "selected_key": wrong_k})

        fail_submit = await user_a.post(
            f"/api/v1/academy/modules/{first_module_slug}/quiz/submit",
            json={"assessment_type": "FINAL_ASSESSMENT", "answers": wrong_answers},
            headers=csrf_headers(user_a),
        )
        assert fail_submit.status_code == 200
        assert fail_submit.json()["attempt"]["score_percent"] == 0
        assert fail_submit.json()["attempt"]["passed"] is False

        # Verify User A's progress dashboard reflects completions, streak, and 2 quiz attempts
        prog_a = (await user_a.get("/api/v1/academy/progress")).json()
        assert prog_a["total_lessons"] == 36
        assert prog_a["completed_lessons"] == 2
        assert prog_a["overall_completion_percent"] == round((2 / 36) * 100)
        assert prog_a["current_streak_days"] == 1
        assert prog_a["total_quiz_attempts"] == 2
        assert prog_a["passed_assessments_count"] == 1
        assert len(prog_a["recent_attempts"]) == 2

        # Cross-user isolation: User B must see 0 completions, 0 attempts, and 0 streak
        prog_b = (await user_b.get("/api/v1/academy/progress")).json()
        assert prog_b["completed_lessons"] == 0
        assert prog_b["in_progress_lessons"] == 0
        assert prog_b["overall_completion_percent"] == 0
        assert prog_b["current_streak_days"] == 0
        assert prog_b["total_quiz_attempts"] == 0
        assert prog_b["recent_attempts"] == []

        quiz_b = (
            await user_b.get(
                f"/api/v1/academy/modules/{first_module_slug}/quiz",
                params={"assessment_type": "MODULE_QUIZ"},
            )
        ).json()
        assert quiz_b["recent_attempts"] == []


async def test_glossary_search_and_category_filtering(
    test_engine: AsyncEngine,
    db_session: AsyncSession,
) -> None:
    await seed_academy_data(db_session)

    async with await _make_client(test_engine) as client:
        all_res = await client.get("/api/v1/academy/glossary")
        assert all_res.status_code == 200
        all_data = all_res.json()
        assert all_data["total"] >= 20
        assert len(all_data["categories"]) >= 3

        search_res = await client.get("/api/v1/academy/glossary", params={"q": "slippage"})
        assert search_res.status_code == 200
        search_data = search_res.json()
        assert search_data["total"] >= 1
        assert any("Slippage" in entry["term"] for entry in search_data["entries"])

        cat = all_data["categories"][0]
        cat_res = await client.get("/api/v1/academy/glossary", params={"category": cat})
        assert cat_res.status_code == 200
        assert all(entry["category"] == cat for entry in cat_res.json()["entries"])
