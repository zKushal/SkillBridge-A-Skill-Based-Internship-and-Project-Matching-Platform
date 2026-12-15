from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update

from app.api.deps import DB, CurrentUser, PageParams
from app.core.errors import NotFound
from app.models import Notification
from app.schemas.common import Message
from app.services.notifications import get_prefs

router = APIRouter(prefix="/notifications", tags=["notifications"])


class PrefsIn(BaseModel):
    email_enabled: bool = True
    match_alerts_enabled: bool = True
    min_match_score: int = Field(default=40, ge=0, le=100)
    frequency: str = Field(default="instant", pattern="^(instant|daily|weekly)$")
    internship_alerts: bool = True
    job_alerts: bool = True
    project_alerts: bool = True
    application_updates: bool = True
    message_alerts: bool = True
    deadline_reminders: bool = True


def _out(n: Notification) -> dict:
    return {"id": n.id, "category": n.category, "title": n.title, "body": n.body, "link": n.link,
            "read": n.read_at is not None, "created_at": n.created_at}


@router.get("")
def list_notifications(user: CurrentUser, db: DB, page: PageParams, category: str | None = None, unread: bool = False):
    stmt = select(Notification).where(Notification.user_id == user.id)
    if category:
        stmt = stmt.where(Notification.category == category)
    if unread:
        stmt = stmt.where(Notification.read_at.is_(None))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Notification.created_at.desc()).offset(page.offset).limit(page.page_size)).all()
    return {"items": [_out(n) for n in rows], "total": total, "page": page.page, "page_size": page.page_size}


@router.get("/unread-count")
def unread_count(user: CurrentUser, db: DB):
    return {"count": db.scalar(select(func.count()).select_from(Notification).where(Notification.user_id == user.id,
                                                                                     Notification.read_at.is_(None)))}


@router.post("/{notification_id}/read", response_model=Message)
def mark_read(notification_id: uuid.UUID, user: CurrentUser, db: DB):
    n = db.get(Notification, notification_id)
    if not n or n.user_id != user.id:
        raise NotFound("Notification")
    n.read_at = n.read_at or datetime.now(timezone.utc)
    db.commit()
    return {"message": "Marked as read"}


@router.post("/read-all", response_model=Message)
def mark_all(user: CurrentUser, db: DB):
    db.execute(update(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None))
               .values(read_at=datetime.now(timezone.utc)))
    db.commit()
    return {"message": "All notifications marked as read"}


@router.get("/preferences")
def get_preferences(user: CurrentUser, db: DB):
    p = get_prefs(db, user.id)
    db.commit()
    return PrefsIn.model_validate(p, from_attributes=True)


@router.put("/preferences")
def set_preferences(data: PrefsIn, user: CurrentUser, db: DB):
    p = get_prefs(db, user.id)
    for k, v in data.model_dump().items():
        setattr(p, k, v)
    db.commit()
    return data
