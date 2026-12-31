from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import AuthContext, get_alerts_service, get_current_auth, require_csrf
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
from app.services.alerts_service import AlertsAndNotificationsService

router = APIRouter(tags=["Smart Alerts & Notifications"])


@router.get("/alerts", response_model=list[AlertRuleResponse], summary="List user alert rules")
async def list_alert_rules(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[AlertsAndNotificationsService, Depends(get_alerts_service)],
    market: Annotated[str | None, Query(max_length=8)] = None,
) -> list[AlertRuleResponse]:
    return await service.list_rules(user_id=auth_context.user.id, market=market)


@router.post(
    "/alerts",
    response_model=AlertRuleResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a smart alert rule",
)
async def create_alert_rule(
    payload: CreateAlertRuleRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[AlertsAndNotificationsService, Depends(get_alerts_service)],
) -> AlertRuleResponse:
    return await service.create_rule(
        user_id=auth_context.user.id,
        acting_user_email=auth_context.user.email,
        payload=payload,
    )


@router.patch(
    "/alerts/{rule_id}",
    response_model=AlertRuleResponse,
    summary="Update or pause/resume an alert rule",
)
async def update_alert_rule(
    rule_id: uuid.UUID,
    payload: UpdateAlertRuleRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[AlertsAndNotificationsService, Depends(get_alerts_service)],
) -> AlertRuleResponse:
    return await service.update_rule(
        rule_id=rule_id,
        user_id=auth_context.user.id,
        payload=payload,
    )


@router.delete(
    "/alerts/{rule_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an alert rule",
)
async def delete_alert_rule(
    rule_id: uuid.UUID,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[AlertsAndNotificationsService, Depends(get_alerts_service)],
) -> None:
    await service.delete_rule(rule_id=rule_id, user_id=auth_context.user.id)


@router.post(
    "/alerts/evaluate",
    response_model=AlertEvaluationSummaryResponse,
    summary="Evaluate user's active alerts deterministically against current verified data",
)
async def evaluate_alerts(
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[AlertsAndNotificationsService, Depends(get_alerts_service)],
) -> AlertEvaluationSummaryResponse:
    return await service.evaluate_alerts_for_user(
        user_id=auth_context.user.id,
        acting_user_email=auth_context.user.email,
    )


@router.get(
    "/notifications",
    response_model=NotificationInboxResponse,
    summary="Get authenticated user's notification inbox and unread badge count",
)
async def list_notifications(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[AlertsAndNotificationsService, Depends(get_alerts_service)],
    unread_only: Annotated[bool, Query()] = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> NotificationInboxResponse:
    return await service.list_notifications(
        user_id=auth_context.user.id,
        unread_only=unread_only,
        limit=limit,
    )


@router.post(
    "/notifications/{notification_id}/read",
    response_model=NotificationItemResponse,
    summary="Mark a notification as read",
)
async def mark_notification_read(
    notification_id: uuid.UUID,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[AlertsAndNotificationsService, Depends(get_alerts_service)],
) -> NotificationItemResponse:
    return await service.mark_notification_read(
        notification_id=notification_id,
        user_id=auth_context.user.id,
    )


@router.post(
    "/notifications/read-all",
    summary="Mark all user notifications as read",
)
async def mark_all_notifications_read(
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[AlertsAndNotificationsService, Depends(get_alerts_service)],
) -> dict[str, int]:
    updated = await service.mark_all_read(user_id=auth_context.user.id)
    return {"marked_read": updated}


@router.get(
    "/notifications/preferences",
    response_model=NotificationPreferenceResponse,
    summary="Get user quiet hours, channels and rate cap preferences",
)
async def get_notification_preferences(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[AlertsAndNotificationsService, Depends(get_alerts_service)],
) -> NotificationPreferenceResponse:
    return await service.get_preferences(user_id=auth_context.user.id)


@router.patch(
    "/notifications/preferences",
    response_model=NotificationPreferenceResponse,
    summary="Update quiet hours, channels and rate cap preferences",
)
async def update_notification_preferences(
    payload: UpdateNotificationPreferenceRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[AlertsAndNotificationsService, Depends(get_alerts_service)],
) -> NotificationPreferenceResponse:
    return await service.update_preferences(
        user_id=auth_context.user.id,
        payload=payload,
    )


@router.get(
    "/push/vapid-public-key",
    response_model=PushVapidConfigResponse,
    summary="Check whether Web Push VAPID keys are configured (never exposes private key)",
)
async def get_vapid_public_key(
    service: Annotated[AlertsAndNotificationsService, Depends(get_alerts_service)],
) -> PushVapidConfigResponse:
    return service.get_vapid_public_config()


@router.post(
    "/push/subscribe",
    response_model=NotificationPreferenceResponse,
    summary="Register an opt-in Web Push subscription (auth secret encrypted at rest)",
)
async def register_push_subscription(
    payload: PushSubscriptionRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[AlertsAndNotificationsService, Depends(get_alerts_service)],
) -> NotificationPreferenceResponse:
    return await service.register_push_subscription(
        user_id=auth_context.user.id,
        payload=payload,
    )


@router.delete(
    "/push/unsubscribe",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a registered Web Push subscription",
)
async def unsubscribe_push(
    endpoint: Annotated[str, Query(min_length=12, max_length=500)],
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[AlertsAndNotificationsService, Depends(get_alerts_service)],
) -> None:
    await service.unsubscribe_push(user_id=auth_context.user.id, endpoint=endpoint)
