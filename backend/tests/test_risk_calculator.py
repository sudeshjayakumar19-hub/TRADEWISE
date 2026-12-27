from __future__ import annotations

from decimal import Decimal

from httpx import AsyncClient


async def test_risk_calculator_decimal_accuracy_inr_and_usd(client: AsyncClient) -> None:
    # India (INR) exact Decimal calculation with fees
    res_in = await client.post(
        "/api/v1/risk-calculator/calculate",
        json={
            "market": "IN",
            "symbol": "reliance",
            "account_capital": "500000",
            "risk_percent": "1.0",
            "entry_price": "1280.00",
            "stop_loss_price": "1235.00",
            "target_price": "1370.00",
            "brokerage_fee_bps": "10",
            "flat_fee_per_order": "20",
            "other_fees": "25",
        },
    )
    assert res_in.status_code == 200, res_in.text
    data_in = res_in.json()
    assert data_in["market"] == "IN"
    assert data_in["currency"] == "INR"
    assert data_in["symbol"] == "RELIANCE"
    assert data_in["is_estimate"] is True
    assert Decimal(data_in["max_risk_amount"]) == Decimal("5000.00")
    assert Decimal(data_in["risk_per_share"]) == Decimal("45.0000")
    assert Decimal(data_in["reward_per_share"]) == Decimal("90.0000")
    assert Decimal(data_in["risk_reward_ratio"]) == Decimal("2.00")
    # Effective risk per share = 45 + (1280 + 1235) * 0.001 = 47.515
    # Effective budget = 5000 - (40 + 25) = 4935 -> floor(4935 / 47.515) = 103 whole shares
    assert data_in["suggested_quantity"] == 103
    assert data_in["constrained_by"] == "RISK_BUDGET"
    assert Decimal(data_in["estimated_max_loss"]) <= Decimal("5000.00")
    assert Decimal(data_in["total_position_value"]) == Decimal("131840.00")
    assert Decimal(data_in["remaining_capital"]) > Decimal("0")
    assert len(data_in["explanations"]) >= 5

    # US (USD) exact Decimal calculation capped by cash capital (no leverage)
    res_us = await client.post(
        "/api/v1/risk-calculator/calculate",
        json={
            "market": "US",
            "symbol": "AAPL",
            "account_capital": "5000",
            "risk_percent": "10.0",
            "entry_price": "200.00",
            "stop_loss_price": "195.00",
            "target_price": "215.00",
            "brokerage_fee_bps": "0",
            "flat_fee_per_order": "0",
            "other_fees": "0",
        },
    )
    assert res_us.status_code == 200, res_us.text
    data_us = res_us.json()
    assert data_us["market"] == "US"
    assert data_us["currency"] == "USD"
    # Risk budget allows 500 / 5 = 100 shares, but $5,000 capital caps at 25 whole shares
    assert data_us["raw_risk_based_quantity"] == 100
    assert data_us["max_affordable_quantity"] == 25
    assert data_us["suggested_quantity"] == 25
    assert data_us["constrained_by"] == "CAPITAL_LIMIT"
    assert Decimal(data_us["capital_exposed_percent"]) == Decimal("100.00")
    assert Decimal(data_us["remaining_capital"]) == Decimal("0.00")
    assert any("capped" in w.lower() for w in data_us["warnings"])


async def test_risk_calculator_validation_rejects_invalid_and_impossible_inputs(
    client: AsyncClient,
) -> None:
    # Stop-loss >= entry rejected
    r1 = await client.post(
        "/api/v1/risk-calculator/calculate",
        json={
            "market": "IN",
            "account_capital": "100000",
            "risk_percent": "1",
            "entry_price": "500",
            "stop_loss_price": "500",
            "target_price": "550",
        },
    )
    assert r1.status_code == 422

    # Target <= entry rejected
    r2 = await client.post(
        "/api/v1/risk-calculator/calculate",
        json={
            "market": "US",
            "account_capital": "10000",
            "risk_percent": "1",
            "entry_price": "100",
            "stop_loss_price": "95",
            "target_price": "99",
        },
    )
    assert r2.status_code == 422

    # Negative capital / invalid risk % rejected
    r3 = await client.post(
        "/api/v1/risk-calculator/calculate",
        json={
            "market": "IN",
            "account_capital": "-50000",
            "risk_percent": "1",
            "entry_price": "100",
            "stop_loss_price": "95",
            "target_price": "110",
        },
    )
    assert r3.status_code == 422

    r4 = await client.post(
        "/api/v1/risk-calculator/calculate",
        json={
            "market": "IN",
            "account_capital": "50000",
            "risk_percent": "150",
            "entry_price": "100",
            "stop_loss_price": "95",
            "target_price": "110",
        },
    )
    assert r4.status_code == 422

    # Impossible 0-share quantity (risk budget too small for 1 share) rejected with 422
    r5 = await client.post(
        "/api/v1/risk-calculator/calculate",
        json={
            "market": "IN",
            "account_capital": "5000",
            "risk_percent": "0.5",
            "entry_price": "1200",
            "stop_loss_price": "1100",
            "target_price": "1400",
        },
    )
    assert r5.status_code == 422
    assert "0 whole shares" in r5.json()["detail"]

    # Worked examples endpoint returns both IN and US scenarios
    ex_res = await client.get("/api/v1/risk-calculator/examples")
    assert ex_res.status_code == 200
    examples = ex_res.json()
    assert len(examples) == 2
    assert {e["market"] for e in examples} == {"IN", "US"}
    assert {e["currency"] for e in examples} == {"INR", "USD"}
