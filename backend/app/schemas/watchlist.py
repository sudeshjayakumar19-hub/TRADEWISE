from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.market import InstrumentSnapshotResponse


class CreateWatchlistRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=80)
    market: Literal["IN", "US"]

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Watchlist name cannot be blank.")
        return cleaned


class UpdateWatchlistRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=80)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Watchlist name cannot be blank.")
        return cleaned


class AddWatchlistItemRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instrument_id: uuid.UUID


class WatchlistItemResponse(BaseModel):
    id: uuid.UUID
    instrument_id: uuid.UUID
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]
    position_order: int
    created_at: datetime
    instrument: InstrumentSnapshotResponse


class WatchlistResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]
    is_default: bool
    created_at: datetime
    updated_at: datetime
    items: list[WatchlistItemResponse]
