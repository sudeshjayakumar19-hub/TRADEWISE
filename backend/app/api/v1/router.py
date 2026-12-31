from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import (
    ai_research,
    alerts,
    auth,
    backtest,
    education,
    health,
    journal,
    markets,
    news,
    paper_trading,
    portfolio,
    providers,
    risk_calculator,
    stocks,
    users,
    watchlists,
    ws_markets,
)

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(users.router)
api_v1_router.include_router(markets.router)
api_v1_router.include_router(stocks.router)
api_v1_router.include_router(providers.router)
api_v1_router.include_router(ws_markets.router)
api_v1_router.include_router(watchlists.router)
api_v1_router.include_router(paper_trading.router)
api_v1_router.include_router(portfolio.router)
api_v1_router.include_router(news.router)
api_v1_router.include_router(alerts.router)
api_v1_router.include_router(ai_research.router)
api_v1_router.include_router(education.router)
api_v1_router.include_router(risk_calculator.router)
api_v1_router.include_router(journal.router)
api_v1_router.include_router(backtest.router)
