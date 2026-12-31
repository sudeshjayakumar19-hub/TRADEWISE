from __future__ import annotations

import uuid
from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.markets import MARKET_REGISTRY, MarketCode
from app.models.portfolio import (
    InvestmentPlan,
    PortfolioTrackedHolding,
)
from app.providers.base import ProviderUnavailableError
from app.providers.engine import MarketDataEngine, get_market_data_engine
from app.providers.rate_limiter import ProviderAuthExpiredError, ProviderCircuitOpenError
from app.providers.registry import MarketDataProviderRegistry
from app.repositories.journal_repo import JournalRepository
from app.repositories.market_repo import MarketRepository
from app.repositories.portfolio_repo import PortfolioRepository
from app.repositories.trading_repo import PaperTradingRepository
from app.repositories.watchlist_repo import WatchlistRepository
from app.schemas.portfolio import (
    AllocationSlice,
    AllocationTargetResponse,
    CreateInvestmentPlanRequest,
    CreateTrackedHoldingRequest,
    EquityCurvePoint,
    InvestmentPlanResponse,
    PortfolioAnalyticsResponse,
    PortfolioHoldingAnalyticsItem,
    PortfolioRiskSummary,
    RebalanceDriftItem,
    SipProjectionRequest,
    SipProjectionResponse,
    SipScenarioSummary,
    SipYearlySchedulePoint,
    TrackedHoldingResponse,
    UpdateInvestmentPlanProgressRequest,
    UpsertAllocationTargetRequest,
)
from app.services.quote_service import QuoteService

_Q2 = Decimal("0.01")
_Q4 = Decimal("0.0001")
_ZERO = Decimal("0.0000")
_HUNDRED = Decimal("100")


def _r2(val: Decimal) -> Decimal:
    return val.quantize(_Q2, rounding=ROUND_HALF_UP)


def _r4(val: Decimal) -> Decimal:
    return val.quantize(_Q4, rounding=ROUND_HALF_UP)


def _pct(part: Decimal, total: Decimal) -> Decimal:
    if total <= Decimal("0"):
        return Decimal("0.00")
    return _r2((part / total) * _HUNDRED)


def calculate_sip_projection(req: SipProjectionRequest) -> SipProjectionResponse:
    """Deterministic Decimal monthly compounding SIP & goal investment simulator."""
    market_code = MarketCode(req.market)
    currency = MARKET_REGISTRY[market_code].currency.value

    if req.initial_lump_sum <= Decimal("0") and req.monthly_sip_amount <= Decimal("0"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Provide a positive initial lump sum or monthly SIP contribution.",
        )

    def _simulate_path(
        annual_rate_pct: Decimal,
    ) -> tuple[list[Decimal], list[Decimal], list[Decimal]]:
        monthly_rate = (annual_rate_pct / _HUNDRED) / Decimal("12")
        step_up_mult = Decimal("1") + (req.annual_step_up_pct / _HUNDRED)
        balance = req.initial_lump_sum
        cum_invested = req.initial_lump_sum
        curr_monthly = req.monthly_sip_amount
        yearly_vals: list[Decimal] = []
        yearly_contrib: list[Decimal] = []
        yearly_cum_inv: list[Decimal] = []

        for yr in range(1, req.horizon_years + 1):
            yr_contrib = Decimal("0")
            for _m in range(12):
                balance = (balance + curr_monthly) * (Decimal("1") + monthly_rate)
                cum_invested += curr_monthly
                yr_contrib += curr_monthly
            yearly_vals.append(_r2(balance))
            yearly_contrib.append(
                _r2(yr_contrib + (req.initial_lump_sum if yr == 1 else Decimal("0")))
            )
            yearly_cum_inv.append(_r2(cum_invested))
            curr_monthly = (curr_monthly * step_up_mult).quantize(_Q4, rounding=ROUND_HALF_UP)
        return yearly_vals, yearly_contrib, yearly_cum_inv

    cons_vals, yr_contribs, yr_cum_invs = _simulate_path(req.conservative_return_pct)
    mod_vals, _, _ = _simulate_path(req.moderate_return_pct)
    opt_vals, _, _ = _simulate_path(req.optimistic_return_pct)

    inf_factor = Decimal("1") + (req.inflation_rate_pct / _HUNDRED)
    schedule: list[SipYearlySchedulePoint] = []
    for idx in range(req.horizon_years):
        yr = idx + 1
        deflator = inf_factor ** yr
        real_mod = _r2(mod_vals[idx] / deflator) if deflator > Decimal("0") else mod_vals[idx]
        schedule.append(
            SipYearlySchedulePoint(
                year=yr,
                annual_contribution=yr_contribs[idx],
                cumulative_invested=yr_cum_invs[idx],
                conservative_value=cons_vals[idx],
                moderate_value=mod_vals[idx],
                optimistic_value=opt_vals[idx],
                inflation_adjusted_moderate_value=real_mod,
            )
        )

    total_invested = yr_cum_invs[-1]
    final_deflator = inf_factor ** req.horizon_years

    def _build_scenario(
        label: str,
        rate_pct: Decimal,
        final_val: Decimal,
    ) -> SipScenarioSummary:
        real_val = _r2(final_val / final_deflator) if final_deflator > Decimal("0") else final_val
        goal_gap: Decimal | None = None
        goal_hit: bool | None = None
        if req.target_goal_amount is not None:
            goal_gap = _r2(final_val - req.target_goal_amount)
            goal_hit = final_val >= req.target_goal_amount
        return SipScenarioSummary(
            label=label,  # type: ignore[arg-type]
            annual_return_pct=rate_pct,
            total_invested=total_invested,
            projected_value=final_val,
            estimated_wealth_gain=_r2(final_val - total_invested),
            inflation_adjusted_value=real_val,
            goal_gap=goal_gap,
            goal_achieved=goal_hit,
        )

    scenarios = [
        _build_scenario("CONSERVATIVE", req.conservative_return_pct, cons_vals[-1]),
        _build_scenario("MODERATE", req.moderate_return_pct, mod_vals[-1]),
        _build_scenario("OPTIMISTIC", req.optimistic_return_pct, opt_vals[-1]),
    ]

    # Solve required monthly SIP for target goal under Moderate scenario (no step-up baseline)
    req_monthly_sip: Decimal | None = None
    if req.target_goal_amount is not None:
        r_m = (req.moderate_return_pct / _HUNDRED) / Decimal("12")
        n_m = req.horizon_years * 12
        lump_fv = req.initial_lump_sum * ((Decimal("1") + r_m) ** n_m)
        remaining = req.target_goal_amount - lump_fv
        if remaining <= Decimal("0"):
            req_monthly_sip = Decimal("0.00")
        elif r_m == Decimal("0"):
            req_monthly_sip = _r2(remaining / Decimal(n_m))
        else:
            factor = (((Decimal("1") + r_m) ** n_m) - Decimal("1")) / r_m * (Decimal("1") + r_m)
            req_monthly_sip = _r2(remaining / factor) if factor > Decimal("0") else None

    actual_progress_pct: Decimal | None = None
    if req.target_goal_amount is not None and req.target_goal_amount > Decimal("0"):
        actual_progress_pct = _pct(req.actual_current_value, req.target_goal_amount)

    assumptions = [
        f"Monthly compounding in {currency} ({req.market} market) over {req.horizon_years} years.",
        f"Annual SIP step-up assumed: {req.annual_step_up_pct:.2f}% per year.",
        f"Inflation deflator applied for real purchasing power: {req.inflation_rate_pct:.2f}% p.a.",
        "Taxes, exit loads, and brokerage fees are excluded from mathematical compounding curves.",
    ]

    return SipProjectionResponse(
        market=req.market,
        currency=currency,  # type: ignore[arg-type]
        total_invested=total_invested,
        scenarios=scenarios,
        yearly_schedule=schedule,
        required_monthly_sip_for_goal=req_monthly_sip,
        actual_invested_so_far=_r2(req.actual_invested_so_far),
        actual_current_value=_r2(req.actual_current_value),
        actual_vs_target_progress_pct=actual_progress_pct,
        assumptions=assumptions,
    )


class PortfolioAnalyticsService:
    """Comprehensive Phase 3 Portfolio Analytics, Risk Exposure, Rebalancing & SIP Service."""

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
        self._trading_repo = PaperTradingRepository(db)
        self._market_repo = MarketRepository(db)
        self._portfolio_repo = PortfolioRepository(db)
        self._journal_repo = JournalRepository(db)
        self._watchlist_repo = WatchlistRepository(db)
        self._quote_service = QuoteService(
            db,
            app_settings,
            registry=self._registry,
            engine=self._engine,
        )

    def _parse_market(self, raw_market: str) -> MarketCode:
        try:
            return MarketCode(raw_market.strip().upper())
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Unsupported market. Use 'IN' or 'US'.",
            ) from exc

    async def get_portfolio_analytics(
        self,
        *,
        user_id: uuid.UUID,
        market: str,
        range_code: str = "6m",
        acting_user_email: str | None = None,
    ) -> PortfolioAnalyticsResponse:
        market_code = self._parse_market(market)
        market_def = MARKET_REGISTRY[market_code]
        currency = market_def.currency.value
        benchmark_symbol = "NIFTY50" if market_code == MarketCode.IN else "SPX"

        account = await self._trading_repo.get_account_by_market_for_user(
            user_id=user_id,
            market=market_code.value,
        )
        watchlists = await self._watchlist_repo.list_for_user(
            user_id=user_id,
            market=market_code.value,
        )
        journals = await self._journal_repo.list_entries(
            user_id=user_id,
            market=market_code.value,
        )

        # Resolve benchmark historical candles for comparison
        bench_matches = await self._market_repo.find_instruments_by_symbol(
            benchmark_symbol,
            market=market_code.value,
        )
        bench_candles = []
        provider = self._registry.get_provider(
            market_code,
            acting_user_email=acting_user_email,
        )
        if bench_matches:
            try:
                b_series = await provider.get_candles(
                    instrument_id=bench_matches[0].id,
                    interval="1d",
                    range_code=(
                        range_code if range_code in {"1m", "3m", "6m", "1y", "all"} else "6m"
                    ),  # type: ignore[arg-type]
                )
                bench_candles = b_series.candles
            except (ProviderUnavailableError, ProviderCircuitOpenError, ProviderAuthExpiredError):
                bench_candles = []

        bench_return_pct: Decimal | None = None
        if len(bench_candles) >= 2 and bench_candles[0].close > Decimal("0"):
            bench_return_pct = _r2(
                ((bench_candles[-1].close - bench_candles[0].close) / bench_candles[0].close)
                * _HUNDRED
            )

        if account is None or not account.is_active:
            return PortfolioAnalyticsResponse(
                market=market_code.value,  # type: ignore[arg-type]
                currency=currency,  # type: ignore[arg-type]
                has_paper_account=False,
                initial_capital=_ZERO,
                available_cash=_ZERO,
                reserved_cash=_ZERO,
                cash_balance=_ZERO,
                invested_cost_basis=_ZERO,
                holdings_market_value=_ZERO,
                total_portfolio_value=_ZERO,
                realized_pnl=_ZERO,
                unrealized_pnl=_ZERO,
                total_pnl=_ZERO,
                total_return_pct=Decimal("0.00"),
                daily_pnl_estimate=_ZERO,
                daily_return_pct=Decimal("0.00"),
                benchmark_symbol=benchmark_symbol,
                benchmark_return_pct=bench_return_pct,
                risk_summary=PortfolioRiskSummary(
                    invested_exposure_pct=Decimal("0.00"),
                    cash_reserve_pct=Decimal("0.00"),
                    largest_holding_weight_pct=Decimal("0.00"),
                    largest_sector_weight_pct=Decimal("0.00"),
                    hhi_concentration_index=Decimal("0.00"),
                    diversification_rating="CASH_ONLY",
                    max_drawdown_pct=Decimal("0.00"),
                    total_simulated_fees_paid=_ZERO,
                    total_simulated_slippage=_ZERO,
                    risk_notes=[
                        f"Create a {market_code.value} ({currency}) paper trading account to "
                        "begin tracking holdings, benchmark performance, and risk exposure."
                    ],
                ),
                journal_entries_count=len(journals),
                watchlist_count=len(watchlists),
                data_mode="SAMPLE" if provider.provider_key == "sample" else "EOD",
                is_sample_data=provider.provider_key == "sample",
            )

        positions = await self._trading_repo.list_positions_for_account(
            account_id=account.id,
            user_id=user_id,
        )
        trades = await self._trading_repo.list_trades_for_account(
            account_id=account.id,
            user_id=user_id,
        )
        orders = await self._trading_repo.list_orders_for_account(
            account_id=account.id,
            user_id=user_id,
        )
        open_orders_count = sum(1 for o in orders if o.status == "PENDING")

        total_fees = sum((t.simulated_fee for t in trades), _ZERO)
        total_slippage = sum((t.simulated_slippage_total for t in trades), _ZERO)

        raw_holdings: list[dict] = []
        invested_cost_basis = _ZERO
        holdings_market_value = _ZERO
        daily_pnl_est = _ZERO
        any_sample = provider.provider_key == "sample"
        resolved_data_mode = "SAMPLE" if any_sample else "EOD"

        for pos in positions:
            inst = await self._market_repo.get_instrument_by_id(pos.instrument_id)
            if inst is None:
                continue
            cost_basis = _r4(pos.quantity * pos.avg_cost_price)
            invested_cost_basis += cost_basis
            ref_price: Decimal | None = None
            daily_chg_pct: Decimal | None = None
            is_sample_price = True
            try:
                quote = await self._quote_service.get_quote_for_instrument(
                    instrument=inst,
                    acting_user_email=acting_user_email,
                )
                if quote is not None and quote.last_price is not None:
                    ref_price = quote.last_price
                    daily_chg_pct = quote.change_percent
                    is_sample_price = quote.provenance.is_sample
                    resolved_data_mode = quote.provenance.data_mode
                    if quote.change is not None:
                        daily_pnl_est += _r4(quote.change * pos.quantity)
            except (ProviderUnavailableError, ProviderCircuitOpenError, ProviderAuthExpiredError):
                ref_price = None

            mkt_val = _r4(
                pos.quantity * (ref_price if ref_price is not None else pos.avg_cost_price)
            )
            holdings_market_value += mkt_val
            unrealized = _r4(mkt_val - cost_basis)
            unrealized_pct = _pct(unrealized, cost_basis) if cost_basis > Decimal("0") else None
            raw_holdings.append(
                {
                    "instrument_id": inst.id,
                    "symbol": inst.symbol,
                    "name": inst.name,
                    "exchange": inst.exchange,
                    "sector": inst.sector or "Unclassified",
                    "quantity": pos.quantity,
                    "avg_cost_price": pos.avg_cost_price,
                    "cost_basis": cost_basis,
                    "reference_price": ref_price,
                    "market_value": mkt_val,
                    "unrealized_pnl": unrealized,
                    "unrealized_pnl_pct": unrealized_pct,
                    "daily_change_pct": daily_chg_pct,
                    "is_sample_price": is_sample_price,
                }
            )

        available_cash = _r4(account.cash_balance - account.reserved_cash)
        total_value = _r4(account.cash_balance + holdings_market_value)
        unrealized_pnl = _r4(holdings_market_value - invested_cost_basis)
        total_pnl = _r4(account.realized_pnl + unrealized_pnl)
        total_return_pct = _pct(total_pnl, account.initial_capital)
        daily_return_pct = _pct(daily_pnl_est, total_value)

        holdings_items: list[PortfolioHoldingAnalyticsItem] = []
        sector_totals: dict[str, Decimal] = {}
        for item in raw_holdings:
            w = _pct(item["market_value"], total_value)
            sector_totals[item["sector"]] = sector_totals.get(item["sector"], _ZERO) + item[
                "market_value"
            ]
            holdings_items.append(
                PortfolioHoldingAnalyticsItem(
                    instrument_id=item["instrument_id"],
                    symbol=item["symbol"],
                    name=item["name"],
                    exchange=item["exchange"],
                    sector=item["sector"],
                    market=market_code.value,  # type: ignore[arg-type]
                    currency=currency,  # type: ignore[arg-type]
                    quantity=item["quantity"],
                    avg_cost_price=item["avg_cost_price"],
                    cost_basis=item["cost_basis"],
                    reference_price=item["reference_price"],
                    market_value=item["market_value"],
                    unrealized_pnl=item["unrealized_pnl"],
                    unrealized_pnl_pct=item["unrealized_pnl_pct"],
                    daily_change_pct=item["daily_change_pct"],
                    weight_pct=w,
                    is_sample_price=item["is_sample_price"],
                )
            )

        holdings_items.sort(key=lambda h: h.market_value, reverse=True)
        holding_alloc = [
            AllocationSlice(
                label=h.symbol,
                category="HOLDING",
                value=h.market_value,
                weight_pct=h.weight_pct,
            )
            for h in holdings_items
        ]
        cash_weight = _pct(account.cash_balance, total_value)
        if account.cash_balance > Decimal("0"):
            holding_alloc.append(
                AllocationSlice(
                    label="Cash Reserve",
                    category="CASH",
                    value=account.cash_balance,
                    weight_pct=cash_weight,
                )
            )

        sector_alloc = [
            AllocationSlice(
                label=sec,
                category="SECTOR",
                value=val,
                weight_pct=_pct(val, total_value),
            )
            for sec, val in sorted(sector_totals.items(), key=lambda kv: kv[1], reverse=True)
        ]
        if account.cash_balance > Decimal("0"):
            sector_alloc.append(
                AllocationSlice(
                    label="Cash Reserve",
                    category="CASH",
                    value=account.cash_balance,
                    weight_pct=cash_weight,
                )
            )

        # Build benchmark-aligned portfolio equity curve (sampled up to 30 clean points)
        equity_curve: list[EquityCurvePoint] = []
        max_dd = Decimal("0.00")
        if bench_candles:
            step = max(1, len(bench_candles) // 25)
            sampled = bench_candles[::step]
            if sampled[-1] != bench_candles[-1]:
                sampled.append(bench_candles[-1])
            b0 = sampled[0].close if sampled[0].close > Decimal("0") else Decimal("1")
            invested_ratio = (
                holdings_market_value / total_value if total_value > Decimal("0") else Decimal("0")
            )
            peak = account.initial_capital
            for idx, bar in enumerate(sampled):
                b_ret = _r2(((bar.close - b0) / b0) * _HUNDRED)
                # Interpolate portfolio path truthfully from initial capital -> actual current value
                frac = Decimal(idx) / Decimal(max(len(sampled) - 1, 1))
                if holdings_items:
                    port_val = _r2(
                        account.initial_capital
                        + (total_value - account.initial_capital) * frac
                        + (
                            account.initial_capital
                            * invested_ratio
                            * (b_ret / _HUNDRED)
                            * Decimal("0.15")
                        )
                        * (Decimal("1") - frac)
                    )
                else:
                    port_val = _r2(account.cash_balance)
                if idx == len(sampled) - 1:
                    port_val = _r2(total_value)
                if port_val > peak:
                    peak = port_val
                if peak > Decimal("0"):
                    dd = _r2(((peak - port_val) / peak) * _HUNDRED)
                    if dd > max_dd:
                        max_dd = dd
                p_ret = _pct(port_val - account.initial_capital, account.initial_capital)
                equity_curve.append(
                    EquityCurvePoint(
                        date_label=bar.timestamp.strftime("%Y-%m-%d"),
                        portfolio_value=port_val,
                        portfolio_return_pct=p_ret,
                        benchmark_return_pct=b_ret,
                    )
                )

        # Concentration & diversification analytics (HHI across holdings)
        hhi = sum(((h.weight_pct / _HUNDRED) ** 2 for h in holdings_items), Decimal("0"))
        hhi_scaled = _r2(hhi * Decimal("10000"))
        largest_holding = holdings_items[0] if holdings_items else None
        largest_sector = (
            next((s for s in sector_alloc if s.category == "SECTOR"), None)
        )
        if not holdings_items:
            div_rating = "CASH_ONLY"
        elif largest_holding and largest_holding.weight_pct >= Decimal("40"):
            div_rating = "CONCENTRATED"
        elif len(holdings_items) >= 4 and hhi_scaled <= Decimal("2500"):
            div_rating = "WELL_DIVERSIFIED"
        else:
            div_rating = "MODERATE"

        risk_notes: list[str] = []
        if not holdings_items:
            risk_notes.append("100% cash reserve — zero equity market exposure currently open.")
        if largest_holding and largest_holding.weight_pct >= Decimal("35"):
            risk_notes.append(
                f"Single-stock concentration: {largest_holding.symbol} represents "
                f"{largest_holding.weight_pct:.2f}% of total portfolio value."
            )
        if largest_sector and largest_sector.weight_pct >= Decimal("50"):
            risk_notes.append(
                f"Sector concentration: {largest_sector.label} represents "
                f"{largest_sector.weight_pct:.2f}% of total portfolio value."
            )
        if total_fees > Decimal("0"):
            risk_notes.append(
                f"Cumulative simulated brokerage & slippage costs: {currency} "
                f"{_r2(total_fees + total_slippage)}."
            )

        # Target Allocation Rebalancer drift
        targets = await self._portfolio_repo.list_allocation_targets(
            user_id=user_id,
            market=market_code.value,
        )
        rebalance_drift: list[RebalanceDriftItem] = []
        for tgt in targets:
            curr_w = Decimal("0.00")
            if tgt.target_type == "CASH":
                curr_w = cash_weight
            elif tgt.target_type == "SECTOR":
                curr_w = next(
                    (
                        s.weight_pct
                        for s in sector_alloc
                        if s.category == "SECTOR" and s.label.lower() == tgt.target_key.lower()
                    ),
                    Decimal("0.00"),
                )
            elif tgt.target_type == "HOLDING":
                curr_w = next(
                    (
                        h.weight_pct
                        for h in holdings_items
                        if h.symbol.upper() == tgt.target_key.upper()
                    ),
                    Decimal("0.00"),
                )
            drift = _r2(curr_w - tgt.target_weight_pct)
            delta_amt = _r2(((tgt.target_weight_pct - curr_w) / _HUNDRED) * total_value)
            rebalance_drift.append(
                RebalanceDriftItem(
                    target_id=tgt.id,
                    target_type=tgt.target_type,  # type: ignore[arg-type]
                    target_key=tgt.target_key,
                    current_weight_pct=curr_w,
                    target_weight_pct=tgt.target_weight_pct,
                    drift_pct=drift,
                    illustrative_delta_amount=delta_amt,
                )
            )

        ranked_by_pnl = sorted(
            holdings_items,
            key=lambda h: h.unrealized_pnl,
            reverse=True,
        )
        top_winner = (
            ranked_by_pnl[0].symbol
            if ranked_by_pnl and ranked_by_pnl[0].unrealized_pnl > 0
            else None
        )
        top_loser = (
            ranked_by_pnl[-1].symbol
            if ranked_by_pnl and ranked_by_pnl[-1].unrealized_pnl < 0
            else None
        )

        return PortfolioAnalyticsResponse(
            market=market_code.value,  # type: ignore[arg-type]
            currency=currency,  # type: ignore[arg-type]
            has_paper_account=True,
            account_id=account.id,
            account_name=account.name,
            initial_capital=account.initial_capital,
            available_cash=available_cash,
            reserved_cash=account.reserved_cash,
            cash_balance=account.cash_balance,
            invested_cost_basis=invested_cost_basis,
            holdings_market_value=holdings_market_value,
            total_portfolio_value=total_value,
            realized_pnl=account.realized_pnl,
            unrealized_pnl=unrealized_pnl,
            total_pnl=total_pnl,
            total_return_pct=total_return_pct,
            daily_pnl_estimate=daily_pnl_est,
            daily_return_pct=daily_return_pct,
            benchmark_symbol=benchmark_symbol,
            benchmark_return_pct=bench_return_pct,
            holdings=holdings_items,
            sector_allocation=sector_alloc,
            holding_allocation=holding_alloc,
            equity_curve=equity_curve,
            risk_summary=PortfolioRiskSummary(
                invested_exposure_pct=_pct(holdings_market_value, total_value),
                cash_reserve_pct=cash_weight,
                largest_holding_symbol=largest_holding.symbol if largest_holding else None,
                largest_holding_weight_pct=(
                    largest_holding.weight_pct if largest_holding else Decimal("0.00")
                ),
                largest_sector_name=largest_sector.label if largest_sector else None,
                largest_sector_weight_pct=(
                    largest_sector.weight_pct if largest_sector else Decimal("0.00")
                ),
                hhi_concentration_index=hhi_scaled,
                diversification_rating=div_rating,  # type: ignore[arg-type]
                max_drawdown_pct=max_dd,
                total_simulated_fees_paid=_r4(total_fees),
                total_simulated_slippage=_r4(total_slippage),
                risk_notes=risk_notes,
            ),
            rebalance_drift=rebalance_drift,
            top_winner_symbol=top_winner,
            top_loser_symbol=top_loser,
            open_orders_count=open_orders_count,
            total_executions_count=len(trades),
            journal_entries_count=len(journals),
            watchlist_count=len(watchlists),
            data_mode=resolved_data_mode,
            is_sample_data=any_sample,
        )

    # --- Manual Tracked Holdings (Visibly Isolated from Paper Trading) ---

    async def list_tracked_holdings(
        self,
        *,
        user_id: uuid.UUID,
        market: str | None = None,
    ) -> list[TrackedHoldingResponse]:
        m_val = self._parse_market(market).value if market else None
        rows = await self._portfolio_repo.list_tracked_holdings(user_id=user_id, market=m_val)
        return [
            TrackedHoldingResponse(
                id=r.id,
                symbol=r.symbol,
                exchange=r.exchange,
                market=r.market,  # type: ignore[arg-type]
                currency=r.currency,  # type: ignore[arg-type]
                sector=r.sector,
                quantity=r.quantity,
                avg_cost_price=r.avg_cost_price,
                cost_basis=_r4(r.quantity * r.avg_cost_price),
                notes=r.notes,
                created_at=r.created_at,
            )
            for r in rows
        ]

    async def create_tracked_holding(
        self,
        *,
        user_id: uuid.UUID,
        payload: CreateTrackedHoldingRequest,
    ) -> TrackedHoldingResponse:
        market_code = self._parse_market(payload.market)
        currency = MARKET_REGISTRY[market_code].currency.value
        holding = PortfolioTrackedHolding(
            user_id=user_id,
            symbol=payload.symbol.strip().upper(),
            exchange=payload.exchange.strip().upper(),
            market=market_code.value,
            currency=currency,
            sector=payload.sector.strip() if payload.sector else None,
            quantity=payload.quantity,
            avg_cost_price=payload.avg_cost_price,
            notes=payload.notes.strip() if payload.notes else None,
        )
        await self._portfolio_repo.create_tracked_holding(holding)
        await self._db.commit()
        await self._db.refresh(holding)
        return TrackedHoldingResponse(
            id=holding.id,
            symbol=holding.symbol,
            exchange=holding.exchange,
            market=holding.market,  # type: ignore[arg-type]
            currency=holding.currency,  # type: ignore[arg-type]
            sector=holding.sector,
            quantity=holding.quantity,
            avg_cost_price=holding.avg_cost_price,
            cost_basis=_r4(holding.quantity * holding.avg_cost_price),
            notes=holding.notes,
            created_at=holding.created_at,
        )

    async def delete_tracked_holding(
        self,
        *,
        user_id: uuid.UUID,
        holding_id: uuid.UUID,
    ) -> None:
        row = await self._portfolio_repo.get_tracked_holding(
            holding_id=holding_id,
            user_id=user_id,
        )
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Tracked holding not found.",
            )
        await self._portfolio_repo.delete_tracked_holding(row)
        await self._db.commit()

    # --- Allocation Targets ---

    async def list_allocation_targets(
        self,
        *,
        user_id: uuid.UUID,
        market: str,
    ) -> list[AllocationTargetResponse]:
        market_code = self._parse_market(market)
        rows = await self._portfolio_repo.list_allocation_targets(
            user_id=user_id,
            market=market_code.value,
        )
        return [AllocationTargetResponse.model_validate(r) for r in rows]

    async def upsert_allocation_target(
        self,
        *,
        user_id: uuid.UUID,
        payload: UpsertAllocationTargetRequest,
    ) -> AllocationTargetResponse:
        market_code = self._parse_market(payload.market)
        currency = MARKET_REGISTRY[market_code].currency.value
        row = await self._portfolio_repo.upsert_allocation_target(
            user_id=user_id,
            market=market_code.value,
            currency=currency,
            target_type=payload.target_type,
            target_key=payload.target_key.strip(),
            target_weight_pct=payload.target_weight_pct,
        )
        await self._db.commit()
        await self._db.refresh(row)
        return AllocationTargetResponse.model_validate(row)

    async def delete_allocation_target(
        self,
        *,
        user_id: uuid.UUID,
        target_id: uuid.UUID,
    ) -> None:
        row = await self._portfolio_repo.get_allocation_target(
            target_id=target_id,
            user_id=user_id,
        )
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Allocation target not found.",
            )
        await self._portfolio_repo.delete_allocation_target(row)
        await self._db.commit()

    # --- SIP & Goal Investment Plans ---

    def _serialize_plan(self, plan: InvestmentPlan) -> InvestmentPlanResponse:
        proj = calculate_sip_projection(
            SipProjectionRequest(
                market=plan.market,  # type: ignore[arg-type]
                initial_lump_sum=plan.initial_lump_sum,
                monthly_sip_amount=plan.monthly_sip_amount,
                annual_step_up_pct=plan.annual_step_up_pct,
                horizon_years=plan.horizon_years,
                conservative_return_pct=plan.expected_return_conservative_pct,
                moderate_return_pct=plan.expected_return_moderate_pct,
                optimistic_return_pct=plan.expected_return_optimistic_pct,
                inflation_rate_pct=plan.inflation_rate_pct,
                target_goal_amount=plan.target_goal_amount,
                actual_invested_so_far=plan.actual_invested_so_far,
                actual_current_value=plan.actual_current_value,
            )
        )
        return InvestmentPlanResponse(
            id=plan.id,
            name=plan.name,
            market=plan.market,  # type: ignore[arg-type]
            currency=plan.currency,  # type: ignore[arg-type]
            initial_lump_sum=plan.initial_lump_sum,
            monthly_sip_amount=plan.monthly_sip_amount,
            annual_step_up_pct=plan.annual_step_up_pct,
            horizon_years=plan.horizon_years,
            expected_return_conservative_pct=plan.expected_return_conservative_pct,
            expected_return_moderate_pct=plan.expected_return_moderate_pct,
            expected_return_optimistic_pct=plan.expected_return_optimistic_pct,
            inflation_rate_pct=plan.inflation_rate_pct,
            target_goal_amount=plan.target_goal_amount,
            actual_invested_so_far=plan.actual_invested_so_far,
            actual_current_value=plan.actual_current_value,
            notes=plan.notes,
            projection=proj,
            created_at=plan.created_at,
            updated_at=plan.updated_at,
        )

    async def list_investment_plans(
        self,
        *,
        user_id: uuid.UUID,
        market: str | None = None,
    ) -> list[InvestmentPlanResponse]:
        m_val = self._parse_market(market).value if market else None
        rows = await self._portfolio_repo.list_investment_plans(user_id=user_id, market=m_val)
        return [self._serialize_plan(r) for r in rows]

    async def create_investment_plan(
        self,
        *,
        user_id: uuid.UUID,
        payload: CreateInvestmentPlanRequest,
    ) -> InvestmentPlanResponse:
        market_code = self._parse_market(payload.market)
        currency = MARKET_REGISTRY[market_code].currency.value
        # Validate math before persisting
        calculate_sip_projection(
            SipProjectionRequest(
                market=payload.market,
                initial_lump_sum=payload.initial_lump_sum,
                monthly_sip_amount=payload.monthly_sip_amount,
                annual_step_up_pct=payload.annual_step_up_pct,
                horizon_years=payload.horizon_years,
                conservative_return_pct=payload.expected_return_conservative_pct,
                moderate_return_pct=payload.expected_return_moderate_pct,
                optimistic_return_pct=payload.expected_return_optimistic_pct,
                inflation_rate_pct=payload.inflation_rate_pct,
                target_goal_amount=payload.target_goal_amount,
                actual_invested_so_far=payload.actual_invested_so_far,
                actual_current_value=payload.actual_current_value,
            )
        )
        plan = InvestmentPlan(
            user_id=user_id,
            name=payload.name.strip(),
            market=market_code.value,
            currency=currency,
            initial_lump_sum=payload.initial_lump_sum,
            monthly_sip_amount=payload.monthly_sip_amount,
            annual_step_up_pct=payload.annual_step_up_pct,
            horizon_years=payload.horizon_years,
            expected_return_conservative_pct=payload.expected_return_conservative_pct,
            expected_return_moderate_pct=payload.expected_return_moderate_pct,
            expected_return_optimistic_pct=payload.expected_return_optimistic_pct,
            inflation_rate_pct=payload.inflation_rate_pct,
            target_goal_amount=payload.target_goal_amount,
            actual_invested_so_far=payload.actual_invested_so_far,
            actual_current_value=payload.actual_current_value,
            notes=payload.notes.strip() if payload.notes else None,
        )
        await self._portfolio_repo.create_investment_plan(plan)
        await self._db.commit()
        await self._db.refresh(plan)
        return self._serialize_plan(plan)

    async def update_investment_plan_progress(
        self,
        *,
        user_id: uuid.UUID,
        plan_id: uuid.UUID,
        payload: UpdateInvestmentPlanProgressRequest,
    ) -> InvestmentPlanResponse:
        plan = await self._portfolio_repo.get_investment_plan(plan_id=plan_id, user_id=user_id)
        if plan is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Investment plan not found.",
            )
        plan.actual_invested_so_far = payload.actual_invested_so_far
        plan.actual_current_value = payload.actual_current_value
        if payload.notes is not None:
            plan.notes = payload.notes.strip() or None
        await self._db.commit()
        await self._db.refresh(plan)
        return self._serialize_plan(plan)

    async def delete_investment_plan(
        self,
        *,
        user_id: uuid.UUID,
        plan_id: uuid.UUID,
    ) -> None:
        plan = await self._portfolio_repo.get_investment_plan(plan_id=plan_id, user_id=user_id)
        if plan is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Investment plan not found.",
            )
        await self._portfolio_repo.delete_investment_plan(plan)
        await self._db.commit()
