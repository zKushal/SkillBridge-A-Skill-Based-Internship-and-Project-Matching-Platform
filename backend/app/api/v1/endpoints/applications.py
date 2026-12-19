"""Applications: student submission/withdrawal and organization-scoped applicant management."""
from __future__ import annotations

import csv
import io
import uuid

from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError

from app.api.deps import DB, OrgCtx, PageParams, StudentUser, VerifiedOrgCtx
from app.core.errors import AppError, BadRequest, NotFound
from app.matching.service import compute_for
from app.models import (
    Application,
    ApplicationAnswer,
    ApplicationStatusHistory,
    Interview,
    MatchingResult,
    Opportunity,
    ProfileVisibilitySetting,
    RecruiterNote,
    Resume,
    StoredFile,
    StudentProfile,
    User,
    UserSkill,
)
from app.models.enums import ACTIVE_APPLICATION_STATUSES, ApplicationStatus
from app.schemas.common import Message
from app.services import opportunities as opp_svc
from app.services.audit import audit
from app.services.notifications import notify
from app.services.profile_view import student_profile_for_org

router = APIRouter(tags=["applications"])
AS = ApplicationStatus

# allowed provider transitions
TRANSITIONS: dict[AS, set[AS]] = {
    AS.SUBMITTED: {AS.VIEWED, AS.UNDER_REVIEW, AS.SHORTLISTED, AS.REJECTED, AS.ARCHIVED},
    AS.VIEWED: {AS.UNDER_REVIEW, AS.SHORTLISTED, AS.REJECTED, AS.ARCHIVED},
    AS.UNDER_REVIEW: {AS.SHORTLISTED, AS.ASSESSMENT, AS.REJECTED, AS.ARCHIVED},
    AS.SHORTLISTED: {AS.INTERVIEW_SCHEDULED, AS.ASSESSMENT, AS.ACCEPTED, AS.REJECTED, AS.ARCHIVED},
    AS.INTERVIEW_SCHEDULED: {AS.ASSESSMENT, AS.ACCEPTED, AS.REJECTED, AS.SHORTLISTED, AS.ARCHIVED},
    AS.ASSESSMENT: {AS.INTERVIEW_SCHEDULED, AS.ACCEPTED, AS.REJECTED, AS.ARCHIVED},
    AS.ACCEPTED: {AS.ARCHIVED},
    AS.REJECTED: {AS.ARCHIVED},
    AS.WITHDRAWN: {AS.ARCHIVED},
    AS.ARCHIVED: set(),
}
WITHDRAWABLE = {AS.SUBMITTED, AS.VIEWED, AS.UNDER_REVIEW, AS.SHORTLISTED, AS.INTERVIEW_SCHEDULED, AS.ASSESSMENT}
STUDENT_NOTIFY = {AS.VIEWED, AS.UNDER_REVIEW, AS.SHORTLISTED, AS.ASSESSMENT, AS.ACCEPTED, AS.REJECTED}


class AnswerIn(BaseModel):
    question_id: uuid.UUID
    answer: str = Field(max_length=5000)


class ApplyIn(BaseModel):
    resume_id: uuid.UUID | None = None
    cover_letter: str | None = Field(default=None, max_length=8000)
    portfolio_url: HttpUrl | None = None
    answers: list[AnswerIn] = Field(default_factory=list, max_length=20)
    share_resume: bool = True  # consent to share the selected resume with this organization
    confirm: bool

    def model_post_init(self, _):
        if not self.confirm:
            raise ValueError("Please confirm your application")


class StatusIn(BaseModel):
    status: ApplicationStatus
    note: str | None = Field(default=None, max_length=2000)
    rejection_reason: str | None = Field(default=None, max_length=2000)


class NoteIn(BaseModel):
    note: str = Field(min_length=1, max_length=5000)


class WithdrawIn(BaseModel):
    reason: str | None = Field(default=None, max_length=2000)


def _history(db, app: Application, to: AS, actor_id, note=None) -> None:
    db.add(ApplicationStatusHistory(application_id=app.id, from_status=app.status.value if app.status else None,
                                    to_status=to.value, changed_by=actor_id, note=note))
    app.status = to


def _student_view(db, a: Application) -> dict:
    o = a.opportunity
    hist = db.scalars(select(ApplicationStatusHistory).where(ApplicationStatusHistory.application_id == a.id)
                      .order_by(ApplicationStatusHistory.created_at)).all()
    interviews = db.scalars(select(Interview).where(Interview.application_id == a.id).order_by(Interview.scheduled_at)).all()
    return {
        "id": a.id, "status": a.status.value, "submitted_at": a.submitted_at, "updated_at": a.updated_at,
        "opportunity": {"id": o.id, "title": o.title, "organization": opp_svc.org_summary(o.organization),
                        "opportunity_type": o.opportunity_type.value, "status": o.status.value},
        "cover_letter": a.cover_letter, "portfolio_url": a.portfolio_url, "resume_id": a.resume_id,
        "match_score_at_submission": a.match_score_at_submission,
        "answers": [{"question": x.question_text, "answer": x.answer} for x in a.answers],
        "history": [{"status": h.to_status, "at": h.created_at} for h in hist],  # notes are internal; not exposed
        "interviews": [_interview_student(i) for i in interviews],
        "can_withdraw": a.status in WITHDRAWABLE,
        "rejection_reason": a.rejection_reason if a.status == AS.REJECTED else None,
    }


def _interview_student(i: Interview) -> dict:
    return {"id": i.id, "title": i.title, "interview_type": i.interview_type.value, "scheduled_at": i.scheduled_at,
            "duration_minutes": i.duration_minutes, "timezone": i.timezone, "meeting_link": i.meeting_link,
            "location": i.location, "candidate_instructions": i.candidate_instructions, "status": i.status.value,
            "student_response_note": i.student_response_note}


# ================================================================== student
@router.post("/applications/opportunities/{opp_id}", status_code=201)
def apply(opp_id: uuid.UUID, data: ApplyIn, user: StudentUser, db: DB):
    o = db.get(Opportunity, opp_id)
    if not o or o.deleted_at:
        raise NotFound("Opportunity")
    ok, reason = opp_svc.can_apply(o)
    if not ok:
        raise AppError(409, "not_accepting_applications", reason or "Not accepting applications")
    existing = db.scalar(select(Application).where(Application.student_id == user.id, Application.opportunity_id == o.id,
                                                   Application.status.in_([s.value for s in ACTIVE_APPLICATION_STATUSES])))
    if existing:
        raise AppError(409, "duplicate_application", "You already have an active application for this opportunity")
    resume = None
    if data.resume_id:
        resume = db.get(Resume, data.resume_id)
        if not resume or resume.user_id != user.id:
            raise BadRequest("Select one of your own resumes")
    questions = {q.id: q for q in o.questions}
    answered = {a.question_id: a for a in data.answers}
    for qid in answered:
        if qid not in questions:
            raise BadRequest("Answer refers to an unknown question")
    missing = [q.question for q in o.questions if q.is_required and not (answered.get(q.id) and answered[q.id].answer.strip())]
    if missing:
        raise BadRequest("Please answer all required questions", "missing_answers", missing)
    for qid, a in answered.items():
        q = questions[qid]
        if q.question_type == "single_choice" and a.answer not in [x.label for x in q.options]:
            raise BadRequest(f"Invalid option for: {q.question}")
        if q.question_type == "yes_no" and a.answer not in ("yes", "no"):
            raise BadRequest(f"Answer yes or no for: {q.question}")
    try:
        match, _ = compute_for(db, user.id, o)
        score = match.total_score
    except Exception:
        score = None
    a = Application(student_id=user.id, opportunity_id=o.id, organization_id=o.organization_id,
                    resume_id=resume.id if resume else None, cover_letter=data.cover_letter,
                    consent_share_resume=bool(resume) and data.share_resume,
                    portfolio_url=str(data.portfolio_url) if data.portfolio_url else None,
                    status=AS.SUBMITTED, submitted_at=opp_svc.now(), match_score_at_submission=score)
    db.add(a)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise AppError(409, "duplicate_application", "You already have an active application for this opportunity") from None
    db.add(ApplicationStatusHistory(application_id=a.id, from_status=None, to_status=AS.SUBMITTED.value, changed_by=user.id))
    for qid, ans in answered.items():
        db.add(ApplicationAnswer(application_id=a.id, question_id=qid, question_text=questions[qid].question, answer=ans.answer))
    notify(db, user, category="application", title=f"Application submitted: {o.title}",
           body=f"Your application to {o.organization.name} was submitted.", link=f"/student/applications/{a.id}",
           email_template="application_submitted", email_context={"title": o.title, "org": o.organization.name},
           dedupe_key=f"app_submitted:{a.id}", pref_field="application_updates")
    from app.services.organizations import owners
    from app.models import OrganizationMember

    recipients = db.scalars(select(User).join(OrganizationMember, OrganizationMember.user_id == User.id).where(
        OrganizationMember.organization_id == o.organization_id, OrganizationMember.is_active.is_(True),
        OrganizationMember.role.in_(["owner", "hr_manager", "recruiter"]))).all()
    for r in recipients:
        notify(db, r, category="application", title=f"New application: {o.title}", body=f"{user.full_name} applied.",
               link=f"/provider/applications/{a.id}", email_template="provider_new_application",
               email_context={"title": o.title, "student": user.full_name, "app_id": str(a.id)},
               dedupe_key=f"app_new:{a.id}:{r.id}", pref_field="application_updates")
    audit(db, user.id, "application.submitted", "application", a.id, {"opportunity_id": str(o.id)})
    db.commit()
    db.refresh(a)
    return _student_view(db, a)


@router.get("/applications/mine")
def my_applications(user: StudentUser, db: DB, status: AS | None = None):
    stmt = select(Application).where(Application.student_id == user.id)
    if status:
        stmt = stmt.where(Application.status == status)
    rows = db.scalars(stmt.order_by(Application.submitted_at.desc())).all()
    return [{"id": a.id, "status": a.status.value, "submitted_at": a.submitted_at, "updated_at": a.updated_at,
             "match_score_at_submission": a.match_score_at_submission,
             "opportunity": {"id": a.opportunity.id, "title": a.opportunity.title,
                             "organization": opp_svc.org_summary(a.opportunity.organization),
                             "opportunity_type": a.opportunity.opportunity_type.value}} for a in rows]


@router.get("/applications/mine/{app_id}")
def my_application(app_id: uuid.UUID, user: StudentUser, db: DB):
    a = db.get(Application, app_id)
    if not a or a.student_id != user.id:
        raise NotFound("Application")
    return _student_view(db, a)


@router.post("/applications/mine/{app_id}/withdraw")
def withdraw(app_id: uuid.UUID, data: WithdrawIn, user: StudentUser, db: DB):
    a = db.get(Application, app_id)
    if not a or a.student_id != user.id:
        raise NotFound("Application")
    if a.status not in WITHDRAWABLE:
        raise BadRequest(f"An application with status '{a.status.value}' cannot be withdrawn", "invalid_state")
    if not opp_svc.setting(db, "application_withdrawal_allowed", True):
        raise BadRequest("Withdrawing applications is currently disabled by the platform administrators", "withdrawal_disabled")
    _history(db, a, AS.WITHDRAWN, user.id, data.reason)
    a.withdrawn_at, a.withdraw_reason = opp_svc.now(), data.reason
    for i in db.scalars(select(Interview).where(Interview.application_id == a.id, Interview.status.in_(["scheduled", "confirmed"]))):
        i.status = "cancelled"
    audit(db, user.id, "application.withdrawn", "application", a.id)
    db.commit()
    return _student_view(db, a)


# ================================================================== provider (organization-scoped)
def _org_app(db, ctx, app_id) -> Application:
    a = db.get(Application, app_id)
    if not a or a.organization_id != ctx.org.id:
        raise NotFound("Application")
    return a


def _provider_row(a: Application, student: User, match: MatchingResult | None) -> dict:
    return {
        "id": a.id, "status": a.status.value, "submitted_at": a.submitted_at, "updated_at": a.updated_at,
        "student": {"id": student.id, "full_name": student.full_name},
        "opportunity": {"id": a.opportunity.id, "title": a.opportunity.title},
        "match_score": match.total_score if match else a.match_score_at_submission,
        "is_eligible": match.is_eligible if match else None,
        "matched_skills": [m["skill"] for m in (match.matched_skills if match else [])],
        "missing_skills": [m["skill"] for m in (match.missing_skills if match else [])],
    }


@router.get("/organizations/{org_id}/applications")
def org_applications(ctx: VerifiedOrgCtx, db: DB, page: PageParams, opportunity_id: uuid.UUID | None = None,
                     status: list[AS] = Query(default_factory=list), q: str | None = Query(None, max_length=100),
                     skill: str | None = None, min_score: float | None = Query(None, ge=0, le=100),
                     sort: str = Query("newest", pattern="^(newest|oldest|score)$")):
    ctx.require("view")
    mr = MatchingResult
    stmt = (select(Application, User, mr).join(User, User.id == Application.student_id)
            .outerjoin(mr, (mr.student_id == Application.student_id) & (mr.opportunity_id == Application.opportunity_id))
            .where(Application.organization_id == ctx.org.id))
    if opportunity_id:
        stmt = stmt.where(Application.opportunity_id == opportunity_id)
    if status:
        stmt = stmt.where(Application.status.in_([s.value for s in status]))
    if q:
        stmt = stmt.where(or_(User.full_name.ilike(f"%{q}%"), User.email.ilike(f"%{q}%")))
    if skill:
        from app.matching.normalizer import get_index

        r = get_index(db).resolve(skill)
        sid = r.skill_id if r else uuid.uuid4()
        stmt = stmt.where(Application.student_id.in_(select(UserSkill.user_id).where(UserSkill.skill_id == sid)))
    if min_score is not None:
        stmt = stmt.where(func.coalesce(mr.total_score, Application.match_score_at_submission) >= min_score)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    order = {"newest": Application.submitted_at.desc(), "oldest": Application.submitted_at.asc(),
             "score": func.coalesce(mr.total_score, Application.match_score_at_submission).desc().nulls_last()}[sort]
    rows = db.execute(stmt.order_by(order).offset(page.offset).limit(page.page_size)).all()
    return {"items": [_provider_row(a, u, m) for a, u, m in rows], "total": total, "page": page.page, "page_size": page.page_size}


@router.get("/organizations/{org_id}/applications/export")
def export_applications(ctx: VerifiedOrgCtx, db: DB, opportunity_id: uuid.UUID | None = None):
    """CSV summary of applications to this organization only. Contact details are excluded."""
    ctx.require("export_applications")
    stmt = (select(Application, User, MatchingResult).join(User, User.id == Application.student_id)
            .outerjoin(MatchingResult, (MatchingResult.student_id == Application.student_id) & (MatchingResult.opportunity_id == Application.opportunity_id))
            .where(Application.organization_id == ctx.org.id))
    if opportunity_id:
        stmt = stmt.where(Application.opportunity_id == opportunity_id)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["application_id", "opportunity", "candidate", "status", "submitted_at", "compatibility_score",
                "eligible", "matched_skills", "missing_skills"])
    for a, u, m in db.execute(stmt.order_by(Application.submitted_at)).all():
        w.writerow([a.id, a.opportunity.title, u.full_name, a.status.value, a.submitted_at.isoformat(),
                    m.total_score if m else a.match_score_at_submission, m.is_eligible if m else "",
                    "; ".join(x["skill"] for x in (m.matched_skills if m else [])),
                    "; ".join(x["skill"] for x in (m.missing_skills if m else []))])
    audit(db, ctx.user.id, "application.exported", "organization", ctx.org.id)
    db.commit()
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": 'attachment; filename="applications.csv"'})


@router.get("/organizations/{org_id}/applications/{app_id}")
def org_application(app_id: uuid.UUID, ctx: VerifiedOrgCtx, db: DB):
    ctx.require("view")
    a = _org_app(db, ctx, app_id)
    if a.status == AS.SUBMITTED and ctx.role.value != "read_only":
        _history(db, a, AS.VIEWED, ctx.user.id)
        a.viewed_at = opp_svc.now()
        student = db.get(User, a.student_id)
        notify(db, student, category="application", title=f"Application viewed: {a.opportunity.title}",
               body=f"{ctx.org.name} viewed your application.", link=f"/student/applications/{a.id}",
               email_template="application_status",
               email_context={"title": a.opportunity.title, "org": ctx.org.name, "status": "viewed", "status_label": "Viewed"},
               dedupe_key=f"app_status:{a.id}:viewed", pref_field="application_updates")
        db.commit()
    student = db.get(User, a.student_id)
    match = db.scalar(select(MatchingResult).where(MatchingResult.student_id == a.student_id,
                                                   MatchingResult.opportunity_id == a.opportunity_id))
    notes = db.execute(select(RecruiterNote, User.full_name).outerjoin(User, User.id == RecruiterNote.author_id)
                       .where(RecruiterNote.application_id == a.id).order_by(RecruiterNote.created_at.desc())).all()
    hist = db.scalars(select(ApplicationStatusHistory).where(ApplicationStatusHistory.application_id == a.id)
                      .order_by(ApplicationStatusHistory.created_at)).all()
    interviews = db.scalars(select(Interview).where(Interview.application_id == a.id).order_by(Interview.scheduled_at)).all()
    resume = None
    vis = db.scalar(select(ProfileVisibilitySetting).where(ProfileVisibilitySetting.user_id == a.student_id))
    if a.resume_id and a.consent_share_resume and (vis is None or vis.show_resume_to_applied_orgs):
        r = db.get(Resume, a.resume_id)
        f = db.get(StoredFile, r.file_id) if r else None
        if f and not f.deleted_at:
            resume = {"id": r.id, "title": r.title, "file_name": f.original_name,
                      "download_url": f"/api/v1/uploads/{f.id}?application_id={a.id}"}
    return {
        **_provider_row(a, student, match),
        "cover_letter": a.cover_letter, "portfolio_url": a.portfolio_url,
        "answers": [{"question": x.question_text, "answer": x.answer} for x in a.answers],
        "resume": resume,
        "student_profile": student_profile_for_org(db, a.student_id, ctx.org, has_applied=True),
        "match": _match_dict(match),
        "notes": [{"id": n.id, "note": n.note, "author": name, "created_at": n.created_at} for n, name in notes],
        "history": [{"from": h.from_status, "to": h.to_status, "note": h.note, "at": h.created_at} for h in hist],
        "interviews": [{**_interview_student(i), "internal_notes": i.internal_notes} for i in interviews],
        "allowed_transitions": sorted(s.value for s in TRANSITIONS.get(a.status, set())),
    }


def _match_dict(m: MatchingResult | None) -> dict | None:
    if not m:
        return None
    return {"total_score": m.total_score, "required_score": m.required_score, "preferred_score": m.preferred_score,
            "proficiency_score": m.proficiency_score, "education_score": m.education_score,
            "preference_score": m.preference_score, "applied_weights": m.applied_weights,
            "matched_skills": m.matched_skills, "partial_matches": m.partial_matches, "missing_skills": m.missing_skills,
            "additional_skills": m.additional_skills, "is_eligible": m.is_eligible,
            "eligibility_issues": m.eligibility_issues, "explanation": m.explanation,
            "algorithm_version": m.algorithm_version, "semantic_used": m.semantic_used, "calculated_at": m.calculated_at}


@router.post("/application-status/{org_id}/{app_id}")
def change_status(app_id: uuid.UUID, data: StatusIn, ctx: VerifiedOrgCtx, db: DB):
    ctx.require("manage_applications")
    a = _org_app(db, ctx, app_id)
    if data.status == AS.WITHDRAWN:
        raise BadRequest("Only the student can withdraw an application")
    if data.status not in TRANSITIONS.get(a.status, set()):
        raise BadRequest(f"Cannot change status from {a.status.value} to {data.status.value}", "invalid_transition")
    prev = a.status
    _history(db, a, data.status, ctx.user.id, data.note)
    if data.status == AS.REJECTED:
        a.rejection_reason = data.rejection_reason
    if data.status in STUDENT_NOTIFY:
        student = db.get(User, a.student_id)
        label = data.status.value.replace("_", " ").title()
        notify(db, student, category="application", title=f"Application update: {a.opportunity.title}",
               body=f"Status changed to {label}.", link=f"/student/applications/{a.id}",
               email_template="application_status",
               email_context={"title": a.opportunity.title, "org": ctx.org.name, "status": data.status.value, "status_label": label},
               dedupe_key=f"app_status:{a.id}:{data.status.value}:{opp_svc.now().timestamp()}", pref_field="application_updates")
    audit(db, ctx.user.id, "application.status_changed", "application", a.id, {"from": prev.value, "to": data.status.value})
    db.commit()
    return {"id": a.id, "status": a.status.value, "allowed_transitions": sorted(s.value for s in TRANSITIONS.get(a.status, set()))}


@router.post("/organizations/{org_id}/applications/{app_id}/notes", status_code=201)
def add_note(app_id: uuid.UUID, data: NoteIn, ctx: VerifiedOrgCtx, db: DB):
    ctx.require("manage_applications")
    a = _org_app(db, ctx, app_id)
    n = RecruiterNote(application_id=a.id, organization_id=ctx.org.id, author_id=ctx.user.id, note=data.note)
    db.add(n)
    db.commit()
    return {"id": n.id, "note": n.note, "author": ctx.user.full_name, "created_at": n.created_at}


@router.delete("/organizations/{org_id}/applications/{app_id}/notes/{note_id}", response_model=Message)
def delete_note(app_id: uuid.UUID, note_id: uuid.UUID, ctx: VerifiedOrgCtx, db: DB):
    ctx.require("manage_applications")
    n = db.get(RecruiterNote, note_id)
    if not n or n.application_id != app_id or n.organization_id != ctx.org.id:
        raise NotFound("Note")
    db.delete(n)
    db.commit()
    return {"message": "Note deleted"}
