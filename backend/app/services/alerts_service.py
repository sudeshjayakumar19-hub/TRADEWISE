from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.encryption import encrypt_secret
from app.core.markets import MARKET_REGISTRY, MarketCode
from app.models.alerts import (
    UserAlertRule,
    UserNotification,
    UserNotificationPreference,
    UserPushSubscription,
)
from app.models.market import MarketCandle
from app.models.market_data_ops import ProviderOAuthToken
from app.models.news import CorporateEvent, NewsArticle
from app.providers.base import ProviderUnavailableError
from app.providers.engine import MarketDataEngine, get_market_data_engine
from app.providers.rate_limiter import ProviderAuthExpiredError, ProviderCircuitOpenError
from app.providers.registry import MarketDataProviderRegistry
from app.repositories.market_repo import MarketRepository
from app.repositories.trading_repo import PaperTradingRepository
from app.repositories.watchlist_repo import WatchlistRepository
from app.schemas.alerts import (
    AlertEvaluationSummaryResponse,
    AlertRuleResponse,
    CreateAlertRuleRequest,
    NotificationInboxResponse,
    NotificationItemResponse,
    NotificationPreferenceResponse,
    PushSubscriptionRequest,
    PushVapidConfigResponse,
    UpdateAlertRuleRequest,
    UpdateNotificationPreferenceRequest,
)
from app.services.indicator_service import compute_indicators
from app.services.quote_service import QuoteService


def _is_in_quiet_hours(now_utc: datetime, start_h: int, end_h: int) -> bool:
    hour = now_utc.hour
    if start_h == end_h:
        return False
    if start_h < end_h:
        return start_h <= hour < end_h
    return hour >= start_h or hour < end_h


def _to_rule_resp(row: UserAlertRule) -> AlertRuleResponse:
    return AlertRuleResponse(
        id=row.id,
        market=row.market,  # type: ignore[arg-type]
        symbol=row.symbol,
        rule_type=row.rule_type,  # type: ignore[arg-type]
        threshold_value=row.threshold_value,
        secondary_param=row.secondary_param,
        cooldown_minutes=row.cooldown_minutes,
        is_active=row.is_active,
        notify_in_app=row.notify_in_app,
        notify_push=row.notify_push,
        last_triggered_at=row.last_triggered_at,
        trigger_count=row.trigger_count,
        notes=row.notes,
        created_at=row.created_at,
    )


def _to_notif_resp(row: UserNotification) -> NotificationItemResponse:
    return NotificationItemResponse(
        id=row.id,
        alert_rule_id=row.alert_rule_id,
        category=row.category,  # type: ignore[arg-type]
        severity=row.severity,  # type: ignore[arg-type]
        title=row.title,
        body=row.body,
        action_url=row.action_url,
        is_read=row.is_read,
        read_at=row.read_at,
        delivered_push=row.delivered_push,
        provenance_label=row.provenance_label,
        created_at=row.created_at,
    )


class AlertsAndNotificationsService:
    """User-isolated Smart Alerts Engine, Notification Inbox, Quiet Hours & Push Manager."""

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
        self._watchlist_repo = WatchlistRepository(db)
        self._trading_repo = PaperTradingRepository(db)
        self._quote_service = QuoteService(
            db,
            app_settings,
            registry=self._registry,
            engine=self._engine,
        )

    async def _get_or_create_prefs(self, user_id: uuid.UUID) -> UserNotificationPreference:
        stmt = select(UserNotificationPreference).where(
            UserNotificationPreference.user_id == user_id
        )
        pref = (await self._db.execute(stmt)).scalar_one_or_none()
        if pref is None:
            pref = UserNotificationPreference(user_id=user_id)
            self._db.add(pref)
            await self._db.flush()
        return pref

    async def list_rules(
        self,
        *,
        user_id: uuid.UUID,
        market: str | None = None,
    ) -> list[AlertRuleResponse]:
        stmt = select(UserAlertRule).where(UserAlertRule.user_id == user_id)
        if market and market.upper() in {"IN", "US"}:
            stmt = stmt.where(UserAlertRule.market == market.upper())
        stmt = stmt.order_by(UserAlertRule.created_at.desc())
        rows = list((await self._db.execute(stmt)).scalars().all())
        return [_to_rule_resp(r) for r in rows]

    async def create_rule(
        self,
        *,
        user_id: uuid.UUID,
        acting_user_email: str,
        payload: CreateAlertRuleRequest,
    ) -> AlertRuleResponse:
        if payload.rule_type == "PROVIDER_TOKEN_EXPIRY":
            owner_email = self._settings.PERSONAL_DATA_OWNER_EMAIL
            if not owner_email or acting_user_email.lower() != owner_email.lower():
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Provider token expiry alerts are restricted to the configured owner.",
                )
        row = UserAlertRule(
            user_id=user_id,
            market=payload.market,
            symbol=payload.symbol.strip().upper() if payload.symbol else None,
            rule_type=payload.rule_type,
            threshold_value=payload.threshold_value,
            secondary_param=payload.secondary_param.strip() if payload.secondary_param else None,
            cooldown_minutes=payload.cooldown_minutes,
            notify_in_app=payload.notify_in_app,
            notify_push=payload.notify_push,
            notes=payload.notes.strip() if payload.notes else None,
        )
        self._db.add(row)
        await self._db.commit()
        await self._db.refresh(row)
        return _to_rule_resp(row)

    async def update_rule(
        self,
        *,
        rule_id: uuid.UUID,
        user_id: uuid.UUID,
        payload: UpdateAlertRuleRequest,
    ) -> AlertRuleResponse:
        stmt = select(UserAlertRule).where(
            UserAlertRule.id == rule_id,
            UserAlertRule.user_id == user_id,
        )
        row = (await self._db.execute(stmt)).scalar_one_or_none()
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
        if payload.is_active is not None:
            row.is_active = payload.is_active
        if payload.threshold_value is not None:
            row.threshold_value = payload.threshold_value
        if payload.cooldown_minutes is not None:
            row.cooldown_minutes = payload.cooldown_minutes
        if payload.notify_in_app is not None:
            row.notify_in_app = payload.notify_in_app
        if payload.notify_push is not None:
            row.notify_push = payload.notify_push
        if payload.notes is not None:
            row.notes = payload.notes.strip() or None
        await self._db.commit()
        await self._db.refresh(row)
        return _to_rule_resp(row)

    async def delete_rule(self, *, rule_id: uuid.UUID, user_id: uuid.UUID) -> None:
        stmt = select(UserAlertRule).where(
            UserAlertRule.id == rule_id,
            UserAlertRule.user_id == user_id,
        )
        row = (await self._db.execute(stmt)).scalar_one_or_none()
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
        await self._db.delete(row)
        await self._db.commit()

    async def evaluate_alerts_for_user(
        self,
        *,
        user_id: uuid.UUID,
        acting_user_email: str,
        now_utc: datetime | None = None,
    ) -> AlertEvaluationSummaryResponse:
        """Deterministically evaluate active alert rules with stale/cooldown/quiet suppression."""
        now = now_utc or datetime.now(UTC)
        prefs = await self._get_or_create_prefs(user_id)

        rules = list(
            (
                await self._db.execute(
                    select(UserAlertRule)
                    .where(
                        UserAlertRule.user_id == user_id,
                        UserAlertRule.is_active.is_(True),
                    )
                    .order_by(UserAlertRule.created_at.asc())
                )
            )
            .scalars()
            .all()
        )

        # Count notifications delivered in the last 60 minutes for hourly frequency cap
        one_hour_ago = now - timedelta(hours=1)
        recent_count = int(
            (
                await self._db.execute(
                    select(func.count(UserNotification.id)).where(
                        UserNotification.user_id == user_id,
                        UserNotification.created_at >= one_hour_ago,
                    )
                )
            ).scalar_one()
        )

        in_quiet = prefs.quiet_hours_enabled and _is_in_quiet_hours(
            now, prefs.quiet_start_hour_utc, prefs.quiet_end_hour_utc
        )

        triggered_notifs: list[UserNotification] = []
        suppressed_stale = 0
        suppressed_cd_quiet = 0

        for rule in rules:
            if in_quiet or recent_count >= prefs.max_notifications_per_hour:
                suppressed_cd_quiet += 1
                continue
            if rule.last_triggered_at is not None:
                last_t = (
                    rule.last_triggered_at
                    if rule.last_triggered_at.tzinfo
                    else rule.last_triggered_at.replace(tzinfo=UTC)
                )
                if now - last_t < timedelta(minutes=rule.cooldown_minutes):
                    suppressed_cd_quiet += 1
                    continue

            eval_res = await self._evaluate_single_rule(
                rule=rule,
                user_id=user_id,
                acting_user_email=acting_user_email,
                now=now,
            )
            if eval_res == "STALE":
                suppressed_stale += 1
                continue
            if eval_res is None:
                continue

            category, severity, title, body, action_url, dedup_key, prov_label = eval_res
            existing_dup = (
                await self._db.execute(
                    select(UserNotification).where(
                        UserNotification.user_id == user_id,
                        UserNotification.dedup_key == dedup_key,
                        UserNotification.created_at
                        >= now - timedelta(minutes=rule.cooldown_minutes),
                    )
                )
            ).scalar_one_or_none()
            if existing_dup is not None:
                suppressed_cd_quiet += 1
                continue

            rule.last_triggered_at = now
            rule.trigger_count += 1
            if prefs.in_app_enabled and rule.notify_in_app:
                notif = UserNotification(
                    user_id=user_id,
                    alert_rule_id=rule.id,
                    category=category,
                    severity=severity,
                    title=title[:160],
                    body=body,
                    action_url=action_url,
                    dedup_key=dedup_key[:160],
                    provenance_label=prov_label[:48],
                )
                self._db.add(notif)
                triggered_notifs.append(notif)
                recent_count += 1

        await self._db.commit()
        for n in triggered_notifs:
            await self._db.refresh(n)

        return AlertEvaluationSummaryResponse(
            rules_evaluated=len(rules),
            triggered_count=len(triggered_notifs),
            suppressed_stale_count=suppressed_stale,
            suppressed_cooldown_or_quiet_count=suppressed_cd_quiet,
            created_notifications=[_to_notif_resp(n) for n in triggered_notifs],
        )

    async def _evaluate_single_rule(
        self,
        *,
        rule: UserAlertRule,
        user_id: uuid.UUID,
        acting_user_email: str,
        now: datetime,
    ) -> tuple[str, str, str, str, str | None, str, str] | str | None:
        market_code = MarketCode(rule.market)
        currency = MARKET_REGISTRY[market_code].currency.value
        day_bucket = now.strftime("%Y-%m-%d-%H")

        # 1. Price / % Change / Volume rules
        if rule.rule_type in {"PRICE_ABOVE", "PRICE_BELOW", "PCT_CHANGE", "VOLUME_SPIKE"}:
            if not rule.symbol or rule.threshold_value is None:
                return None
            matches = await self._market_repo.find_instruments_by_symbol(
                rule.symbol, market=rule.market
            )
            if not matches:
                return None
            inst = matches[0]
            try:
                quote = await self._quote_service.get_quote_for_instrument(
                    instrument=inst,
                    acting_user_email=acting_user_email,
                )
            except (ProviderUnavailableError, ProviderCircuitOpenError, ProviderAuthExpiredError):
                return "STALE"
            if quote is None or quote.last_price is None or quote.provenance.is_stale:
                return "STALE"

            prov = "SAMPLE" if quote.provenance.is_sample else quote.provenance.data_mode
            href = f"/stocks/{inst.symbol}?market={inst.market}"
            if rule.rule_type == "PRICE_ABOVE" and quote.last_price >= rule.threshold_value:
                return (
                    "PRICE_ALERT",
                    "HIGH",
                    f"{inst.symbol} reached {currency} {quote.last_price:.2f}",
                    f"Reference price {currency} {quote.last_price:.2f} met/exceeded your "
                    f"threshold of {currency} {rule.threshold_value:.2f} ({prov}).",
                    href,
                    f"rule:{rule.id}:{day_bucket}",
                    prov,
                )
            if rule.rule_type == "PRICE_BELOW" and quote.last_price <= rule.threshold_value:
                return (
                    "PRICE_ALERT",
                    "HIGH",
                    f"{inst.symbol} moved to/below {currency} {quote.last_price:.2f}",
                    f"Reference price {currency} {quote.last_price:.2f} is at/below your "
                    f"threshold of {currency} {rule.threshold_value:.2f} ({prov}).",
                    href,
                    f"rule:{rule.id}:{day_bucket}",
                    prov,
                )
            if (
                rule.rule_type == "PCT_CHANGE"
                and quote.change_percent is not None
                and abs(quote.change_percent) >= rule.threshold_value
            ):
                return (
                    "PRICE_ALERT",
                    "WARNING",
                    f"{inst.symbol} moved {quote.change_percent:+.2f}%",
                    f"Absolute move of {abs(quote.change_percent):.2f}% exceeded your "
                    f"{rule.threshold_value:.2f}% alert threshold ({prov}).",
                    href,
                    f"rule:{rule.id}:{day_bucket}",
                    prov,
                )
            if rule.rule_type == "VOLUME_SPIKE" and quote.volume is not None:
                candles = list(
                    (
                        await self._db.execute(
                            select(MarketCandle)
                            .where(MarketCandle.instrument_id == inst.id)
                            .order_by(MarketCandle.timestamp.desc())
                            .limit(25)
                        )
                    )
                    .scalars()
                    .all()
                )
                vols = [c.volume for c in candles if c.volume > 0]
                if len(vols) >= 5:
                    avg_vol = Decimal(sum(vols)) / Decimal(len(vols))
                    ratio = Decimal(quote.volume) / avg_vol if avg_vol > 0 else Decimal("0")
                    if ratio >= rule.threshold_value:
                        return (
                            "PRICE_ALERT",
                            "WARNING",
                            f"{inst.symbol} volume spike ({ratio:.2f}x avg)",
                            f"Latest volume ({quote.volume:,}) is {ratio:.2f}x its recent average "
                            f"({int(avg_vol):,}) [{prov}].",
                            href,
                            f"rule:{rule.id}:{day_bucket}",
                            prov,
                        )
            return None

        # 2. Technical Indicator rules (RSI / MA Cross)
        if rule.rule_type in {"INDICATOR_RSI_ABOVE", "INDICATOR_RSI_BELOW", "INDICATOR_MA_CROSS"}:
            if not rule.symbol:
                return None
            matches = await self._market_repo.find_instruments_by_symbol(
                rule.symbol, market=rule.market
            )
            if not matches:
                return None
            inst = matches[0]
            provider = self._registry.get_provider(
                market_code, acting_user_email=acting_user_email
            )
            try:
                series = await provider.get_candles(
                    instrument_id=inst.id, interval="1d", range_code="6m"
                )
            except (ProviderUnavailableError, ProviderCircuitOpenError, ProviderAuthExpiredError):
                return "STALE"
            if len(series.candles) < 25:
                return None
            prov = "SAMPLE" if provider.provider_key == "sample" else "EOD"
            href = f"/stocks/{inst.symbol}?market={inst.market}"
            inds = {
                i.key: i for i in compute_indicators(series.candles, ["rsi", "sma", "ema"])
            }
            if rule.rule_type in {"INDICATOR_RSI_ABOVE", "INDICATOR_RSI_BELOW"}:
                if rule.threshold_value is None or "rsi" not in inds:
                    return None
                rsi_pts = [
                    p.values.get("value")
                    for p in inds["rsi"].series
                    if p.values.get("value") is not None
                ]
                if not rsi_pts:
                    return None
                latest_rsi = Decimal(str(round(rsi_pts[-1], 2)))
                if rule.rule_type == "INDICATOR_RSI_ABOVE" and latest_rsi >= rule.threshold_value:
                    return (
                        "INDICATOR_ALERT",
                        "WARNING",
                        f"{inst.symbol} RSI(14) reached {latest_rsi:.2f}",
                        f"RSI(14)={latest_rsi:.2f} crossed above {rule.threshold_value:.2f} "
                        f"(historical technical reading; not a trade recommendation).",
                        href,
                        f"rule:{rule.id}:{day_bucket}",
                        prov,
                    )
                if rule.rule_type == "INDICATOR_RSI_BELOW" and latest_rsi <= rule.threshold_value:
                    return (
                        "INDICATOR_ALERT",
                        "WARNING",
                        f"{inst.symbol} RSI(14) dropped to {latest_rsi:.2f}",
                        f"RSI(14)={latest_rsi:.2f} crossed below {rule.threshold_value:.2f} "
                        f"(historical technical reading; not a trade recommendation).",
                        href,
                        f"rule:{rule.id}:{day_bucket}",
                        prov,
                    )
            if rule.rule_type == "INDICATOR_MA_CROSS" and "sma" in inds and "ema" in inds:
                sma_pts = [
                    p.values.get("value")
                    for p in inds["sma"].series
                    if p.values.get("value") is not None
                ]
                ema_pts = [
                    p.values.get("value")
                    for p in inds["ema"].series
                    if p.values.get("value") is not None
                ]
                if sma_pts and ema_pts:
                    direction = (rule.secondary_param or "ABOVE").upper()
                    ema_now, sma_now = ema_pts[-1], sma_pts[-1]
                    if (direction == "ABOVE" and ema_now >= sma_now) or (
                        direction == "BELOW" and ema_now <= sma_now
                    ):
                        return (
                            "INDICATOR_ALERT",
                            "INFO",
                            f"{inst.symbol} EMA(20) {direction.lower()} SMA(20)",
                            f"EMA(20)={ema_now:.2f} vs SMA(20)={sma_now:.2f} ({prov}).",
                            href,
                            f"rule:{rule.id}:{day_bucket}",
                            prov,
                        )
            return None

        # 3. Watchlist move alert
        if rule.rule_type == "WATCHLIST_MOVE" and rule.threshold_value is not None:
            watchlists = await self._watchlist_repo.list_for_user(
                user_id=user_id, market=rule.market
            )
            movers: list[str] = []
            for wl in watchlists:
                for item in wl.items:
                    if item.instrument is None:
                        continue
                    try:
                        q = await self._quote_service.get_quote_for_instrument(
                            instrument=item.instrument,
                            acting_user_email=acting_user_email,
                        )
                    except (
                        ProviderUnavailableError,
                        ProviderCircuitOpenError,
                        ProviderAuthExpiredError,
                    ):
                        continue
                    if (
                        q is not None
                        and not q.provenance.is_stale
                        and q.change_percent is not None
                        and abs(q.change_percent) >= rule.threshold_value
                    ):
                        movers.append(f"{item.instrument.symbol} ({q.change_percent:+.2f}%)")
            if movers:
                return (
                    "WATCHLIST",
                    "WARNING",
                    f"{rule.market} Watchlist movers >= {rule.threshold_value:.1f}%",
                    "Triggered symbols: " + ", ".join(movers[:5]),
                    f"/markets?market={rule.market}",
                    f"rule:{rule.id}:{day_bucket}",
                    "SAMPLE" if self._settings.DATA_LICENSE_MODE == "sample" else "LIVE",
                )
            return None

        # 4. Portfolio drawdown / cash alert
        if rule.rule_type == "PORTFOLIO_DRAWDOWN" and rule.threshold_value is not None:
            acc = await self._trading_repo.get_account_by_market_for_user(
                user_id=user_id, market=rule.market
            )
            if acc is None or acc.initial_capital <= Decimal("0"):
                return None
            # Compare realized_pnl loss against threshold %
            if acc.realized_pnl < Decimal("0"):
                loss_pct = (abs(acc.realized_pnl) / acc.initial_capital) * Decimal("100")
                if loss_pct >= rule.threshold_value:
                    return (
                        "PORTFOLIO",
                        "HIGH",
                        f"{rule.market} Portfolio drawdown alert ({loss_pct:.2f}%)",
                        f"Simulated realized loss reached {loss_pct:.2f}% of initial capital "
                        f"({currency} {acc.initial_capital:.2f}), exceeding "
                        f"{rule.threshold_value:.2f}%.",
                        "/portfolio",
                        f"rule:{rule.id}:{day_bucket}",
                        "SIMULATED",
                    )
            return None

        # 5. Earnings / Corporate Event alert
        if rule.rule_type == "EARNINGS_EVENT" and rule.symbol:
            ev = (
                await self._db.execute(
                    select(CorporateEvent)
                    .where(
                        CorporateEvent.symbol == rule.symbol.upper(),
                        CorporateEvent.market == rule.market,
                    )
                    .order_by(CorporateEvent.event_date.asc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            if ev is not None:
                return (
                    "EVENT",
                    "INFO",
                    f"Upcoming {ev.event_type} for {ev.symbol}",
                    f"{ev.title} scheduled on {ev.event_date.isoformat()} (Source: {ev.source}).",
                    f"/stocks/{ev.symbol}?market={ev.market}",
                    f"rule:{rule.id}:ev:{ev.id}",
                    "SAMPLE" if ev.is_sample else ev.source,
                )
            return None

        # 6. Market News alert
        if rule.rule_type == "MARKET_NEWS" and rule.symbol:
            articles = list(
                (
                    await self._db.execute(
                        select(NewsArticle)
                        .order_by(NewsArticle.published_at.desc())
                        .limit(30)
                    )
                )
                .scalars()
                .all()
            )
            for art in articles:
                syms = {s.strip().upper() for s in art.related_symbols_csv.split(",") if s.strip()}
                if rule.symbol.upper() in syms:
                    return (
                        "NEWS",
                        "INFO",
                        f"News for {rule.symbol}: {art.headline[:110]}",
                        f"{art.publisher} — {art.summary or art.headline}",
                        f"/news?symbol={rule.symbol}",
                        f"rule:{rule.id}:art:{art.id}",
                        "SAMPLE" if art.is_sample else "RSS_FEED",
                    )
            return None

        # 7. Owner-only Provider Token Expiry alert
        if rule.rule_type == "PROVIDER_TOKEN_EXPIRY":
            tokens = list((await self._db.execute(select(ProviderOAuthToken))).scalars().all())
            for tok in tokens:
                if tok.expires_at is not None:
                    exp = (
                        tok.expires_at
                        if tok.expires_at.tzinfo
                        else tok.expires_at.replace(tzinfo=UTC)
                    )
                    if exp <= now + timedelta(hours=6):
                        return (
                            "SYSTEM_PROVIDER",
                            "HIGH",
                            f"{tok.provider_key} OAuth token expiring soon",
                            f"Stored personal provider token expires at {exp.isoformat()}. "
                            "Reconnect in Settings -> Provider Diagnostics.",
                            "/settings",
                            f"rule:{rule.id}:tok:{tok.provider_key}:{day_bucket}",
                            "SYSTEM",
                        )
            return None

        return None

    async def list_notifications(
        self,
        *,
        user_id: uuid.UUID,
        unread_only: bool = False,
        limit: int = 50,
    ) -> NotificationInboxResponse:
        base = select(UserNotification).where(UserNotification.user_id == user_id)
        total_count = int(
            (
                await self._db.execute(
                    select(func.count(UserNotification.id)).where(
                        UserNotification.user_id == user_id
                    )
                )
            ).scalar_one()
        )
        unread_count = int(
            (
                await self._db.execute(
                    select(func.count(UserNotification.id)).where(
                        UserNotification.user_id == user_id,
                        UserNotification.is_read.is_(False),
                    )
                )
            ).scalar_one()
        )
        stmt = base.where(UserNotification.is_read.is_(False)) if unread_only else base
        stmt = stmt.order_by(UserNotification.created_at.desc()).limit(max(1, min(limit, 100)))
        rows = list((await self._db.execute(stmt)).scalars().all())
        return NotificationInboxResponse(
            notifications=[_to_notif_resp(r) for r in rows],
            unread_count=unread_count,
            total_count=total_count,
        )

    async def mark_notification_read(
        self,
        *,
        notification_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> NotificationItemResponse:
        stmt = select(UserNotification).where(
            UserNotification.id == notification_id,
            UserNotification.user_id == user_id,
        )
        row = (await self._db.execute(stmt)).scalar_one_or_none()
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found."
            )
        row.is_read = True
        row.read_at = datetime.now(UTC)
        await self._db.commit()
        await self._db.refresh(row)
        return _to_notif_resp(row)

    async def mark_all_read(self, *, user_id: uuid.UUID) -> int:
        rows = list(
            (
                await self._db.execute(
                    select(UserNotification).where(
                        UserNotification.user_id == user_id,
                        UserNotification.is_read.is_(False),
                    )
                )
            )
            .scalars()
            .all()
        )
        now = datetime.now(UTC)
        for row in rows:
            row.is_read = True
            row.read_at = now
        await self._db.commit()
        return len(rows)

    async def get_preferences(self, *, user_id: uuid.UUID) -> NotificationPreferenceResponse:
        pref = await self._get_or_create_prefs(user_id)
        await self._db.commit()
        subs_count = int(
            (
                await self._db.execute(
                    select(func.count(UserPushSubscription.id)).where(
                        UserPushSubscription.user_id == user_id,
                        UserPushSubscription.is_active.is_(True),
                    )
                )
            ).scalar_one()
        )
        vapid_ok = bool(self._settings.VAPID_PUBLIC_KEY and self._settings.VAPID_PRIVATE_KEY)
        return NotificationPreferenceResponse(
            in_app_enabled=pref.in_app_enabled,
            push_enabled=pref.push_enabled,
            quiet_hours_enabled=pref.quiet_hours_enabled,
            quiet_start_hour_utc=pref.quiet_start_hour_utc,
            quiet_end_hour_utc=pref.quiet_end_hour_utc,
            max_notifications_per_hour=pref.max_notifications_per_hour,
            push_subscriptions_count=subs_count,
            vapid_configured=vapid_ok,
        )

    async def update_preferences(
        self,
        *,
        user_id: uuid.UUID,
        payload: UpdateNotificationPreferenceRequest,
    ) -> NotificationPreferenceResponse:
        pref = await self._get_or_create_prefs(user_id)
        if payload.in_app_enabled is not None:
            pref.in_app_enabled = payload.in_app_enabled
        if payload.push_enabled is not None:
            pref.push_enabled = payload.push_enabled
        if payload.quiet_hours_enabled is not None:
            pref.quiet_hours_enabled = payload.quiet_hours_enabled
        if payload.quiet_start_hour_utc is not None:
            pref.quiet_start_hour_utc = payload.quiet_start_hour_utc
        if payload.quiet_end_hour_utc is not None:
            pref.quiet_end_hour_utc = payload.quiet_end_hour_utc
        if payload.max_notifications_per_hour is not None:
            pref.max_notifications_per_hour = payload.max_notifications_per_hour
        await self._db.commit()
        return await self.get_preferences(user_id=user_id)

    async def register_push_subscription(
        self,
        *,
        user_id: uuid.UUID,
        payload: PushSubscriptionRequest,
    ) -> NotificationPreferenceResponse:
        stmt = select(UserPushSubscription).where(
            UserPushSubscription.user_id == user_id,
            UserPushSubscription.endpoint == payload.endpoint,
        )
        existing = (await self._db.execute(stmt)).scalar_one_or_none()
        encrypted_auth = encrypt_secret(
            payload.auth_secret, app_secret=self._settings.APP_SECRET_KEY
        )
        if existing is None:
            self._db.add(
                UserPushSubscription(
                    user_id=user_id,
                    endpoint=payload.endpoint,
                    p256dh_key=payload.p256dh_key,
                    auth_secret_encrypted=encrypted_auth,
                    user_agent=payload.user_agent,
                    is_active=True,
                )
            )
        else:
            existing.p256dh_key = payload.p256dh_key
            existing.auth_secret_encrypted = encrypted_auth
            existing.user_agent = payload.user_agent
            existing.is_active = True
        pref = await self._get_or_create_prefs(user_id)
        pref.push_enabled = True
        await self._db.commit()
        return await self.get_preferences(user_id=user_id)

    async def unsubscribe_push(self, *, user_id: uuid.UUID, endpoint: str) -> None:
        stmt = select(UserPushSubscription).where(
            UserPushSubscription.user_id == user_id,
            UserPushSubscription.endpoint == endpoint,
        )
        row = (await self._db.execute(stmt)).scalar_one_or_none()
        if row is not None:
            await self._db.delete(row)
            await self._db.commit()

    def get_vapid_public_config(self) -> PushVapidConfigResponse:
        vapid_ok = bool(self._settings.VAPID_PUBLIC_KEY and self._settings.VAPID_PRIVATE_KEY)
        return PushVapidConfigResponse(
            vapid_configured=vapid_ok,
            public_key=self._settings.VAPID_PUBLIC_KEY if vapid_ok else None,
        )
