from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

AlertRuleType = Literal[
    "PRICE_ABOVE",
    "PRICE_BELOW",
    "PCT_CHANGE",
    "VOLUME_SPIKE",
    "INDICATOR_RSI_ABOVE",
    "INDICATOR_RSI_BELOW",
    "INDICATOR_MA_CROSS",
    "WATCHLIST_MOVE",
    "PORTFOLIO_DRAWDOWN",
    "EARNINGS_EVENT",
    "MARKET_NEWS",
    "PROVIDER_TOKEN_EXPIRY",
]

NotificationCategory = Literal[
    "PRICE_ALERT",
    "INDICATOR_ALERT",
    "WATCHLIST",
    "PORTFOLIO",
    "EVENT",
    "NEWS",
    "SYSTEM_PROVIDER",
]

_SYMBOL_REQUIRED_RULES = {
    "PRICE_ABOVE",
    "PRICE_BELOW",
    "PCT_CHANGE",
    "VOLUME_SPIKE",
    "INDICATOR_RSI_ABOVE",
    "INDICATOR_RSI_BELOW",
    "INDICATOR_MA_CROSS",
    "EARNINGS_EVENT",
    "MARKET_NEWS",
}

_THRESHOLD_REQUIRED_RULES = {
    "PRICE_ABOVE",
    "PRICE_BELOW",
    "PCT_CHANGE",
    "VOLUME_SPIKE",
    "INDICATOR_RSI_ABOVE",
    "INDICATOR_RSI_BELOW",
    "WATCHLIST_MOVE",
    "PORTFOLIO_DRAWDOWN",
}


class CreateAlertRuleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    market: Literal["IN", "US"]
    symbol: str | None = Field(default=None, max_length=32)
    rule_type: AlertRuleType
    threshold_value: Decimal | None = Field(default=None, ge=Decimal("0"))
    secondary_param: str | None = Field(default=None, max_length=64)
    cooldown_minutes: int = Field(default=60, ge=1, le=10080)
    notify_in_app: bool = True
    notify_push: bool = False
    notes: str | None = Field(default=None, max_length=240)

    @model_validator(mode="after")
    def validate_rule(self) -> CreateAlertRuleRequest:
        if self.rule_type in _SYMBOL_REQUIRED_RULES and not (self.symbol and self.symbol.strip()):
            raise ValueError(f"Rule type {self.rule_type} requires a stock symbol.")
        if self.rule_type in _THRESHOLD_REQUIRED_RULES and self.threshold_value is None:
            raise ValueError(f"Rule type {self.rule_type} requires a threshold_value.")
        if self.rule_type in {"INDICATOR_RSI_ABOVE", "INDICATOR_RSI_BELOW"} and (
            self.threshold_value is not None and self.threshold_value > Decimal("100")
        ):
            raise ValueError("RSI threshold must be between 0 and 100.")
        return self


class UpdateAlertRuleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_active: bool | None = None
    threshold_value: Decimal | None = Field(default=None, ge=Decimal("0"))
    cooldown_minutes: int | None = Field(default=None, ge=1, le=10080)
    notify_in_app: bool | None = None
    notify_push: bool | None = None
    notes: str | None = Field(default=None, max_length=240)


class AlertRuleResponse(BaseModel):
    id: uuid.UUID
    market: Literal["IN", "US"]
    symbol: str | None
    rule_type: AlertRuleType
    threshold_value: Decimal | None
    secondary_param: str | None
    cooldown_minutes: int
    is_active: bool
    notify_in_app: bool
    notify_push: bool
    last_triggered_at: datetime | None
    trigger_count: int
    notes: str | None
    created_at: datetime


class NotificationItemResponse(BaseModel):
    id: uuid.UUID
    alert_rule_id: uuid.UUID | None
    category: NotificationCategory
    severity: Literal["INFO", "WARNING", "HIGH"]
    title: str
    body: str
    action_url: str | None
    is_read: bool
    read_at: datetime | None
    delivered_push: bool
    provenance_label: str
    created_at: datetime


class NotificationInboxResponse(BaseModel):
    notifications: list[NotificationItemResponse]
    unread_count: int
    total_count: int


class AlertEvaluationSummaryResponse(BaseModel):
    rules_evaluated: int
    triggered_count: int
    suppressed_stale_count: int
    suppressed_cooldown_or_quiet_count: int
    created_notifications: list[NotificationItemResponse]


class NotificationPreferenceResponse(BaseModel):
    in_app_enabled: bool
    push_enabled: bool
    quiet_hours_enabled: bool
    quiet_start_hour_utc: int
    quiet_end_hour_utc: int
    max_notifications_per_hour: int
    push_subscriptions_count: int
    vapid_configured: bool


class UpdateNotificationPreferenceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    in_app_enabled: bool | None = None
    push_enabled: bool | None = None
    quiet_hours_enabled: bool | None = None
    quiet_start_hour_utc: int | None = Field(default=None, ge=0, le=23)
    quiet_end_hour_utc: int | None = Field(default=None, ge=0, le=23)
    max_notifications_per_hour: int | None = Field(default=None, ge=1, le=100)


class PushSubscriptionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    endpoint: str = Field(min_length=12, max_length=500)
    p256dh_key: str = Field(min_length=8, max_length=255)
    auth_secret: str = Field(min_length=8, max_length=255)
    user_agent: str | None = Field(default=None, max_length=200)


class PushVapidConfigResponse(BaseModel):
    vapid_configured: bool
    public_key: str | None = None
