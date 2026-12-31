from __future__ import annotations

import uuid
from collections import Counter
from datetime import UTC, date, datetime

import httpx
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models.market import Instrument
from app.models.news import CorporateEvent, MacroEconomicEvent, NewsArticle, NewsRefreshLog
from app.providers.news.catalog_and_providers import (
    SAMPLE_CORPORATE_EVENTS,
    SAMPLE_MACRO_EVENTS,
    SAMPLE_NEWS_RECORDS,
    RawCorporateEvent,
    RawMacroEvent,
    RawNewsRecord,
    fetch_rss_feed,
)
from app.repositories.watchlist_repo import WatchlistRepository
from app.schemas.news import (
    CorporateEventResponse,
    MacroEventResponse,
    NewsArticleResponse,
    NewsFeedResponse,
    NewsRefreshStatusResponse,
    TrendingNewsSymbolResponse,
)


def _to_article_response(row: NewsArticle) -> NewsArticleResponse:
    syms = [s.strip() for s in (row.related_symbols_csv or "").split(",") if s.strip()]
    return NewsArticleResponse(
        id=row.id,
        provider_key=row.provider_key,
        headline=row.headline,
        summary=row.summary,
        publisher=row.publisher,
        source_url=row.source_url,
        published_at=row.published_at,
        fetched_at=row.fetched_at,
        market=row.market,  # type: ignore[arg-type]
        category=row.category,  # type: ignore[arg-type]
        is_official_filing=row.is_official_filing,
        is_sample=row.is_sample,
        redistribution_scope=row.redistribution_scope,
        provenance_source=row.provenance_source,
        related_symbols=syms,
        relevance_note=row.relevance_note,
    )


class NewsAndEventsService:
    """Phase 4 Market News Wire, Exchange Filings, Corporate Events & Macro Calendar Service."""

    def __init__(self, db: AsyncSession, app_settings: Settings) -> None:
        self._db = db
        self._settings = app_settings
        self._watchlist_repo = WatchlistRepository(db)

    async def ensure_sample_seeded(self) -> int:
        """Idempotently seed explicitly labelled sample news, corporate & macro events."""
        existing = (
            await self._db.execute(
                select(NewsArticle.id).where(NewsArticle.is_sample.is_(True)).limit(1)
            )
        ).scalar_one_or_none()
        if existing is not None:
            return 0
        count = await self._upsert_news_records(SAMPLE_NEWS_RECORDS)
        ev_count = await self._upsert_corporate_events(SAMPLE_CORPORATE_EVENTS)
        ev_count += await self._upsert_macro_events(SAMPLE_MACRO_EVENTS)
        self._db.add(
            NewsRefreshLog(
                provider_key="sample_news",
                status="COMPLETED",
                articles_ingested=count,
                events_ingested=ev_count,
                refreshed_at=datetime.now(UTC),
            )
        )
        await self._db.commit()
        return count

    async def _upsert_news_records(
        self, records: tuple[RawNewsRecord, ...] | list[RawNewsRecord]
    ) -> int:
        inserted = 0
        for rec in records:
            stmt = select(NewsArticle).where(
                NewsArticle.provider_key == rec.provider_key,
                NewsArticle.external_id == rec.external_id,
            )
            existing = (await self._db.execute(stmt)).scalar_one_or_none()
            syms_csv = ",".join(s.upper() for s in rec.related_symbols)
            if existing is None:
                self._db.add(
                    NewsArticle(
                        provider_key=rec.provider_key,
                        external_id=rec.external_id,
                        headline=rec.headline,
                        summary=rec.summary,
                        publisher=rec.publisher,
                        source_url=rec.source_url,
                        published_at=rec.published_at,
                        fetched_at=datetime.now(UTC),
                        market=rec.market,
                        category=rec.category,
                        is_official_filing=rec.is_official_filing,
                        is_sample=rec.is_sample,
                        redistribution_scope=rec.redistribution_scope,
                        provenance_source=rec.provenance_source,
                        related_symbols_csv=syms_csv,
                        relevance_note=rec.relevance_note,
                    )
                )
                inserted += 1
            else:
                existing.headline = rec.headline
                existing.summary = rec.summary
                existing.related_symbols_csv = syms_csv
                existing.fetched_at = datetime.now(UTC)
        await self._db.flush()
        return inserted

    async def _upsert_corporate_events(
        self, events: tuple[RawCorporateEvent, ...] | list[RawCorporateEvent]
    ) -> int:
        instruments = (await self._db.execute(select(Instrument))).scalars().all()
        inst_map = {(i.symbol.upper(), i.market): i.id for i in instruments}
        inserted = 0
        for ev in events:
            stmt = select(CorporateEvent).where(
                CorporateEvent.source == ev.source,
                CorporateEvent.symbol == ev.symbol.upper(),
                CorporateEvent.event_type == ev.event_type,
                CorporateEvent.event_date == ev.event_date,
                CorporateEvent.is_sample.is_(ev.is_sample),
            )
            existing = (await self._db.execute(stmt)).scalar_one_or_none()
            if existing is None:
                self._db.add(
                    CorporateEvent(
                        instrument_id=inst_map.get((ev.symbol.upper(), ev.market)),
                        symbol=ev.symbol.upper(),
                        exchange=ev.exchange.upper(),
                        market=ev.market,
                        event_type=ev.event_type,
                        event_date=ev.event_date,
                        title=ev.title,
                        details=ev.details,
                        source=ev.source,
                        source_url=ev.source_url,
                        is_sample=ev.is_sample,
                        fetched_at=datetime.now(UTC),
                    )
                )
                inserted += 1
        await self._db.flush()
        return inserted

    async def _upsert_macro_events(
        self, events: tuple[RawMacroEvent, ...] | list[RawMacroEvent]
    ) -> int:
        inserted = 0
        for ev in events:
            stmt = select(MacroEconomicEvent).where(
                MacroEconomicEvent.source == ev.source,
                MacroEconomicEvent.region == ev.region,
                MacroEconomicEvent.event_name == ev.event_name,
                MacroEconomicEvent.scheduled_at == ev.scheduled_at,
                MacroEconomicEvent.is_sample.is_(ev.is_sample),
            )
            existing = (await self._db.execute(stmt)).scalar_one_or_none()
            if existing is None:
                self._db.add(
                    MacroEconomicEvent(
                        region=ev.region,
                        event_name=ev.event_name,
                        category=ev.category,
                        scheduled_at=ev.scheduled_at,
                        importance=ev.importance,
                        previous_value=ev.previous_value,
                        consensus_value=ev.consensus_value,
                        actual_value=ev.actual_value,
                        source=ev.source,
                        source_url=ev.source_url,
                        is_sample=ev.is_sample,
                        fetched_at=datetime.now(UTC),
                    )
                )
                inserted += 1
        await self._db.flush()
        return inserted

    async def _user_watchlist_symbols(self, user_id: uuid.UUID) -> set[str]:
        watchlists = await self._watchlist_repo.list_for_user(user_id=user_id)
        syms: set[str] = set()
        for wl in watchlists:
            for item in wl.items:
                if item.instrument is not None:
                    syms.add(item.instrument.symbol.upper())
        return syms

    async def list_news(
        self,
        *,
        market: str = "ALL",
        category: str | None = None,
        symbol: str | None = None,
        official_only: bool = False,
        watchlist_only: bool = False,
        q: str | None = None,
        limit: int = 40,
        user_id: uuid.UUID | None = None,
    ) -> NewsFeedResponse:
        await self.ensure_sample_seeded()

        if watchlist_only and user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required to filter news by your watchlists.",
            )

        use_sample_only = self._settings.DATA_LICENSE_MODE == "sample"
        stmt = select(NewsArticle)
        if use_sample_only:
            stmt = stmt.where(NewsArticle.is_sample.is_(True))

        m_upper = market.strip().upper()
        if m_upper in {"IN", "US", "GLOBAL"}:
            stmt = stmt.where(NewsArticle.market == m_upper)
        if category and category.strip().upper() != "ALL":
            stmt = stmt.where(NewsArticle.category == category.strip().upper())
        if official_only:
            stmt = stmt.where(NewsArticle.is_official_filing.is_(True))

        stmt = stmt.order_by(NewsArticle.published_at.desc()).limit(200)
        rows = list((await self._db.execute(stmt)).scalars().all())

        wl_syms: set[str] | None = None
        if watchlist_only and user_id is not None:
            wl_syms = await self._user_watchlist_symbols(user_id)

        sym_upper = symbol.strip().upper() if symbol and symbol.strip() else None
        q_lower = q.strip().lower() if q and q.strip() else None

        filtered: list[NewsArticle] = []
        mention_counts: Counter[tuple[str, str]] = Counter()
        for row in rows:
            row_syms = [
                s.strip().upper()
                for s in (row.related_symbols_csv or "").split(",")
                if s.strip()
            ]
            for s in row_syms:
                mention_counts[(s, row.market)] += 1
            if sym_upper and sym_upper not in row_syms:
                continue
            if wl_syms is not None and not (wl_syms.intersection(row_syms)):
                continue
            if q_lower:
                hay = (
                    f"{row.headline} {row.summary or ''} "
                    f"{row.publisher} {row.related_symbols_csv}"
                ).lower()
                if q_lower not in hay:
                    continue
            filtered.append(row)

        latest_log = (
            await self._db.execute(
                select(NewsRefreshLog).order_by(NewsRefreshLog.refreshed_at.desc()).limit(1)
            )
        ).scalar_one_or_none()

        trending = [
            TrendingNewsSymbolResponse(symbol=sym, market=mkt, mentions=cnt)
            for (sym, mkt), cnt in mention_counts.most_common(8)
        ]
        sliced = filtered[: max(1, min(limit, 100))]
        has_live = any(not r.is_sample for r in sliced)

        return NewsFeedResponse(
            articles=[_to_article_response(r) for r in sliced],
            total_count=len(filtered),
            trending_symbols=trending,
            data_mode="RSS_FEED" if has_live else "SAMPLE",
            is_sample=not has_live,
            last_refreshed_at=latest_log.refreshed_at if latest_log else None,
            auto_refresh_enabled=bool(getattr(self._settings, "NEWS_AUTO_REFRESH_ENABLED", False)),
            refresh_interval_minutes=int(
                getattr(self._settings, "NEWS_REFRESH_INTERVAL_MINUTES", 30)
            ),
        )

    async def list_corporate_events(
        self,
        *,
        market: str = "ALL",
        symbol: str | None = None,
        event_type: str | None = None,
        scope: str = "all",
        watchlist_only: bool = False,
        user_id: uuid.UUID | None = None,
    ) -> list[CorporateEventResponse]:
        await self.ensure_sample_seeded()
        if watchlist_only and user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required to filter corporate events by your watchlists.",
            )
        stmt = select(CorporateEvent)
        if self._settings.DATA_LICENSE_MODE == "sample":
            stmt = stmt.where(CorporateEvent.is_sample.is_(True))
        m_upper = market.strip().upper()
        if m_upper in {"IN", "US"}:
            stmt = stmt.where(CorporateEvent.market == m_upper)
        if symbol and symbol.strip():
            stmt = stmt.where(CorporateEvent.symbol == symbol.strip().upper())
        if event_type and event_type.strip().upper() != "ALL":
            stmt = stmt.where(CorporateEvent.event_type == event_type.strip().upper())
        today = date.today()
        if scope == "upcoming":
            stmt = stmt.where(CorporateEvent.event_date >= today)
        elif scope == "historical":
            stmt = stmt.where(CorporateEvent.event_date < today)
        stmt = stmt.order_by(CorporateEvent.event_date.asc()).limit(100)
        rows = list((await self._db.execute(stmt)).scalars().all())
        if watchlist_only and user_id is not None:
            wl_syms = await self._user_watchlist_symbols(user_id)
            rows = [r for r in rows if r.symbol.upper() in wl_syms]
        return [
            CorporateEventResponse(
                id=r.id,
                instrument_id=r.instrument_id,
                symbol=r.symbol,
                exchange=r.exchange,
                market=r.market,  # type: ignore[arg-type]
                event_type=r.event_type,  # type: ignore[arg-type]
                event_date=r.event_date,
                title=r.title,
                details=r.details,
                source=r.source,
                source_url=r.source_url,
                is_sample=r.is_sample,
            )
            for r in rows
        ]

    async def list_macro_events(
        self,
        *,
        region: str = "ALL",
        importance: str = "ALL",
    ) -> list[MacroEventResponse]:
        await self.ensure_sample_seeded()
        stmt = select(MacroEconomicEvent)
        if self._settings.DATA_LICENSE_MODE == "sample":
            stmt = stmt.where(MacroEconomicEvent.is_sample.is_(True))
        r_upper = region.strip().upper()
        if r_upper in {"IN", "US", "GLOBAL"}:
            stmt = stmt.where(MacroEconomicEvent.region == r_upper)
        i_upper = importance.strip().upper()
        if i_upper in {"HIGH", "MEDIUM", "LOW"}:
            stmt = stmt.where(MacroEconomicEvent.importance == i_upper)
        stmt = stmt.order_by(MacroEconomicEvent.scheduled_at.asc()).limit(100)
        rows = list((await self._db.execute(stmt)).scalars().all())
        return [
            MacroEventResponse(
                id=r.id,
                region=r.region,  # type: ignore[arg-type]
                event_name=r.event_name,
                category=r.category,  # type: ignore[arg-type]
                scheduled_at=r.scheduled_at,
                importance=r.importance,  # type: ignore[arg-type]
                previous_value=r.previous_value,
                consensus_value=r.consensus_value,
                actual_value=r.actual_value,
                source=r.source,
                source_url=r.source_url,
                is_sample=r.is_sample,
            )
            for r in rows
        ]

    async def refresh_feeds(
        self,
        *,
        rss_feeds: list[tuple[str, str]] | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> NewsRefreshStatusResponse:
        """Idempotently refresh configured public RSS feeds (or sample seed in sample mode)."""
        await self.ensure_sample_seeded()
        articles_added = 0
        errors: list[str] = []
        provider_label = "sample_news"

        if rss_feeds and self._settings.DATA_LICENSE_MODE != "sample":
            provider_label = "rss_feed"
            instruments = (await self._db.execute(select(Instrument.symbol))).scalars().all()
            sym_set = {s.upper() for s in instruments}
            for market_code, url in rss_feeds:
                try:
                    fetched = await fetch_rss_feed(
                        url,
                        market=market_code,
                        known_symbols=sym_set,
                        transport=transport,
                    )
                    articles_added += await self._upsert_news_records(fetched)
                except Exception as exc:  # pragma: no cover - network/parse guard
                    errors.append(f"{url}: {exc}")

        log_status = "COMPLETED" if not errors else ("PARTIAL" if articles_added > 0 else "FAILED")
        self._db.add(
            NewsRefreshLog(
                provider_key=provider_label,
                status=log_status,
                articles_ingested=articles_added,
                events_ingested=0,
                error_message="; ".join(errors)[:300] if errors else None,
                refreshed_at=datetime.now(UTC),
            )
        )
        await self._db.commit()
        return await self.get_refresh_status()

    async def get_refresh_status(self) -> NewsRefreshStatusResponse:
        await self.ensure_sample_seeded()
        latest_log = (
            await self._db.execute(
                select(NewsRefreshLog).order_by(NewsRefreshLog.refreshed_at.desc()).limit(1)
            )
        ).scalar_one_or_none()
        a_count = len((await self._db.execute(select(NewsArticle.id))).scalars().all())
        c_count = len((await self._db.execute(select(CorporateEvent.id))).scalars().all())
        m_count = len((await self._db.execute(select(MacroEconomicEvent.id))).scalars().all())
        is_sample = self._settings.DATA_LICENSE_MODE == "sample"
        return NewsRefreshStatusResponse(
            active_provider=latest_log.provider_key if latest_log else "sample_news",
            data_mode="SAMPLE" if is_sample else "RSS_FEED",
            is_sample=is_sample,
            auto_refresh_enabled=bool(getattr(self._settings, "NEWS_AUTO_REFRESH_ENABLED", False)),
            refresh_interval_minutes=int(
                getattr(self._settings, "NEWS_REFRESH_INTERVAL_MINUTES", 30)
            ),
            last_refreshed_at=latest_log.refreshed_at if latest_log else None,
            last_status=latest_log.status if latest_log else "COMPLETED",
            articles_count=a_count,
            corporate_events_count=c_count,
            macro_events_count=m_count,
        )
