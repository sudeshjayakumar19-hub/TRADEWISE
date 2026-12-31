from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class AICitationItem(BaseModel):
    label: str
    source: str
    metric_key: str
    value: str
    as_of: datetime | None = None
    is_sample: bool = True


class AIQualityRadarDimension(BaseModel):
    dimension: str
    score_100: int = Field(ge=0, le=100)
    status: Literal["STRONG", "MODERATE", "WATCH", "INSUFFICIENT_DATA"]
    rationale: str


class AIAnomalyItem(BaseModel):
    symbol: str
    market: Literal["IN", "US"]
    anomaly_type: Literal["VOLUME_SPIKE", "PRICE_RANGE_SPIKE", "GAP_MOVE"]
    severity: Literal["MODERATE", "HIGH"]
    z_score: Decimal
    observed_date: str
    description: str
    is_sample: bool = True


class AITradingScenarioItem(BaseModel):
    stance: Literal["BULLISH", "NEUTRAL", "BEARISH"]
    title: str
    thesis: str
    reference_entry_zone: str
    reference_target_zone: str
    reference_stop_loss: str
    invalidation_condition: str
    illustrative_rr_ratio: Decimal | None = None
    uncertainty_note: str


class AIPositionSizingBridge(BaseModel):
    assumed_capital: Decimal
    risk_pct: Decimal
    entry_price: Decimal
    stop_loss_price: Decimal
    target_price: Decimal
    currency: Literal["INR", "USD"]
    suggested_whole_shares: int
    max_monetary_risk: Decimal
    risk_reward_ratio: Decimal | None = None
    disclaimer: str = (
        "Illustrative Decimal position-sizing math only — adjust to your actual capital and "
        "risk tolerance before any simulated trade."
    )


class AIStockAnalysisResponse(BaseModel):
    symbol: str
    exchange: str
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]
    company_name: str
    provider_name: str
    model_name: str
    data_mode: str
    is_sample_data: bool
    generated_at: datetime

    # Mandatory 4-tier analytical separation
    verified_facts: list[AICitationItem]
    calculated_values: list[AICitationItem]
    scenarios: list[AITradingScenarioItem]
    interpretations: list[str]

    quality_radar: list[AIQualityRadarDimension]
    anomalies: list[AIAnomalyItem]
    position_sizing_bridge: AIPositionSizingBridge | None = None
    recent_news_count: int = 0
    upcoming_events_count: int = 0
    limitations: list[str] = []
    non_advisory_disclaimer: str = (
        "Educational analytical research synthesis grounded in verified TRADEWISE records. "
        "Not personalized investment advice, SEBI/SEC registered research, or a buy/sell guarantee."
    )


class AIPeerCompareResponse(BaseModel):
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]
    symbols: list[str]
    leaders: dict[str, str]
    verified_facts: list[AICitationItem]
    interpretations: list[str]
    is_sample_data: bool
    non_advisory_disclaimer: str = (
        "Same-market peer comparison preserving strict currency isolation. Educational use only."
    )


class AIMarketOpportunityItem(BaseModel):
    symbol: str
    exchange: str
    sector: str | None
    latest_close: Decimal | None
    change_percent: Decimal | None
    roe_pct: Decimal | None
    pe_ratio: Decimal | None
    criteria_matched: list[str]
    is_sample: bool = True


class AIMarketIntelligenceResponse(BaseModel):
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]
    benchmark_symbol: str
    market_regime: Literal["TRENDING_UP", "TRENDING_DOWN", "RANGE_BOUND", "HIGH_VOLATILITY"]
    regime_explanation: str
    sector_leaders: list[str]
    sector_laggards: list[str]
    anomalies: list[AIAnomalyItem]
    news_highlights: list[str]
    quantitative_watchlist_ideas: list[AIMarketOpportunityItem]
    verified_facts: list[AICitationItem]
    is_sample_data: bool
    generated_at: datetime
    non_advisory_disclaimer: str = (
        "Quantitative screening & regime observation for educational research only — not a "
        "trade signal or guaranteed return forecast."
    )


class AIStrategyCompareRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_ids: list[uuid.UUID] = Field(min_length=2, max_length=5)


class AIStrategyCompareResponse(BaseModel):
    compared_runs_count: int
    best_return_strategy: str | None
    lowest_drawdown_strategy: str | None
    verified_facts: list[AICitationItem]
    interpretations: list[str]
    non_advisory_disclaimer: str = (
        "Historical backtest comparison reflects past simulated rules and does not guarantee "
        "future performance."
    )


class AIAcademyRecommendation(BaseModel):
    lesson_slug: str
    lesson_title: str
    reason: str


class AIPersonalCoachResponse(BaseModel):
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]
    journal_entries_reviewed: int
    paper_trades_reviewed: int
    observed_strengths: list[str]
    recurring_mistakes: list[str]
    discipline_checklist: list[str]
    recommended_lessons: list[AIAcademyRecommendation]
    verified_facts: list[AICitationItem]
    non_advisory_disclaimer: str = (
        "Personal educational review derived strictly from your own isolated paper trades and "
        "journal notes."
    )


class AIChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prompt: str = Field(min_length=2, max_length=1500)
    session_id: uuid.UUID | None = None
    context_symbol: str | None = Field(default=None, max_length=32)
    context_market: Literal["IN", "US"] | None = None


class AIMessageResponse(BaseModel):
    id: uuid.UUID
    role: Literal["USER", "ASSISTANT"]
    content: str
    citations: list[AICitationItem] = []
    data_mode: str
    created_at: datetime


class AISessionSummaryResponse(BaseModel):
    id: uuid.UUID
    title: str
    context_symbol: str | None
    context_market: Literal["IN", "US"] | None
    provider_name: str
    model_name: str
    last_message_at: datetime


class AISessionDetailResponse(AISessionSummaryResponse):
    messages: list[AIMessageResponse]


class AIChatResponse(BaseModel):
    session_id: uuid.UUID
    user_message: AIMessageResponse
    assistant_message: AIMessageResponse
    provider_name: str
    model_name: str
    used_external_llm: bool
    daily_requests_used: int
    daily_request_limit: int


class SaveAIBriefRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    brief_type: Literal[
        "STOCK_ANALYSIS",
        "PEER_COMPARE",
        "MARKET_INTEL",
        "STRATEGY_COMPARE",
        "PERSONAL_COACH",
    ]
    market: Literal["IN", "US"]
    symbol: str | None = Field(default=None, max_length=32)
    title: str = Field(min_length=3, max_length=180)
    summary: str = Field(min_length=5, max_length=5000)
    payload: dict[str, Any] = Field(default_factory=dict)


class AISavedBriefResponse(BaseModel):
    id: uuid.UUID
    brief_type: str
    market: Literal["IN", "US"]
    symbol: str | None
    title: str
    summary: str
    exported_journal_entry_id: uuid.UUID | None
    created_at: datetime


class AIStudioStatusResponse(BaseModel):
    active_provider: str
    active_model: str
    external_llm_configured: bool
    data_license_mode: str
    daily_requests_used: int
    daily_request_limit: int
