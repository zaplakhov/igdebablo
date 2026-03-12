"""
Module: notifications_api
Role: API seller-safety настроек, inbox-state и debug-trigger endpoints
Source of Truth: backend/app/api/notifications.py
Uses: app.services.notification_service:NotificationService:true, app.services.alert_service:AlertService:true
Used by: backend/app/main.py:include_router:true
Glossary: ai/glossary/analytics.md
"""
import logging
from typing import List, cast

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_active_user
from app.database import get_db
from app.models.user import User
from app.schemas.notification import (
    NotificationActionResponse,
    NotificationBulkActionRequest,
    NotificationCheckResponse,
    NotificationCheckResult,
    NotificationLogResponse,
    NotificationSettingsResponse,
    NotificationSettingsUpdate,
    NotificationTestResponse,
    NotificationUnreadSummaryResponse,
)
from app.services.alert_service import AlertService
from app.services.notification_service import NOTIFICATION_RUNTIME_UNAVAILABLE_DETAIL, NotificationService

router = APIRouter()
logger = logging.getLogger(__name__)


def _raise_notification_runtime_unavailable(exc: SQLAlchemyError) -> None:
    logger.exception("Notification runtime unavailable")
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=NOTIFICATION_RUNTIME_UNAVAILABLE_DETAIL,
    ) from exc


@router.get("/settings", response_model=NotificationSettingsResponse)
async def get_notification_settings(current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return NotificationService.get_settings_snapshot(db, current_user)
    except SQLAlchemyError as exc:
        _raise_notification_runtime_unavailable(exc)


@router.patch("/settings", response_model=NotificationSettingsResponse)
async def update_notification_settings(settings_update: NotificationSettingsUpdate, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    return NotificationService.update_settings(db, current_user, settings_update)


@router.get("/history", response_model=List[NotificationLogResponse])
async def get_notification_history(limit: int = 50, offset: int = 0, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        history = NotificationService.get_history(db, cast(int, current_user.id), limit + offset)
        return history[offset:offset + limit]
    except SQLAlchemyError as exc:
        _raise_notification_runtime_unavailable(exc)


@router.get("/unread", response_model=NotificationUnreadSummaryResponse)
async def get_unread_summary(current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return NotificationService.get_unread_summary(db, cast(int, current_user.id))
    except SQLAlchemyError as exc:
        _raise_notification_runtime_unavailable(exc)


@router.post("/mark-read", response_model=NotificationActionResponse)
async def mark_read(request: NotificationBulkActionRequest, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    return NotificationService.mark_selected_read(db, cast(int, current_user.id), ids=request.ids, mark_all=request.all or not request.ids)


@router.post("/clear", response_model=NotificationActionResponse)
async def clear_history(request: NotificationBulkActionRequest, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    return NotificationService.clear_history_view(db, cast(int, current_user.id), ids=request.ids, clear_all=request.all or not request.ids)


@router.post("/test", response_model=NotificationTestResponse)
async def test_notification(current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    return await NotificationService.send_test_notification(db, current_user)


@router.post("/check", response_model=NotificationCheckResponse)
async def check_alerts(current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    raw_results = await AlertService.check_thresholds(db, cast(int, current_user.id))
    results = [NotificationCheckResult(**result) for result in raw_results]
    return NotificationCheckResponse(checked=True, alerts_sent=len(results), results=results)
