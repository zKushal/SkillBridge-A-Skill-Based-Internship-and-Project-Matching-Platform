from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.errors import AppError, BadRequest
from app.models import (
    MatchingResult,
    Opportunity,
    OpportunityQuestion,
    OpportunityQuestionOption,
    OpportunitySkill,
    PlatformSetting,
    SavedOpportunity,
    Skill,
    StoredFile,
)
from app.models.enums import OpportunityStatus, OrgVerificationStatus
from app.schemas.opportunity import OpportunityIn
from app.services.skills import resolve_or_create
from app.tasks.dispatch import defer

ST = OpportunityStatus


def now() -> datetime:
    return datetime.now(timezone.utc)


def setting(db: Session, key: str, default):
    row = db.scalar(select(PlatformSetting).where(PlatformSetting.key == key))
    return row.value.get("value", default) if row else default


def apply_fields(db: Session, opp: Opportunity, data: OpportunityIn) -> bool:
    """Write fields, skills and questions. Returns True if skill requirements changed."""
    d = data.model_dump(exclude={"skills", "questions"})
    for k, v in d.items():
        setattr(opp, k, v)
    before = sorted((str(s.skill_id), s.kind.value, s.importance, s.min_proficiency.value if s.min_proficiency else None,
                     s.is_mandatory) for s in opp.skills)
    opp.skills.clear()
    db.flush()
    seen: set[uuid.UUID] = set()
    for s in data.skills:
        if s.skill_id:
            skill = db.get(Skill, s.skill_id)
            if not skill:
                raise BadRequest("Unknown skill id", details=str(s.skill_id))
        else:
            skill, _ = resolve_or_create(db, s.name or "", source="provider")
        if skill.id in seen:
            raise BadRequest(f"{skill.name} is listed more than once (aliases resolve to the same skill)")
        seen.add(skill.id)
        opp.skills.append(OpportunitySkill(skill_id=skill.id, skill=skill, kind=s.kind, importance=s.importance,
                                           min_proficiency=s.min_proficiency, is_mandatory=s.is_mandatory,
                                           description=s.description, source=s.source))
    opp.questions.clear()
    db.flush()
    for i, q in enumerate(data.questions):
        qq = OpportunityQuestion(question=q.question, question_type=q.question_type, is_required=q.is_required, position=i)
        qq.options = [OpportunityQuestionOption(label=o, position=j) for j, o in enumerate(q.options)]
        opp.questions.append(qq)
    after = sorted((str(s.skill_id), s.kind.value, s.importance, s.min_proficiency.value if s.min_proficiency else None,
                    s.is_mandatory) for s in opp.skills)
    return before != after


def refresh_search_vector(db: Session, opp_id: uuid.UUID) -> None:
    db.execute(text("""
        UPDATE opportunities o SET search_vector =
            setweight(to_tsvector('simple', coalesce(o.title,'')), 'A') ||
            setweight(to_tsvector('simple', coalesce(org.name,'')), 'B') ||
            setweight(to_tsvector('simple', coalesce((SELECT string_agg(s.name, ' ') FROM opportunity_skills os
                      JOIN skills s ON s.id = os.skill_id WHERE os.opportunity_id = o.id), '')), 'A') ||
            setweight(to_tsvector('simple', coalesce(o.short_description,'') || ' ' || coalesce(o.location,'') || ' ' ||
                      coalesce(o.city,'') || ' ' || coalesce(o.country,'')), 'B') ||
            setweight(to_tsvector('simple', coalesce(o.description,'') || ' ' || coalesce(o.requirements,'')), 'C')
        FROM organizations org WHERE org.id = o.organization_id AND o.id = :id
    """), {"id": opp_id})


def validate_publishable(opp: Opportunity) -> None:
    problems = []
    if opp.organization.verification_status != OrgVerificationStatus.VERIFIED:
        raise AppError(403, "organization_not_verified",
                       "Only verified organizations can publish opportunities. You can keep this as a draft.")
    if not any(s.kind.value == "required" for s in opp.skills):
        problems.append("Add at least one required skill")
    if opp.application_deadline and opp.application_deadline <= now():
        problems.append("Application deadline must be in the future")
    if len(opp.description or "") < 30:
        problems.append("Description is too short")
    if problems:
        raise BadRequest("This opportunity is not ready to publish", "not_publishable", problems)


def publish(db: Session, opp: Opportunity, actor_id: uuid.UUID) -> None:
    validate_publishable(opp)
    if setting(db, "opportunity_moderation_required", False):
        opp.status = ST.PENDING_REVIEW
        return
    mark_published(db, opp, actor_id)


def mark_published(db: Session, opp: Opportunity, actor_id: uuid.UUID | None) -> None:
    opp.status = ST.PUBLISHED
    opp.published_at = opp.published_at or now()
    opp.closed_at = None
    refresh_search_vector(db, opp.id)
    defer(db, "app.tasks.jobs.opportunity_published", str(opp.id))


def can_apply(opp: Opportunity) -> tuple[bool, str | None]:
    if opp.deleted_at or opp.status != ST.PUBLISHED:
        return False, "This opportunity is not accepting applications"
    if opp.application_deadline and opp.application_deadline <= now():
        return False, "The application deadline has passed"
    if opp.organization.verification_status != OrgVerificationStatus.VERIFIED:
        return False, "This organization is not currently verified"
    return True, None


def file_url(file_id: uuid.UUID | None) -> str | None:
    return f"/api/v1/uploads/{file_id}" if file_id else None


def org_summary(org) -> dict:
    return {"id": org.id, "name": org.name, "slug": org.slug, "is_verified": org.is_verified,
            "verification_status": org.verification_status.value, "logo_url": file_url(org.logo_file_id),
            "city": org.city, "country": org.country, "org_type": org.org_type.value}


def serialize(opp: Opportunity, *, full: bool = False, saved: bool | None = None, match: MatchingResult | None = None,
              private: bool = False) -> dict:
    d = {
        "id": opp.id, "title": opp.title, "opportunity_type": opp.opportunity_type.value,
        "category": {"id": opp.category.id, "name": opp.category.name} if opp.category else None,
        "short_description": opp.short_description, "organization": org_summary(opp.organization),
        "compensation": opp.compensation.value, "compensation_min": opp.compensation_min,
        "compensation_max": opp.compensation_max, "currency": opp.currency,
        "pay_frequency": opp.pay_frequency.value if opp.pay_frequency else None,
        "duration": opp.duration, "duration_months": opp.duration_months,
        "work_arrangement": opp.work_arrangement.value, "location": opp.location, "city": opp.city, "country": opp.country,
        "experience_level": opp.experience_level.value, "min_education": opp.min_education.value if opp.min_education else None,
        "application_deadline": opp.application_deadline, "published_at": opp.published_at, "status": opp.status.value,
        "vacancies": opp.vacancies, "banner_url": file_url(opp.banner_file_id),
        "skills": [{"skill_id": s.skill_id, "name": s.skill.name, "kind": s.kind.value, "importance": s.importance,
                    "min_proficiency": s.min_proficiency.value if s.min_proficiency else None,
                    "is_mandatory": s.is_mandatory, "description": s.description} for s in opp.skills],
        "accepting_applications": can_apply(opp)[0],
    }
    if saved is not None:
        d["saved"] = saved
    if match is not None:
        d["match"] = {"score": match.total_score, "is_eligible": match.is_eligible,
                      "matched": [m["skill"] for m in match.matched_skills],
                      "missing": [m["skill"] for m in match.missing_skills]}
    if full:
        d.update({
            "description": opp.description, "responsibilities": opp.responsibilities, "requirements": opp.requirements,
            "preferred_education": opp.preferred_education.value if opp.preferred_education else None,
            "education_mandatory": opp.education_mandatory, "required_degree_field": opp.required_degree_field,
            "mandatory_certifications": opp.mandatory_certifications,
            "work_authorization_country": opp.work_authorization_country,
            "onsite_availability_required": opp.onsite_availability_required, "working_hours": opp.working_hours,
            "start_date": opp.start_date, "application_instructions": opp.application_instructions,
            "source_url": opp.source_url, "source_published_at": opp.source_published_at,
            "contact_person": opp.contact_person, "image_urls": [file_url(i) for i in (opp.image_file_ids or [])],
            "image_file_ids": opp.image_file_ids or [],
            "questions": [{"id": q.id, "question": q.question, "question_type": q.question_type,
                           "is_required": q.is_required, "options": [o.label for o in q.options]} for q in opp.questions],
            "view_count": opp.view_count if private else None,
            "category_id": opp.category_id,
        })
        if private:
            d.update({"contact_email": opp.contact_email, "moderation_note": opp.moderation_note,
                      "requirements_version": opp.requirements_version, "created_at": opp.created_at,
                      "updated_at": opp.updated_at, "banner_file_id": opp.banner_file_id})
    return d


def saved_ids(db: Session, user_id: uuid.UUID | None, opp_ids: list[uuid.UUID]) -> set[uuid.UUID]:
    if not user_id or not opp_ids:
        return set()
    return set(db.scalars(select(SavedOpportunity.opportunity_id).where(SavedOpportunity.user_id == user_id,
                                                                        SavedOpportunity.opportunity_id.in_(opp_ids))))


def attachments(db: Session, opp_id: uuid.UUID) -> list[dict]:
    from app.models import OpportunityAttachment

    rows = db.execute(select(OpportunityAttachment, StoredFile).join(StoredFile, StoredFile.id == OpportunityAttachment.file_id)
                      .where(OpportunityAttachment.opportunity_id == opp_id)).all()
    return [{"id": a.id, "title": a.title, "file_name": f.original_name, "url": file_url(f.id), "size_bytes": f.size_bytes}
            for a, f in rows]
