from __future__ import annotations

import math
from datetime import UTC, datetime
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.markets import MARKET_REGISTRY, MarketCode
from app.providers.base import ProviderUnavailableError
from app.providers.engine import MarketDataEngine, get_market_data_engine
from app.providers.rate_limiter import ProviderAuthExpiredError, ProviderCircuitOpenError
from app.providers.registry import MarketDataProviderRegistry
from app.repositories.fundamentals_repo import FundamentalsRepository
from app.repositories.market_repo import MarketRepository
from app.schemas.stocks import (
    CitedInsightResponse,
    FilingReferenceResponse,
    MarketScreenerResponse,
    ResearchCitationResponse,
    ScreenerItemResponse,
    SectorBreadthItemResponse,
    StockCompareItemResponse,
    StockCompareResponse,
    StockResearchResponse,
    TechnicalContextResponse,
    ValuationContextResponse,
)
from app.services.fundamentals_service import FundamentalsService
from app.services.indicator_service import compute_indicators
from app.services.market_service import _to_provenance_response
from app.services.stock_workstation_service import StockWorkstationService


def _d2(val: float | Decimal | None) -> Decimal | None:
    if val is None:
        return None
    d = val if isinstance(val, Decimal) else Decimal(str(val))
    if not d.is_finite():
        return None
    return d.quantize(Decimal("0.01"))


class StockResearchService:
    """Data-traceable non-advisory research synthesis, peer comparison, and market screener."""

    def __init__(
        self,
        db: AsyncSession,
        app_settings: Settings,
        *,
        registry: MarketDataProviderRegistry | None = None,
        engine: MarketDataEngine | None = None,
    ) -> None:
        self._db = db
        self._settings = app_settings
        self._engine = engine or get_market_data_engine(app_settings)
        self._registry = registry or MarketDataProviderRegistry(db, app_settings)
        self._market_repo = MarketRepository(db)
        self._fund_repo = FundamentalsRepository(db)
        self._workstation = StockWorkstationService(
            db,
            app_settings,
            registry=self._registry,
            engine=self._engine,
        )
        self._fundamentals = FundamentalsService(
            db,
            app_settings,
            market_registry=self._registry,
            engine=self._engine,
        )

    async def get_stock_research(
        self,
        *,
        symbol_param: str,
        exchange: str | None = None,
        market: str | None = None,
        acting_user_email: str | None = None,
    ) -> StockResearchResponse:
        overview = await self._workstation.get_workstation_overview(
            symbol_param=symbol_param,
            exchange=exchange,
            market=market,
            acting_user_email=acting_user_email,
        )
        primary, _ = await self._workstation.resolve_instrument(
            symbol_param=symbol_param,
            exchange=exchange,
            market=market,
        )
        fundamentals = await self._fundamentals.get_fundamentals_for_instrument(
            instrument=primary,
            acting_user_email=acting_user_email,
        )

        # Compute factual technical readings strictly from historical candles
        provider = self._registry.get_provider(
            MarketCode(primary.market),
            acting_user_email=acting_user_email,
        )
        candles = []
        try:
            series = await provider.get_candles(
                instrument_id=primary.id,
                interval="1d",
                range_code="all",
            )
            candles = series.candles
        except (ProviderUnavailableError, ProviderCircuitOpenError, ProviderAuthExpiredError):
            candles = []

        tech_ctx = self._build_technical_context(candles)
        strengths: list[CitedInsightResponse] = []
        risks: list[CitedInsightResponse] = []

        snap = fundamentals.latest_snapshot
        f_prov = fundamentals.provenance
        period_lbl = fundamentals.reporting_period_label or "Latest Period"

        def _cite(metric_key: str, metric_value: str) -> ResearchCitationResponse:
            return ResearchCitationResponse(
                source_label=f_prov.data_source,
                period_label=period_lbl,
                metric_key=metric_key,
                metric_value=metric_value,
                as_of=f_prov.as_of,
                is_sample=f_prov.is_sample,
            )

        if fundamentals.is_applicable and snap is not None:
            # Growth observations
            if snap.revenue_growth_yoy_pct is not None:
                rg = snap.revenue_growth_yoy_pct
                if rg >= Decimal("8"):
                    strengths.append(
                        CitedInsightResponse(
                            title="Consistent Top-Line Expansion",
                            detail=(
                                f"Reported annual revenue grew {rg:.2f}% YoY in {period_lbl} "
                                f"({fundamentals.currency})."
                            ),
                            category="GROWTH",
                            citation=_cite("revenue_growth_yoy_pct", f"{rg:.2f}%"),
                        )
                    )
                elif rg < Decimal("0"):
                    risks.append(
                        CitedInsightResponse(
                            title="Negative YoY Revenue Growth",
                            detail=f"Revenue contracted {rg:.2f}% YoY in {period_lbl}.",
                            category="GROWTH",
                            citation=_cite("revenue_growth_yoy_pct", f"{rg:.2f}%"),
                        )
                    )

            # Profitability observations
            if snap.roe_pct is not None:
                if snap.roe_pct >= Decimal("15"):
                    strengths.append(
                        CitedInsightResponse(
                            title="Elevated Return on Equity (ROE)",
                            detail=(
                                f"Derived ROE stands at {snap.roe_pct:.2f}% for {period_lbl}, "
                                "reflecting efficient net profit generation per unit of equity."
                            ),
                            category="PROFITABILITY",
                            citation=_cite("roe_pct", f"{snap.roe_pct:.2f}%"),
                        )
                    )
                elif snap.roe_pct < Decimal("8"):
                    risks.append(
                        CitedInsightResponse(
                            title="Modest Return on Equity",
                            detail=(
                                f"Derived ROE is {snap.roe_pct:.2f}% in {period_lbl}; compare "
                                "against sector peers and capital intensity."
                            ),
                            category="PROFITABILITY",
                            citation=_cite("roe_pct", f"{snap.roe_pct:.2f}%"),
                        )
                    )

            if snap.operating_margin_pct is not None:
                if snap.operating_margin_pct >= Decimal("20"):
                    strengths.append(
                        CitedInsightResponse(
                            title="Strong Operating Margin Profile",
                            detail=(
                                f"Operating margin reached {snap.operating_margin_pct:.2f}% "
                                f"in {period_lbl}."
                            ),
                            category="PROFITABILITY",
                            citation=_cite(
                                "operating_margin_pct", f"{snap.operating_margin_pct:.2f}%"
                            ),
                        )
                    )
                elif snap.operating_margin_pct < Decimal("8"):
                    risks.append(
                        CitedInsightResponse(
                            title="Tight Operating Margins",
                            detail=(
                                f"Operating margin of {snap.operating_margin_pct:.2f}% leaves "
                                "narrower cushion against input-cost inflation."
                            ),
                            category="PROFITABILITY",
                            citation=_cite(
                                "operating_margin_pct", f"{snap.operating_margin_pct:.2f}%"
                            ),
                        )
                    )

            # Balance Sheet & Leverage
            if snap.debt_to_equity is not None:
                if snap.debt_to_equity <= Decimal("0.50"):
                    strengths.append(
                        CitedInsightResponse(
                            title="Conservative Balance Sheet Leverage",
                            detail=(
                                f"Debt-to-Equity ratio is {snap.debt_to_equity:.2f}x as of "
                                f"{period_lbl}, indicating modest financial leverage."
                            ),
                            category="BALANCE_SHEET",
                            citation=_cite("debt_to_equity", f"{snap.debt_to_equity:.2f}x"),
                        )
                    )
                elif snap.debt_to_equity > Decimal("1.50"):
                    risks.append(
                        CitedInsightResponse(
                            title="Higher Financial Leverage",
                            detail=(
                                f"Debt-to-Equity stands at {snap.debt_to_equity:.2f}x in "
                                f"{period_lbl}; review interest coverage and sector norms "
                                "(financial institutions structurally carry higher liabilities)."
                            ),
                            category="BALANCE_SHEET",
                            citation=_cite("debt_to_equity", f"{snap.debt_to_equity:.2f}x"),
                        )
                    )

            # Cash Flow
            if snap.free_cash_flow_ttm is not None:
                if snap.free_cash_flow_ttm > Decimal("0"):
                    strengths.append(
                        CitedInsightResponse(
                            title="Positive Free Cash Flow Generation",
                            detail=(
                                f"Derived Free Cash Flow was positive in {period_lbl} "
                                f"(OCF minus CapEx in {fundamentals.currency})."
                            ),
                            category="CASH_FLOW",
                            citation=_cite(
                                "free_cash_flow_ttm",
                                f"{snap.free_cash_flow_ttm:.2f} {fundamentals.currency}",
                            ),
                        )
                    )
                else:
                    risks.append(
                        CitedInsightResponse(
                            title="Negative Free Cash Flow",
                            detail=(
                                f"Derived Free Cash Flow was negative in {period_lbl}, "
                                "reflecting heavy CapEx or operating cash outflows."
                            ),
                            category="CASH_FLOW",
                            citation=_cite(
                                "free_cash_flow_ttm",
                                f"{snap.free_cash_flow_ttm:.2f} {fundamentals.currency}",
                            ),
                        )
                    )

            # Valuation watchpoint (purely contextual, never buy/sell advice)
            if snap.pe_ratio is not None and snap.pe_ratio > Decimal("35"):
                risks.append(
                    CitedInsightResponse(
                        title="Elevated Earnings Multiple Context",
                        detail=(
                            f"Derived P/E multiple is {snap.pe_ratio:.2f}x based on latest "
                            "reference price and EPS; higher multiples typically reflect "
                            "elevated growth expectations and greater multiple-compression risk."
                        ),
                        category="VALUATION",
                        citation=_cite("pe_ratio", f"{snap.pe_ratio:.2f}x"),
                    )
                )

        # Add factual technical volatility / RSI watchpoints if applicable
        if tech_ctx.rsi_14 is not None and tech_ctx.rsi_zone in {"ELEVATED", "OVERSOLD"}:
            risks.append(
                CitedInsightResponse(
                    title=f"RSI (14) in {tech_ctx.rsi_zone.title()} Historical Zone",
                    detail=(
                        f"Historical 14-bar RSI currently reads {tech_ctx.rsi_14:.2f} "
                        f"({tech_ctx.rsi_zone.lower()} range). Oscillators describe recent "
                        "price momentum and do not guarantee reversals."
                    ),
                    category="TECHNICAL",
                    citation=ResearchCitationResponse(
                        source_label=overview.provenance.provider,
                        period_label="1D Candles",
                        metric_key="rsi_14",
                        metric_value=f"{tech_ctx.rsi_14:.2f}",
                        as_of=overview.provenance.as_of,
                        is_sample=overview.provenance.is_sample,
                    ),
                )
            )

        # Valuation context
        hist_snaps = fundamentals.historical_snapshots
        if snap is None:
            val_note = (
                fundamentals.inapplicable_reason
                or "Fundamental valuation multiples are unavailable for this instrument."
            )
        elif len(hist_snaps) < 2:
            val_note = (
                "Fewer than 2 historical fundamental snapshots are stored; multi-year "
                "valuation multiple range context requires additional historical snapshots."
            )
        else:
            val_note = (
                f"Current valuation multiples derive from latest {overview.currency} reference "
                f"price paired with {period_lbl} reported filings ({len(hist_snaps)} annual "
                f"snapshots tracked)."
            )

        valuation_ctx = ValuationContextResponse(
            current_pe=snap.pe_ratio if snap else None,
            current_pb=snap.pb_ratio if snap else None,
            current_dividend_yield_pct=snap.dividend_yield_pct if snap else None,
            historical_snapshots_available=len(hist_snaps),
            summary_note=val_note,
        )

        # Filing references for News & Filings tab hook
        periods_db = await self._fund_repo.list_periods(
            instrument_id=primary.id,
            provider_key=f_prov.provider_key,
            is_sample=f_prov.is_sample,
            period_type="ANNUAL",
            limit=6,
        )
        filing_refs = [
            FilingReferenceResponse(
                period_label=p.period_label,
                form_type=p.form_type,
                filing_date=p.filing_date,
                period_end_date=p.period_end_date,
                source_accession_id=p.source_accession_id,
                is_restated=bool(p.form_type and p.form_type.upper().endswith("/A")),
                is_sample=p.is_sample,
            )
            for p in periods_db
        ]

        return StockResearchResponse(
            instrument_id=primary.id,
            symbol=primary.symbol,
            exchange=primary.exchange,
            market=primary.market,  # type: ignore[arg-type]
            currency=primary.currency,  # type: ignore[arg-type]
            name=primary.name,
            asset_class=primary.asset_class,  # type: ignore[arg-type]
            business_overview=fundamentals.profile.description if fundamentals.profile else None,
            strengths=strengths,
            risk_watchpoints=risks,
            valuation_context=valuation_ctx,
            technical_context=tech_ctx,
            filing_references=filing_refs,
            news_feed_status="ACTIVE",
            ai_context_ready=True,
            citations_count=len(strengths) + len(risks),
            provenance=overview.provenance,
            fundamentals_provenance=f_prov,
        )

    def _build_technical_context(self, candles: list) -> TechnicalContextResponse:
        if not candles:
            return TechnicalContextResponse(
                summary_notes=["No historical OHLCV bars available for technical calculations."]
            )
        ind_list = compute_indicators(
            candles,
            ["sma", "ema", "rsi", "macd", "bbands", "atr"],
        )
        ind_map = {item.key: item for item in ind_list}
        latest_close = candles[-1].close

        def _last_val(key: str, field: str = "value") -> float | None:
            res = ind_map.get(key)
            if not res:
                return None
            for pt in reversed(res.series):
                v = pt.values.get(field)
                if v is not None:
                    return v
            return None

        sma20 = _d2(_last_val("sma"))
        ema20 = _d2(_last_val("ema"))
        rsi14 = _d2(_last_val("rsi"))
        macd_hist = _d2(_last_val("macd", "histogram"))
        bb_upper = _d2(_last_val("bbands", "upper"))
        bb_lower = _d2(_last_val("bbands", "lower"))
        atr14 = _d2(_last_val("atr"))

        price_vs_sma: Decimal | None = None
        if sma20 is not None and sma20 > Decimal("0"):
            price_vs_sma = _d2(((latest_close - sma20) / sma20) * Decimal("100"))

        rsi_zone = "UNAVAILABLE"
        if rsi14 is not None:
            if rsi14 <= Decimal("30"):
                rsi_zone = "OVERSOLD"
            elif rsi14 >= Decimal("70"):
                rsi_zone = "ELEVATED"
            else:
                rsi_zone = "NEUTRAL"

        bb_pos = "UNAVAILABLE"
        if bb_upper is not None and bb_lower is not None:
            if latest_close > bb_upper:
                bb_pos = "ABOVE_UPPER"
            elif latest_close < bb_lower:
                bb_pos = "BELOW_LOWER"
            else:
                bb_pos = "INSIDE_BANDS"

        atr_pct: Decimal | None = None
        if atr14 is not None and latest_close > Decimal("0"):
            atr_pct = _d2((atr14 / latest_close) * Decimal("100"))

        # Annualized 30-day historical close-to-close volatility
        vol_30d: Decimal | None = None
        recent_closes = [float(c.close) for c in candles[-31:] if c.close > Decimal("0")]
        if len(recent_closes) >= 10:
            rets = [
                math.log(recent_closes[i] / recent_closes[i - 1])
                for i in range(1, len(recent_closes))
            ]
            mean_r = sum(rets) / len(rets)
            var = sum((r - mean_r) ** 2 for r in rets) / max(len(rets) - 1, 1)
            vol_30d = _d2(math.sqrt(var) * math.sqrt(252.0) * 100.0)

        notes: list[str] = []
        if price_vs_sma is not None:
            rel = "above" if price_vs_sma >= Decimal("0") else "below"
            notes.append(
                f"Latest close sits {abs(price_vs_sma):.2f}% {rel} its 20-day SMA."
            )
        if rsi14 is not None:
            notes.append(f"Wilder 14-period RSI reads {rsi14:.2f} ({rsi_zone.lower()} band).")
        if atr14 is not None and atr_pct is not None:
            notes.append(
                f"14-day Average True Range (ATR) is {atr14:.2f} (~{atr_pct:.2f}% of price)."
            )
        if vol_30d is not None:
            notes.append(f"30-session annualized historical volatility: {vol_30d:.2f}%.")

        return TechnicalContextResponse(
            latest_close=_d2(latest_close),
            sma_20=sma20,
            ema_20=ema20,
            price_vs_sma20_pct=price_vs_sma,
            rsi_14=rsi14,
            rsi_zone=rsi_zone,  # type: ignore[arg-type]
            macd_histogram=macd_hist,
            bollinger_position=bb_pos,  # type: ignore[arg-type]
            atr_14=atr14,
            atr_pct_of_price=atr_pct,
            volatility_30d_annualized_pct=vol_30d,
            summary_notes=notes,
        )

    async def compare_stocks(
        self,
        *,
        symbols: list[str],
        market: str,
        acting_user_email: str | None = None,
    ) -> StockCompareResponse:
        try:
            market_code = MarketCode(market.strip().upper())
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Market must be 'IN' or 'US'. Cross-market comparisons are not mixed.",
            ) from exc

        cleaned = []
        seen: set[str] = set()
        for raw in symbols:
            tok = raw.strip().upper()
            if tok and tok not in seen:
                seen.add(tok)
                cleaned.append(tok)
        if len(cleaned) < 2 or len(cleaned) > 4:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Provide between 2 and 4 distinct symbols in the same market to compare.",
            )

        market_def = MARKET_REGISTRY[market_code]
        items: list[StockCompareItemResponse] = []
        for sym in cleaned:
            primary, _ = await self._workstation.resolve_instrument(
                symbol_param=sym,
                market=market_code.value,
            )
            overview = await self._workstation.get_workstation_overview(
                symbol_param=sym,
                market=market_code.value,
                acting_user_email=acting_user_email,
            )
            fund = await self._fundamentals.get_fundamentals_for_instrument(
                instrument=primary,
                acting_user_email=acting_user_email,
            )
            snap = fund.latest_snapshot
            items.append(
                StockCompareItemResponse(
                    instrument_id=primary.id,
                    symbol=primary.symbol,
                    exchange=primary.exchange,
                    market=market_code.value,  # type: ignore[arg-type]
                    currency=market_def.currency.value,  # type: ignore[arg-type]
                    name=primary.name,
                    sector=primary.sector,
                    latest_close=overview.latest_close,
                    change_percent=overview.change_percent,
                    market_cap=snap.market_cap if snap else None,
                    pe_ratio=snap.pe_ratio if snap else None,
                    pb_ratio=snap.pb_ratio if snap else None,
                    roe_pct=snap.roe_pct if snap else None,
                    roce_pct=snap.roce_pct if snap else None,
                    revenue_growth_yoy_pct=snap.revenue_growth_yoy_pct if snap else None,
                    operating_margin_pct=snap.operating_margin_pct if snap else None,
                    net_margin_pct=snap.net_margin_pct if snap else None,
                    debt_to_equity=snap.debt_to_equity if snap else None,
                    free_cash_flow_ttm=snap.free_cash_flow_ttm if snap else None,
                    dividend_yield_pct=snap.dividend_yield_pct if snap else None,
                    is_sample=overview.provenance.is_sample or fund.provenance.is_sample,
                )
            )

        return StockCompareResponse(
            market=market_code.value,  # type: ignore[arg-type]
            currency=market_def.currency.value,  # type: ignore[arg-type]
            items=items,
        )

    async def screen_market(
        self,
        *,
        market: str,
        exchange: str | None = None,
        sector: str | None = None,
        query: str | None = None,
        min_price: Decimal | None = None,
        max_price: Decimal | None = None,
        min_change_percent: Decimal | None = None,
        max_change_percent: Decimal | None = None,
        max_pe: Decimal | None = None,
        min_roe: Decimal | None = None,
        sort_by: str = "market_cap",
        sort_dir: str = "desc",
        acting_user_email: str | None = None,
    ) -> MarketScreenerResponse:
        try:
            market_code = MarketCode(market.strip().upper())
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Unsupported market code. Use 'IN' or 'US'.",
            ) from exc

        market_def = MARKET_REGISTRY[market_code]
        provider = self._registry.get_provider(
            market_code,
            acting_user_email=acting_user_email,
        )
        snapshots = await provider.list_instrument_snapshots(
            market=market_code,
            asset_class="EQUITY",
        )
        instruments = await self._market_repo.list_instruments(
            market=market_code.value,
            asset_class="EQUITY",
        )
        inst_by_id = {inst.id: inst for inst in instruments}

        available_sectors = sorted({s.sector for s in snapshots if s.sector})
        available_exchanges = sorted({s.exchange for s in snapshots if s.exchange})

        # Compute sector breadth across all equities in this market before filtering
        sector_groups: dict[str, list[Decimal | None]] = {}
        for s in snapshots:
            sec_name = s.sector or "Other"
            sector_groups.setdefault(sec_name, []).append(s.change_percent)
        sector_breadth: list[SectorBreadthItemResponse] = []
        for sec_name, changes in sorted(sector_groups.items()):
            valid = [c for c in changes if c is not None]
            adv = sum(1 for c in valid if c > Decimal("0"))
            dec = sum(1 for c in valid if c < Decimal("0"))
            avg_chg = (
                (sum(valid, Decimal("0")) / Decimal(len(valid))).quantize(Decimal("0.01"))
                if valid
                else None
            )
            sector_breadth.append(
                SectorBreadthItemResponse(
                    sector=sec_name,
                    count=len(changes),
                    advancers=adv,
                    decliners=dec,
                    avg_change_percent=avg_chg,
                )
            )

        q_lower = query.strip().lower() if query else None
        ex_upper = (
            exchange.strip().upper()
            if exchange and exchange.strip().upper() != "ALL"
            else None
        )
        sec_lower = (
            sector.strip().lower()
            if sector and sector.strip().upper() != "ALL"
            else None
        )

        matched: list[ScreenerItemResponse] = []
        first_prov = snapshots[0].provenance if snapshots else None

        for snap in snapshots:
            if ex_upper and snap.exchange.upper() != ex_upper:
                continue
            if sec_lower and (snap.sector or "").lower() != sec_lower:
                continue
            if q_lower and q_lower not in snap.symbol.lower() and q_lower not in snap.name.lower():
                continue
            if min_price is not None and (
                snap.latest_close is None or snap.latest_close < min_price
            ):
                continue
            if max_price is not None and (
                snap.latest_close is None or snap.latest_close > max_price
            ):
                continue
            if min_change_percent is not None and (
                snap.change_percent is None or snap.change_percent < min_change_percent
            ):
                continue
            if max_change_percent is not None and (
                snap.change_percent is None or snap.change_percent > max_change_percent
            ):
                continue

            inst = inst_by_id.get(snap.id)
            fund_snap = None
            if inst is not None:
                fund_res = await self._fundamentals.get_fundamentals_for_instrument(
                    instrument=inst,
                    acting_user_email=acting_user_email,
                )
                fund_snap = fund_res.latest_snapshot

            if max_pe is not None and (
                fund_snap is None or fund_snap.pe_ratio is None or fund_snap.pe_ratio > max_pe
            ):
                continue
            if min_roe is not None and (
                fund_snap is None or fund_snap.roe_pct is None or fund_snap.roe_pct < min_roe
            ):
                continue

            matched.append(
                ScreenerItemResponse(
                    instrument_id=snap.id,
                    symbol=snap.symbol,
                    exchange=snap.exchange,
                    market=market_code.value,  # type: ignore[arg-type]
                    currency=market_def.currency.value,  # type: ignore[arg-type]
                    name=snap.name,
                    sector=snap.sector,
                    latest_close=snap.latest_close,
                    change_percent=snap.change_percent,
                    latest_volume=snap.latest_volume,
                    market_cap=fund_snap.market_cap if fund_snap else None,
                    pe_ratio=fund_snap.pe_ratio if fund_snap else None,
                    pb_ratio=fund_snap.pb_ratio if fund_snap else None,
                    roe_pct=fund_snap.roe_pct if fund_snap else None,
                    revenue_growth_yoy_pct=(
                        fund_snap.revenue_growth_yoy_pct if fund_snap else None
                    ),
                    dividend_yield_pct=fund_snap.dividend_yield_pct if fund_snap else None,
                    is_sample=snap.provenance.is_sample,
                )
            )

        reverse = sort_dir.strip().lower() != "asc"
        sort_field_map = {
            "market_cap": lambda x: x.market_cap,
            "change_percent": lambda x: x.change_percent,
            "pe_ratio": lambda x: x.pe_ratio,
            "roe_pct": lambda x: x.roe_pct,
            "revenue_growth_yoy_pct": lambda x: x.revenue_growth_yoy_pct,
            "price": lambda x: x.latest_close,
        }
        getter = sort_field_map.get(sort_by, sort_field_map["market_cap"])
        with_val = [item for item in matched if getter(item) is not None]
        without_val = [item for item in matched if getter(item) is None]
        with_val.sort(key=lambda item: getter(item), reverse=reverse)  # type: ignore[arg-type,return-value]
        ordered = with_val + without_val

        if first_prov is not None:
            prov_resp = _to_provenance_response(first_prov)
        else:
            from app.core.market_hours import get_market_session_info
            from app.providers.sample_catalog import (
                SAMPLE_DATA_SOURCE,
                SAMPLE_DATASET_DISCLAIMER,
                SAMPLE_DATASET_VERSION,
            )
            from app.schemas.market import DataProvenanceResponse

            now = datetime.now(UTC)
            prov_resp = DataProvenanceResponse(
                provider=provider.provider_name or SAMPLE_DATA_SOURCE,
                provider_key=provider.provider_key,
                data_mode="UNAVAILABLE",
                is_sample=provider.provider_key == "sample",
                as_of=now,
                last_updated_at=now,
                fetched_at=now,
                exchange=market_def.exchanges[0],
                currency=market_def.currency.value,  # type: ignore[arg-type]
                market_status=get_market_session_info(market_code).status,
                delay_minutes=None,
                is_stale=True,
                stale_reason="No equities available in catalog.",
                redistribution_scope=provider.redistribution_scope,
                dataset_version=SAMPLE_DATASET_VERSION,
                disclaimer=SAMPLE_DATASET_DISCLAIMER,
            )

        return MarketScreenerResponse(
            market=market_code.value,  # type: ignore[arg-type]
            currency=market_def.currency.value,  # type: ignore[arg-type]
            total_matched=len(ordered),
            items=ordered,
            available_sectors=available_sectors,
            available_exchanges=available_exchanges,
            sector_breadth=sector_breadth,
            provenance=prov_resp,
        )
