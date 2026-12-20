"""Basic secure messaging between a student and an organization's authorized members."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_, func, or_, select

from app.api.deps import DB, CurrentUser, get_membership
from app.core.errors import AppError, BadRequest, Forbidden, NotFound
from app.core.ratelimit import hit
from app.models import (
    Application,
    Conversation,
    ConversationParticipant,
    Message,
    Organization,
    OrganizationMember,
    Report,
    User,
)
from app.models.enums import OrgVerificationStatus
from app.permissions.org import org_can
from app.services.notifications import notify
from app.services.profile_view import can_org_view

router = APIRouter(tags=["messaging"])


class StartIn(BaseModel):
    organization_id: uuid.UUID
    student_id: uuid.UUID | None = None  # required when an organization member starts the conversation
    subject: str | None = Field(default=None, max_length=200)
    opportunity_id: uuid.UUID | None = None
    body: str = Field(min_length=1, max_length=5000)


class MessageIn(BaseModel):
    body: str = Field(min_length=1, max_length=5000)


class ReportIn(BaseModel):
    reason: str = Field(min_length=3, max_length=60)
    details: str | None = Field(default=None, max_length=2000)


def now():
    return datetime.now(timezone.utc)


def _side(db, conv: Conversation, user) -> str:
    """Return 'student' or 'organization' if the user may access this conversation, else raise 404."""
    if conv.student_id == user.id:
        return "student"
    m = get_membership(db, user.id, conv.organization_id)
    if m and org_can(m.role, "view"):
        if m.organization.verification_status != OrgVerificationStatus.VERIFIED:
            raise AppError(403, "org_not_verified", "Organization verification must be approved before this action is available")
        return "organization"
    raise NotFound("Conversation")


def _out(db, c: Conversation, user, side: str) -> dict:
    org = db.get(Organization, c.organization_id)
    student = db.get(User, c.student_id)
    last = db.scalar(select(Message).where(Message.conversation_id == c.id).order_by(Message.created_at.desc()).limit(1))
    part = db.scalar(select(ConversationParticipant).where(ConversationParticipant.conversation_id == c.id,
                                                           ConversationParticipant.user_id == user.id))
    q = select(func.count()).select_from(Message).where(Message.conversation_id == c.id, Message.sender_side != side)
    if part and part.last_read_at:
        q = q.where(Message.created_at > part.last_read_at)
    return {"id": c.id, "subject": c.subject, "organization": {"id": org.id, "name": org.name, "is_verified": org.is_verified},
            "student": {"id": student.id, "full_name": student.full_name}, "my_side": side,
            "blocked": c.blocked_by_student or c.blocked_by_org, "blocked_by_me": (c.blocked_by_student if side == "student" else c.blocked_by_org),
            "last_message": {"body": last.body[:200], "at": last.created_at, "side": last.sender_side} if last else None,
            "unread": db.scalar(q), "last_message_at": c.last_message_at}


def _touch(db, conv, user, side):
    p = db.scalar(select(ConversationParticipant).where(ConversationParticipant.conversation_id == conv.id,
                                                        ConversationParticipant.user_id == user.id))
    if not p:
        p = ConversationParticipant(conversation_id=conv.id, user_id=user.id, side=side)
        db.add(p)
    p.last_read_at = now()


def _send(db, conv: Conversation, user, side: str, body: str) -> Message:
    if conv.blocked_by_student or conv.blocked_by_org:
        raise AppError(403, "conversation_blocked", "This conversation is blocked")
    hit(f"msg:{user.id}", 60, 3600)
    msg = Message(conversation_id=conv.id, sender_id=user.id, sender_side=side, body=body.strip())
    db.add(msg)
    conv.last_message_at = now()
    _touch(db, conv, user, side)
    if side == "organization":
        recipients = [db.get(User, conv.student_id)]
        path = f"/student/messages?c={conv.id}"
        sender = db.get(Organization, conv.organization_id).name
    else:
        recipients = list(db.scalars(select(User).join(OrganizationMember, OrganizationMember.user_id == User.id).where(
            OrganizationMember.organization_id == conv.organization_id, OrganizationMember.is_active.is_(True),
            OrganizationMember.role.in_(["owner", "hr_manager", "recruiter"]))))
        path = f"/provider/messages?c={conv.id}"
        sender = user.full_name
    for r in recipients:
        notify(db, r, category="message", title=f"New message from {sender}", body=body[:140], link=path,
               email_template="new_message", email_context={"sender": sender, "path": path}, pref_field="message_alerts",
               dedupe_key=f"msg:{conv.id}:{r.id}:{now():%Y%m%d%H}")
    return msg


@router.get("/conversations")
def list_conversations(user: CurrentUser, db: DB, organization_id: uuid.UUID | None = None):
    if organization_id:
        m = get_membership(db, user.id, organization_id)
        if not m or m.organization.deleted_at:
            raise NotFound("Organization")
        if m.organization.verification_status != OrgVerificationStatus.VERIFIED:
            raise AppError(403, "org_not_verified", "Organization verification must be approved before this action is available")
        rows = db.scalars(select(Conversation).where(Conversation.organization_id == organization_id)
                          .order_by(Conversation.last_message_at.desc().nulls_last())).all()
        return [_out(db, c, user, "organization") for c in rows]
    rows = db.scalars(select(Conversation).where(Conversation.student_id == user.id)
                      .order_by(Conversation.last_message_at.desc().nulls_last())).all()
    return [_out(db, c, user, "student") for c in rows]


@router.post("/conversations", status_code=201)
def start(data: StartIn, user: CurrentUser, db: DB):
    org = db.get(Organization, data.organization_id)
    if not org or org.deleted_at:
        raise NotFound("Organization")
    member = get_membership(db, user.id, org.id)
    if member:
        if not org_can(member.role, "message_candidates"):
            raise Forbidden("Your organization role cannot message candidates")
        if member.organization.verification_status != OrgVerificationStatus.VERIFIED:
            raise AppError(403, "org_not_verified", "Organization verification must be approved before this action is available")
        if not data.student_id:
            raise BadRequest("student_id is required")
        student = db.get(User, data.student_id)
        if not student or "student" not in student.role_names:
            raise NotFound("Student")
        applied = bool(db.scalar(select(Application.id).where(Application.student_id == student.id,
                                                              Application.organization_id == org.id)))
        if not org.is_verified:
            raise Forbidden("Only verified organizations can message students")
        if not can_org_view(db, student.id, org, applied):
            raise NotFound("Student")
        side, student_id = "organization", student.id
    elif "student" in user.role_names:
        applied = bool(db.scalar(select(Application.id).where(Application.student_id == user.id,
                                                              Application.organization_id == org.id)))
        if not applied:
            raise Forbidden("You can message an organization after applying to one of its opportunities")
        side, student_id = "student", user.id
    else:
        raise Forbidden("You cannot start this conversation")
    conv = db.scalar(select(Conversation).where(Conversation.organization_id == org.id, Conversation.student_id == student_id))
    if not conv:
        conv = Conversation(organization_id=org.id, student_id=student_id, subject=data.subject,
                            opportunity_id=data.opportunity_id, created_by=user.id)
        db.add(conv)
        db.flush()
        db.add(ConversationParticipant(conversation_id=conv.id, user_id=student_id, side="student"))
        db.flush()
    _send(db, conv, user, side, data.body)
    db.commit()
    return _out(db, conv, user, side)


@router.get("/conversations/{conv_id}/messages")
def messages(conv_id: uuid.UUID, user: CurrentUser, db: DB, before: datetime | None = None, limit: int = Query(50, ge=1, le=200)):
    conv = db.get(Conversation, conv_id)
    if not conv:
        raise NotFound("Conversation")
    side = _side(db, conv, user)
    stmt = select(Message, User.full_name).outerjoin(User, User.id == Message.sender_id).where(
        Message.conversation_id == conv.id, Message.deleted_at.is_(None))
    if before:
        stmt = stmt.where(Message.created_at < before)
    rows = db.execute(stmt.order_by(Message.created_at.desc()).limit(limit)).all()
    other_part = db.scalars(select(ConversationParticipant.last_read_at).where(
        ConversationParticipant.conversation_id == conv.id, ConversationParticipant.side != side)).all()
    other_read = max([x for x in other_part if x], default=None)
    _touch(db, conv, user, side)
    db.commit()
    return {"conversation": _out(db, conv, user, side),
            "messages": [{"id": m.id, "body": m.body, "side": m.sender_side, "sender": name if (side == "organization" or m.sender_side == "student") else db.get(Organization, conv.organization_id).name,
                          "mine": m.sender_id == user.id, "created_at": m.created_at,
                          "read": bool(other_read and m.created_at <= other_read)} for m, name in reversed(rows)]}


@router.post("/messages/{conv_id}", status_code=201)
def send(conv_id: uuid.UUID, data: MessageIn, user: CurrentUser, db: DB):
    conv = db.get(Conversation, conv_id)
    if not conv:
        raise NotFound("Conversation")
    side = _side(db, conv, user)
    if side == "organization":
        m = get_membership(db, user.id, conv.organization_id)
        if not org_can(m.role, "message_candidates"):
            raise Forbidden("Your organization role cannot send messages")
    msg = _send(db, conv, user, side, data.body)
    db.commit()
    return {"id": msg.id, "body": msg.body, "side": side, "mine": True, "created_at": msg.created_at, "read": False}


@router.post("/conversations/{conv_id}/block")
def block(conv_id: uuid.UUID, user: CurrentUser, db: DB, blocked: bool = True):
    conv = db.get(Conversation, conv_id)
    if not conv:
        raise NotFound("Conversation")
    side = _side(db, conv, user)
    if side == "student":
        conv.blocked_by_student = blocked
    else:
        conv.blocked_by_org = blocked
    db.commit()
    return _out(db, conv, user, side)


@router.post("/conversations/{conv_id}/report", status_code=201)
def report(conv_id: uuid.UUID, data: ReportIn, user: CurrentUser, db: DB):
    conv = db.get(Conversation, conv_id)
    if not conv:
        raise NotFound("Conversation")
    _side(db, conv, user)
    db.add(Report(reporter_id=user.id, target_type="conversation", target_id=conv.id, reason=data.reason, details=data.details))
    db.commit()
    return {"message": "Report submitted. An administrator will review it."}
