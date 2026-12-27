from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import (
    auth,
    backtest,
    education,
    health,
    journal,
    markets,
    paper_trading,
    risk_calculator,
    users,
    watchlists,
)

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(users.router)
api_v1_router.include_router(markets.router)
api_v1_router.include_router(watchlists.router)
api_v1_router.include_router(paper_trading.router)
api_v1_router.include_router(education.router)
api_v1_router.include_router(risk_calculator.router)
api_v1_router.include_router(journal.router)
api_v1_router.include_router(backtest.router)
