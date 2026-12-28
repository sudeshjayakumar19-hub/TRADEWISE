from __future__ import annotations

import asyncio
import json
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import _is_allowed_origin, get_app_settings, get_db
from app.core.config import Settings
from app.core.security import hash_token, utc_now
from app.providers.engine import get_market_data_engine
from app.providers.registry import MarketDataProviderRegistry
from app.repositories.auth_repo import AuthRepository
from app.services.market_service import quote_to_response

router = APIRouter(tags=["Market Streaming"])


@router.websocket("/ws/markets")
async def markets_quote_stream(
    websocket: WebSocket,
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> None:
    """Authenticated, Origin-checked WebSocket quote stream with strict owner isolation.

    Security guarantees:
    - Validates Origin header against CORS_ORIGINS (blocks Cross-Site WebSocket Hijacking).
    - Requires a valid HttpOnly session cookie (rejects unauthenticated connections).
    - Non-owner users are strictly limited to 'sample' channels and NEVER receive
      ticks from personal_single_user Upstox or Alpaca feeds.
    """
    origin = websocket.headers.get("origin")
    if origin and not _is_allowed_origin(origin, app_settings):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Origin not allowed.")
        return

    raw_session_token = websocket.cookies.get(app_settings.SESSION_COOKIE_NAME)
    if not raw_session_token:
        await websocket.close(
            code=status.WS_1008_POLICY_VIOLATION,
            reason="Authentication required.",
        )
        return

    auth_repo = AuthRepository(db)
    session_obj = await auth_repo.get_active_session_by_token_hash(
        hash_token(raw_session_token),
        now=utc_now(),
    )
    if session_obj is None or session_obj.user is None or not session_obj.user.is_active:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Invalid session.")
        return

    registry = MarketDataProviderRegistry(db, app_settings)
    is_owner = registry.is_personal_owner(session_obj.user.email)

    allowed_providers: set[str] = {"sample"}
    if is_owner:
        allowed_providers.add(app_settings.IN_MARKET_PROVIDER)
        allowed_providers.add(app_settings.US_MARKET_PROVIDER)
    elif app_settings.DATA_LICENSE_MODE == "commercial_licensed":
        allowed_providers.add(app_settings.IN_MARKET_PROVIDER)
        allowed_providers.add(app_settings.US_MARKET_PROVIDER)

    await websocket.accept()
    engine = get_market_data_engine(app_settings)
    sub_id, queue = engine.stream_hub.register_subscriber(
        allowed_provider_keys=frozenset(allowed_providers),
    )

    await websocket.send_json(
        {
            "type": "connected",
            "data_license_mode": app_settings.DATA_LICENSE_MODE,
            "allowed_providers": sorted(allowed_providers),
        }
    )

    async def _sender() -> None:
        while True:
            tick = await queue.get()
            payload = quote_to_response(tick).model_dump(mode="json")
            await websocket.send_json({"type": "quote", "data": payload})

    sender_task = asyncio.create_task(_sender())
    try:
        while True:
            raw_msg = await websocket.receive_text()
            try:
                cmd = json.loads(raw_msg)
            except ValueError:
                await websocket.send_json({"type": "error", "detail": "Invalid JSON message."})
                continue

            action = cmd.get("action") if isinstance(cmd, dict) else None
            if action == "ping":
                await websocket.send_json({"type": "pong"})
                continue

            if action in {"subscribe", "unsubscribe"}:
                raw_ids = cmd.get("instrument_ids", [])
                parsed_ids: list[uuid.UUID] = []
                if isinstance(raw_ids, list):
                    for item in raw_ids[:50]:
                        try:
                            parsed_ids.append(uuid.UUID(str(item)))
                        except ValueError:
                            continue
                if action == "subscribe":
                    engine.stream_hub.update_subscriptions(sub_id, add=parsed_ids)
                else:
                    engine.stream_hub.update_subscriptions(sub_id, remove=parsed_ids)

                # Dynamically wire/reconcile upstream personal WS streams ONLY for owner sessions
                if is_owner:
                    await engine.reconcile_upstream_streams(db, app_settings)

                await websocket.send_json(
                    {
                        "type": "ack",
                        "action": action,
                        "count": len(parsed_ids),
                    }
                )
    except WebSocketDisconnect:
        pass
    finally:
        sender_task.cancel()
        try:
            await sender_task
        except asyncio.CancelledError:
            pass
        engine.stream_hub.unregister_subscriber(sub_id)
        if is_owner:
            await engine.reconcile_upstream_streams(db, app_settings)
