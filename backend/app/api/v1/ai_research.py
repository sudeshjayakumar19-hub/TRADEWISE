from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import AuthContext, get_ai_research_service, get_current_auth, require_csrf
from app.schemas.ai_research import (
    AIChatRequest,
    AIChatResponse,
    AIMarketIntelligenceResponse,
    AIPeerCompareResponse,
    AIPersonalCoachResponse,
    AISavedBriefResponse,
    AISessionDetailResponse,
    AISessionSummaryResponse,
    AIStockAnalysisResponse,
    AIStrategyCompareRequest,
    AIStrategyCompareResponse,
    AIStudioStatusResponse,
    SaveAIBriefRequest,
)
from app.services.ai_research_service import AIResearchStudioService

router = APIRouter(prefix="/ai", tags=["AI Research Studio & Trading Companion"])


@router.get(
    "/status",
    response_model=AIStudioStatusResponse,
    summary="Get active AI Research Studio provider status and per-user daily quota",
)
async def get_ai_status(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[AIResearchStudioService, Depends(get_ai_research_service)],
) -> AIStudioStatusResponse:
    return await service.get_status(user_id=auth_context.user.id)


@router.get(
    "/stocks/compare",
    response_model=AIPeerCompareResponse,
    summary="Grounded same-market AI peer comparison (2-4 equities)",
)
async def compare_stocks_ai(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[AIResearchStudioService, Depends(get_ai_research_service)],
    symbols: Annotated[str, Query(min_length=3, max_length=120)],
    market: Annotated[str, Query(max_length=8)] = "IN",
) -> AIPeerCompareResponse:
    sym_list = [s.strip().upper() for s in symbols.split(",") if s.strip()]
    if len(sym_list) < 2 or len(sym_list) > 4:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Provide 2 to 4 comma-separated stock symbols in the same market.",
        )
    return await service.compare_stocks(
        symbols=sym_list,
        market=market,
        acting_user_email=auth_context.user.email,
    )


@router.get(
    "/stocks/{symbol}/analysis",
    response_model=AIStockAnalysisResponse,
    summary="Grounded AI stock analysis with facts, radar, anomalies, scenarios & sizing bridge",
)
async def analyze_stock_ai(
    symbol: str,
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[AIResearchStudioService, Depends(get_ai_research_service)],
    market: Annotated[str | None, Query(max_length=8)] = None,
) -> AIStockAnalysisResponse:
    return await service.analyze_stock(
        symbol=symbol,
        market=market,
        user_id=auth_context.user.id,
        acting_user_email=auth_context.user.email,
    )


@router.get(
    "/markets/{market}/intelligence",
    response_model=AIMarketIntelligenceResponse,
    summary="Market trend, regime classification, anomalies & quantitative screening",
)
async def get_market_intelligence(
    market: str,
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[AIResearchStudioService, Depends(get_ai_research_service)],
) -> AIMarketIntelligenceResponse:
    return await service.get_market_intelligence(
        market=market,
        acting_user_email=auth_context.user.email,
    )


@router.post(
    "/strategies/compare",
    response_model=AIStrategyCompareResponse,
    summary="Synthesize comparison of user's own saved historical backtest runs",
)
async def compare_strategies_ai(
    payload: AIStrategyCompareRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[AIResearchStudioService, Depends(get_ai_research_service)],
) -> AIStrategyCompareResponse:
    return await service.compare_strategies(
        run_ids=payload.run_ids,
        user_id=auth_context.user.id,
    )


@router.get(
    "/coach/review",
    response_model=AIPersonalCoachResponse,
    summary="Personal Trading Companion reviewing user's own journal, paper trades & Academy path",
)
async def get_personal_coach_review(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[AIResearchStudioService, Depends(get_ai_research_service)],
    market: Annotated[str, Query(max_length=8)] = "IN",
) -> AIPersonalCoachResponse:
    return await service.review_personal_trading(
        user_id=auth_context.user.id,
        market=market,
    )


@router.get(
    "/sessions",
    response_model=list[AISessionSummaryResponse],
    summary="List authenticated user's persisted AI research sessions",
)
async def list_ai_sessions(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[AIResearchStudioService, Depends(get_ai_research_service)],
) -> list[AISessionSummaryResponse]:
    return await service.list_sessions(user_id=auth_context.user.id)


@router.get(
    "/sessions/{session_id}",
    response_model=AISessionDetailResponse,
    summary="Get messages and citations for a persisted user AI research session",
)
async def get_ai_session_detail(
    session_id: uuid.UUID,
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[AIResearchStudioService, Depends(get_ai_research_service)],
) -> AISessionDetailResponse:
    return await service.get_session_detail(
        session_id=session_id,
        user_id=auth_context.user.id,
    )


@router.post(
    "/chat",
    response_model=AIChatResponse,
    summary="Ask the grounded AI Research Companion with citations, guardrails & daily quota",
)
async def chat_with_companion(
    payload: AIChatRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[AIResearchStudioService, Depends(get_ai_research_service)],
) -> AIChatResponse:
    return await service.ask_companion(
        payload=payload,
        user_id=auth_context.user.id,
        acting_user_email=auth_context.user.email,
    )


@router.get(
    "/briefs",
    response_model=list[AISavedBriefResponse],
    summary="List user's saved AI research briefs",
)
async def list_saved_briefs(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[AIResearchStudioService, Depends(get_ai_research_service)],
) -> list[AISavedBriefResponse]:
    return await service.list_saved_briefs(user_id=auth_context.user.id)


@router.post(
    "/briefs",
    response_model=AISavedBriefResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Save a grounded AI research brief",
)
async def save_ai_brief(
    payload: SaveAIBriefRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[AIResearchStudioService, Depends(get_ai_research_service)],
) -> AISavedBriefResponse:
    return await service.save_brief(user_id=auth_context.user.id, payload=payload)


@router.delete(
    "/briefs/{brief_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a saved AI research brief",
)
async def delete_ai_brief(
    brief_id: uuid.UUID,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[AIResearchStudioService, Depends(get_ai_research_service)],
) -> None:
    await service.delete_saved_brief(brief_id=brief_id, user_id=auth_context.user.id)


@router.post(
    "/briefs/{brief_id}/export-journal",
    response_model=AISavedBriefResponse,
    summary="Export a saved AI brief into user's Trading Journal as a manual research note",
)
async def export_brief_to_journal(
    brief_id: uuid.UUID,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[AIResearchStudioService, Depends(get_ai_research_service)],
) -> AISavedBriefResponse:
    return await service.export_brief_to_journal(
        brief_id=brief_id,
        user_id=auth_context.user.id,
    )
