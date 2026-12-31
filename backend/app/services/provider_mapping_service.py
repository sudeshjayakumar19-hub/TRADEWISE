from __future__ import annotations

import re
import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.market import Instrument
from app.models.market_data_ops import InstrumentProviderMapping
from app.providers.credentials import ALPACA_PROVIDER_KEY, UPSTOX_PROVIDER_KEY
from app.providers.sample_catalog import SAMPLE_INSTRUMENTS

SEC_EDGAR_PROVIDER_KEY = "sec_edgar"

_ISIN_PATTERN = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")


def is_valid_isin(isin: str | None) -> bool:
    """Validate ISO 6166 ISIN format and Luhn check digit."""
    if not isin:
        return False
    code = isin.strip().upper()
    if not _ISIN_PATTERN.match(code):
        return False
    # Expand letters A=10 .. Z=35 into digits, then apply Luhn mod-10
    digits_str = "".join(str(ord(ch) - 55) if ch.isalpha() else ch for ch in code)
    total = 0
    for idx, ch in enumerate(reversed(digits_str)):
        val = int(ch)
        if idx % 2 == 1:
            val *= 2
            if val > 9:
                val -= 9
        total += val
    return total % 10 == 0


@dataclass(frozen=True, slots=True)
class ProviderMappingBootstrapReport:
    """Idempotent summary of verified ISIN backfill and provider mapping upserts."""

    isins_updated: int
    mappings_created: int
    mappings_updated: int
    mappings_unchanged: int
    total_active_mappings: int


@dataclass(frozen=True, slots=True)
class ProviderMappingEntry:
    instrument_id: uuid.UUID
    symbol: str
    exchange: str
    market: str
    asset_class: str
    isin: str | None
    provider_key: str
    provider_symbol: str
    provider_token: str
    exchange_segment: str
    is_active: bool


@dataclass(frozen=True, slots=True)
class ProviderMappingCoverage:
    provider_key: str
    market: str
    total_instruments: int
    eligible_instruments: int
    mapped_instruments: int
    unmapped_symbols: tuple[str, ...]


class ProviderMappingService:
    """Manages verified ISO 6166 ISINs and provider-specific instrument tokens."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def bootstrap_verified_mappings(
        self,
        *,
        commit: bool = True,
    ) -> ProviderMappingBootstrapReport:
        """Idempotently populate verified ISINs and Upstox/Alpaca instrument mappings."""
        spec_by_key = {(spec.exchange, spec.symbol): spec for spec in SAMPLE_INSTRUMENTS}
        instruments = (
            await self._db.execute(select(Instrument).where(Instrument.is_active.is_(True)))
        ).scalars().all()

        isins_updated = 0
        created = 0
        updated = 0
        unchanged = 0

        for inst in instruments:
            spec = spec_by_key.get((inst.exchange, inst.symbol))
            if spec is None:
                continue

            if spec.isin:
                if not is_valid_isin(spec.isin):
                    raise ValueError(f"Invalid catalog ISIN '{spec.isin}' for {inst.symbol}.")
                if inst.isin != spec.isin:
                    inst.isin = spec.isin
                    isins_updated += 1

            # Upstox India mapping (NSE/BSE equities & indices)
            if spec.upstox_instrument_key and spec.upstox_segment:
                status_flag = await self._upsert_mapping(
                    instrument_id=inst.id,
                    provider_key=UPSTOX_PROVIDER_KEY,
                    provider_symbol=inst.symbol,
                    provider_token=spec.upstox_instrument_key,
                    exchange_segment=spec.upstox_segment,
                )
                if status_flag == "created":
                    created += 1
                elif status_flag == "updated":
                    updated += 1
                else:
                    unchanged += 1

            # Alpaca US mapping (NYSE/NASDAQ equities only; cash indices are not stock tickers)
            if spec.alpaca_symbol:
                status_flag = await self._upsert_mapping(
                    instrument_id=inst.id,
                    provider_key=ALPACA_PROVIDER_KEY,
                    provider_symbol=spec.alpaca_symbol,
                    provider_token=spec.alpaca_symbol,
                    exchange_segment=inst.exchange,
                )
                if status_flag == "created":
                    created += 1
                elif status_flag == "updated":
                    updated += 1
                else:
                    unchanged += 1

            # SEC EDGAR 10-digit CIK mapping for US SEC-reporting equities
            if spec.sec_cik:
                cik10 = spec.sec_cik.zfill(10)
                status_flag = await self._upsert_mapping(
                    instrument_id=inst.id,
                    provider_key=SEC_EDGAR_PROVIDER_KEY,
                    provider_symbol=inst.symbol,
                    provider_token=f"CIK{cik10}",
                    exchange_segment="SEC_EDGAR",
                )
                if status_flag == "created":
                    created += 1
                elif status_flag == "updated":
                    updated += 1
                else:
                    unchanged += 1

        await self._db.flush()
        if commit:
            await self._db.commit()

        total_active = len(
            (
                await self._db.execute(
                    select(InstrumentProviderMapping.id).where(
                        InstrumentProviderMapping.is_active.is_(True)
                    )
                )
            ).scalars().all()
        )
        return ProviderMappingBootstrapReport(
            isins_updated=isins_updated,
            mappings_created=created,
            mappings_updated=updated,
            mappings_unchanged=unchanged,
            total_active_mappings=total_active,
        )

    async def _upsert_mapping(
        self,
        *,
        instrument_id: uuid.UUID,
        provider_key: str,
        provider_symbol: str,
        provider_token: str,
        exchange_segment: str,
    ) -> str:
        stmt = select(InstrumentProviderMapping).where(
            InstrumentProviderMapping.instrument_id == instrument_id,
            InstrumentProviderMapping.provider_key == provider_key,
        )
        existing = (await self._db.execute(stmt)).scalar_one_or_none()
        if existing is None:
            self._db.add(
                InstrumentProviderMapping(
                    instrument_id=instrument_id,
                    provider_key=provider_key,
                    provider_symbol=provider_symbol,
                    provider_token=provider_token,
                    exchange_segment=exchange_segment,
                    is_active=True,
                )
            )
            return "created"

        if (
            existing.provider_symbol == provider_symbol
            and existing.provider_token == provider_token
            and existing.exchange_segment == exchange_segment
            and existing.is_active
        ):
            return "unchanged"

        existing.provider_symbol = provider_symbol
        existing.provider_token = provider_token
        existing.exchange_segment = exchange_segment
        existing.is_active = True
        return "updated"

    async def list_mappings(
        self,
        *,
        provider_key: str | None = None,
        market: str | None = None,
    ) -> list[ProviderMappingEntry]:
        stmt = (
            select(InstrumentProviderMapping, Instrument)
            .join(Instrument, Instrument.id == InstrumentProviderMapping.instrument_id)
            .where(Instrument.is_active.is_(True))
            .order_by(Instrument.market.asc(), Instrument.exchange.asc(), Instrument.symbol.asc())
        )
        if provider_key:
            stmt = stmt.where(InstrumentProviderMapping.provider_key == provider_key)
        if market:
            stmt = stmt.where(Instrument.market == market)

        rows = (await self._db.execute(stmt)).all()
        return [
            ProviderMappingEntry(
                instrument_id=inst.id,
                symbol=inst.symbol,
                exchange=inst.exchange,
                market=inst.market,
                asset_class=inst.asset_class,
                isin=inst.isin,
                provider_key=mapping.provider_key,
                provider_symbol=mapping.provider_symbol,
                provider_token=mapping.provider_token,
                exchange_segment=mapping.exchange_segment,
                is_active=mapping.is_active,
            )
            for mapping, inst in rows
        ]

    async def get_coverage(self, *, provider_key: str, market: str) -> ProviderMappingCoverage:
        instruments = (
            await self._db.execute(
                select(Instrument)
                .where(Instrument.market == market, Instrument.is_active.is_(True))
                .order_by(Instrument.symbol.asc())
            )
        ).scalars().all()

        # Alpaca Stocks v2 API supports equities/ETFs; Upstox covers both equities and indices
        eligible = [
            inst
            for inst in instruments
            if provider_key != ALPACA_PROVIDER_KEY or inst.asset_class == "EQUITY"
        ]
        mapped_rows = (
            await self._db.execute(
                select(InstrumentProviderMapping.instrument_id).where(
                    InstrumentProviderMapping.provider_key == provider_key,
                    InstrumentProviderMapping.is_active.is_(True),
                )
            )
        ).scalars().all()
        mapped_ids = set(mapped_rows)

        mapped_eligible = [inst for inst in eligible if inst.id in mapped_ids]
        unmapped = tuple(inst.symbol for inst in eligible if inst.id not in mapped_ids)

        return ProviderMappingCoverage(
            provider_key=provider_key,
            market=market,
            total_instruments=len(instruments),
            eligible_instruments=len(eligible),
            mapped_instruments=len(mapped_eligible),
            unmapped_symbols=unmapped,
        )
