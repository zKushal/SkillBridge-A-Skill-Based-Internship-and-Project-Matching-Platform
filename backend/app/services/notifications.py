from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Notification, NotificationPreference, User
from app.services.email import queue_email


def get_prefs(db: Session, user_id: uuid.UUID) -> NotificationPreference:
    p = db.scalar(select(NotificationPreference).where(NotificationPreference.user_id == user_id))
    if not p:
        from app.services.opportunities import setting

        default_min = int(setting(db, "default_match_notify_threshold", 40))
        p = NotificationPreference(user_id=user_id, min_match_score=default_min)
        db.add(p)
        db.flush()
    return p


def notify(
    db: Session,
    user: User,
    *,
    category: str,
    title: str,
    body: str,
    link: str | None = None,
    dedupe_key: str | None = None,
    email_template: str | None = None,
    email_context: dict | None = None,
    pref_field: str | None = None,
    force_email: bool = False,
    data: dict | None = None,
) -> Notification | None:
    """Create an in-app notification and (subject to preferences) queue an email."""
    if dedupe_key and db.scalar(select(Notification.id).where(Notification.dedupe_key == dedupe_key)):
        return None
    n = Notification(user_id=user.id, category=category, title=title, body=body, link=link, dedupe_key=dedupe_key, data=data or {})
    db.add(n)
    db.flush()
    if email_template:
        prefs = get_prefs(db, user.id)
        allowed = force_email or (prefs.email_enabled and (pref_field is None or getattr(prefs, pref_field, True)))
        if allowed:
            queue_email(
                db,
                to=user.email,
                template=email_template,
                context=email_context or {},
                user_id=user.id,
                dedupe_key=f"email:{dedupe_key}" if dedupe_key else None,
            )
    return n
