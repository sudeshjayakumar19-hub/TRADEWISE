from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import (
    AuthContext,
    get_current_auth,
    get_education_service,
    get_optional_auth_context,
    require_csrf,
)
from app.schemas.education import (
    AssessmentTypeValue,
    CourseDetailResponse,
    CourseSummaryResponse,
    GlossaryListResponse,
    KnowledgeCheckFeedbackResponse,
    KnowledgeCheckSubmitRequest,
    LearningProgressDashboardResponse,
    LessonDetailResponse,
    LessonProgressResponse,
    ModuleQuizResponse,
    QuizSubmissionResultResponse,
    SubmitModuleQuizRequest,
    UpdateLessonProgressRequest,
)
from app.services.education_service import EducationService

router = APIRouter(prefix="/academy", tags=["Trading Academy"])


@router.get(
    "/courses",
    response_model=list[CourseSummaryResponse],
    summary="List Trading Academy levels (Beginner, Intermediate, Advanced) with progress",
)
async def list_courses(
    service: Annotated[EducationService, Depends(get_education_service)],
    optional_auth: Annotated[AuthContext | None, Depends(get_optional_auth_context)],
) -> list[CourseSummaryResponse]:
    return await service.list_courses(user_id=optional_auth.user.id if optional_auth else None)


@router.get(
    "/courses/{course_slug}",
    response_model=CourseDetailResponse,
    summary="Get modules, lessons, and user progress for a specific learning level",
)
async def get_course_detail(
    course_slug: str,
    service: Annotated[EducationService, Depends(get_education_service)],
    optional_auth: Annotated[AuthContext | None, Depends(get_optional_auth_context)],
) -> CourseDetailResponse:
    return await service.get_course_detail(
        course_slug=course_slug,
        user_id=optional_auth.user.id if optional_auth else None,
    )


@router.get(
    "/lessons/{lesson_slug}",
    response_model=LessonDetailResponse,
    summary="Read a structured interactive lesson (with optional historical sample chart lab)",
)
async def get_lesson_detail(
    lesson_slug: str,
    service: Annotated[EducationService, Depends(get_education_service)],
    optional_auth: Annotated[AuthContext | None, Depends(get_optional_auth_context)],
) -> LessonDetailResponse:
    return await service.get_lesson_detail(
        lesson_slug=lesson_slug,
        user_id=optional_auth.user.id if optional_auth else None,
    )


@router.post(
    "/lessons/{lesson_slug}/check",
    response_model=KnowledgeCheckFeedbackResponse,
    summary="Submit an answer to a lesson's short knowledge check for immediate explanation",
)
async def check_lesson_knowledge(
    lesson_slug: str,
    payload: KnowledgeCheckSubmitRequest,
    service: Annotated[EducationService, Depends(get_education_service)],
) -> KnowledgeCheckFeedbackResponse:
    return await service.check_lesson_knowledge(lesson_slug=lesson_slug, payload=payload)


@router.post(
    "/lessons/{lesson_slug}/progress",
    response_model=LessonProgressResponse,
    summary="Persist user-specific lesson status (IN_PROGRESS or COMPLETED) and update streak",
)
async def update_lesson_progress(
    lesson_slug: str,
    payload: UpdateLessonProgressRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[EducationService, Depends(get_education_service)],
) -> LessonProgressResponse:
    return await service.update_lesson_progress(
        user_id=auth_context.user.id,
        lesson_slug=lesson_slug,
        payload=payload,
    )


@router.get(
    "/modules/{module_slug}/quiz",
    response_model=ModuleQuizResponse,
    summary="Fetch module quiz or final assessment questions (answers never revealed beforehand)",
)
async def get_module_quiz(
    module_slug: str,
    service: Annotated[EducationService, Depends(get_education_service)],
    optional_auth: Annotated[AuthContext | None, Depends(get_optional_auth_context)],
    assessment_type: Annotated[AssessmentTypeValue, Query()] = "MODULE_QUIZ",
) -> ModuleQuizResponse:
    return await service.get_module_quiz(
        module_slug=module_slug,
        assessment_type=assessment_type,
        user_id=optional_auth.user.id if optional_auth else None,
    )


@router.post(
    "/modules/{module_slug}/quiz/submit",
    response_model=QuizSubmissionResultResponse,
    summary="Grade module quiz or final assessment server-side and record user attempt history",
)
async def submit_module_quiz(
    module_slug: str,
    payload: SubmitModuleQuizRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[EducationService, Depends(get_education_service)],
) -> QuizSubmissionResultResponse:
    return await service.submit_module_quiz(
        user_id=auth_context.user.id,
        module_slug=module_slug,
        payload=payload,
    )


@router.get(
    "/progress",
    response_model=LearningProgressDashboardResponse,
    summary="Retrieve authenticated user's isolated learning progress, streak, and attempt history",
)
async def get_my_learning_progress(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[EducationService, Depends(get_education_service)],
) -> LearningProgressDashboardResponse:
    return await service.get_progress_dashboard(user_id=auth_context.user.id)


@router.get(
    "/glossary",
    response_model=GlossaryListResponse,
    summary="Search and filter educational trading glossary entries",
)
async def list_glossary(
    service: Annotated[EducationService, Depends(get_education_service)],
    q: Annotated[str | None, Query(max_length=80)] = None,
    category: Annotated[str | None, Query(max_length=64)] = None,
) -> GlossaryListResponse:
    return await service.list_glossary(query=q, category=category)
