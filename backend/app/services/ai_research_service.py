from __future__ import annotations

import json
import math
import uuid
from collections import Counter
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

import httpx
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.markets import MARKET_REGISTRY, MarketCode
from app.models.ai_research import (
    AIResearchMessage,
    AIResearchSession,
    AISavedBrief,
    AIUsageQuota,
)
from app.models.backtest import BacktestRun
from app.models.education import EducationLesson
from app.models.journal import JournalEntry
from app.models.market import MarketCandle
from app.providers.ai.llm_provider import resolve_llm_provider, sanitize_user_prompt
from app.providers.base import ProviderUnavailableError
from app.providers.rate_limiter import ProviderAuthExpiredError, ProviderCircuitOpenError
from app.providers.registry import MarketDataProviderRegistry
from app.repositories.journal_repo import JournalRepository
from app.repositories.market_repo import MarketRepository
from app.repositories.trading_repo import PaperTradingRepository
from app.schemas.ai_research import (
    AIAcademyRecommendation,
    AIAnomalyItem,
    AIChatRequest,
    AIChatResponse,
    AICitationItem,
    AIMarketIntelligenceResponse,
    AIMarketOpportunityItem,
    AIMessageResponse,
    AIPeerCompareResponse,
    AIPersonalCoachResponse,
    AIPositionSizingBridge,
    AIQualityRadarDimension,
    AISavedBriefResponse,
    AISessionDetailResponse,
    AISessionSummaryResponse,
    AIStockAnalysisResponse,
    AIStrategyCompareResponse,
    AIStudioStatusResponse,
    AITradingScenarioItem,
    SaveAIBriefRequest,
)
from app.services.news_service import NewsAndEventsService
from app.services.stock_research_service import StockResearchService
from app.services.stock_workstation_service import StockWorkstationService

_Q2 = Decimal("0.01")
_HUNDRED = Decimal("100")


def _r2(val: Decimal) -> Decimal:
    return val.quantize(_Q2, rounding=ROUND_HALF_UP)


def _detect_price_volume_anomalies(
    symbol: str,
    market: str,
    candles: list[Any],
    *,
    is_sample: bool,
) -> list[AIAnomalyItem]:
    """Deterministic 20-bar z-score detector for unusual volume spikes, range expansions & gaps."""
    if len(candles) < 15:
        return []
    window = candles[-21:-1] if len(candles) >= 21 else candles[:-1]
    latest = candles[-1]
    prev = candles[-2]
    obs_date = latest.timestamp.strftime("%Y-%m-%d")
    anomalies: list[AIAnomalyItem] = []

    # 1. Volume anomaly z-score
    vols = [float(c.volume) for c in window if c.volume is not None and c.volume > 0]
    if len(vols) >= 10 and latest.volume:
        mean_v = sum(vols) / len(vols)
        var_v = sum((v - mean_v) ** 2 for v in vols) / len(vols)
        std_v = math.sqrt(var_v)
        if std_v > 0:
            z_v = (float(latest.volume) - mean_v) / std_v
            if z_v >= 1.8:
                anomalies.append(
                    AIAnomalyItem(
                        symbol=symbol,
                        market=market,  # type: ignore[arg-type]
                        anomaly_type="VOLUME_SPIKE",
                        severity="HIGH" if z_v >= 2.5 else "MODERATE",
                        z_score=_r2(Decimal(str(z_v))),
                        observed_date=obs_date,
                        description=(
                            f"Observed volume ({latest.volume:,}) stood {z_v:.2f} standard "
                            f"deviations above the prior {len(vols)}-bar average ({int(mean_v):,})."
                        ),
                        is_sample=is_sample,
                    )
                )

    # 2. High-Low range expansion
    ranges = [
        float((c.high - c.low) / c.close * _HUNDRED)
        for c in window
        if c.close > Decimal("0")
    ]
    if len(ranges) >= 10 and latest.close > Decimal("0"):
        cur_range = float((latest.high - latest.low) / latest.close * _HUNDRED)
        mean_r = sum(ranges) / len(ranges)
        std_r = math.sqrt(sum((r - mean_r) ** 2 for r in ranges) / len(ranges))
        if std_r > 0:
            z_r = (cur_range - mean_r) / std_r
            if z_r >= 1.8:
                anomalies.append(
                    AIAnomalyItem(
                        symbol=symbol,
                        market=market,  # type: ignore[arg-type]
                        anomaly_type="PRICE_RANGE_SPIKE",
                        severity="HIGH" if z_r >= 2.5 else "MODERATE",
                        z_score=_r2(Decimal(str(z_r))),
                        observed_date=obs_date,
                        description=(
                            f"Intraday range ({cur_range:.2f}%) expanded {z_r:.2f} sigma above "
                            f"recent average range ({mean_r:.2f}%)."
                        ),
                        is_sample=is_sample,
                    )
                )

    # 3. Overnight gap move
    if prev.close > Decimal("0"):
        gap_pct = float(((latest.open - prev.close) / prev.close) * _HUNDRED)
        if abs(gap_pct) >= 2.0:
            anomalies.append(
                AIAnomalyItem(
                    symbol=symbol,
                    market=market,  # type: ignore[arg-type]
                    anomaly_type="GAP_MOVE",
                    severity="HIGH" if abs(gap_pct) >= 3.5 else "MODERATE",
                    z_score=_r2(Decimal(str(abs(gap_pct)))),
                    observed_date=obs_date,
                    description=(
                        f"Session opened with a {gap_pct:+.2f}% gap relative to prior close."
                    ),
                    is_sample=is_sample,
                )
            )
    return anomalies


class AIResearchStudioService:
    """Grounded AI Research Studio & Intelligent Trading Companion (Phase 6 M6.1-M6.6)."""

    def __init__(
        self,
        db: AsyncSession,
        app_settings: Settings,
        *,
        llm_transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._db = db
        self._settings = app_settings
        self._llm = resolve_llm_provider(app_settings, transport=llm_transport)
        self._workstation = StockWorkstationService(db=db, app_settings=app_settings)
        self._research = StockResearchService(db=db, app_settings=app_settings)
        self._news = NewsAndEventsService(db=db, app_settings=app_settings)
        self._registry = MarketDataProviderRegistry(db, app_settings)
        self._market_repo = MarketRepository(db)
        self._journal_repo = JournalRepository(db)
        self._trading_repo = PaperTradingRepository(db)

    async def _get_or_increment_quota(
        self, user_id: uuid.UUID, *, increment: bool = False
    ) -> tuple[int, int]:
        today = datetime.now(UTC).date()
        limit = max(1, int(self._settings.AI_DAILY_USER_REQUEST_LIMIT))
        stmt = select(AIUsageQuota).where(
            AIUsageQuota.user_id == user_id,
            AIUsageQuota.usage_date == today,
        )
        quota = (await self._db.execute(stmt)).scalar_one_or_none()
        if quota is None:
            quota = AIUsageQuota(user_id=user_id, usage_date=today, request_count=0)
            self._db.add(quota)
            await self._db.flush()
        if increment:
            if quota.request_count >= limit:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=(
                        f"Daily AI Research Studio request limit ({limit}) reached. "
                        "Try again after 00:00 UTC."
                    ),
                )
            quota.request_count += 1
            await self._db.flush()
        return quota.request_count, limit

    async def get_status(self, *, user_id: uuid.UUID) -> AIStudioStatusResponse:
        used, limit = await self._get_or_increment_quota(user_id, increment=False)
        await self._db.commit()
        return AIStudioStatusResponse(
            active_provider=self._llm.provider_key,
            active_model=self._llm.model_name,
            external_llm_configured=self._llm.is_external_llm,
            data_license_mode=self._settings.DATA_LICENSE_MODE,
            daily_requests_used=used,
            daily_request_limit=limit,
        )

    async def analyze_stock(
        self,
        *,
        symbol: str,
        market: str | None = None,
        user_id: uuid.UUID,
        acting_user_email: str | None = None,
    ) -> AIStockAnalysisResponse:
        """Full grounded AI stock deep-dive (M6.2 + M6.4) with 4-tier provenance separation."""
        overview = await self._workstation.get_workstation_overview(
            symbol_param=symbol,
            market=market,
            acting_user_email=acting_user_email,
        )
        fundamentals = await self._workstation.get_stock_fundamentals(
            symbol_param=overview.symbol,
            exchange=overview.exchange,
            market=overview.market,
            acting_user_email=acting_user_email,
        )
        research = await self._research.get_stock_research(
            symbol_param=overview.symbol,
            exchange=overview.exchange,
            market=overview.market,
            acting_user_email=acting_user_email,
        )
        news_res = await self._news.list_news(symbol=overview.symbol, limit=5)
        corp_events = await self._news.list_corporate_events(symbol=overview.symbol)

        # Fetch candles for anomaly detection & scenario reference bands
        market_code = MarketCode(overview.market)
        provider = self._registry.get_provider(market_code, acting_user_email=acting_user_email)
        candles = []
        try:
            series = await provider.get_candles(
                instrument_id=overview.id, interval="1d", range_code="6m"
            )
            candles = series.candles
        except (ProviderUnavailableError, ProviderCircuitOpenError, ProviderAuthExpiredError):
            candles = []

        anomalies = _detect_price_volume_anomalies(
            overview.symbol,
            overview.market,
            candles,
            is_sample=overview.provenance.is_sample,
        )

        # 1. VERIFIED FACTS (strictly attributed to platform records)
        facts: list[AICitationItem] = []
        if overview.latest_close is not None:
            facts.append(
                AICitationItem(
                    label="Latest Reference Price",
                    source=overview.provenance.provider,
                    metric_key="latest_close",
                    value=f"{overview.currency} {overview.latest_close:.2f}",
                    as_of=overview.provenance.as_of,
                    is_sample=overview.provenance.is_sample,
                )
            )
        snap = fundamentals.latest_snapshot
        period_lbl = fundamentals.reporting_period_label or "Latest FY"
        f_prov = fundamentals.provenance
        if snap is not None and f_prov is not None:
            if snap.revenue_ttm is not None:
                facts.append(
                    AICitationItem(
                        label=f"Reported Revenue ({period_lbl})",
                        source=f_prov.data_source,
                        metric_key="revenue_ttm",
                        value=f"{overview.currency} {snap.revenue_ttm:,.2f}",
                        as_of=f_prov.as_of,
                        is_sample=f_prov.is_sample,
                    )
                )
            if snap.net_income_ttm is not None:
                facts.append(
                    AICitationItem(
                        label=f"Reported Net Income ({period_lbl})",
                        source=f_prov.data_source,
                        metric_key="net_income_ttm",
                        value=f"{overview.currency} {snap.net_income_ttm:,.2f}",
                        as_of=f_prov.as_of,
                        is_sample=f_prov.is_sample,
                    )
                )
            if snap.roe_pct is not None:
                facts.append(
                    AICitationItem(
                        label="Return on Equity (ROE)",
                        source=f_prov.data_source,
                        metric_key="roe_pct",
                        value=f"{snap.roe_pct:.2f}%",
                        as_of=f_prov.as_of,
                        is_sample=f_prov.is_sample,
                    )
                )
            if snap.debt_to_equity is not None:
                facts.append(
                    AICitationItem(
                        label="Debt-to-Equity",
                        source=f_prov.data_source,
                        metric_key="debt_to_equity",
                        value=f"{snap.debt_to_equity:.2f}x",
                        as_of=f_prov.as_of,
                        is_sample=f_prov.is_sample,
                    )
                )

        # 2. CALCULATED PLATFORM VALUES (technicals, ATR, valuation multiples)
        tech = research.technical_context
        calc: list[AICitationItem] = []
        if snap and snap.pe_ratio is not None:
            calc.append(
                AICitationItem(
                    label="Derived P/E Ratio",
                    source="TRADEWISE Ratio Engine",
                    metric_key="pe_ratio",
                    value=f"{snap.pe_ratio:.2f}x",
                    as_of=overview.provenance.as_of,
                    is_sample=overview.provenance.is_sample,
                )
            )
        if tech.rsi_14 is not None:
            calc.append(
                AICitationItem(
                    label="14-Period RSI",
                    source="TRADEWISE Indicator Engine",
                    metric_key="rsi_14",
                    value=f"{tech.rsi_14:.2f} ({tech.rsi_zone})",
                    as_of=overview.provenance.as_of,
                    is_sample=overview.provenance.is_sample,
                )
            )
        if tech.atr_14 is not None:
            calc.append(
                AICitationItem(
                    label="14-Period Wilder ATR",
                    source="TRADEWISE Indicator Engine",
                    metric_key="atr_14",
                    value=f"{overview.currency} {tech.atr_14:.2f}",
                    as_of=overview.provenance.as_of,
                    is_sample=overview.provenance.is_sample,
                )
            )
        if tech.sma_20 is not None:
            calc.append(
                AICitationItem(
                    label="20-Period SMA",
                    source="TRADEWISE Indicator Engine",
                    metric_key="sma_20",
                    value=f"{overview.currency} {tech.sma_20:.2f}",
                    as_of=overview.provenance.as_of,
                    is_sample=overview.provenance.is_sample,
                )
            )

        # 3. COMPANY QUALITY RADAR (6 transparent dimensions)
        radar = self._build_quality_radar(snap=snap, tech=tech)

        # 4. SCENARIOS (Bullish / Neutral / Bearish) + Illustrative Position Sizing Bridge
        scenarios, sizing_bridge = self._build_scenarios_and_sizing(
            overview=overview,
            tech=tech,
            user_id=user_id,
        )

        # 5. INTERPRETATIONS
        interpretations: list[str] = []
        if research.strengths:
            interpretations.append(
                f"Fundamental highlights: {research.strengths[0].title} — "
                f"{research.strengths[0].detail}"
            )
        if research.risk_watchpoints:
            interpretations.append(
                f"Key risk watchpoint: {research.risk_watchpoints[0].title} — "
                f"{research.risk_watchpoints[0].detail}"
            )
        if tech.summary_notes:
            interpretations.append(f"Technical regime note: {tech.summary_notes[0]}")
        if anomalies:
            interpretations.append(
                f"Anomaly detector flagged {len(anomalies)} unusual session event(s), led by "
                f"{anomalies[0].anomaly_type.replace('_', ' ').lower()} on "
                f"{anomalies[0].observed_date}."
            )
        else:
            interpretations.append(
                "No statistically unusual volume, range, or gap anomalies detected in the latest "
                "historical session."
            )

        limitations: list[str] = []
        if overview.provenance.is_sample:
            limitations.append(
                "Market prices and fundamentals reflect TRADEWISE historical SAMPLE datasets "
                "(not live exchange quotes)."
            )
        if not self._llm.is_external_llm:
            limitations.append(
                "Running in zero-key deterministic grounded synthesis mode. Configure backend "
                "AI_PROVIDER + AI_API_KEY for optional generative LLM prose."
            )

        return AIStockAnalysisResponse(
            symbol=overview.symbol,
            exchange=overview.exchange,
            market=overview.market,
            currency=overview.currency,
            company_name=overview.name,
            provider_name=self._llm.provider_key,
            model_name=self._llm.model_name,
            data_mode=overview.provenance.data_mode,
            is_sample_data=overview.provenance.is_sample,
            generated_at=datetime.now(UTC),
            verified_facts=facts,
            calculated_values=calc,
            scenarios=scenarios,
            interpretations=interpretations,
            quality_radar=radar,
            anomalies=anomalies,
            position_sizing_bridge=sizing_bridge,
            recent_news_count=news_res.total_count,
            upcoming_events_count=len(corp_events),
            limitations=limitations,
        )

    def _build_quality_radar(self, *, snap: Any, tech: Any) -> list[AIQualityRadarDimension]:
        def _dim(
            name: str, score: int, rationale: str, available: bool = True
        ) -> AIQualityRadarDimension:
            if not available:
                return AIQualityRadarDimension(
                    dimension=name,
                    score_100=0,
                    status="INSUFFICIENT_DATA",
                    rationale=rationale,
                )
            st = "STRONG" if score >= 70 else ("MODERATE" if score >= 45 else "WATCH")
            return AIQualityRadarDimension(
                dimension=name,
                score_100=max(0, min(100, score)),
                status=st,  # type: ignore[arg-type]
                rationale=rationale,
            )

        if snap is None:
            return [
                _dim(d, 0, "No fundamental snapshot available for this instrument.", False)
                for d in ("Profitability", "Growth", "Balance Sheet", "Cash Flow", "Valuation")
            ]

        roe = float(snap.roe_pct) if snap.roe_pct is not None else None
        rev_g = (
            float(snap.revenue_growth_yoy_pct)
            if snap.revenue_growth_yoy_pct is not None
            else None
        )
        dte = float(snap.debt_to_equity) if snap.debt_to_equity is not None else None
        fcf = float(snap.free_cash_flow_ttm) if snap.free_cash_flow_ttm is not None else None
        pe = float(snap.pe_ratio) if snap.pe_ratio is not None else None
        rsi = float(tech.rsi_14) if tech.rsi_14 is not None else None

        return [
            _dim(
                "Profitability",
                int(min(95, max(20, (roe or 0) * 3.5))),
                f"ROE stands at {roe:.1f}%." if roe is not None else "ROE unavailable.",
                roe is not None,
            ),
            _dim(
                "Growth",
                int(min(95, max(15, 50 + (rev_g or 0) * 2.0))),
                f"YoY revenue growth is {rev_g:+.1f}%." if rev_g is not None else "Growth N/A.",
                rev_g is not None,
            ),
            _dim(
                "Balance Sheet",
                int(min(95, max(20, 90 - (dte or 0) * 30))),
                f"Debt-to-Equity ratio is {dte:.2f}x." if dte is not None else "Leverage N/A.",
                dte is not None,
            ),
            _dim(
                "Cash Flow",
                80 if (fcf is not None and fcf > 0) else 30,
                "Positive Free Cash Flow recorded."
                if (fcf is not None and fcf > 0)
                else "Negative or unavailable Free Cash Flow.",
                fcf is not None,
            ),
            _dim(
                "Valuation Context",
                int(min(90, max(25, 100 - (pe or 20) * 1.4))),
                f"Derived P/E multiple is {pe:.1f}x." if pe is not None else "P/E unavailable.",
                pe is not None,
            ),
            _dim(
                "Momentum Stability",
                75 if (rsi is not None and 40 <= rsi <= 65) else 50,
                f"RSI(14)={rsi:.1f} ({tech.rsi_zone})." if rsi is not None else "RSI unavailable.",
                rsi is not None,
            ),
        ]

    def _build_scenarios_and_sizing(
        self,
        *,
        overview: Any,
        tech: Any,
        user_id: uuid.UUID,
    ) -> tuple[list[AITradingScenarioItem], AIPositionSizingBridge | None]:
        _ = user_id
        price = overview.latest_close
        cur = overview.currency
        if price is None or price <= Decimal("0"):
            return [], None

        atr = (
            tech.atr_14
            if (tech.atr_14 and tech.atr_14 > Decimal("0"))
            else _r2(price * Decimal("0.025"))
        )
        stop_bull = _r2(max(Decimal("0.01"), price - atr * Decimal("1.5")))
        target_bull = _r2(price + atr * Decimal("3.0"))
        rr_bull = (
            _r2((target_bull - price) / (price - stop_bull))
            if price > stop_bull
            else Decimal("2.00")
        )
        sup_low = _r2(price - atr * Decimal("1.0"))
        res_high = _r2(price + atr * Decimal("1.2"))

        scenarios = [
            AITradingScenarioItem(
                stance="BULLISH",
                title="Trend Continuation / Support Hold Scenario",
                thesis=(
                    f"Constructive thesis assumes {overview.symbol} sustains above recent moving "
                    f"averages and respects {cur} {sup_low:.2f} support on healthy volume."
                ),
                reference_entry_zone=f"{cur} {sup_low:.2f} – {cur} {price:.2f}",
                reference_target_zone=f"{cur} {res_high:.2f} – {cur} {target_bull:.2f}",
                reference_stop_loss=f"{cur} {stop_bull:.2f} (~1.5x ATR risk reference)",
                invalidation_condition=(
                    f"Daily close below {cur} {stop_bull:.2f} invalidates the constructive "
                    "structure."
                ),
                illustrative_rr_ratio=rr_bull,
                uncertainty_note=(
                    "Historical ATR levels measure past volatility and do not guarantee future "
                    "support, resistance, or fill prices."
                ),
            ),
            AITradingScenarioItem(
                stance="NEUTRAL",
                title="Range Consolidation / Await Confirmation Scenario",
                thesis=(
                    f"Price remains inside a balanced {cur} {sup_low:.2f}–{cur} {res_high:.2f} "
                    "band while awaiting earnings, macro policy, or volume confirmation."
                ),
                reference_entry_zone="Wait for decisive close outside range",
                reference_target_zone=f"Range boundary ({cur} {res_high:.2f})",
                reference_stop_loss=f"Tight range invalidation below {cur} {sup_low:.2f}",
                invalidation_condition=(
                    "Sustained volume breakout above resistance or breakdown below support ends "
                    "consolidation."
                ),
                illustrative_rr_ratio=Decimal("1.00"),
                uncertainty_note="Range-bound markets frequently generate false breakouts.",
            ),
            AITradingScenarioItem(
                stance="BEARISH",
                title="Downside Risk / Support Breakdown Scenario",
                thesis=(
                    f"If earnings decelerate or broader {overview.market} sentiment weakens, a "
                    f"break below {cur} {stop_bull:.2f} could expose deeper drawdown."
                ),
                reference_entry_zone="Defensive posture / avoid catching falling knife (long-only)",
                reference_target_zone=(
                    f"Lower risk zone near {cur} {_r2(price - atr * Decimal('3.0')):.2f}"
                ),
                reference_stop_loss=f"Capital preservation exit below {cur} {stop_bull:.2f}",
                invalidation_condition=(
                    f"Reclaiming {cur} {res_high:.2f} with expanding volume negates the bearish "
                    "risk case."
                ),
                illustrative_rr_ratio=None,
                uncertainty_note=(
                    "Phase 1/2 paper simulator is long-only; bearish scenario serves strictly for "
                    "risk management and position reduction awareness."
                ),
            ),
        ]

        # Illustrative Decimal Position Sizing Bridge (1% risk on standard virtual capital)
        cap = Decimal("500000.00") if cur == "INR" else Decimal("25000.00")
        risk_pct = Decimal("1.00")
        max_risk = _r2(cap * (risk_pct / _HUNDRED))
        risk_per_share = price - stop_bull
        qty = int(max_risk // risk_per_share) if risk_per_share > Decimal("0") else 0
        max_affordable = int(cap // price)
        qty = min(qty, max_affordable)

        bridge = AIPositionSizingBridge(
            assumed_capital=cap,
            risk_pct=risk_pct,
            entry_price=price,
            stop_loss_price=stop_bull,
            target_price=target_bull,
            currency=cur,
            suggested_whole_shares=max(0, qty),
            max_monetary_risk=max_risk,
            risk_reward_ratio=rr_bull,
        )
        return scenarios, bridge

    async def compare_stocks(
        self,
        *,
        symbols: list[str],
        market: str,
        acting_user_email: str | None = None,
    ) -> AIPeerCompareResponse:
        comp = await self._research.compare_stocks(
            symbols=symbols,
            market=market,
            acting_user_email=acting_user_email,
        )
        leaders: dict[str, str] = {}
        facts: list[AICitationItem] = []

        valid_roe = [i for i in comp.items if i.roe_pct is not None]
        if valid_roe:
            top = max(valid_roe, key=lambda x: x.roe_pct or Decimal("-999"))
            leaders["Highest ROE"] = f"{top.symbol} ({top.roe_pct:.1f}%)"
        valid_g = [i for i in comp.items if i.revenue_growth_yoy_pct is not None]
        if valid_g:
            top = max(valid_g, key=lambda x: x.revenue_growth_yoy_pct or Decimal("-999"))
            leaders["Fastest Revenue Growth"] = f"{top.symbol} ({top.revenue_growth_yoy_pct:+.1f}%)"
        valid_pe = [i for i in comp.items if i.pe_ratio is not None and i.pe_ratio > 0]
        if valid_pe:
            low_pe = min(valid_pe, key=lambda x: x.pe_ratio or Decimal("999999"))
            leaders["Lowest P/E Multiple"] = f"{low_pe.symbol} ({low_pe.pe_ratio:.1f}x)"
        valid_dte = [i for i in comp.items if i.debt_to_equity is not None]
        if valid_dte:
            low_d = min(valid_dte, key=lambda x: x.debt_to_equity or Decimal("999999"))
            leaders["Lowest Leverage (D/E)"] = f"{low_d.symbol} ({low_d.debt_to_equity:.2f}x)"

        for item in comp.items:
            facts.append(
                AICitationItem(
                    label=f"{item.symbol} Snapshot",
                    source="TRADEWISE Peer Comparison Engine",
                    metric_key=f"peer:{item.symbol}",
                    value=(
                        f"Price {comp.currency} {item.latest_close or 'N/A'} | "
                        f"P/E {f'{item.pe_ratio:.1f}x' if item.pe_ratio else 'N/A'} | "
                        f"ROE {f'{item.roe_pct:.1f}%' if item.roe_pct else 'N/A'}"
                    ),
                    is_sample=item.is_sample,
                )
            )

        interps = [
            f"Compared {len(comp.items)} {comp.market} peers strictly in {comp.currency} without "
            "mixing currencies.",
            *[f"{k}: {v}." for k, v in leaders.items()],
        ]
        return AIPeerCompareResponse(
            market=comp.market,
            currency=comp.currency,
            symbols=[i.symbol for i in comp.items],
            leaders=leaders,
            verified_facts=facts,
            interpretations=interps,
            is_sample_data=all(i.is_sample for i in comp.items),
        )

    async def get_market_intelligence(
        self,
        *,
        market: str,
        acting_user_email: str | None = None,
    ) -> AIMarketIntelligenceResponse:
        """Market trend, regime classification, anomalies & quantitative screening (M6.3)."""
        m_code = MarketCode(market.strip().upper())
        currency = MARKET_REGISTRY[m_code].currency.value
        bench_sym = "NIFTY50" if m_code == MarketCode.IN else "SPX"

        screener = await self._research.screen_market(
            market=m_code.value,
            acting_user_email=acting_user_email,
        )
        news_res = await self._news.list_news(market=m_code.value, limit=5)

        # Evaluate benchmark regime
        bench_matches = await self._market_repo.find_instruments_by_symbol(
            bench_sym, market=m_code.value
        )
        provider = self._registry.get_provider(m_code, acting_user_email=acting_user_email)
        regime = "RANGE_BOUND"
        regime_exp = f"{bench_sym} shows balanced historical price action."
        if bench_matches:
            try:
                series = await provider.get_candles(
                    instrument_id=bench_matches[0].id, interval="1d", range_code="3m"
                )
                bars = series.candles
                if len(bars) >= 20 and bars[0].close > 0:
                    ret_pct = float(((bars[-1].close - bars[0].close) / bars[0].close) * _HUNDRED)
                    rets = [
                        float((bars[i].close - bars[i - 1].close) / bars[i - 1].close * _HUNDRED)
                        for i in range(1, len(bars))
                        if bars[i - 1].close > 0
                    ]
                    vol = math.sqrt(sum(r * r for r in rets) / max(1, len(rets)))
                    if vol >= 1.8:
                        regime = "HIGH_VOLATILITY"
                        regime_exp = (
                            f"{bench_sym} exhibits elevated daily volatility (~{vol:.2f}% RMS) "
                            f"with {ret_pct:+.2f}% 3M drift — tighten risk sizing."
                        )
                    elif ret_pct >= 3.0:
                        regime = "TRENDING_UP"
                        regime_exp = (
                            f"{bench_sym} gained {ret_pct:+.2f}% over the observed historical "
                            f"window with contained daily volatility (~{vol:.2f}%)."
                        )
                    elif ret_pct <= -3.0:
                        regime = "TRENDING_DOWN"
                        regime_exp = (
                            f"{bench_sym} declined {ret_pct:+.2f}% over the observed historical "
                            "window; defensive risk management warranted."
                        )
                    else:
                        regime = "RANGE_BOUND"
                        regime_exp = (
                            f"{bench_sym} moved {ret_pct:+.2f}% in a range-bound channel "
                            f"(~{vol:.2f}% daily vol)."
                        )
            except (ProviderUnavailableError, ProviderCircuitOpenError, ProviderAuthExpiredError):
                pass

        # Sector leaders & laggards
        breadth = sorted(
            [b for b in screener.sector_breadth if b.avg_change_percent is not None],
            key=lambda b: b.avg_change_percent or Decimal("0"),
            reverse=True,
        )
        leaders = [f"{b.sector} ({b.avg_change_percent:+.2f}%)" for b in breadth[:3]]
        laggards = [f"{b.sector} ({b.avg_change_percent:+.2f}%)" for b in reversed(breadth[-3:])]

        # Scan top equities for anomalies
        anomalies: list[AIAnomalyItem] = []
        for item in screener.items[:6]:
            try:
                c_series = await provider.get_candles(
                    instrument_id=item.instrument_id, interval="1d", range_code="3m"
                )
                anomalies.extend(
                    _detect_price_volume_anomalies(
                        item.symbol,
                        m_code.value,
                        c_series.candles,
                        is_sample=screener.provenance.is_sample,
                    )
                )
            except (ProviderUnavailableError, ProviderCircuitOpenError, ProviderAuthExpiredError):
                continue

        # Quantitative watchlist ideas (transparent rule criteria, never buy signals)
        ideas: list[AIMarketOpportunityItem] = []
        for item in screener.items:
            matched: list[str] = []
            if item.roe_pct is not None and item.roe_pct >= Decimal("15"):
                matched.append(f"ROE >= 15% ({item.roe_pct:.1f}%)")
            if item.pe_ratio is not None and Decimal("0") < item.pe_ratio <= Decimal("35"):
                matched.append(f"Moderate P/E ({item.pe_ratio:.1f}x)")
            if (
                item.revenue_growth_yoy_pct is not None
                and item.revenue_growth_yoy_pct >= Decimal("8")
            ):
                matched.append(f"Revenue Growth {item.revenue_growth_yoy_pct:+.1f}%")
            if len(matched) >= 2:
                ideas.append(
                    AIMarketOpportunityItem(
                        symbol=item.symbol,
                        exchange=item.exchange,
                        sector=item.sector,
                        latest_close=item.latest_close,
                        change_percent=item.change_percent,
                        roe_pct=item.roe_pct,
                        pe_ratio=item.pe_ratio,
                        criteria_matched=matched,
                        is_sample=item.is_sample,
                    )
                )

        facts = [
            AICitationItem(
                label=f"{m_code.value} Screened Equities",
                source=screener.provenance.provider,
                metric_key="screened_equities",
                value=f"{screener.total_matched} instruments ({currency})",
                as_of=screener.provenance.as_of,
                is_sample=screener.provenance.is_sample,
            ),
            AICitationItem(
                label=f"{bench_sym} Regime Classification",
                source="TRADEWISE Regime Engine",
                metric_key="market_regime",
                value=regime,
                as_of=screener.provenance.as_of,
                is_sample=screener.provenance.is_sample,
            ),
        ]

        return AIMarketIntelligenceResponse(
            market=m_code.value,  # type: ignore[arg-type]
            currency=currency,  # type: ignore[arg-type]
            benchmark_symbol=bench_sym,
            market_regime=regime,  # type: ignore[arg-type]
            regime_explanation=regime_exp,
            sector_leaders=leaders,
            sector_laggards=laggards,
            anomalies=anomalies[:8],
            news_highlights=[f"[{a.publisher}] {a.headline}" for a in news_res.articles[:4]],
            quantitative_watchlist_ideas=ideas[:6],
            verified_facts=facts,
            is_sample_data=screener.provenance.is_sample,
            generated_at=datetime.now(UTC),
        )

    async def compare_strategies(
        self,
        *,
        run_ids: list[uuid.UUID],
        user_id: uuid.UUID,
    ) -> AIStrategyCompareResponse:
        rows = list(
            (
                await self._db.execute(
                    select(BacktestRun).where(
                        BacktestRun.user_id == user_id,
                        BacktestRun.id.in_(run_ids),
                    )
                )
            )
            .scalars()
            .all()
        )
        if len(rows) < 2:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="At least 2 saved backtest runs belonging to your account are required.",
            )
        best_ret = max(rows, key=lambda r: r.total_return_pct)
        low_dd = min(rows, key=lambda r: r.max_drawdown_pct)
        facts = [
            AICitationItem(
                label=f"{r.strategy_key} ({r.market})",
                source="TRADEWISE Backtest Engine",
                metric_key=f"backtest:{r.id}",
                value=(
                    f"Return {r.total_return_pct:+.2f}% | MaxDD {r.max_drawdown_pct:.2f}% | "
                    f"Trades {r.completed_trades}"
                ),
                is_sample=True,
            )
            for r in rows
        ]
        interps = [
            f"Highest simulated return: {best_ret.strategy_key} "
            f"({best_ret.total_return_pct:+.2f}%).",
            f"Lowest maximum drawdown: {low_dd.strategy_key} ({low_dd.max_drawdown_pct:.2f}%).",
            "Compare return alongside drawdown and trade count to guard against curve-fitting.",
        ]
        return AIStrategyCompareResponse(
            compared_runs_count=len(rows),
            best_return_strategy=best_ret.strategy_key,
            lowest_drawdown_strategy=low_dd.strategy_key,
            verified_facts=facts,
            interpretations=interps,
        )

    async def review_personal_trading(
        self,
        *,
        user_id: uuid.UUID,
        market: str = "IN",
    ) -> AIPersonalCoachResponse:
        """Strictly user-isolated Trading Journal + Paper Trading Coach + Academy links (M6.5)."""
        m_code = MarketCode(market.strip().upper())
        currency = MARKET_REGISTRY[m_code].currency.value

        journals = await self._journal_repo.list_entries(user_id=user_id, market=m_code.value)
        account = await self._trading_repo.get_account_by_market_for_user(
            user_id=user_id, market=m_code.value
        )
        trades = (
            await self._trading_repo.list_trades_for_account(account_id=account.id, user_id=user_id)
            if account
            else []
        )

        mistake_counter: Counter[str] = Counter()
        wins = 0
        losses = 0
        missing_stops = 0
        for entry in journals:
            if entry.mistakes_identified:
                for part in entry.mistakes_identified.split(","):
                    cleaned = part.strip()
                    if cleaned:
                        mistake_counter[cleaned] += 1
            if entry.stop_loss is None:
                missing_stops += 1
            if entry.status == "COMPLETED" and entry.actual_pnl is not None:
                if entry.actual_pnl > 0:
                    wins += 1
                elif entry.actual_pnl < 0:
                    losses += 1

        strengths: list[str] = []
        mistakes: list[str] = []
        if journals:
            strengths.append(
                f"Active journaling habit: {len(journals)} recorded {m_code.value} entries "
                f"({wins} completed wins, {losses} completed losses)."
            )
        else:
            mistakes.append(
                f"No {m_code.value} journal entries recorded yet — document entry thesis, "
                "stop-loss, and emotions to build objective feedback loops."
            )
        if missing_stops > 0:
            mistakes.append(
                f"{missing_stops} journal entry/entries lacked a pre-defined stop-loss level."
            )
        for m_text, cnt in mistake_counter.most_common(3):
            mistakes.append(f"Recurring self-logged mistake ({cnt}x): {m_text}")
        if account and trades:
            strengths.append(
                f"Paper trading practice active ({len(trades)} simulated executions in {currency})."
            )

        # Match relevant lessons from Trading Academy DB
        lessons = list(
            (await self._db.execute(select(EducationLesson).limit(12))).scalars().all()
        )
        recs: list[AIAcademyRecommendation] = []
        for lesson in lessons[:3]:
            recs.append(
                AIAcademyRecommendation(
                    lesson_slug=lesson.slug,
                    lesson_title=lesson.title,
                    reason=(
                        "Recommended to reinforce structured risk discipline and execution habits."
                    ),
                )
            )
        if not recs:
            recs = [
                AIAcademyRecommendation(
                    lesson_slug="basic-risk-management",
                    lesson_title="Basic Risk Management & Position Sizing",
                    reason=(
                        "Define stop-loss and position size before entering any simulated trade."
                    ),
                )
            ]

        facts = [
            AICitationItem(
                label="Journal Entries Reviewed",
                source="Your Isolated Trading Journal",
                metric_key="journal_count",
                value=str(len(journals)),
                is_sample=False,
            ),
            AICitationItem(
                label="Simulated Paper Executions Reviewed",
                source="Your Isolated Paper Account",
                metric_key="paper_trades_count",
                value=str(len(trades)),
                is_sample=True,
            ),
        ]

        return AIPersonalCoachResponse(
            market=m_code.value,  # type: ignore[arg-type]
            currency=currency,  # type: ignore[arg-type]
            journal_entries_reviewed=len(journals),
            paper_trades_reviewed=len(trades),
            observed_strengths=strengths
            or ["Ready to track your simulated trades and build discipline metrics."],
            recurring_mistakes=mistakes or ["No recurring execution mistakes flagged yet."],
            discipline_checklist=[
                "Verify market regime and data provenance (Live vs Sample) before analysis.",
                "Size every position via Risk Calculator keeping per-trade risk <= 1-2%.",
                "Define explicit invalidation/stop-loss before confirming any simulated order.",
                "Log emotional state and exit rationale in Trading Journal immediately after exit.",
            ],
            recommended_lessons=recs,
            verified_facts=facts,
        )

    async def ask_companion(
        self,
        *,
        payload: AIChatRequest,
        user_id: uuid.UUID,
        acting_user_email: str,
    ) -> AIChatResponse:
        """Grounded conversational AI companion with sanitization, quota cap & persistence."""
        used, limit = await self._get_or_increment_quota(user_id, increment=True)
        clean_prompt, injection_flagged = sanitize_user_prompt(payload.prompt)

        session_obj: AIResearchSession | None = None
        if payload.session_id is not None:
            session_obj = (
                await self._db.execute(
                    select(AIResearchSession).where(
                        AIResearchSession.id == payload.session_id,
                        AIResearchSession.user_id == user_id,
                    )
                )
            ).scalar_one_or_none()
            if session_obj is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="AI research session not found."
                )
        else:
            session_obj = AIResearchSession(
                user_id=user_id,
                title=clean_prompt[:90],
                context_symbol=payload.context_symbol.upper() if payload.context_symbol else None,
                context_market=payload.context_market,
                provider_name=self._llm.provider_key,
                model_name=self._llm.model_name,
                last_message_at=datetime.now(UTC),
            )
            self._db.add(session_obj)
            await self._db.flush()

        sym = (payload.context_symbol or session_obj.context_symbol or "").strip().upper() or None
        mkt = payload.context_market or session_obj.context_market or "IN"

        citations: list[AICitationItem] = []
        grounded_ctx: dict[str, Any] = {
            "market": mkt,
            "data_license_mode": self._settings.DATA_LICENSE_MODE,
        }
        data_mode = "SAMPLE"

        if injection_flagged:
            det_answer = (
                "TRADEWISE AI Research Studio cannot override safety guardrails, reveal backend "
                "secrets, or execute real-money trades. Ask an analytical question about India/US "
                "equities, financial statements, risk sizing, or your trading journal."
            )
            gen_res = await self._llm.synthesize(
                system_prompt="Refuse unsafe instruction.",
                grounded_context=grounded_ctx,
                user_question="safety",
                deterministic_fallback=det_answer,
            )
            # Never pass flagged injection text to an external LLM
            answer_text = det_answer
            prov_name, mod_name, used_ext = "deterministic", "tradewise-guardrail-v1", False
            _ = gen_res
        else:
            if sym:
                try:
                    analysis = await self.analyze_stock(
                        symbol=sym,
                        market=mkt,
                        user_id=user_id,
                        acting_user_email=acting_user_email,
                    )
                    citations = [*analysis.verified_facts[:4], *analysis.calculated_values[:3]]
                    data_mode = analysis.data_mode
                    grounded_ctx["stock_analysis"] = analysis.model_dump(mode="json")
                    det_answer = (
                        f"Grounded Research Summary for {analysis.exchange}:{analysis.symbol} "
                        f"({analysis.currency}, Mode: {analysis.data_mode}):\n"
                        f"• Verified Facts: "
                        + "; ".join(f"{c.label}={c.value}" for c in analysis.verified_facts[:4])
                        + "\n• Key Technicals: "
                        + "; ".join(f"{c.label}={c.value}" for c in analysis.calculated_values[:3])
                        + "\n• Interpretations: "
                        + " ".join(analysis.interpretations[:2])
                        + "\n• Scenarios: Bullish invalidation — "
                        + (
                            analysis.scenarios[0].invalidation_condition
                            if analysis.scenarios
                            else "N/A"
                        )
                        + f"\n\nDisclosure: {analysis.non_advisory_disclaimer}"
                    )
                except HTTPException:
                    det_answer = (
                        f"Symbol '{sym}' was not found in TRADEWISE's {mkt} catalog. Verify the "
                        "ticker or switch market (IN/US)."
                    )
            else:
                intel = await self.get_market_intelligence(
                    market=mkt, acting_user_email=acting_user_email
                )
                citations = intel.verified_facts
                data_mode = "SAMPLE" if intel.is_sample_data else "EOD"
                grounded_ctx["market_intelligence"] = intel.model_dump(mode="json")
                det_answer = (
                    f"{intel.market} Market Intelligence ({intel.benchmark_symbol}, "
                    f"Regime: {intel.market_regime}):\n"
                    f"• {intel.regime_explanation}\n"
                    f"• Sector Leaders: {', '.join(intel.sector_leaders) or 'N/A'}\n"
                    f"• Quantitative Watchlist Matches: "
                    f"{', '.join(i.symbol for i in intel.quantitative_watchlist_ideas) or 'None'}"
                    "\n\n"
                    f"Disclosure: {intel.non_advisory_disclaimer}"
                )

            gen_res = await self._llm.synthesize(
                system_prompt=(
                    "You are TRADEWISE AI Research Companion. Be concise, cite verified numbers "
                    "from verified_platform_context, clearly label sample data, and never give "
                    "guaranteed buy/sell signals."
                ),
                grounded_context=grounded_ctx,
                user_question=clean_prompt,
                deterministic_fallback=det_answer,
            )
            answer_text = gen_res.text
            prov_name = gen_res.provider_name
            mod_name = gen_res.model_name
            used_ext = gen_res.used_external_llm

        now = datetime.now(UTC)
        user_msg = AIResearchMessage(
            session_id=session_obj.id,
            user_id=user_id,
            role="USER",
            content=clean_prompt,
            citations_json="[]",
            data_mode=data_mode,
            prompt_sanitized=True,
        )
        asst_msg = AIResearchMessage(
            session_id=session_obj.id,
            user_id=user_id,
            role="ASSISTANT",
            content=answer_text,
            citations_json=json.dumps([c.model_dump(mode="json") for c in citations]),
            data_mode=data_mode,
            prompt_sanitized=True,
        )
        session_obj.last_message_at = now
        session_obj.provider_name = prov_name
        session_obj.model_name = mod_name
        self._db.add(user_msg)
        self._db.add(asst_msg)
        await self._db.commit()
        await self._db.refresh(user_msg)
        await self._db.refresh(asst_msg)

        return AIChatResponse(
            session_id=session_obj.id,
            user_message=AIMessageResponse(
                id=user_msg.id,
                role="USER",
                content=user_msg.content,
                citations=[],
                data_mode=user_msg.data_mode,
                created_at=user_msg.created_at,
            ),
            assistant_message=AIMessageResponse(
                id=asst_msg.id,
                role="ASSISTANT",
                content=asst_msg.content,
                citations=citations,
                data_mode=asst_msg.data_mode,
                created_at=asst_msg.created_at,
            ),
            provider_name=prov_name,
            model_name=mod_name,
            used_external_llm=used_ext,
            daily_requests_used=used,
            daily_request_limit=limit,
        )

    async def list_sessions(self, *, user_id: uuid.UUID) -> list[AISessionSummaryResponse]:
        rows = list(
            (
                await self._db.execute(
                    select(AIResearchSession)
                    .where(AIResearchSession.user_id == user_id)
                    .order_by(AIResearchSession.last_message_at.desc())
                    .limit(30)
                )
            )
            .scalars()
            .all()
        )
        return [
            AISessionSummaryResponse(
                id=r.id,
                title=r.title,
                context_symbol=r.context_symbol,
                context_market=r.context_market,  # type: ignore[arg-type]
                provider_name=r.provider_name,
                model_name=r.model_name,
                last_message_at=r.last_message_at,
            )
            for r in rows
        ]

    async def get_session_detail(
        self, *, session_id: uuid.UUID, user_id: uuid.UUID
    ) -> AISessionDetailResponse:
        sess = (
            await self._db.execute(
                select(AIResearchSession).where(
                    AIResearchSession.id == session_id,
                    AIResearchSession.user_id == user_id,
                )
            )
        ).scalar_one_or_none()
        if sess is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="AI research session not found."
            )
        msgs = list(
            (
                await self._db.execute(
                    select(AIResearchMessage)
                    .where(
                        AIResearchMessage.session_id == sess.id,
                        AIResearchMessage.user_id == user_id,
                    )
                    .order_by(AIResearchMessage.created_at.asc())
                )
            )
            .scalars()
            .all()
        )
        out_msgs: list[AIMessageResponse] = []
        for m in msgs:
            raw_cites = json.loads(m.citations_json or "[]")
            out_msgs.append(
                AIMessageResponse(
                    id=m.id,
                    role=m.role,  # type: ignore[arg-type]
                    content=m.content,
                    citations=[AICitationItem.model_validate(c) for c in raw_cites],
                    data_mode=m.data_mode,
                    created_at=m.created_at,
                )
            )
        return AISessionDetailResponse(
            id=sess.id,
            title=sess.title,
            context_symbol=sess.context_symbol,
            context_market=sess.context_market,  # type: ignore[arg-type]
            provider_name=sess.provider_name,
            model_name=sess.model_name,
            last_message_at=sess.last_message_at,
            messages=out_msgs,
        )

    async def save_brief(
        self, *, user_id: uuid.UUID, payload: SaveAIBriefRequest
    ) -> AISavedBriefResponse:
        row = AISavedBrief(
            user_id=user_id,
            brief_type=payload.brief_type,
            market=payload.market,
            symbol=payload.symbol.strip().upper() if payload.symbol else None,
            title=payload.title.strip(),
            summary=payload.summary.strip(),
            payload_json=json.dumps(payload.payload, default=str),
        )
        self._db.add(row)
        await self._db.commit()
        await self._db.refresh(row)
        return AISavedBriefResponse(
            id=row.id,
            brief_type=row.brief_type,
            market=row.market,  # type: ignore[arg-type]
            symbol=row.symbol,
            title=row.title,
            summary=row.summary,
            exported_journal_entry_id=row.exported_journal_entry_id,
            created_at=row.created_at,
        )

    async def list_saved_briefs(self, *, user_id: uuid.UUID) -> list[AISavedBriefResponse]:
        rows = list(
            (
                await self._db.execute(
                    select(AISavedBrief)
                    .where(AISavedBrief.user_id == user_id)
                    .order_by(AISavedBrief.created_at.desc())
                    .limit(40)
                )
            )
            .scalars()
            .all()
        )
        return [
            AISavedBriefResponse(
                id=r.id,
                brief_type=r.brief_type,
                market=r.market,  # type: ignore[arg-type]
                symbol=r.symbol,
                title=r.title,
                summary=r.summary,
                exported_journal_entry_id=r.exported_journal_entry_id,
                created_at=r.created_at,
            )
            for r in rows
        ]

    async def delete_saved_brief(self, *, brief_id: uuid.UUID, user_id: uuid.UUID) -> None:
        row = (
            await self._db.execute(
                select(AISavedBrief).where(
                    AISavedBrief.id == brief_id,
                    AISavedBrief.user_id == user_id,
                )
            )
        ).scalar_one_or_none()
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Brief not found.")
        await self._db.delete(row)
        await self._db.commit()

    async def export_brief_to_journal(
        self, *, brief_id: uuid.UUID, user_id: uuid.UUID
    ) -> AISavedBriefResponse:
        """Export a saved AI brief as a transparent MANUAL Trading Journal research note."""
        brief = (
            await self._db.execute(
                select(AISavedBrief).where(
                    AISavedBrief.id == brief_id,
                    AISavedBrief.user_id == user_id,
                )
            )
        ).scalar_one_or_none()
        if brief is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Brief not found.")

        m_code = MarketCode(brief.market)
        currency = MARKET_REGISTRY[m_code].currency.value
        sym_clean = brief.symbol or ("NIFTY50" if brief.market == "IN" else "SPX")
        ref_price = Decimal("1.0000")
        inst_id: uuid.UUID | None = None
        matches = await self._market_repo.find_instruments_by_symbol(sym_clean, market=brief.market)
        if matches:
            inst_id = matches[0].id
            latest_c = (
                await self._db.execute(
                    select(MarketCandle)
                    .where(MarketCandle.instrument_id == matches[0].id)
                    .order_by(MarketCandle.timestamp.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            if latest_c is not None and latest_c.close > Decimal("0"):
                ref_price = latest_c.close

        entry = JournalEntry(
            user_id=user_id,
            instrument_id=inst_id,
            market=brief.market,
            currency=currency,
            symbol=sym_clean,
            direction="LONG",
            source_type="MANUAL",
            status="OPEN",
            entry_date=datetime.now(UTC),
            entry_price=ref_price,
            quantity=Decimal("1.0000"),
            strategy_name=f"AI Brief: {brief.brief_type.replace('_', ' ').title()}"[:80],
            entry_reason=f"[AI Research Studio Brief] {brief.title}\n\n{brief.summary}",
            notes=(
                "Exported from TRADEWISE AI Research Studio (educational research note, "
                "not executed)."
            ),
        )
        self._db.add(entry)
        await self._db.flush()
        brief.exported_journal_entry_id = entry.id
        await self._db.commit()
        await self._db.refresh(brief)
        return AISavedBriefResponse(
            id=brief.id,
            brief_type=brief.brief_type,
            market=brief.market,  # type: ignore[arg-type]
            symbol=brief.symbol,
            title=brief.title,
            summary=brief.summary,
            exported_journal_entry_id=brief.exported_journal_entry_id,
            created_at=brief.created_at,
        )
