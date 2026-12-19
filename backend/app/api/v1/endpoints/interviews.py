from __future__ import annotations

import uuid
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter
from pydantic import BaseModel, Field, HttpUrl, field_validator
from sqlalchemy import select

from app.api.deps import DB, OrgCtx, StudentUser, VerifiedOrgCtx
from app.core.errors import BadRequest, NotFound
from app.models import Application, ApplicationStatusHistory, Interview, OrganizationMember, User
from app.models.enums import ApplicationStatus, InterviewStatus, InterviewType
from app.services.audit import audit
from app.services.notifications import notify

router = APIRouter(prefix="/interviews", tags=["interviews"])
IS = InterviewStatus


class InterviewIn(BaseModel):
    application_id: uuid.UUID
    title: str = Field(min_length=3, max_length=200)
    interview_type: InterviewType
    scheduled_at: datetime
    duration_minutes: int = Field(default=45, ge=10, le=480)
    timezone: str = Field(default="UTC", max_length=64)
    meeting_link: HttpUrl | None = None
    location: str | None = Field(default=None, max_length=300)
    candidate_instructions: str | None = Field(default=None, max_length=3000)
    internal_notes: str | None = Field(default=None, max_length=5000)

    @field_validator("timezone")
    @classmethod
    def _tz(cls, v):
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError("Unknown timezone") from None
        return v


class InterviewUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    scheduled_at: datetime | None = None
    duration_minutes: int | None = Field(default=None, ge=10, le=480)
    meeting_link: HttpUrl | None = None
    location: str | None = Field(default=None, max_length=300)
    candidate_instructions: str | None = Field(default=None, max_length=3000)
    internal_notes: str | None = Field(default=None, max_length=5000)
    status: InterviewStatus | None = None


class RespondIn(BaseModel):
    response: str = Field(pattern="^(confirm|decline|reschedule)$")
    note: str | None = Field(default=None, max_length=1000)


def _aware(dt: datetime, tz: str) -> datetime:
    return dt.replace(tzinfo=ZoneInfo(tz)) if dt.tzinfo is None else dt


def _provider(i: Interview, student_name: str | None = None) -> dict:
    return {"id": i.id, "application_id": i.application_id, "opportunity_id": i.opportunity_id, "student_id": i.student_id,
            "student_name": student_name, "title": i.title, "interview_type": i.interview_type.value,
            "scheduled_at": i.scheduled_at, "duration_minutes": i.duration_minutes, "timezone": i.timezone,
            "meeting_link": i.meeting_link, "location": i.location, "candidate_instructions": i.candidate_instructions,
            "internal_notes": i.internal_notes, "status": i.status.value, "student_response_note": i.student_response_note}


def _student(i: Interview, org_name: str, title: str) -> dict:
    d = _provider(i)
    d.pop("internal_notes")  # recruiter-only
    d.update({"organization": org_name, "opportunity_title": title})
    return d


@router.get("/organizations/{org_id}")
def org_interviews(ctx: VerifiedOrgCtx, db: DB, upcoming: bool = False):
    stmt = select(Interview, User.full_name).join(User, User.id == Interview.student_id).where(Interview.organization_id == ctx.org.id)
    if upcoming:
        stmt = stmt.where(Interview.scheduled_at >= datetime.now(timezone.utc))
    return [_provider(i, n) for i, n in db.execute(stmt.order_by(Interview.scheduled_at)).all()]


@router.post("/organizations/{org_id}", status_code=201)
def schedule(data: InterviewIn, ctx: VerifiedOrgCtx, db: DB):
    ctx.require("manage_interviews")
    a = db.get(Application, data.application_id)
    if not a or a.organization_id != ctx.org.id:
        raise NotFound("Application")
    if a.status in (ApplicationStatus.WITHDRAWN, ApplicationStatus.REJECTED, ApplicationStatus.ARCHIVED):
        raise BadRequest("Cannot schedule an interview for a closed application", "invalid_state")
    when = _aware(data.scheduled_at, data.timezone)
    if when <= datetime.now(timezone.utc):
        raise BadRequest("Interview time must be in the future")
    if data.interview_type == InterviewType.ONLINE and not data.meeting_link:
        raise BadRequest("An online interview needs a meeting link")
    if data.interview_type == InterviewType.IN_PERSON and not data.location:
        raise BadRequest("An in-person interview needs a location")
    i = Interview(application_id=a.id, organization_id=ctx.org.id, student_id=a.student_id, opportunity_id=a.opportunity_id,
                  title=data.title, interview_type=data.interview_type, scheduled_at=when,
                  duration_minutes=data.duration_minutes, timezone=data.timezone,
                  meeting_link=str(data.meeting_link) if data.meeting_link else None, location=data.location,
                  candidate_instructions=data.candidate_instructions, internal_notes=data.internal_notes, created_by=ctx.user.id)
    db.add(i)
    if a.status != ApplicationStatus.INTERVIEW_SCHEDULED:
        db.add(ApplicationStatusHistory(application_id=a.id, from_status=a.status.value,
                                        to_status=ApplicationStatus.INTERVIEW_SCHEDULED.value, changed_by=ctx.user.id))
        a.status = ApplicationStatus.INTERVIEW_SCHEDULED
    db.flush()
    student = db.get(User, a.student_id)
    local = when.astimezone(ZoneInfo(data.timezone))
    notify(db, student, category="interview", title=f"Interview scheduled: {a.opportunity.title}",
           body=f"{ctx.org.name} scheduled an interview on {local:%d %b %Y %H:%M} ({data.timezone}).",
           link="/student/interviews", email_template="interview_scheduled",
           email_context={"org": ctx.org.name, "title": a.opportunity.title, "when": f"{local:%A %d %B %Y, %H:%M}",
                          "timezone": data.timezone, "type": data.interview_type.value.replace("_", " "),
                          "link": i.meeting_link, "location": i.location, "instructions": i.candidate_instructions},
           dedupe_key=f"interview:{i.id}:scheduled", force_email=True)
    audit(db, ctx.user.id, "interview.scheduled", "interview", i.id, {"application_id": str(a.id)})
    db.commit()
    return _provider(i, student.full_name)


@router.patch("/organizations/{org_id}/{interview_id}")
def update_interview(interview_id: uuid.UUID, data: InterviewUpdate, ctx: VerifiedOrgCtx, db: DB):
    ctx.require("manage_interviews")
    i = db.get(Interview, interview_id)
    if not i or i.organization_id != ctx.org.id:
        raise NotFound("Interview")
    d = data.model_dump(exclude_unset=True)
    rescheduled = False
    if "scheduled_at" in d and d["scheduled_at"]:
        d["scheduled_at"] = _aware(d["scheduled_at"], i.timezone)
        if d["scheduled_at"] <= datetime.now(timezone.utc):
            raise BadRequest("Interview time must be in the future")
        rescheduled = d["scheduled_at"] != i.scheduled_at
    if "meeting_link" in d:
        d["meeting_link"] = str(d["meeting_link"]) if d["meeting_link"] else None
    for k, v in d.items():
        setattr(i, k, v)
    if rescheduled:
        i.status = IS.SCHEDULED
    student = db.get(User, i.student_id)
    if rescheduled or d.get("status") == IS.CANCELLED:
        what = "cancelled" if d.get("status") == IS.CANCELLED else "rescheduled"
        notify(db, student, category="interview", title=f"Interview {what}: {i.title}",
               body=f"{ctx.org.name} {what} your interview.", link="/student/interviews",
               dedupe_key=f"interview:{i.id}:{what}:{datetime.now(timezone.utc).timestamp()}")
    audit(db, ctx.user.id, "interview.updated", "interview", i.id, {"fields": sorted(d)})
    db.commit()
    return _provider(i, student.full_name)


@router.get("/mine")
def my_interviews(user: StudentUser, db: DB):
    from app.models import Opportunity, Organization

    rows = db.execute(select(Interview, Organization.name, Opportunity.title)
                      .join(Organization, Organization.id == Interview.organization_id)
                      .join(Opportunity, Opportunity.id == Interview.opportunity_id)
                      .where(Interview.student_id == user.id).order_by(Interview.scheduled_at.desc())).all()
    return [_student(i, o, t) for i, o, t in rows]


@router.post("/mine/{interview_id}/respond")
def respond(interview_id: uuid.UUID, data: RespondIn, user: StudentUser, db: DB):
    i = db.get(Interview, interview_id)
    if not i or i.student_id != user.id:
        raise NotFound("Interview")
    if i.status in (IS.CANCELLED, IS.COMPLETED):
        raise BadRequest("This interview can no longer be changed", "invalid_state")
    i.status = {"confirm": IS.CONFIRMED, "decline": IS.DECLINED, "reschedule": IS.RESCHEDULE_REQUESTED}[data.response]
    i.student_response_note = data.note
    recipients = db.scalars(select(User).join(OrganizationMember, OrganizationMember.user_id == User.id).where(
        OrganizationMember.organization_id == i.organization_id, OrganizationMember.is_active.is_(True),
        OrganizationMember.role.in_(["owner", "hr_manager", "recruiter"]))).all()
    for r in recipients:
        notify(db, r, category="interview", title=f"{user.full_name} responded: {data.response}",
               body=data.note or f"Interview '{i.title}'", link="/provider/interviews", email_template="interview_response",
               email_context={"student": user.full_name, "response": data.response, "note": data.note},
               dedupe_key=f"interview_resp:{i.id}:{r.id}:{datetime.now(timezone.utc).timestamp()}")
    db.commit()
    from app.models import Opportunity, Organization

    return _student(i, db.get(Organization, i.organization_id).name, db.get(Opportunity, i.opportunity_id).title)
