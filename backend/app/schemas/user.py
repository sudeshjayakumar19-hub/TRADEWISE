from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

ThemeValue = Literal["light", "dark", "system"]
MarketValue = Literal["IN", "US"]
CurrencyValue = Literal["INR", "USD"]
DensityValue = Literal["comfortable", "compact"]


class UserPreferencesResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    theme: ThemeValue
    default_market: MarketValue
    default_currency: CurrencyValue
    density_mode: DensityValue = "comfortable"
    dashboard_config_json: str | None = None
    updated_at: datetime


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    is_active: bool
    is_email_verified: bool
    email_verified_at: datetime | None
    role: str
    created_at: datetime
    updated_at: datetime
    preferences: UserPreferencesResponse | None = None


class UpdateProfileRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=2, max_length=120)


class UpdatePreferencesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    theme: ThemeValue | None = None
    default_market: MarketValue | None = None
    density_mode: DensityValue | None = None
    dashboard_config_json: str | None = Field(default=None, max_length=4000)
