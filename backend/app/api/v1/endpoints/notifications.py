from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, get_auth_context
from app.core.exceptions import AppError
from app.db.session import get_db
from app.models.support import Notification
from app.schemas.common import MessageResponse
from app.schemas.notification import NotificationListResponse, NotificationResponse

router = APIRouter(prefix="/notifications", tags=["Notifications"])


def _user_scope_filter(ctx: AuthContext):
    if ctx.organization_id is not None:
        return or_(
            Notification.user_id == ctx.user.id,
            Notification.organization_id == ctx.organization_id,
        )
    return Notification.user_id == ctx.user.id


@router.get("", response_model=NotificationListResponse)
def list_notifications(
    unread_only: bool = Query(default=False),
    limit: int = Query(default=30, ge=1, le=100),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> NotificationListResponse:
    scope = _user_scope_filter(ctx)
    query = select(Notification).where(scope)
    if unread_only:
        query = query.where(Notification.is_read.is_(False))

    items = db.scalars(
        query.order_by(Notification.created_at.desc()).limit(limit)
    ).all()

    unread_count = (
        db.scalar(
            select(func.count(Notification.id)).where(
                scope, Notification.is_read.is_(False)
            )
        )
        or 0
    )

    return NotificationListResponse(
        items=[NotificationResponse.model_validate(n) for n in items],
        unread_count=unread_count,
    )


@router.patch("/{notification_id}/read", response_model=NotificationResponse)
def mark_notification_read(
    notification_id: uuid.UUID,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> NotificationResponse:
    scope = _user_scope_filter(ctx)
    notif = db.scalar(
        select(Notification).where(Notification.id == notification_id, scope)
    )
    if notif is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOTIFICATION_NOT_FOUND",
            message="Notification not found",
        )
    if not notif.is_read:
        notif.is_read = True
        notif.read_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(notif)
    return NotificationResponse.model_validate(notif)


@router.post("/read-all", response_model=MessageResponse)
def mark_all_notifications_read(
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    scope = _user_scope_filter(ctx)
    unread = db.scalars(
        select(Notification).where(scope, Notification.is_read.is_(False))
    ).all()
    now = datetime.now(timezone.utc)
    for notif in unread:
        notif.is_read = True
        notif.read_at = now
    db.commit()
    return MessageResponse(message=f"Marked {len(unread)} notifications as read")
