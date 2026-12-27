from __future__ import annotations

from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal

from fastapi import HTTPException, status

from app.schemas.risk_calculator import (
    CalculationExplanationItem,
    CurrencyValue,
    RiskCalculationRequest,
    RiskCalculationResponse,
    RiskWorkedExampleResponse,
)

MONEY_Q = Decimal("0.01")
PRICE_Q = Decimal("0.0001")
RATIO_Q = Decimal("0.01")
BPS_DIVISOR = Decimal("10000")
HUNDRED = Decimal("100")

DISCLAIMER = (
    "Hypothetical position-sizing estimate for educational risk control only — "
    "never a guaranteed outcome, live quote, buy/sell recommendation, or order submission."
)


def _q2(value: Decimal) -> Decimal:
    return value.quantize(MONEY_Q, rounding=ROUND_HALF_UP)


def _q4(value: Decimal) -> Decimal:
    return value.quantize(PRICE_Q, rounding=ROUND_HALF_UP)


def _currency_for_market(market: str) -> CurrencyValue:
    return "INR" if market == "IN" else "USD"


def _fmt_money(amount: Decimal, currency: CurrencyValue) -> str:
    symbol = "₹" if currency == "INR" else "$"
    return f"{symbol}{_q2(amount):,.2f}"


class RiskCalculatorService:
    """Deterministic Decimal-only position sizing and risk/reward calculator."""

    def calculate(self, req: RiskCalculationRequest) -> RiskCalculationResponse:
        currency = _currency_for_market(req.market)
        capital = req.account_capital
        risk_pct = req.risk_percent
        entry = req.entry_price
        stop = req.stop_loss_price
        target = req.target_price
        fee_bps = req.brokerage_fee_bps
        flat_fee = req.flat_fee_per_order
        other_fees = req.other_fees

        fee_rate = fee_bps / BPS_DIVISOR

        max_risk_amount = _q2(capital * (risk_pct / HUNDRED))
        risk_per_share = _q4(entry - stop)
        reward_per_share = _q4(target - entry)

        # Whole-share quantity respecting both risk budget (including round-trip fees)
        # and available virtual capital (no leverage in Phase 1).
        fixed_round_trip_fees = (flat_fee * Decimal("2")) + other_fees
        per_share_stop_bps_fee = (entry + stop) * fee_rate
        effective_risk_per_share = risk_per_share + per_share_stop_bps_fee
        effective_risk_budget = max_risk_amount - fixed_round_trip_fees

        if effective_risk_budget <= 0:
            raw_risk_qty = 0
        else:
            raw_risk_qty = int(
                (effective_risk_budget / effective_risk_per_share).to_integral_value(
                    rounding=ROUND_FLOOR
                )
            )

        entry_cost_per_share = entry * (Decimal("1") + fee_rate)
        capital_after_entry_fixed = capital - flat_fee - other_fees
        if capital_after_entry_fixed <= 0:
            max_affordable_qty = 0
        else:
            max_affordable_qty = int(
                (capital_after_entry_fixed / entry_cost_per_share).to_integral_value(
                    rounding=ROUND_FLOOR
                )
            )

        suggested_qty = min(raw_risk_qty, max_affordable_qty)
        if suggested_qty < 1:
            if max_affordable_qty < 1:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=(
                        f"Impossible quantity (0 whole shares): entry price "
                        f"{_fmt_money(entry, currency)} plus estimated entry fees exceeds "
                        f"available virtual capital ({_fmt_money(capital, currency)})."
                    ),
                )
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    "Impossible quantity (0 whole shares): maximum monetary risk "
                    f"({_fmt_money(max_risk_amount, currency)}) is below the risk on 1 share "
                    f"({_fmt_money(risk_per_share, currency)}) plus estimated round-trip fees "
                    f"({_fmt_money(fixed_round_trip_fees + per_share_stop_bps_fee, currency)})."
                ),
            )

        constrained_by = (
            "CAPITAL_LIMIT" if max_affordable_qty < raw_risk_qty else "RISK_BUDGET"
        )

        qty_dec = Decimal(suggested_qty)
        position_value = _q2(entry * qty_dec)

        entry_fee = _q2(flat_fee + (position_value * fee_rate))
        stop_exit_value = _q2(stop * qty_dec)
        stop_exit_fee = _q2(flat_fee + (stop_exit_value * fee_rate))
        total_fees_at_stop = _q2(entry_fee + stop_exit_fee + other_fees)

        target_exit_value = _q2(target * qty_dec)
        target_exit_fee = _q2(flat_fee + (target_exit_value * fee_rate))
        total_fees_at_target = _q2(entry_fee + target_exit_fee + other_fees)

        estimated_max_loss = _q2((risk_per_share * qty_dec) + total_fees_at_stop)
        gross_potential_profit = _q2(reward_per_share * qty_dec)
        potential_profit_at_target = _q2(gross_potential_profit - total_fees_at_target)

        risk_reward_ratio = _q2(reward_per_share / risk_per_share)
        net_risk_reward_ratio = (
            _q2(potential_profit_at_target / estimated_max_loss)
            if estimated_max_loss > 0
            else Decimal("0.00")
        )

        capital_exposed_percent = _q2((position_value / capital) * HUNDRED)
        remaining_capital = _q2(capital - position_value - entry_fee - other_fees)
        if remaining_capital < Decimal("0.00"):
            remaining_capital = Decimal("0.00")

        warnings: list[str] = []
        if risk_pct > Decimal("2"):
            warnings.append(
                f"Risk per trade ({_q2(risk_pct)}%) exceeds the commonly taught 1%–2% capital "
                "risk guideline for beginners."
            )
        if constrained_by == "CAPITAL_LIMIT":
            warnings.append(
                f"Risk budget allowed {raw_risk_qty} shares, capped at {max_affordable_qty} whole "
                "shares to stay within 100% cash capital (no leverage in Phase 1)."
            )
        if net_risk_reward_ratio < Decimal("1.50"):
            warnings.append(
                f"Fee-adjusted Risk/Reward ({net_risk_reward_ratio}:1) is below 1.5:1; review "
                "whether estimated fees or tight target spacing erode trade expectancy."
            )
        if potential_profit_at_target <= Decimal("0.00"):
            warnings.append(
                "Estimated fees at target consume the entire gross price gain on this sizing."
            )

        explanations = [
            CalculationExplanationItem(
                label="Maximum Acceptable Risk",
                formula=f"{_fmt_money(capital, currency)} × {_q2(risk_pct)}%",
                value=_fmt_money(max_risk_amount, currency),
                meaning=(
                    "The maximum virtual capital you are willing to lose if the stop-loss triggers."
                ),
            ),
            CalculationExplanationItem(
                label="Risk per Share",
                formula=f"{_fmt_money(entry, currency)} − {_fmt_money(stop, currency)}",
                value=_fmt_money(risk_per_share, currency),
                meaning="Price distance between your planned long entry and stop-loss exit.",
            ),
            CalculationExplanationItem(
                label="Suggested Whole-Share Quantity",
                formula="floor((Max Risk − Fixed Fees) ÷ (Risk/Share + Fee/Share))",
                value=f"{suggested_qty:,} shares",
                meaning=(
                    "Rounded DOWN to whole equity shares and capped by available cash so your "
                    "hypothetical stop-loss does not exceed your risk budget."
                ),
            ),
            CalculationExplanationItem(
                label="Estimated Max Loss (incl. Fees)",
                formula=(
                    f"({suggested_qty:,} × {_fmt_money(risk_per_share, currency)}) + "
                    f"{_fmt_money(total_fees_at_stop, currency)}"
                ),
                value=_fmt_money(estimated_max_loss, currency),
                meaning=(
                    "Price loss at stop-loss plus estimated entry, stop-exit, and fixed fees "
                    "(excludes real-world gap risk or slippage)."
                ),
            ),
            CalculationExplanationItem(
                label="Potential Profit at Target (net of Fees)",
                formula=(
                    f"({suggested_qty:,} × {_fmt_money(reward_per_share, currency)}) − "
                    f"{_fmt_money(total_fees_at_target, currency)}"
                ),
                value=_fmt_money(potential_profit_at_target, currency),
                meaning=(
                    "Hypothetical net gain if price reaches target — a mathematical scenario, "
                    "not a forecast or guarantee."
                ),
            ),
            CalculationExplanationItem(
                label="Risk / Reward Ratio",
                formula=(
                    f"{_fmt_money(reward_per_share, currency)} ÷ "
                    f"{_fmt_money(risk_per_share, currency)}"
                ),
                value=f"1 : {risk_reward_ratio} (Net 1 : {net_risk_reward_ratio})",
                meaning=(
                    "Shows hypothetical units of reward per 1 unit of risk before and after "
                    "estimated brokerage costs."
                ),
            ),
        ]

        return RiskCalculationResponse(
            market=req.market,
            currency=currency,
            symbol=req.symbol.strip().upper() if req.symbol else None,
            account_capital=_q2(capital),
            risk_percent=_q2(risk_pct),
            entry_price=_q4(entry),
            stop_loss_price=_q4(stop),
            target_price=_q4(target),
            brokerage_fee_bps=_q4(fee_bps),
            flat_fee_per_order=_q2(flat_fee),
            other_fees=_q2(other_fees),
            max_risk_amount=max_risk_amount,
            risk_per_share=risk_per_share,
            reward_per_share=reward_per_share,
            suggested_quantity=suggested_qty,
            raw_risk_based_quantity=raw_risk_qty,
            max_affordable_quantity=max_affordable_qty,
            constrained_by=constrained_by,
            total_position_value=position_value,
            estimated_entry_fee=entry_fee,
            estimated_stop_exit_fee=stop_exit_fee,
            estimated_target_exit_fee=target_exit_fee,
            estimated_total_fees_at_stop=total_fees_at_stop,
            estimated_total_fees_at_target=total_fees_at_target,
            estimated_max_loss=estimated_max_loss,
            gross_potential_profit=gross_potential_profit,
            potential_profit_at_target=potential_profit_at_target,
            risk_reward_ratio=risk_reward_ratio,
            net_risk_reward_ratio=net_risk_reward_ratio,
            capital_exposed_percent=capital_exposed_percent,
            remaining_capital=remaining_capital,
            warnings=warnings,
            explanations=explanations,
            is_estimate=True,
            disclaimer=DISCLAIMER,
        )

    def get_worked_examples(self) -> list[RiskWorkedExampleResponse]:
        """Return realistic India (INR) and US (USD) worked sizing examples."""
        examples_spec = [
            (
                "india-nse-1pct-swing",
                "India (NSE · INR): 1% Risk Discipline on RELIANCE",
                (
                    "A learner with ₹5,00,000 virtual capital limits single-trade risk to 1% "
                    "(₹5,000), places a stop ₹45 below entry, and targets a 2:1 price reward "
                    "while accounting for ₹20/order simulated flat brokerage and 10 bps fees."
                ),
                RiskCalculationRequest(
                    market="IN",
                    symbol="RELIANCE",
                    account_capital=Decimal("500000"),
                    risk_percent=Decimal("1.0"),
                    entry_price=Decimal("1280.00"),
                    stop_loss_price=Decimal("1235.00"),
                    target_price=Decimal("1370.00"),
                    brokerage_fee_bps=Decimal("10"),
                    flat_fee_per_order=Decimal("20"),
                    other_fees=Decimal("25"),
                ),
            ),
            (
                "us-nasdaq-1-5pct-pullback",
                "United States (NASDAQ · USD): 1.5% Risk on AAPL Pullback",
                (
                    "A learner with $25,000 USD virtual capital risks 1.5% ($375) on a planned "
                    "long pullback entry with a $6.50 stop distance and $16.25 target distance "
                    "(2.5:1 price R:R) using low per-order simulated US fees."
                ),
                RiskCalculationRequest(
                    market="US",
                    symbol="AAPL",
                    account_capital=Decimal("25000"),
                    risk_percent=Decimal("1.5"),
                    entry_price=Decimal("225.00"),
                    stop_loss_price=Decimal("218.50"),
                    target_price=Decimal("241.25"),
                    brokerage_fee_bps=Decimal("2"),
                    flat_fee_per_order=Decimal("1"),
                    other_fees=Decimal("0"),
                ),
            ),
        ]

        return [
            RiskWorkedExampleResponse(
                id=ex_id,
                title=title,
                market=req.market,
                currency=_currency_for_market(req.market),
                symbol=req.symbol or "",
                scenario_summary=summary,
                inputs=req,
                result=self.calculate(req),
            )
            for ex_id, title, summary, req in examples_spec
        ]
