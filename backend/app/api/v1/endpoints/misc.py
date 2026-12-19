"""Health, public settings/stats, reports and per-role analytics."""
from __future__ import annotations

import uuid
from datetime import date, timedelta

import redis
from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import Date, cast, func, select, text

from app.ai.guidance import top_requested_skills
from app.api.deps import DB, CurrentUser, OrgCtx, StudentUser, VerifiedOrgCtx
from app.core.config import settings
from app.core.errors import BadRequest
from app.matching import semantic
from app.models import (
    Application,
    MatchingResult,
    Opportunity,
    OpportunitySkill,
    OpportunityView,
    Organization,
    PlatformSetting,
    ProjectOpportunity,
    Report,
    SavedOpportunity,
    Skill,
    User,
    UserSkill,
)
from app.models.enums import OpportunityStatus, OrgVerificationStatus
from app.models.user_roles_helpers import role_filter
from app.services.students import profile_completion

router = APIRouter(tags=["system"])


@router.get("/health")
def health(db: DB):
    out = {"status": "ok", "app": settings.APP_NAME, "env": settings.APP_ENV}
    try:
        db.execute(text("SELECT 1"))
        out["database"] = "ok"
        out["pgvector"] = db.scalar(text("SELECT extversion FROM pg_extension WHERE extname='vector'")) or "missing"
    except Exception as e:  # pragma: no cover
        out["database"], out["status"] = f"error: {type(e).__name__}", "degraded"
    try:
        redis.Redis.from_url(settings.REDIS_URL, socket_connect_timeout=0.5).ping()
        out["redis"] = "ok"
    except Exception:
        out["redis"], out["status"] = "unavailable", "degraded"
    out["ai_model"] = semantic.status()
    return out


@router.get("/settings/public")
def public_settings(db: DB):
    keys = ("maintenance_banner", "support_email", "application_withdrawal_allowed")
    rows = {r.key: r.value.get("value") for r in db.scalars(select(PlatformSetting).where(PlatformSetting.key.in_(keys)))}
    return {"app_name": settings.APP_NAME, "maintenance_banner": rows.get("maintenance_banner") or None,
            "support_email": rows.get("support_email"), "llm_enabled": settings.LLM_PROVIDER != "none"}


@router.get("/stats/public")
def public_stats(db: DB):
    """Landing-page statistics computed from actual records."""
    return {
        "active_opportunities": db.scalar(select(func.count()).select_from(Opportunity).where(Opportunity.status == OpportunityStatus.PUBLISHED)),
        "verified_organizations": db.scalar(select(func.count()).select_from(Organization).where(
            Organization.verification_status == OrgVerificationStatus.VERIFIED)),
        "students": db.scalar(select(func.count()).select_from(User).where(role_filter("student"), User.status == "active")),
        "projects": db.scalar(select(func.count()).select_from(ProjectOpportunity).where(ProjectOpportunity.status == "open")),
        "skills_in_taxonomy": db.scalar(select(func.count()).select_from(Skill).where(Skill.is_approved.is_(True), Skill.is_active.is_(True))),
    }


class ReportIn(BaseModel):
    target_type: str = Field(pattern="^(opportunity|organization|user|project|message)$")
    target_id: uuid.UUID
    reason: str = Field(min_length=3, max_length=60)
    details: str | None = Field(default=None, max_length=2000)


@router.post("/reports", status_code=201)
def create_report(data: ReportIn, user: CurrentUser, db: DB):
    from app.core.ratelimit import hit

    hit(f"report:{user.id}", 20, 3600)
    if db.scalar(select(Report.id).where(Report.reporter_id == user.id, Report.target_id == data.target_id,
                                         Report.status.in_(["open", "reviewing"]))):
        raise BadRequest("You already reported this item; it is being reviewed")
    db.add(Report(reporter_id=user.id, **data.model_dump()))
    db.commit()
    return {"message": "Thank you. An administrator will review this report."}


@router.get("/analytics/student")
def student_analytics(user: StudentUser, db: DB):
    by_status = dict(db.execute(select(Application.status, func.count()).where(Application.student_id == user.id)
                                .group_by(Application.status)).all())
    avg = db.scalar(select(func.avg(MatchingResult.total_score)).join(Opportunity, Opportunity.id == MatchingResult.opportunity_id)
                    .where(MatchingResult.student_id == user.id, Opportunity.status == OpportunityStatus.PUBLISHED))
    recs = db.scalar(select(func.count()).select_from(MatchingResult).join(Opportunity, Opportunity.id == MatchingResult.opportunity_id)
                     .where(MatchingResult.student_id == user.id, Opportunity.status == OpportunityStatus.PUBLISHED,
                            MatchingResult.total_score >= settings.MATCHING_MIN_SCORE))
    skills = db.scalars(select(UserSkill).where(UserSkill.user_id == user.id)).all()
    month = cast(func.date_trunc("month", UserSkill.created_at), Date).label("month")
    growth = db.execute(select(month, func.count()).where(UserSkill.user_id == user.id).group_by(month).order_by(month)).all()
    have = {s.skill.name for s in skills}
    requested = top_requested_skills(db, 12)
    return {
        "profile_completion": profile_completion(db, user),
        "applications_total": sum(by_status.values()),
        "applications_by_status": {k.value: v for k, v in by_status.items()},
        "saved_opportunities": db.scalar(select(func.count()).select_from(SavedOpportunity).where(SavedOpportunity.user_id == user.id)),
        "recommended_opportunities": recs,
        "average_compatibility": round(avg, 1) if avg else None,
        "skills_by_proficiency": {lvl: sum(1 for s in skills if s.proficiency.value == lvl) for lvl in ("beginner", "intermediate", "advanced", "expert")},
        "skill_growth": [{"month": m.isoformat()[:7], "added": n} for m, n in growth],
        "most_requested_skills": [r | {"you_have": r["skill"] in have} for r in requested],
    }


@router.get("/analytics/organizations/{org_id}")
def provider_analytics(ctx: VerifiedOrgCtx, db: DB, start: date | None = None, end: date | None = None):
    ctx.require("view_analytics")
    end = end or date.today()
    start = start or end - timedelta(days=29)
    org_id = ctx.org.id
    opps = db.scalars(select(Opportunity).where(Opportunity.organization_id == org_id, Opportunity.deleted_at.is_(None))).all()
    ids = [o.id for o in opps]
    apps_by_opp = dict(db.execute(select(Application.opportunity_id, func.count()).where(Application.organization_id == org_id)
                                  .group_by(Application.opportunity_id)).all())
    by_status = dict(db.execute(select(Application.status, func.count()).where(Application.organization_id == org_id)
                                .group_by(Application.status)).all())
    day = cast(func.date_trunc("day", Application.submitted_at), Date)
    apps_series = dict(db.execute(select(day, func.count()).where(Application.organization_id == org_id,
                                                                  Application.submitted_at >= start).group_by(day)).all())
    vday = cast(func.date_trunc("day", OpportunityView.created_at), Date)
    view_series = dict(db.execute(select(vday, func.count()).where(OpportunityView.opportunity_id.in_(ids),
                                                                   OpportunityView.created_at >= start).group_by(vday)).all()) if ids else {}
    series, d = [], start
    while d <= end:
        series.append({"date": d.isoformat(), "applications": apps_series.get(d, 0), "views": view_series.get(d, 0)})
        d += timedelta(days=1)
    skill_dist = db.execute(select(Skill.name, func.count(func.distinct(Application.student_id)))
                            .join(UserSkill, UserSkill.skill_id == Skill.id)
                            .join(Application, Application.student_id == UserSkill.user_id)
                            .where(Application.organization_id == org_id).group_by(Skill.name)
                            .order_by(func.count(func.distinct(Application.student_id)).desc()).limit(12)).all()
    matches = db.execute(select(func.count(), func.count().filter(MatchingResult.total_score >= 60), func.avg(MatchingResult.total_score))
                         .where(MatchingResult.opportunity_id.in_(ids))).one() if ids else (0, 0, None)
    total_views = sum(o.view_count for o in opps)
    total_apps = sum(by_status.values())
    return {
        "range": {"start": start, "end": end},
        "opportunities": {"total": len(opps), "published": sum(1 for o in opps if o.status == OpportunityStatus.PUBLISHED)},
        "views": total_views, "applications": total_apps,
        "conversion_rate": round(100 * total_apps / total_views, 1) if total_views else None,
        "applications_by_status": {k.value: v for k, v in by_status.items()},
        "shortlisted": by_status.get("shortlisted", 0),
        "listing_performance": [{"id": o.id, "title": o.title, "status": o.status.value, "views": o.view_count,
                                 "applications": apps_by_opp.get(o.id, 0)} for o in opps],
        "timeseries": series,
        "applicant_skills": [{"skill": a, "applicants": b} for a, b in skill_dist],
        "matching": {"candidates": matches[0], "strong": matches[1], "average": round(matches[2], 1) if matches[2] else None},
    }
