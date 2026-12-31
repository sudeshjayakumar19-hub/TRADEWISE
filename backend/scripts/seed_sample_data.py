from __future__ import annotations

import asyncio
import logging

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import AsyncSessionLocal
from app.models.market import Instrument, MarketCandle
from app.providers.sample_catalog import SAMPLE_INSTRUMENTS, generate_historical_sample_candles
from app.services.fundamentals_service import seed_sample_fundamentals
from app.services.provider_mapping_service import ProviderMappingService

logger = logging.getLogger(__name__)


async def seed_sample_market_data(db: AsyncSession) -> tuple[int, int]:
    """Idempotently populate historical sample instruments, verified ISINs, mappings, and candles."""
    instruments_added = 0
    candles_added = 0

    for spec in SAMPLE_INSTRUMENTS:
        stmt = select(Instrument).where(
            Instrument.exchange == spec.exchange,
            Instrument.symbol == spec.symbol,
        )
        instrument = (await db.execute(stmt)).scalar_one_or_none()
        if instrument is None:
            instrument = Instrument(
                symbol=spec.symbol,
                exchange=spec.exchange,
                market=spec.market,
                currency=spec.currency,
                name=spec.name,
                asset_class=spec.asset_class,
                sector=spec.sector,
                isin=spec.isin,
                tick_size=spec.tick_size,
                lot_size=1,
                is_active=True,
            )
            db.add(instrument)
            await db.flush()
            instruments_added += 1
        elif spec.isin and instrument.isin != spec.isin:
            instrument.isin = spec.isin

        existing_count_stmt = select(func.count(MarketCandle.id)).where(
            MarketCandle.instrument_id == instrument.id,
            MarketCandle.interval == "1d",
            MarketCandle.is_sample.is_(True),
        )
        existing_count = int((await db.execute(existing_count_stmt)).scalar_one() or 0)
        if existing_count == 0:
            generated = generate_historical_sample_candles(spec)
            db.add_all(
                [
                    MarketCandle(instrument_id=instrument.id, **bar)  # type: ignore[arg-type]
                    for bar in generated
                ]
            )
            candles_added += len(generated)

    mapping_report = await ProviderMappingService(db).bootstrap_verified_mappings(commit=False)
    fundamentals_seeded = await seed_sample_fundamentals(db, get_settings())

    if (
        instruments_added
        or candles_added
        or mapping_report.isins_updated
        or mapping_report.mappings_created
        or mapping_report.mappings_updated
        or fundamentals_seeded
    ):
        await db.commit()
        logger.info(
            "Seeded sample catalog: +%d instruments, +%d candles, +%d mappings, "
            "+%d sample company profiles (%d ISINs updated).",
            instruments_added,
            candles_added,
            mapping_report.mappings_created,
            fundamentals_seeded,
            mapping_report.isins_updated,
        )
    return instruments_added, candles_added


async def _main() -> None:
    async with AsyncSessionLocal() as session:
        instruments_added, candles_added = await seed_sample_market_data(session)
        print(
            f"Sample seed complete: +{instruments_added} instruments, +{candles_added} candles."
        )


if __name__ == "__main__":
    asyncio.run(_main())
