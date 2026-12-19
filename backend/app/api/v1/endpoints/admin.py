"""Administrator API. Every route requires the admin role plus a specific permission; actions are audit-logged."""
from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import Date, cast, delete, func, or_, select, text, update

from app.api.deps import DB, PageParams, client_ip, require_permission
from app.core.errors import AppError, BadRequest, NotFound
from app.matching import semantic
from app.matching.normalizer import invalidate_index, normalize_text
from app.models import (
    AdminReview,
    Application,
    AuditLog,
    ContentModeration,
    EmailLog,
    LoginHistory,
    MatchingConfiguration,
    MatchingResult,
    MatchNotificationHistory,
    Opportunity,
    OpportunitySkill,
    Organization,
    OrganizationDocument,
    OrganizationMember,
    OrganizationVerification,
    OrganizationVerificationHistory,
    PlatformSetting,
    ProjectIdea,
    ProjectOpportunity,
    RelatedSkill,
    Report,
    Role,
    Skill,
    SkillAlias,
    SkillCategory,
    SkillSuggestionReview,
    StoredFile,
    StudentCertification,
    StudentExperience,
    StudentProject,
    User,
    UserRole,
    UserSkill,
)
from app.models.enums import (
    PROFICIENCY_RANK,
    AccountStatus,
    Difficulty,
    EmailStatus,
    OpportunityStatus,
    OrgVerificationStatus,
    ReportStatus,
)
from app.models.user_roles_helpers import role_filter
from app.schemas.common import Message
from app.services import organizations as org_svc
from app.services.audit import audit
from app.services.auth import now, revoke_user_sessions
from app.services.notifications import notify
from app.services.opportunities import mark_published
from app.tasks.dispatch import defer
from app.api.v1.endpoints.organizations import doc_out

router = APIRouter(prefix="/admin", tags=["admin"])


def perm(code: str):
    return Annotated[User, Depends(require_permission(code))]


DashboardAdmin = perm("admin.dashboard.view")
UsersAdmin = perm("admin.users.manage")
OrgAdmin = perm("admin.organizations.review")
OppAdmin = perm("admin.opportunities.moderate")
SkillsAdmin = perm("admin.skills.manage")
ReportsAdmin = perm("admin.reports.manage")
SettingsAdmin = perm("admin.settings.manage")
AuditAdmin = perm("admin.audit.view")
IdeasAdmin = perm("admin.project_ideas.manage")


def _count(db, model, *conds) -> int:
    return db.scalar(select(func.count()).select_from(model).where(*conds)) or 0


# ================================================================== dashboard
@router.get("/stats")
def stats(admin: DashboardAdmin, db: DB):
    S = OrgVerificationStatus
    email = dict(db.execute(select(EmailLog.status, func.count()).group_by(EmailLog.status)).all())
    return {
        "users": {"total": _count(db, User, User.deleted_at.is_(None)),
                  "students": db.scalar(select(func.count()).select_from(User).where(role_filter("student"))),
                  "providers": db.scalar(select(func.count()).select_from(User).where(role_filter("provider"))),
                  "suspended": _count(db, User, User.status == AccountStatus.SUSPENDED)},
        "organizations": {"total": _count(db, Organization, Organization.deleted_at.is_(None)),
                          "verified": _count(db, Organization, Organization.verification_status == S.VERIFIED),
                          "pending": _count(db, Organization, Organization.verification_status == S.UNDER_REVIEW),
                          "rejected": _count(db, Organization, Organization.verification_status == S.REJECTED),
                          "suspended": _count(db, Organization, Organization.verification_status == S.SUSPENDED)},
        "opportunities": {"total": _count(db, Opportunity, Opportunity.deleted_at.is_(None)),
                          "active": _count(db, Opportunity, Opportunity.status == OpportunityStatus.PUBLISHED),
                          "expired": _count(db, Opportunity, Opportunity.status == OpportunityStatus.EXPIRED),
                          "pending_review": _count(db, Opportunity, Opportunity.status == OpportunityStatus.PENDING_REVIEW)},
        "applications": {"total": _count(db, Application)},
        "projects": {"total": _count(db, ProjectOpportunity), "ideas": _count(db, ProjectIdea, ProjectIdea.generated_for.is_(None))},
        "reports": {"open": _count(db, Report, Report.status.in_([ReportStatus.OPEN, ReportStatus.REVIEWING])),
                    "total": _count(db, Report)},
        "matching": {"results": _count(db, MatchingResult),
                     "last_24h": _count(db, MatchingResult, MatchingResult.calculated_at >= now() - timedelta(days=1)),
                     "notifications_sent": _count(db, MatchNotificationHistory)},
        "email": {k.value: v for k, v in email.items()},
        "ai_model": semantic.status(),
    }


def _series(db, column, start: date, end: date, *conds) -> list[dict]:
    day = cast(func.date_trunc("day", column), Date)
    rows = dict(db.execute(select(day, func.count()).where(column >= start, column < end + timedelta(days=1), *conds)
                           .group_by(day)).all())
    out, d = [], start
    while d <= end:
        out.append({"date": d.isoformat(), "count": rows.get(d, 0)})
        d += timedelta(days=1)
    return out


@router.get("/analytics")
def analytics(admin: DashboardAdmin, db: DB, start: date | None = None, end: date | None = None):
    end = end or date.today()
    start = start or end - timedelta(days=29)
    if (end - start).days > 366:
        raise BadRequest("Date range is limited to one year")
    skill_demand = db.execute(
        select(Skill.name, func.count()).join(OpportunitySkill, OpportunitySkill.skill_id == Skill.id)
        .join(Opportunity, Opportunity.id == OpportunitySkill.opportunity_id)
        .where(Opportunity.published_at >= start, Opportunity.deleted_at.is_(None)).group_by(Skill.name)
        .order_by(func.count().desc()).limit(15)).all()
    return {
        "range": {"start": start, "end": end},
        "user_growth": _series(db, User.created_at, start, end, role_filter("student")),
        "provider_growth": _series(db, Organization.created_at, start, end),
        "verified_organizations": _series(db, Organization.verified_at, start, end),
        "opportunities_published": _series(db, Opportunity.published_at, start, end),
        "applications": _series(db, Application.submitted_at, start, end),
        "matching_activity": _series(db, MatchingResult.calculated_at, start, end),
        "logins": _series(db, LoginHistory.created_at, start, end, LoginHistory.success.is_(True)),
        "reports": _series(db, Report.created_at, start, end),
        "skill_demand": [{"skill": a, "count": b} for a, b in skill_demand],
    }


# ================================================================== users
class UserActionIn(BaseModel):
    action: str = Field(pattern="^(activate|deactivate|suspend|unsuspend)$")
    reason: str | None = Field(default=None, max_length=2000)


@router.get("/users")
def users(admin: UsersAdmin, db: DB, page: PageParams, role: str | None = None, status: AccountStatus | None = None,
          q: str | None = Query(None, max_length=100)):
    stmt = select(User).where(User.deleted_at.is_(None))
    if role:
        stmt = stmt.where(role_filter(role))
    if status:
        stmt = stmt.where(User.status == status)
    if q:
        stmt = stmt.where(or_(User.full_name.ilike(f"%{q}%"), User.email.ilike(f"%{q}%")))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(User.created_at.desc()).offset(page.offset).limit(page.page_size)).all()
    return {"items": [{"id": u.id, "full_name": u.full_name, "email": u.email, "roles": u.role_names, "status": u.status.value,
                       "email_verified": u.email_verified_at is not None, "last_login_at": u.last_login_at,
                       "created_at": u.created_at, "is_demo": u.is_demo} for u in rows],
            "total": total, "page": page.page, "page_size": page.page_size}


@router.get("/users/{user_id}")
def user_detail(user_id: uuid.UUID, admin: UsersAdmin, db: DB):
    u = db.get(User, user_id)
    if not u:
        raise NotFound("User")
    logins = db.scalars(select(LoginHistory).where(LoginHistory.user_id == u.id).order_by(LoginHistory.created_at.desc()).limit(20)).all()
    logs = db.scalars(select(AuditLog).where(or_(AuditLog.actor_id == u.id, AuditLog.entity_id == str(u.id)))
                      .order_by(AuditLog.created_at.desc()).limit(30)).all()
    orgs = db.execute(select(OrganizationMember, Organization.name).join(Organization, Organization.id == OrganizationMember.organization_id)
                      .where(OrganizationMember.user_id == u.id)).all()
    return {"id": u.id, "full_name": u.full_name, "email": u.email, "phone": u.phone, "roles": u.role_names,
            "status": u.status.value, "suspension_reason": u.suspension_reason, "email_verified_at": u.email_verified_at,
            "created_at": u.created_at, "last_login_at": u.last_login_at,
            "organizations": [{"id": m.organization_id, "name": n, "role": m.role.value, "active": m.is_active} for m, n in orgs],
            "applications": _count(db, Application, Application.student_id == u.id),
            "login_history": [{"at": l.created_at, "success": l.success, "reason": l.reason, "ip": l.ip_address} for l in logins],
            "audit": [{"at": a.created_at, "action": a.action, "entity": a.entity_type, "details": a.details} for a in logs]}


@router.post("/users/{user_id}/status")
def user_action(user_id: uuid.UUID, data: UserActionIn, admin: UsersAdmin, db: DB):
    u = db.get(User, user_id)
    if not u:
        raise NotFound("User")
    if u.id == admin.id:
        raise BadRequest("You cannot change your own account status")
    if data.action in ("suspend", "deactivate") and not data.reason:
        raise BadRequest("A reason is required", "reason_required")
    before = u.status.value
    if data.action == "suspend":
        u.status, u.suspension_reason = AccountStatus.SUSPENDED, data.reason
        revoke_user_sessions(db, u.id)
    elif data.action == "deactivate":
        u.status = AccountStatus.DEACTIVATED
        revoke_user_sessions(db, u.id)
    else:
        u.status = AccountStatus.ACTIVE if u.email_verified_at else AccountStatus.PENDING_VERIFICATION
        u.suspension_reason = None
    db.add(ContentModeration(moderator_id=admin.id, target_type="user", target_id=u.id, action=data.action,
                             reason=data.reason or data.action))
    audit(db, admin.id, f"admin.user.{data.action}", "user", u.id, {"from": before, "to": u.status.value, "reason": data.reason})
    db.commit()
    return {"id": u.id, "status": u.status.value}


# ================================================================== organizations & verification
class DecisionIn(BaseModel):
    decision: str = Field(pattern="^(approve|reject|request_corrections|suspend|revoke|reinstate)$")
    reason: str | None = Field(default=None, max_length=3000)
    notes: str | None = Field(default=None, max_length=3000)


class DocReviewIn(BaseModel):
    review_status: str = Field(pattern="^(pending|accepted|rejected)$")


@router.get("/organizations")
def organizations(admin: OrgAdmin, db: DB, page: PageParams, status: OrgVerificationStatus | None = None,
                  q: str | None = Query(None, max_length=100)):
    stmt = select(Organization).where(Organization.deleted_at.is_(None))
    if status:
        stmt = stmt.where(Organization.verification_status == status)
    if q:
        stmt = stmt.where(or_(Organization.name.ilike(f"%{q}%"), Organization.official_email.ilike(f"%{q}%")))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Organization.updated_at.desc()).offset(page.offset).limit(page.page_size)).all()
    return {"items": [{"id": o.id, "name": o.name, "org_type": o.org_type.value, "country": o.country, "city": o.city,
                       "verification_status": o.verification_status.value, "website": o.website, "created_at": o.created_at,
                       "verified_at": o.verified_at, "is_demo": o.is_demo} for o in rows],
            "total": total, "page": page.page, "page_size": page.page_size}


@router.get("/verification-requests")
def verification_queue(admin: OrgAdmin, db: DB, status: str = Query("under_review")):
    if status == "pending":
        stmt = (select(OrganizationVerification, Organization)
                .join(Organization, Organization.id == OrganizationVerification.organization_id)
                .where(OrganizationVerification.status.in_(["under_review", "corrections_requested"]))
                .order_by(OrganizationVerification.submitted_at))
    else:
        stmt = (select(OrganizationVerification, Organization)
                .join(Organization, Organization.id == OrganizationVerification.organization_id)
                .where(OrganizationVerification.status == status)
                .order_by(OrganizationVerification.submitted_at))
    rows = db.execute(stmt).all()
    return [{"id": v.id, "organization_id": o.id, "organization": o.name, "org_type": o.org_type.value, "country": o.country,
             "submitted_at": v.submitted_at, "status": v.status, "submission_note": v.submission_note,
             "documents": _count(db, OrganizationDocument, OrganizationDocument.organization_id == o.id,
                                 OrganizationDocument.deleted_at.is_(None))} for v, o in rows]


@router.get("/organizations/{org_id}")
def organization_detail(org_id: uuid.UUID, admin: OrgAdmin, db: DB):
    o = db.get(Organization, org_id)
    if not o:
        raise NotFound("Organization")
    docs = db.scalars(select(OrganizationDocument).where(OrganizationDocument.organization_id == o.id,
                                                         OrganizationDocument.deleted_at.is_(None))).all()
    members = db.execute(select(OrganizationMember, User).join(User, User.id == OrganizationMember.user_id)
                         .where(OrganizationMember.organization_id == o.id)).all()
    reqs = db.scalars(select(OrganizationVerification).where(OrganizationVerification.organization_id == o.id)
                      .order_by(OrganizationVerification.submitted_at.desc())).all()
    hist = db.execute(select(OrganizationVerificationHistory, User.full_name).outerjoin(User, User.id == OrganizationVerificationHistory.actor_id)
                      .where(OrganizationVerificationHistory.organization_id == o.id)
                      .order_by(OrganizationVerificationHistory.created_at.desc())).all()
    return {
        "organization": {c.key: getattr(o, c.key) for c in Organization.__table__.columns if c.key not in ("deleted_at",)},
        "documents": [{**doc_out(db, d).model_dump(), "url": f"/api/v1/uploads/{d.file_id}"} for d in docs],
        "members": [{"id": m.id, "user_id": u.id, "full_name": u.full_name, "email": u.email, "role": m.role.value,
                     "email_verified": u.email_verified_at is not None, "active": m.is_active} for m, u in members],
        "requests": [{"id": r.id, "status": r.status, "submitted_at": r.submitted_at, "decided_at": r.decided_at,
                      "reviewer_id": r.reviewer_id, "decision_reason": r.decision_reason, "review_notes": r.review_notes,
                      "submission_note": r.submission_note} for r in reqs],
        "history": [{"action": h.action, "from": h.from_status, "to": h.to_status, "note": h.note, "actor": n,
                     "at": h.created_at} for h, n in hist],
        "opportunities": _count(db, Opportunity, Opportunity.organization_id == o.id, Opportunity.deleted_at.is_(None)),
        "notice": "Verify the registration documents and website. Email verification alone does not prove legal authenticity.",
    }


@router.post("/organizations/{org_id}/decision")
def org_decision(org_id: uuid.UUID, data: DecisionIn, admin: OrgAdmin, db: DB):
    o = db.get(Organization, org_id)
    if not o:
        raise NotFound("Organization")
    before = o.verification_status.value
    org_svc.decide(db, o, admin, data.decision, data.reason, data.notes)
    if data.decision in ("suspend", "revoke"):
        db.add(ContentModeration(moderator_id=admin.id, target_type="organization", target_id=o.id, action=data.decision,
                                 reason=data.reason or ""))
    audit(db, admin.id, f"admin.organization.{data.decision}", "organization", o.id,
          {"from": before, "to": o.verification_status.value, "reason": data.reason})
    db.commit()
    return {"id": o.id, "verification_status": o.verification_status.value}


@router.post("/organizations/{org_id}/documents/{doc_id}")
def review_document(org_id: uuid.UUID, doc_id: uuid.UUID, data: DocReviewIn, admin: OrgAdmin, db: DB):
    d = db.get(OrganizationDocument, doc_id)
    if not d or d.organization_id != org_id:
        raise NotFound("Document")
    d.review_status = data.review_status
    audit(db, admin.id, "admin.organization.document_reviewed", "organization", org_id,
          {"document_id": str(d.id), "status": data.review_status})
    db.commit()
    return {"id": d.id, "review_status": d.review_status}


# ================================================================== opportunities moderation
class ModerateIn(BaseModel):
    action: str = Field(pattern="^(approve|reject|remove|restore|pause)$")
    reason: str = Field(min_length=3, max_length=2000)
    report_id: uuid.UUID | None = None


@router.get("/opportunities")
def opportunities(admin: OppAdmin, db: DB, page: PageParams, status: OpportunityStatus | None = None,
                  q: str | None = Query(None, max_length=100), organization_id: uuid.UUID | None = None):
    stmt = select(Opportunity).where(Opportunity.deleted_at.is_(None))
    if status:
        stmt = stmt.where(Opportunity.status == status)
    if q:
        stmt = stmt.where(Opportunity.title.ilike(f"%{q}%"))
    if organization_id:
        stmt = stmt.where(Opportunity.organization_id == organization_id)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Opportunity.updated_at.desc()).offset(page.offset).limit(page.page_size)).all()
    return {"items": [{"id": o.id, "title": o.title, "organization": {"id": o.organization.id, "name": o.organization.name,
                                                                      "verification_status": o.organization.verification_status.value},
                       "opportunity_type": o.opportunity_type.value, "status": o.status.value, "published_at": o.published_at,
                       "application_deadline": o.application_deadline, "view_count": o.view_count,
                       "moderation_note": o.moderation_note,
                       "applications": _count(db, Application, Application.opportunity_id == o.id)} for o in rows],
            "total": total, "page": page.page, "page_size": page.page_size}


@router.post("/opportunities/{opp_id}/moderate")
def moderate(opp_id: uuid.UUID, data: ModerateIn, admin: OppAdmin, db: DB):
    o = db.get(Opportunity, opp_id)
    if not o:
        raise NotFound("Opportunity")
    before = o.status
    if data.action == "approve":
        if o.status != OpportunityStatus.PENDING_REVIEW:
            raise BadRequest("Only opportunities pending review can be approved", "invalid_state")
        mark_published(db, o, admin.id)
    elif data.action == "reject":
        if o.status not in (OpportunityStatus.PENDING_REVIEW, OpportunityStatus.PUBLISHED):
            raise BadRequest("Only pending or published opportunities can be rejected", "invalid_state")
        o.status = OpportunityStatus.REJECTED
    elif data.action == "pause":
        o.status = OpportunityStatus.PAUSED
    elif data.action == "remove":
        o.status, o.deleted_at = OpportunityStatus.CLOSED, now()
    elif data.action == "restore":
        o.deleted_at = None
        o.status = OpportunityStatus.DRAFT
    o.moderation_note = data.reason
    db.add(ContentModeration(moderator_id=admin.id, target_type="opportunity", target_id=o.id, action=data.action,
                             reason=data.reason, report_id=data.report_id))
    db.add(AdminReview(reviewer_id=admin.id, subject_type="opportunity", subject_id=o.id, decision=data.action, notes=data.reason))
    for m in db.scalars(select(User).join(OrganizationMember, OrganizationMember.user_id == User.id).where(
            OrganizationMember.organization_id == o.organization_id, OrganizationMember.is_active.is_(True),
            OrganizationMember.role.in_(["owner", "hr_manager"]))):
        notify(db, m, category="system", title=f"Moderation: {o.title}", body=f"Action: {data.action}. Reason: {data.reason}",
               link=f"/provider/opportunities/{o.id}", dedupe_key=f"moderate:{o.id}:{data.action}:{now().timestamp()}:{m.id}")
    audit(db, admin.id, f"admin.opportunity.{data.action}", "opportunity", o.id,
          {"from": before.value, "to": o.status.value, "reason": data.reason})
    db.commit()
    return {"id": o.id, "status": o.status.value}


@router.get("/applications")
def applications(admin: DashboardAdmin, db: DB, page: PageParams, status: str | None = None):
    stmt = select(Application, User.full_name).join(User, User.id == Application.student_id)
    if status:
        stmt = stmt.where(Application.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.execute(stmt.order_by(Application.submitted_at.desc()).offset(page.offset).limit(page.page_size)).all()
    by_status = dict(db.execute(select(Application.status, func.count()).group_by(Application.status)).all())
    return {"items": [{"id": a.id, "student": n, "opportunity": a.opportunity.title,
                       "organization": a.opportunity.organization.name, "status": a.status.value,
                       "submitted_at": a.submitted_at} for a, n in rows],
            "total": total, "page": page.page, "page_size": page.page_size,
            "by_status": {k.value: v for k, v in by_status.items()}}


# ================================================================== skills taxonomy
class SkillIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    category_id: uuid.UUID | None = None
    description: str | None = Field(default=None, max_length=2000)
    aliases: list[str] = Field(default_factory=list, max_length=30)
    is_active: bool = True
    is_approved: bool = True


class AliasIn(BaseModel):
    alias: str = Field(min_length=1, max_length=120)


class RelationIn(BaseModel):
    related_skill_id: uuid.UUID
    relation_type: str = Field(default="related", pattern="^(related|prerequisite|parent)$")
    strength: float = Field(default=0.5, ge=0, le=1)


class MergeIn(BaseModel):
    source_id: uuid.UUID
    target_id: uuid.UUID

    @model_validator(mode="after")
    def _diff(self):
        if self.source_id == self.target_id:
            raise ValueError("Choose two different skills")
        return self


class CategoryIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=1000)
    is_technical: bool = True


class SuggestionDecisionIn(BaseModel):
    action: str = Field(pattern="^(approve|map|reject)$")
    target_skill_id: uuid.UUID | None = None
    category_id: uuid.UUID | None = None


def _skill_out(db, s: Skill) -> dict:
    rel = db.execute(select(RelatedSkill, Skill.name).join(Skill, Skill.id == RelatedSkill.related_skill_id)
                     .where(RelatedSkill.skill_id == s.id)).all()
    return {"id": s.id, "name": s.name, "category_id": s.category_id, "category": s.category.name if s.category else None,
            "description": s.description, "is_active": s.is_active, "is_approved": s.is_approved, "source": s.source,
            "merged_into_id": s.merged_into_id,
            "aliases": [{"id": a.id, "alias": a.alias} for a in s.aliases],
            "relations": [{"id": r.id, "related_skill_id": r.related_skill_id, "name": n, "relation_type": r.relation_type,
                           "strength": r.strength} for r, n in rel],
            "usage": {"students": _count(db, UserSkill, UserSkill.skill_id == s.id),
                      "opportunities": _count(db, OpportunitySkill, OpportunitySkill.skill_id == s.id)}}


def _check_alias_free(db, norm: str, skill_id: uuid.UUID | None = None) -> None:
    owner = db.scalar(select(SkillAlias.skill_id).where(SkillAlias.normalized_alias == norm))
    if owner and owner != skill_id:
        raise AppError(409, "alias_taken", f"'{norm}' is already an alias of another skill")
    sk = db.scalar(select(Skill.id).where(Skill.normalized_name == norm))
    if sk and sk != skill_id:
        raise AppError(409, "alias_taken", f"'{norm}' is already a skill name")


@router.get("/skills")
def list_skills(admin: SkillsAdmin, db: DB, page: PageParams, q: str | None = None, category_id: uuid.UUID | None = None,
                approved: bool | None = None, include_merged: bool = False):
    stmt = select(Skill)
    if not include_merged:
        stmt = stmt.where(Skill.merged_into_id.is_(None))
    if q:
        stmt = stmt.where(Skill.normalized_name.ilike(f"%{normalize_text(q)}%"))
    if category_id:
        stmt = stmt.where(Skill.category_id == category_id)
    if approved is not None:
        stmt = stmt.where(Skill.is_approved.is_(approved))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Skill.name).offset(page.offset).limit(page.page_size)).all()
    return {"items": [_skill_out(db, s) for s in rows], "total": total, "page": page.page, "page_size": page.page_size}


@router.post("/skills", status_code=201)
def create_skill(data: SkillIn, admin: SkillsAdmin, db: DB):
    norm = normalize_text(data.name)
    _check_alias_free(db, norm)
    s = Skill(name=data.name.strip(), normalized_name=norm, category_id=data.category_id, description=data.description,
              is_active=data.is_active, is_approved=data.is_approved, source="admin")
    db.add(s)
    db.flush()
    for a in data.aliases:
        n = normalize_text(a)
        if n and n != norm:
            _check_alias_free(db, n, s.id)
            db.add(SkillAlias(skill_id=s.id, alias=a.strip(), normalized_alias=n))
    audit(db, admin.id, "admin.skill.created", "skill", s.id, {"name": s.name})
    db.commit()
    invalidate_index()
    db.refresh(s)
    return _skill_out(db, s)


@router.put("/skills/{skill_id}")
def update_skill(skill_id: uuid.UUID, data: SkillIn, admin: SkillsAdmin, db: DB):
    s = db.get(Skill, skill_id)
    if not s:
        raise NotFound("Skill")
    norm = normalize_text(data.name)
    if norm != s.normalized_name:
        _check_alias_free(db, norm, s.id)
        other = db.scalar(select(Skill.id).where(Skill.normalized_name == norm, Skill.id != s.id))
        if other:
            raise AppError(409, "duplicate_skill", "Another skill already has this name; merge them instead")
    s.name, s.normalized_name = data.name.strip(), norm
    s.category_id, s.description, s.is_active, s.is_approved = data.category_id, data.description, data.is_active, data.is_approved
    audit(db, admin.id, "admin.skill.updated", "skill", s.id)
    db.commit()
    invalidate_index()
    return _skill_out(db, s)


@router.post("/skills/{skill_id}/aliases", status_code=201)
def add_alias(skill_id: uuid.UUID, data: AliasIn, admin: SkillsAdmin, db: DB):
    s = db.get(Skill, skill_id)
    if not s:
        raise NotFound("Skill")
    n = normalize_text(data.alias)
    _check_alias_free(db, n, s.id)
    if not db.scalar(select(SkillAlias.id).where(SkillAlias.normalized_alias == n)):
        db.add(SkillAlias(skill_id=s.id, alias=data.alias.strip(), normalized_alias=n))
    db.commit()
    invalidate_index()
    db.refresh(s)
    return _skill_out(db, s)


@router.delete("/skills/{skill_id}/aliases/{alias_id}")
def remove_alias(skill_id: uuid.UUID, alias_id: uuid.UUID, admin: SkillsAdmin, db: DB):
    a = db.get(SkillAlias, alias_id)
    if not a or a.skill_id != skill_id:
        raise NotFound("Alias")
    db.delete(a)
    db.commit()
    invalidate_index()
    return _skill_out(db, db.get(Skill, skill_id))


@router.post("/skills/{skill_id}/relations", status_code=201)
def add_relation(skill_id: uuid.UUID, data: RelationIn, admin: SkillsAdmin, db: DB):
    if skill_id == data.related_skill_id:
        raise BadRequest("A skill cannot relate to itself")
    if not db.get(Skill, skill_id) or not db.get(Skill, data.related_skill_id):
        raise NotFound("Skill")
    r = db.scalar(select(RelatedSkill).where(RelatedSkill.skill_id == skill_id, RelatedSkill.related_skill_id == data.related_skill_id,
                                             RelatedSkill.relation_type == data.relation_type))
    if r:
        r.strength = data.strength
    else:
        db.add(RelatedSkill(skill_id=skill_id, related_skill_id=data.related_skill_id, relation_type=data.relation_type,
                            strength=data.strength))
    audit(db, admin.id, "admin.skill.relation_set", "skill", skill_id, data.model_dump(mode="json"))
    db.commit()
    return _skill_out(db, db.get(Skill, skill_id))


@router.delete("/skills/{skill_id}/relations/{relation_id}")
def remove_relation(skill_id: uuid.UUID, relation_id: uuid.UUID, admin: SkillsAdmin, db: DB):
    r = db.get(RelatedSkill, relation_id)
    if not r or r.skill_id != skill_id:
        raise NotFound("Relation")
    db.delete(r)
    db.commit()
    return _skill_out(db, db.get(Skill, skill_id))


@router.post("/skills/merge")
def merge_skills(data: MergeIn, admin: SkillsAdmin, db: DB):
    """Merge `source` into `target` safely: references are re-pointed, conflicts resolved, source kept as an alias."""
    src, tgt = db.get(Skill, data.source_id), db.get(Skill, data.target_id)
    if not src or not tgt:
        raise NotFound("Skill")
    if src.merged_into_id or tgt.merged_into_id:
        raise BadRequest("One of the skills has already been merged")
    # user skills: keep the higher proficiency when a student has both
    for us in db.scalars(select(UserSkill).where(UserSkill.skill_id == src.id)).all():
        other = db.scalar(select(UserSkill).where(UserSkill.user_id == us.user_id, UserSkill.skill_id == tgt.id))
        if other:
            if PROFICIENCY_RANK[us.proficiency] > PROFICIENCY_RANK[other.proficiency]:
                other.proficiency = us.proficiency
            db.delete(us)
        else:
            us.skill_id = tgt.id
    for os_ in db.scalars(select(OpportunitySkill).where(OpportunitySkill.skill_id == src.id)).all():
        other = db.scalar(select(OpportunitySkill).where(OpportunitySkill.opportunity_id == os_.opportunity_id,
                                                         OpportunitySkill.skill_id == tgt.id))
        if other:
            other.importance = max(other.importance, os_.importance)
            other.is_mandatory = other.is_mandatory or os_.is_mandatory
            db.delete(os_)
        else:
            os_.skill_id = tgt.id
    db.flush()
    for a in list(src.aliases):
        a.skill_id = tgt.id
    db.flush()
    if not db.scalar(select(SkillAlias.id).where(SkillAlias.normalized_alias == src.normalized_name)):
        db.add(SkillAlias(skill_id=tgt.id, alias=src.name, normalized_alias=src.normalized_name))
    for r in db.scalars(select(RelatedSkill).where(or_(RelatedSkill.skill_id == src.id, RelatedSkill.related_skill_id == src.id))).all():
        a = tgt.id if r.skill_id == src.id else r.skill_id
        b = tgt.id if r.related_skill_id == src.id else r.related_skill_id
        dup = db.scalar(select(RelatedSkill.id).where(RelatedSkill.skill_id == a, RelatedSkill.related_skill_id == b,
                                                      RelatedSkill.relation_type == r.relation_type, RelatedSkill.id != r.id))
        if a == b or dup:
            db.delete(r)
        else:
            r.skill_id, r.related_skill_id = a, b
    for table in ("student_experience", "student_projects", "student_certifications", "project_opportunities"):
        db.execute(text(f"UPDATE {table} SET skill_ids = array_remove(array_replace(skill_ids, :s, :t), NULL) "
                        f"WHERE :s = ANY(skill_ids)"), {"s": src.id, "t": tgt.id})
    src.merged_into_id, src.is_active = tgt.id, False
    src.normalized_name = f"{src.normalized_name}__merged_{src.id.hex[:8]}"[:120]
    db.execute(update(SkillSuggestionReview).where(SkillSuggestionReview.resolved_skill_id == src.id)
               .values(resolved_skill_id=tgt.id, status="mapped"))
    audit(db, admin.id, "admin.skill.merged", "skill", tgt.id, {"source": str(src.id), "source_name": src.name})
    db.commit()
    invalidate_index()
    defer(db, "app.tasks.jobs.refresh_all_matches")
    db.commit()
    return _skill_out(db, tgt)


@router.get("/skill-categories")
def list_categories(admin: SkillsAdmin, db: DB):
    return [{"id": c.id, "name": c.name, "slug": c.slug, "description": c.description, "is_technical": c.is_technical}
            for c in db.scalars(select(SkillCategory).order_by(SkillCategory.name))]


@router.post("/skill-categories", status_code=201)
def create_category(data: CategoryIn, admin: SkillsAdmin, db: DB):
    from app.services.auth import slugify

    c = SkillCategory(name=data.name, slug=slugify(data.name), description=data.description, is_technical=data.is_technical)
    db.add(c)
    db.commit()
    return {"id": c.id, "name": c.name, "slug": c.slug}


@router.put("/skill-categories/{cat_id}")
def update_category(cat_id: uuid.UUID, data: CategoryIn, admin: SkillsAdmin, db: DB):
    c = db.get(SkillCategory, cat_id)
    if not c:
        raise NotFound("Category")
    c.name, c.description, c.is_technical = data.name, data.description, data.is_technical
    db.commit()
    return {"id": c.id, "name": c.name, "slug": c.slug}


@router.get("/skill-suggestions")
def skill_suggestions(admin: SkillsAdmin, db: DB, status: str = "pending"):
    rows = db.scalars(select(SkillSuggestionReview).where(SkillSuggestionReview.status == status)
                      .order_by(SkillSuggestionReview.occurrences.desc())).all()
    return [{"id": r.id, "raw_name": r.raw_name, "source": r.source, "occurrences": r.occurrences, "status": r.status,
             "resolved_skill_id": r.resolved_skill_id, "created_at": r.created_at} for r in rows]


@router.post("/skill-suggestions/{sug_id}")
def decide_suggestion(sug_id: uuid.UUID, data: SuggestionDecisionIn, admin: SkillsAdmin, db: DB):
    r = db.get(SkillSuggestionReview, sug_id)
    if not r:
        raise NotFound("Suggestion")
    s = db.get(Skill, r.resolved_skill_id) if r.resolved_skill_id else None
    if data.action == "approve":
        if not s:
            raise BadRequest("No skill is attached to this suggestion")
        s.is_approved = True
        if data.category_id:
            s.category_id = data.category_id
    elif data.action == "map":
        if not data.target_skill_id:
            raise BadRequest("Choose the existing skill to map to")
        if s and s.id != data.target_skill_id:
            r.reviewed_by, r.reviewed_at, r.status = admin.id, now(), "mapped"
            db.commit()
            return merge_skills(MergeIn(source_id=s.id, target_id=data.target_skill_id), admin, db)
    else:
        if s:
            s.is_approved = False
    r.status = {"approve": "approved", "map": "mapped", "reject": "rejected"}[data.action]
    r.reviewed_by, r.reviewed_at = admin.id, now()
    audit(db, admin.id, f"admin.skill_suggestion.{data.action}", "skill", r.resolved_skill_id, {"raw": r.raw_name})
    db.commit()
    invalidate_index()
    return {"id": r.id, "status": r.status}


# ================================================================== project ideas directory
class IdeaIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    problem_statement: str = Field(min_length=10)
    description: str = Field(min_length=10)
    domain: str = Field(min_length=2, max_length=80)
    difficulty: Difficulty
    technologies: list[str] = Field(default_factory=list)
    required_skills: list[str] = Field(default_factory=list)
    objectives: list[str] = Field(default_factory=list)
    modules: list[str] = Field(default_factory=list)
    steps: list[str] = Field(default_factory=list)
    expected_outcome: str = Field(min_length=5)
    skills_learned: list[str] = Field(default_factory=list)
    career_objectives: list[str] = Field(default_factory=list)
    is_published: bool = True


@router.get("/project-ideas")
def list_ideas(admin: IdeasAdmin, db: DB):
    from app.api.v1.endpoints.matching import _idea

    return [_idea(i) | {"is_published": i.is_published} for i in db.scalars(
        select(ProjectIdea).where(ProjectIdea.generated_for.is_(None)).order_by(ProjectIdea.title))]


@router.post("/project-ideas", status_code=201)
def create_idea(data: IdeaIn, admin: IdeasAdmin, db: DB):
    i = ProjectIdea(**data.model_dump(), source="curated", created_by=admin.id)
    db.add(i)
    audit(db, admin.id, "admin.project_idea.created", "project_idea", None, {"title": data.title})
    db.commit()
    return {"id": i.id}


@router.put("/project-ideas/{idea_id}")
def update_idea(idea_id: uuid.UUID, data: IdeaIn, admin: IdeasAdmin, db: DB):
    i = db.get(ProjectIdea, idea_id)
    if not i or i.generated_for:
        raise NotFound("Project idea")
    for k, v in data.model_dump().items():
        setattr(i, k, v)
    audit(db, admin.id, "admin.project_idea.updated", "project_idea", i.id)
    db.commit()
    return {"id": i.id}


@router.delete("/project-ideas/{idea_id}", response_model=Message)
def delete_idea(idea_id: uuid.UUID, admin: IdeasAdmin, db: DB):
    i = db.get(ProjectIdea, idea_id)
    if not i:
        raise NotFound("Project idea")
    i.is_published = False
    audit(db, admin.id, "admin.project_idea.unpublished", "project_idea", i.id)
    db.commit()
    return {"message": "Idea unpublished"}


# ================================================================== reports & moderation
class ResolveIn(BaseModel):
    status: ReportStatus
    note: str = Field(min_length=3, max_length=2000)


@router.get("/reports")
def reports(admin: ReportsAdmin, db: DB, page: PageParams, status: ReportStatus | None = None):
    stmt = select(Report, User.full_name).outerjoin(User, User.id == Report.reporter_id)
    if status:
        stmt = stmt.where(Report.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.execute(stmt.order_by(Report.created_at.desc()).offset(page.offset).limit(page.page_size)).all()
    return {"items": [{"id": r.id, "reporter": n, "target_type": r.target_type, "target_id": r.target_id, "reason": r.reason,
                       "details": r.details, "status": r.status.value, "created_at": r.created_at,
                       "resolution_note": r.resolution_note} for r, n in rows],
            "total": total, "page": page.page, "page_size": page.page_size}


@router.post("/reports/{report_id}")
def resolve_report(report_id: uuid.UUID, data: ResolveIn, admin: ReportsAdmin, db: DB):
    r = db.get(Report, report_id)
    if not r:
        raise NotFound("Report")
    r.status, r.resolution_note = data.status, data.note
    if data.status in (ReportStatus.RESOLVED, ReportStatus.DISMISSED):
        r.resolved_by, r.resolved_at = admin.id, now()
    db.add(ContentModeration(moderator_id=admin.id, target_type=r.target_type, target_id=r.target_id,
                             action=f"report_{data.status.value}", reason=data.note, report_id=r.id))
    audit(db, admin.id, "admin.report.updated", "report", r.id, {"status": data.status.value})
    db.commit()
    return {"id": r.id, "status": r.status.value}


@router.get("/moderation")
def moderation_history(admin: ReportsAdmin, db: DB, page: PageParams, target_type: str | None = None):
    stmt = select(ContentModeration, User.full_name).outerjoin(User, User.id == ContentModeration.moderator_id)
    if target_type:
        stmt = stmt.where(ContentModeration.target_type == target_type)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.execute(stmt.order_by(ContentModeration.created_at.desc()).offset(page.offset).limit(page.page_size)).all()
    return {"items": [{"id": m.id, "moderator": n, "target_type": m.target_type, "target_id": m.target_id, "action": m.action,
                       "reason": m.reason, "created_at": m.created_at} for m, n in rows],
            "total": total, "page": page.page, "page_size": page.page_size}


# ================================================================== matching configuration & analytics
class MatchingConfigIn(BaseModel):
    required_weight: float = Field(ge=0, le=100)
    preferred_weight: float = Field(ge=0, le=100)
    proficiency_weight: float = Field(ge=0, le=100)
    education_weight: float = Field(ge=0, le=100)
    preference_weight: float = Field(ge=0, le=100)
    related_credit: float = Field(default=0.5, ge=0, le=1)
    semantic_credit: float = Field(default=0.4, ge=0, le=1)
    semantic_threshold: float = Field(default=0.72, ge=0.3, le=0.99)
    notify_min_score: float = Field(default=40, ge=0, le=100)
    recompute: bool = True

    @model_validator(mode="after")
    def _sum(self):
        total = self.required_weight + self.preferred_weight + self.proficiency_weight + self.education_weight + self.preference_weight
        if abs(total - 100) > 0.01:
            raise ValueError(f"Weights must add up to 100 (currently {total:g})")
        if self.required_weight < 30:
            raise ValueError("Required-skill weight should be at least 30 to keep matching skill-based")
        if self.semantic_credit > self.related_credit + 0.3:
            raise ValueError("Semantic credit must not greatly exceed related-skill credit")
        return self


@router.get("/matching/config")
def get_matching_config(admin: SettingsAdmin, db: DB):
    from app.matching.service import active_config

    c = active_config(db)
    db.commit()
    history = db.scalars(select(MatchingConfiguration).order_by(MatchingConfiguration.created_at.desc()).limit(10)).all()
    fields = ["required_weight", "preferred_weight", "proficiency_weight", "education_weight", "preference_weight",
              "related_credit", "semantic_credit", "semantic_threshold", "notify_min_score"]
    return {"active": {f: getattr(c, f) for f in fields} | {"id": c.id, "created_at": c.created_at},
            "history": [{f: getattr(h, f) for f in fields} | {"id": h.id, "created_at": h.created_at, "is_active": h.is_active}
                        for h in history]}


@router.put("/matching/config")
def set_matching_config(data: MatchingConfigIn, admin: SettingsAdmin, db: DB):
    db.execute(update(MatchingConfiguration).values(is_active=False))
    c = MatchingConfiguration(**data.model_dump(exclude={"recompute"}), is_active=True, created_by=admin.id)
    db.add(c)
    audit(db, admin.id, "admin.matching.config_changed", "matching_configuration", None, data.model_dump())
    if data.recompute:
        defer(db, "app.tasks.jobs.refresh_all_matches")
    db.commit()
    return get_matching_config(admin, db)


@router.post("/matching/recompute", response_model=Message)
def recompute(admin: SettingsAdmin, db: DB):
    defer(db, "app.tasks.jobs.refresh_all_matches")
    audit(db, admin.id, "admin.matching.recompute", "matching", None)
    db.commit()
    return {"message": "Recalculation queued"}


@router.get("/matching/stats")
def matching_stats(admin: DashboardAdmin, db: DB):
    buckets = db.execute(select(func.width_bucket(MatchingResult.total_score, 0, 100.0001, 10).label("b"), func.count())
                         .group_by("b").order_by("b")).all()
    avg = db.execute(select(func.avg(MatchingResult.total_score), func.count(),
                            func.count().filter(MatchingResult.is_eligible.is_(False)),
                            func.count().filter(MatchingResult.semantic_used.is_(True)))).one()
    by_version = dict(db.execute(select(MatchingResult.algorithm_version, func.count()).group_by(MatchingResult.algorithm_version)).all())
    return {"distribution": [{"range": f"{(b - 1) * 10}-{b * 10}", "count": n} for b, n in buckets],
            "average_score": round(avg[0], 1) if avg[0] else None, "total": avg[1], "ineligible": avg[2],
            "semantic_used": avg[3], "by_algorithm_version": by_version,
            "notifications": dict(db.execute(select(MatchNotificationHistory.channel, func.count())
                                             .group_by(MatchNotificationHistory.channel)).all()),
            "model": semantic.status()}


@router.get("/ai/status")
def ai_status(admin: DashboardAdmin):
    return semantic.status()


@router.post("/ai/retry")
def ai_retry(admin: SettingsAdmin, db: DB):
    defer(db, "app.tasks.jobs.init_embedding_model")
    audit(db, admin.id, "admin.ai.retry", "ai_model", None)
    db.commit()
    p = semantic.load(force=True)
    return semantic.status() | {"loaded_in_api": p is not None}


# ================================================================== email & audit logs
@router.get("/email-logs")
def email_logs(admin: AuditAdmin, db: DB, page: PageParams, status: EmailStatus | None = None, template: str | None = None,
               q: str | None = None):
    stmt = select(EmailLog)
    if status:
        stmt = stmt.where(EmailLog.status == status)
    if template:
        stmt = stmt.where(EmailLog.template == template)
    if q:
        stmt = stmt.where(or_(EmailLog.to_email.ilike(f"%{q}%"), EmailLog.subject.ilike(f"%{q}%")))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(EmailLog.created_at.desc()).offset(page.offset).limit(page.page_size)).all()
    stats_ = dict(db.execute(select(EmailLog.status, func.count()).group_by(EmailLog.status)).all())
    return {"items": [{"id": e.id, "to": e.to_email, "subject": e.subject, "template": e.template, "status": e.status.value,
                       "attempts": e.attempts, "last_error": e.last_error, "sent_at": e.sent_at, "created_at": e.created_at}
                      for e in rows],
            "total": total, "page": page.page, "page_size": page.page_size, "stats": {k.value: v for k, v in stats_.items()}}


@router.post("/email-logs/{log_id}/retry", response_model=Message)
def retry_email(log_id: uuid.UUID, admin: AuditAdmin, db: DB):
    e = db.get(EmailLog, log_id)
    if not e:
        raise NotFound("Email")
    if e.contains_secret:
        raise BadRequest("Emails containing one-time links cannot be resent; ask the user to request a new link")
    if e.status == EmailStatus.SENT:
        raise BadRequest("Email was already sent")
    e.status, e.attempts = EmailStatus.RETRYING, 0
    defer(db, "app.tasks.jobs.send_email", str(e.id))
    db.commit()
    return {"message": "Retry queued"}


@router.get("/audit-logs")
def audit_logs(admin: AuditAdmin, db: DB, page: PageParams, action: str | None = None, entity_type: str | None = None,
               actor_id: uuid.UUID | None = None):
    stmt = select(AuditLog, User.full_name).outerjoin(User, User.id == AuditLog.actor_id)
    if action:
        stmt = stmt.where(AuditLog.action.ilike(f"%{action}%"))
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    if actor_id:
        stmt = stmt.where(AuditLog.actor_id == actor_id)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.execute(stmt.order_by(AuditLog.created_at.desc()).offset(page.offset).limit(page.page_size)).all()
    return {"items": [{"id": a.id, "actor": n, "actor_id": a.actor_id, "action": a.action, "entity_type": a.entity_type,
                       "entity_id": a.entity_id, "details": a.details, "ip": a.ip_address, "created_at": a.created_at}
                      for a, n in rows], "total": total, "page": page.page, "page_size": page.page_size}


# ================================================================== platform settings
SETTING_KEYS = {
    "opportunity_moderation_required": (bool, "Require admin approval before opportunities go live"),
    "application_withdrawal_allowed": (bool, "Allow students to withdraw applications"),
    "deadline_reminder_days": (int, "Days before deadline to remind students who saved an opportunity"),
    "default_match_notify_threshold": (int, "Default minimum score for match notifications"),
    "max_daily_match_emails": (int, "Maximum instant match emails per student per day"),
    "maintenance_banner": (str, "Banner text shown to all users (empty to hide)"),
    "support_email": (str, "Support contact shown in the footer"),
}


class SettingIn(BaseModel):
    key: str
    value: bool | int | str


@router.get("/settings")
def get_settings(admin: SettingsAdmin, db: DB):
    rows = {r.key: r for r in db.scalars(select(PlatformSetting))}
    return [{"key": k, "description": d, "type": t.__name__, "value": rows[k].value.get("value") if k in rows else None,
             "updated_at": rows[k].updated_at if k in rows else None} for k, (t, d) in SETTING_KEYS.items()]


@router.put("/settings")
def set_setting(data: SettingIn, admin: SettingsAdmin, db: DB):
    if data.key not in SETTING_KEYS:
        raise BadRequest("Unknown setting")
    typ = SETTING_KEYS[data.key][0]
    if typ is bool and not isinstance(data.value, bool):
        raise BadRequest("Value must be true or false")
    if typ is int and (isinstance(data.value, bool) or not isinstance(data.value, int) or data.value < 0):
        raise BadRequest("Value must be a non-negative integer")
    if typ is str and (not isinstance(data.value, str) or len(data.value) > 500):
        raise BadRequest("Value must be text up to 500 characters")
    row = db.scalar(select(PlatformSetting).where(PlatformSetting.key == data.key))
    if not row:
        row = PlatformSetting(key=data.key, value={}, description=SETTING_KEYS[data.key][1])
        db.add(row)
    row.value, row.updated_by = {"value": data.value}, admin.id
    audit(db, admin.id, "admin.setting.changed", "platform_setting", data.key, {"value": data.value})
    db.commit()
    return get_settings(admin, db)
