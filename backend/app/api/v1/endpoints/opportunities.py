"""Opportunity management (organization-scoped) and public discovery/search."""
from __future__ import annotations

import uuid
from datetime import timedelta

from fastapi import APIRouter, File, Form, Query, UploadFile
from sqlalchemy import Float, and_, case, cast, func, literal, or_, select
from sqlalchemy.orm import Session

from app.ai.extraction import extract_vacancy
from app.ai.guidance import opportunity_suggestions
from app.api.deps import DB, OptionalUser, OrgCtx, PageParams, StudentUser, VerifiedOrgCtx
from app.core.errors import AppError, BadRequest, NotFound
from app.matching.normalizer import get_index
from app.matching.service import similar_opportunities
from app.models import (
    Application,
    MatchingResult,
    Opportunity,
    OpportunityAttachment,
    OpportunityCategory,
    OpportunitySkill,
    OpportunityView,
    Organization,
    SavedOpportunity,
    SavedSearch,
    SearchHistory,
    Skill,
    StoredFile,
)
from app.models.enums import (
    OPPORTUNITY_GROUP,
    ApplicationStatus,
    Compensation,
    FileKind,
    OpportunityStatus,
    OrgVerificationStatus,
)
from app.schemas.common import Message
from app.schemas.opportunity import AssistIn, ExtractIn, OpportunityIn, SavedSearchIn, StatusAction
from app.services import opportunities as svc
from app.services.audit import audit
from app.services.files import read_upload, store_bytes
from app.services.notifications import notify
from app.storage.validation import DOC_TYPES, IMAGE_TYPES
from app.tasks.dispatch import defer

router = APIRouter(tags=["opportunities"])
ST = OpportunityStatus


def _org_opp(db: Session, ctx, opp_id: uuid.UUID) -> Opportunity:
    o = db.get(Opportunity, opp_id)
    if not o or o.organization_id != ctx.org.id or o.deleted_at:
        raise NotFound("Opportunity")
    return o


def _full(db, o: Opportunity) -> dict:
    d = svc.serialize(o, full=True, private=True)
    d["attachments"] = svc.attachments(db, o.id)
    d["application_count"] = db.scalar(select(func.count()).select_from(Application).where(Application.opportunity_id == o.id))
    return d


# ================================================================== provider management
@router.get("/organizations/{org_id}/opportunities")
def list_org_opportunities(ctx: VerifiedOrgCtx, db: DB, page: PageParams, status: ST | None = None, q: str | None = None):
    stmt = select(Opportunity).where(Opportunity.organization_id == ctx.org.id, Opportunity.deleted_at.is_(None))
    if status:
        stmt = stmt.where(Opportunity.status == status)
    if q:
        stmt = stmt.where(Opportunity.title.ilike(f"%{q}%"))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Opportunity.updated_at.desc()).offset(page.offset).limit(page.page_size)).all()
    counts = dict(db.execute(select(Application.opportunity_id, func.count()).where(
        Application.opportunity_id.in_([r.id for r in rows])).group_by(Application.opportunity_id)).all())
    items = []
    for r in rows:
        d = svc.serialize(r)
        d["application_count"] = counts.get(r.id, 0)
        d["view_count"] = r.view_count
        d["updated_at"] = r.updated_at
        items.append(d)
    return {"items": items, "total": total, "page": page.page, "page_size": page.page_size}


@router.post("/organizations/{org_id}/opportunities", status_code=201)
def create_opportunity(data: OpportunityIn, ctx: VerifiedOrgCtx, db: DB):
    ctx.require("manage_opportunities")
    o = Opportunity(organization_id=ctx.org.id, organization=ctx.org, created_by=ctx.user.id, status=ST.DRAFT,
                    title=data.title, short_description=data.short_description, description=data.description,
                    opportunity_type=data.opportunity_type)
    db.add(o)
    db.flush()
    svc.apply_fields(db, o, data)
    db.flush()
    svc.refresh_search_vector(db, o.id)
    audit(db, ctx.user.id, "opportunity.created", "opportunity", o.id, {"organization_id": str(ctx.org.id)})
    db.commit()
    return _full(db, o)


@router.get("/organizations/{org_id}/opportunities/{opp_id}")
def get_org_opportunity(opp_id: uuid.UUID, ctx: VerifiedOrgCtx, db: DB):
    return _full(db, _org_opp(db, ctx, opp_id))


@router.put("/organizations/{org_id}/opportunities/{opp_id}")
def update_opportunity(opp_id: uuid.UUID, data: OpportunityIn, ctx: VerifiedOrgCtx, db: DB):
    ctx.require("manage_opportunities")
    o = _org_opp(db, ctx, opp_id)
    if o.status in (ST.CLOSED, ST.EXPIRED) and data.application_deadline and data.application_deadline <= svc.now():
        pass
    changed = svc.apply_fields(db, o, data)
    if changed:
        o.requirements_version += 1
    db.flush()
    svc.refresh_search_vector(db, o.id)
    if o.status == ST.PUBLISHED:
        if o.application_deadline and o.application_deadline <= svc.now():
            raise BadRequest("Application deadline must be in the future for a published opportunity")
        defer(db, "app.tasks.jobs.opportunity_published" if changed else "app.tasks.jobs.embed_opportunity", str(o.id))
    audit(db, ctx.user.id, "opportunity.updated", "opportunity", o.id, {"requirements_changed": changed})
    db.commit()
    return _full(db, o)


def _transition(db, ctx, opp_id, action: str, reason: str | None = None) -> dict:
    o = _org_opp(db, ctx, opp_id)
    s = o.status
    if action == "publish":
        ctx.require("publish_opportunities")
        if s not in (ST.DRAFT, ST.PAUSED, ST.REJECTED):
            raise BadRequest(f"Cannot publish from status {s.value}", "invalid_state")
        svc.publish(db, o, ctx.user.id)
        if o.status == ST.PUBLISHED:
            notify(db, ctx.user, category="system", title=f"Published: {o.title}",
                   body="Your opportunity is live. Matching candidates are being identified.", link=f"/provider/opportunities/{o.id}",
                   email_template="opportunity_published", email_context={"title": o.title, "opp_id": str(o.id)},
                   dedupe_key=f"published:{o.id}:{o.requirements_version}:{svc.now().date()}")
    elif action == "pause":
        ctx.require("manage_opportunities")
        if s != ST.PUBLISHED:
            raise BadRequest("Only published opportunities can be paused", "invalid_state")
        o.status = ST.PAUSED
    elif action == "close":
        ctx.require("manage_opportunities")
        if s not in (ST.PUBLISHED, ST.PAUSED, ST.PENDING_REVIEW):
            raise BadRequest("Only active opportunities can be closed", "invalid_state")
        o.status, o.closed_at = ST.CLOSED, svc.now()
    elif action == "reopen":
        ctx.require("publish_opportunities")
        if s not in (ST.CLOSED, ST.EXPIRED, ST.PAUSED):
            raise BadRequest("Only closed, expired or paused opportunities can be reopened", "invalid_state")
        if o.application_deadline and o.application_deadline <= svc.now():
            raise BadRequest("Set a future application deadline before reopening", "deadline_passed")
        svc.publish(db, o, ctx.user.id)
    else:
        raise BadRequest("Unknown action")
    audit(db, ctx.user.id, f"opportunity.{action}", "opportunity", o.id, {"from": s.value, "to": o.status.value, "reason": reason})
    db.commit()
    return _full(db, o)


@router.post("/organizations/{org_id}/opportunities/{opp_id}/publish")
def publish(opp_id: uuid.UUID, ctx: VerifiedOrgCtx, db: DB):
    return _transition(db, ctx, opp_id, "publish")


@router.post("/organizations/{org_id}/opportunities/{opp_id}/pause")
def pause(opp_id: uuid.UUID, ctx: VerifiedOrgCtx, db: DB):
    return _transition(db, ctx, opp_id, "pause")


@router.post("/organizations/{org_id}/opportunities/{opp_id}/close")
def close(opp_id: uuid.UUID, ctx: VerifiedOrgCtx, db: DB, data: StatusAction | None = None):
    return _transition(db, ctx, opp_id, "close", data.reason if data else None)


@router.post("/organizations/{org_id}/opportunities/{opp_id}/reopen")
def reopen(opp_id: uuid.UUID, ctx: VerifiedOrgCtx, db: DB):
    return _transition(db, ctx, opp_id, "reopen")


@router.post("/organizations/{org_id}/opportunities/{opp_id}/duplicate", status_code=201)
def duplicate(opp_id: uuid.UUID, ctx: VerifiedOrgCtx, db: DB):
    ctx.require("manage_opportunities")
    src = _org_opp(db, ctx, opp_id)
    cols = [c.key for c in Opportunity.__table__.columns if c.key not in {
        "id", "created_at", "updated_at", "status", "published_at", "closed_at", "view_count", "search_vector",
        "requirements_version", "moderation_note", "deleted_at", "created_by"}]
    o = Opportunity(**{c: getattr(src, c) for c in cols})
    o.title = f"{src.title} (copy)"[:200]
    o.status, o.created_by = ST.DRAFT, ctx.user.id
    o.application_deadline = None
    db.add(o)
    db.flush()
    from app.models import OpportunityQuestion, OpportunityQuestionOption

    for s in src.skills:
        o.skills.append(OpportunitySkill(skill_id=s.skill_id, skill=s.skill, kind=s.kind, importance=s.importance,
                                         min_proficiency=s.min_proficiency, is_mandatory=s.is_mandatory,
                                         description=s.description, source=s.source))
    for q in src.questions:
        nq = OpportunityQuestion(question=q.question, question_type=q.question_type, is_required=q.is_required, position=q.position)
        nq.options = [OpportunityQuestionOption(label=x.label, position=x.position) for x in q.options]
        o.questions.append(nq)
    db.flush()
    svc.refresh_search_vector(db, o.id)
    audit(db, ctx.user.id, "opportunity.duplicated", "opportunity", o.id, {"source": str(src.id)})
    db.commit()
    return _full(db, o)


@router.delete("/organizations/{org_id}/opportunities/{opp_id}", response_model=Message)
def delete_draft(opp_id: uuid.UUID, ctx: VerifiedOrgCtx, db: DB):
    ctx.require("manage_opportunities")
    o = _org_opp(db, ctx, opp_id)
    if o.status not in (ST.DRAFT, ST.REJECTED):
        raise BadRequest("Only drafts can be deleted. Close the opportunity instead.", "invalid_state")
    o.deleted_at = svc.now()
    audit(db, ctx.user.id, "opportunity.deleted", "opportunity", o.id)
    db.commit()
    return {"message": "Draft deleted"}


@router.post("/organizations/{org_id}/opportunities/{opp_id}/banner")
async def upload_banner(opp_id: uuid.UUID, ctx: VerifiedOrgCtx, db: DB, file: UploadFile = File(...),
                        kind: str = Form("banner", pattern="^(banner|image)$")):
    ctx.require("manage_opportunities")
    o = _org_opp(db, ctx, opp_id)
    data = await read_upload(file)
    f = store_bytes(db, data=data, filename=file.filename or "image", kind=FileKind.OPPORTUNITY_IMAGE, allowed=IMAGE_TYPES,
                    owner_user_id=ctx.user.id, organization_id=ctx.org.id)
    if kind == "banner":
        o.banner_file_id = f.id
    else:
        if len(o.image_file_ids or []) >= 8:
            raise BadRequest("At most 8 additional images")
        o.image_file_ids = [*(o.image_file_ids or []), f.id]
    db.commit()
    return _full(db, o)


@router.delete("/organizations/{org_id}/opportunities/{opp_id}/images/{file_id}")
def remove_image(opp_id: uuid.UUID, file_id: uuid.UUID, ctx: VerifiedOrgCtx, db: DB):
    ctx.require("manage_opportunities")
    o = _org_opp(db, ctx, opp_id)
    if o.banner_file_id == file_id:
        o.banner_file_id = None
    o.image_file_ids = [x for x in (o.image_file_ids or []) if x != file_id]
    db.commit()
    return _full(db, o)


@router.post("/organizations/{org_id}/opportunities/{opp_id}/attachments", status_code=201)
async def add_attachment(opp_id: uuid.UUID, ctx: VerifiedOrgCtx, db: DB, file: UploadFile = File(...), title: str = Form(..., max_length=200)):
    ctx.require("manage_opportunities")
    o = _org_opp(db, ctx, opp_id)
    data = await read_upload(file)
    f = store_bytes(db, data=data, filename=file.filename or "attachment", kind=FileKind.OPPORTUNITY_ATTACHMENT,
                    allowed=DOC_TYPES, owner_user_id=ctx.user.id, organization_id=ctx.org.id)
    db.add(OpportunityAttachment(opportunity_id=o.id, file_id=f.id, title=title))
    db.commit()
    return _full(db, o)


@router.delete("/organizations/{org_id}/opportunities/{opp_id}/attachments/{att_id}")
def remove_attachment(opp_id: uuid.UUID, att_id: uuid.UUID, ctx: VerifiedOrgCtx, db: DB):
    ctx.require("manage_opportunities")
    o = _org_opp(db, ctx, opp_id)
    a = db.get(OpportunityAttachment, att_id)
    if not a or a.opportunity_id != o.id:
        raise NotFound("Attachment")
    db.delete(a)
    db.commit()
    return _full(db, o)


@router.post("/organizations/{org_id}/opportunity-tools/extract-skills")
def ai_extract(data: ExtractIn, ctx: VerifiedOrgCtx, db: DB):
    """AI vacancy analysis: suggestions only; the provider must confirm before they are saved."""
    return extract_vacancy(data.title, data.description, data.requirements, get_index(db))


@router.post("/organizations/{org_id}/opportunity-tools/assistant")
def ai_assistant(data: AssistIn, ctx: VerifiedOrgCtx):
    return {"suggestions": opportunity_suggestions(data.title, data.description, data.responsibilities, data.requirements,
                                                    data.required_count),
            "note": "Suggestions only. Nothing is saved until you edit and save the opportunity yourself."}


@router.get("/organizations/{org_id}/opportunities/{opp_id}/statistics")
def opp_stats(opp_id: uuid.UUID, ctx: VerifiedOrgCtx, db: DB):
    o = _org_opp(db, ctx, opp_id)
    by_status = dict(db.execute(select(Application.status, func.count()).where(Application.opportunity_id == o.id)
                                .group_by(Application.status)).all())
    views = db.execute(select(func.date_trunc("day", OpportunityView.created_at).label("d"), func.count())
                       .where(OpportunityView.opportunity_id == o.id).group_by("d").order_by("d")).all()
    matches = db.execute(select(func.count(), func.avg(MatchingResult.total_score),
                                func.count().filter(MatchingResult.total_score >= 60))
                         .where(MatchingResult.opportunity_id == o.id)).one()
    total_apps = sum(by_status.values())
    return {
        "views": o.view_count,
        "applications": total_apps,
        "applications_by_status": {k.value: v for k, v in by_status.items()},
        "conversion_rate": round(100 * total_apps / o.view_count, 1) if o.view_count else None,
        "views_over_time": [{"date": d.date().isoformat(), "views": n} for d, n in views],
        "matched_candidates": matches[0], "average_match_score": round(matches[1], 1) if matches[1] else None,
        "strong_matches": matches[2],
    }


# ================================================================== public discovery
@router.get("/opportunity-categories")
def categories(db: DB):
    return [{"id": c.id, "name": c.name, "slug": c.slug} for c in db.scalars(select(OpportunityCategory).order_by(OpportunityCategory.name))]


def _public_base():
    return (select(Opportunity).join(Organization, Organization.id == Opportunity.organization_id)
            .where(Opportunity.status == ST.PUBLISHED, Opportunity.deleted_at.is_(None),
                   Organization.verification_status == OrgVerificationStatus.VERIFIED))


@router.get("/opportunity-search")
def search(
    db: DB, user: OptionalUser, page: PageParams,
    q: str | None = Query(None, max_length=200),
    type: list[str] = Query(default_factory=list),
    group: str | None = Query(None, pattern="^(internship|job|project)$"),
    category: str | None = None,
    skill: list[str] = Query(default_factory=list),
    required_skill: list[str] = Query(default_factory=list),
    preferred_skill: list[str] = Query(default_factory=list),
    salary_min: float | None = Query(None, ge=0),
    salary_max: float | None = Query(None, ge=0),
    paid: bool | None = None,
    work_arrangement: list[str] = Query(default_factory=list),
    experience_level: list[str] = Query(default_factory=list),
    education: str | None = None,
    max_duration_months: int | None = Query(None, ge=0),
    location: str | None = Query(None, max_length=100),
    deadline_before: str | None = None,
    organization: str | None = None,
    posted_within_days: int | None = Query(None, ge=1, le=365),
    sort: str = Query("relevance", pattern="^(relevance|newest|deadline|compensation|compatibility)$"),
):
    stmt = _public_base()
    rank = literal(0.0)
    if q:
        tsq = func.websearch_to_tsquery("simple", q)
        like = f"%{q}%"
        stmt = stmt.where(or_(Opportunity.search_vector.op("@@")(tsq), Opportunity.title.ilike(like),
                              Organization.name.ilike(like), Opportunity.description.ilike(like)))
        rank = func.coalesce(func.ts_rank(Opportunity.search_vector, tsq), 0.0) + \
            case((Opportunity.title.ilike(like), 0.5), else_=0.0)
    types = set(type)
    if group:
        types |= {t.value for t in OPPORTUNITY_GROUP[group]}
    if types:
        stmt = stmt.where(Opportunity.opportunity_type.in_(types))
    if category:
        stmt = stmt.join(OpportunityCategory, OpportunityCategory.id == Opportunity.category_id).where(OpportunityCategory.slug == category)
    idx = get_index(db) if (skill or required_skill or preferred_skill) else None

    def skill_ids(names):
        out = []
        for n in names:
            try:
                out.append(uuid.UUID(n))
            except ValueError:
                r = idx.resolve(n) if idx else None
                out.append(r.skill_id if r else uuid.uuid4())  # unknown skill -> matches nothing
        return out

    for kind, names in (("any", skill), ("required", required_skill), ("preferred", preferred_skill)):
        for sid in skill_ids(names):
            cond = [OpportunitySkill.skill_id == sid]
            if kind != "any":
                cond.append(OpportunitySkill.kind == kind)
            stmt = stmt.where(Opportunity.id.in_(select(OpportunitySkill.opportunity_id).where(*cond)))
    if salary_min is not None:
        stmt = stmt.where(func.coalesce(Opportunity.compensation_max, Opportunity.compensation_min) >= salary_min)
    if salary_max is not None:
        stmt = stmt.where(func.coalesce(Opportunity.compensation_min, Opportunity.compensation_max) <= salary_max)
    if paid is True:
        stmt = stmt.where(Opportunity.compensation != Compensation.UNPAID)
    elif paid is False:
        stmt = stmt.where(Opportunity.compensation == Compensation.UNPAID)
    if work_arrangement:
        stmt = stmt.where(Opportunity.work_arrangement.in_(work_arrangement))
    if experience_level:
        stmt = stmt.where(Opportunity.experience_level.in_(experience_level))
    if education:
        stmt = stmt.where(or_(Opportunity.min_education.is_(None), Opportunity.min_education == education))
    if max_duration_months is not None:
        stmt = stmt.where(Opportunity.duration_months <= max_duration_months)
    if location:
        like = f"%{location}%"
        stmt = stmt.where(or_(Opportunity.location.ilike(like), Opportunity.city.ilike(like), Opportunity.country.ilike(like)))
    if deadline_before:
        stmt = stmt.where(Opportunity.application_deadline <= deadline_before)
    if organization:
        stmt = stmt.where(Organization.name.ilike(f"%{organization}%"))
    if posted_within_days:
        stmt = stmt.where(Opportunity.published_at >= svc.now() - timedelta(days=posted_within_days))

    is_student = bool(user and "student" in user.role_names)
    score = None
    if is_student:
        mr = select(MatchingResult.opportunity_id, MatchingResult.total_score).where(MatchingResult.student_id == user.id).subquery()
        stmt = stmt.outerjoin(mr, mr.c.opportunity_id == Opportunity.id)
        score = mr.c.total_score
    total = db.scalar(select(func.count()).select_from(stmt.with_only_columns(Opportunity.id).subquery()))
    if sort == "newest":
        order = [Opportunity.published_at.desc()]
    elif sort == "deadline":
        order = [Opportunity.application_deadline.asc().nulls_last()]
    elif sort == "compensation":
        order = [func.coalesce(Opportunity.compensation_max, Opportunity.compensation_min).desc().nulls_last()]
    elif sort == "compatibility" and score is not None:
        order = [score.desc().nulls_last(), Opportunity.published_at.desc()]
    else:
        order = [rank.desc(), Opportunity.published_at.desc()] if q else [Opportunity.published_at.desc()]
    rows = db.scalars(stmt.order_by(*order).offset(page.offset).limit(page.page_size)).unique().all()
    saved = svc.saved_ids(db, user.id if user else None, [r.id for r in rows])
    matches = {}
    if is_student and rows:
        matches = {m.opportunity_id: m for m in db.scalars(select(MatchingResult).where(
            MatchingResult.student_id == user.id, MatchingResult.opportunity_id.in_([r.id for r in rows])))}
    if user and q and page.page == 1:
        db.add(SearchHistory(user_id=user.id, query=q[:300], params={"type": list(types), "location": location}))
        db.commit()
    return {"items": [svc.serialize(r, saved=(r.id in saved) if user else None, match=matches.get(r.id)) for r in rows],
            "total": total, "page": page.page, "page_size": page.page_size}


@router.get("/opportunity-search/suggestions")
def suggestions(db: DB, q: str = Query(..., min_length=1, max_length=100)):
    like = f"{q}%"
    titles = db.scalars(_public_base().with_only_columns(Opportunity.title).where(Opportunity.title.ilike(f"%{q}%")).distinct().limit(5)).all()
    skills = db.scalars(select(Skill.name).where(Skill.name.ilike(like), Skill.is_approved.is_(True)).limit(5)).all()
    orgs = db.scalars(select(Organization.name).where(Organization.name.ilike(f"%{q}%"),
                                                      Organization.verification_status == OrgVerificationStatus.VERIFIED).limit(5)).all()
    return {"titles": titles, "skills": skills, "organizations": orgs}


@router.get("/opportunity-search/history")
def history(user: StudentUser, db: DB):
    rows = db.scalars(select(SearchHistory).where(SearchHistory.user_id == user.id).order_by(SearchHistory.created_at.desc()).limit(20)).all()
    return [{"id": r.id, "query": r.query, "created_at": r.created_at} for r in rows]


@router.delete("/opportunity-search/history", response_model=Message)
def clear_history(user: StudentUser, db: DB):
    from sqlalchemy import delete

    db.execute(delete(SearchHistory).where(SearchHistory.user_id == user.id))
    db.commit()
    return {"message": "Search history cleared"}


@router.get("/opportunity-search/saved-searches")
def saved_searches(user: StudentUser, db: DB):
    return [{"id": s.id, "name": s.name, "params": s.params, "alert_enabled": s.alert_enabled, "created_at": s.created_at}
            for s in db.scalars(select(SavedSearch).where(SavedSearch.user_id == user.id).order_by(SavedSearch.created_at.desc()))]


@router.post("/opportunity-search/saved-searches", status_code=201)
def save_search(data: SavedSearchIn, user: StudentUser, db: DB):
    if db.scalar(select(func.count()).select_from(SavedSearch).where(SavedSearch.user_id == user.id)) >= 20:
        raise BadRequest("You can keep at most 20 saved searches")
    s = SavedSearch(user_id=user.id, name=data.name, params=data.params, alert_enabled=data.alert_enabled)
    db.add(s)
    db.commit()
    return {"id": s.id, "name": s.name, "params": s.params, "alert_enabled": s.alert_enabled}


@router.delete("/opportunity-search/saved-searches/{search_id}", response_model=Message)
def delete_saved_search(search_id: uuid.UUID, user: StudentUser, db: DB):
    s = db.get(SavedSearch, search_id)
    if not s or s.user_id != user.id:
        raise NotFound("Saved search")
    db.delete(s)
    db.commit()
    return {"message": "Deleted"}


@router.get("/opportunities/saved")
def saved_opportunities(user: StudentUser, db: DB):
    rows = db.scalars(select(Opportunity).join(SavedOpportunity, SavedOpportunity.opportunity_id == Opportunity.id)
                      .where(SavedOpportunity.user_id == user.id, Opportunity.deleted_at.is_(None))
                      .order_by(SavedOpportunity.created_at.desc())).all()
    matches = {m.opportunity_id: m for m in db.scalars(select(MatchingResult).where(
        MatchingResult.student_id == user.id, MatchingResult.opportunity_id.in_([r.id for r in rows])))} if rows else {}
    return [svc.serialize(r, saved=True, match=matches.get(r.id)) for r in rows]


@router.post("/opportunities/{opp_id}/save", response_model=Message)
def save_opportunity(opp_id: uuid.UUID, user: StudentUser, db: DB):
    o = db.get(Opportunity, opp_id)
    if not o or o.deleted_at or o.status != ST.PUBLISHED:
        raise NotFound("Opportunity")
    if not db.scalar(select(SavedOpportunity.id).where(SavedOpportunity.user_id == user.id, SavedOpportunity.opportunity_id == opp_id)):
        db.add(SavedOpportunity(user_id=user.id, opportunity_id=opp_id))
        db.commit()
    return {"message": "Saved"}


@router.delete("/opportunities/{opp_id}/save", response_model=Message)
def unsave_opportunity(opp_id: uuid.UUID, user: StudentUser, db: DB):
    s = db.scalar(select(SavedOpportunity).where(SavedOpportunity.user_id == user.id, SavedOpportunity.opportunity_id == opp_id))
    if s:
        db.delete(s)
        db.commit()
    return {"message": "Removed"}


@router.get("/opportunities/featured")
def featured(db: DB, limit: int = Query(6, ge=1, le=24)):
    rows = db.scalars(_public_base().order_by(Opportunity.published_at.desc()).limit(limit)).all()
    return [svc.serialize(r) for r in rows]


@router.get("/opportunities/{opp_id}")
def public_detail(opp_id: uuid.UUID, db: DB, user: OptionalUser):
    o = db.get(Opportunity, opp_id)
    if not o or o.deleted_at:
        raise NotFound("Opportunity")
    is_member = False
    if user and "provider" in user.role_names:
        from app.api.deps import get_membership

        is_member = get_membership(db, user.id, o.organization_id) is not None
    is_admin = bool(user and "admin" in user.role_names)
    public_states = (ST.PUBLISHED, ST.CLOSED, ST.EXPIRED)
    if (o.status not in public_states or not o.organization.is_verified) and not (is_member or is_admin):
        raise NotFound("Opportunity")
    if o.status == ST.PUBLISHED and not is_member:
        o.view_count += 1
        db.add(OpportunityView(opportunity_id=o.id, user_id=user.id if user else None))
        db.commit()
    match = None
    saved = None
    application = None
    if user and "student" in user.role_names:
        match = db.scalar(select(MatchingResult).where(MatchingResult.student_id == user.id, MatchingResult.opportunity_id == o.id))
        saved = bool(svc.saved_ids(db, user.id, [o.id]))
        app_row = db.scalar(select(Application).where(Application.student_id == user.id, Application.opportunity_id == o.id)
                            .order_by(Application.created_at.desc()).limit(1))
        if app_row:
            application = {"id": app_row.id, "status": app_row.status.value, "submitted_at": app_row.submitted_at}
    d = svc.serialize(o, full=True, saved=saved, match=match, private=is_member)
    d["attachments"] = svc.attachments(db, o.id)
    d["my_application"] = application
    d["preview"] = o.status not in public_states
    ok, reason = svc.can_apply(o)
    d["apply_blocked_reason"] = reason
    return d


@router.get("/opportunities/{opp_id}/similar")
def similar(opp_id: uuid.UUID, db: DB):
    o = db.get(Opportunity, opp_id)
    if not o or o.deleted_at:
        raise NotFound("Opportunity")
    return [svc.serialize(x) for x in similar_opportunities(db, o)]
