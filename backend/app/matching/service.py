"""DB-facing matching orchestration: builds engine inputs, stores results idempotently, triggers notifications."""
from __future__ import annotations

import hashlib
import logging
import uuid
from datetime import date, datetime, timezone

import numpy as np
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.matching import semantic
from app.matching.engine import (
    ALGORITHM_VERSION,
    Config,
    MatchOutput,
    OpportunityIn,
    RequirementIn,
    StudentIn,
    StudentSkillIn,
    compute_match,
    snapshot,
)
from app.models import (
    MatchingConfiguration,
    MatchingResult,
    MatchingSkillDetail,
    MatchNotificationHistory,
    Opportunity,
    OpportunityEmbedding,
    ProfileVisibilitySetting,
    RelatedSkill,
    Skill,
    StudentCertification,
    StudentEducation,
    StudentEmbedding,
    StudentExperience,
    StudentPreference,
    StudentProfile,
    StudentProject,
    User,
    UserSkill,
)
from app.models.enums import (
    EDUCATION_RANK,
    EXPERIENCE_MIN_YEARS,
    OPPORTUNITY_GROUP,
    PROFICIENCY_RANK,
    AccountStatus,
    OpportunityStatus,
)

log = logging.getLogger("skillbridge.matching")


def now() -> datetime:
    return datetime.now(timezone.utc)


# ------------------------------------------------------------------ configuration
def active_config(db: Session) -> MatchingConfiguration:
    cfg = db.scalar(select(MatchingConfiguration).where(MatchingConfiguration.is_active.is_(True))
                    .order_by(MatchingConfiguration.created_at.desc()).limit(1))
    if not cfg:
        cfg = MatchingConfiguration(is_active=True)
        db.add(cfg)
        db.flush()
    return cfg


def engine_config(cfg: MatchingConfiguration) -> Config:
    return Config(
        required_weight=cfg.required_weight, preferred_weight=cfg.preferred_weight,
        proficiency_weight=cfg.proficiency_weight, education_weight=cfg.education_weight,
        preference_weight=cfg.preference_weight, related_credit=cfg.related_credit,
        semantic_credit=cfg.semantic_credit, semantic_threshold=cfg.semantic_threshold,
    )


# ------------------------------------------------------------------ inputs
def _years_between(start: date, end: date | None) -> float:
    end = end or date.today()
    return max(0.0, (end - start).days / 365.25)


def build_student_input(db: Session, user_id: uuid.UUID) -> StudentIn:
    skills = db.scalars(select(UserSkill).where(UserSkill.user_id == user_id)).all()
    evidence: set[uuid.UUID] = set()
    for row in db.execute(select(StudentProject.skill_ids).where(StudentProject.user_id == user_id)):
        evidence.update(row[0] or [])
    for row in db.execute(select(StudentCertification.skill_ids).where(StudentCertification.user_id == user_id)):
        evidence.update(row[0] or [])
    exps = db.scalars(select(StudentExperience).where(StudentExperience.user_id == user_id)).all()
    for e in exps:
        evidence.update(e.skill_ids or [])
    edu = db.scalars(select(StudentEducation).where(StudentEducation.user_id == user_id)).all()
    profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user_id))
    prefs = db.scalar(select(StudentPreference).where(StudentPreference.user_id == user_id))
    certs = db.scalars(select(StudentCertification.name).where(StudentCertification.user_id == user_id)).all()
    user = db.get(User, user_id)
    ranks = [EDUCATION_RANK[e.level] for e in edu]
    if profile and profile.highest_education:
        ranks.append(EDUCATION_RANK[profile.highest_education])
    return StudentIn(
        user_id=str(user_id),
        skills=sorted(
            [
                StudentSkillIn(
                    skill_id=str(s.skill_id), name=s.skill.name, proficiency=PROFICIENCY_RANK[s.proficiency],
                    entered_name=s.entered_name, evidenced=s.skill_id in evidence, years=s.years_experience,
                )
                for s in skills
            ],
            key=lambda x: x.skill_id,
        ),
        education_rank=max(ranks) if ranks else None,
        education_fields=sorted({x for e in edu for x in (e.major, e.degree, e.faculty) if x}),
        years_experience=round(sum(_years_between(e.start_date, e.end_date) for e in exps), 2),
        has_experience_data=bool(exps),
        certifications=sorted(certs),
        preferred_types=sorted(prefs.opportunity_types or []) if prefs else [],
        preferred_arrangements=sorted(prefs.work_arrangements or []) if prefs else [],
        preferred_locations=sorted(prefs.preferred_locations or []) if prefs else [],
        willing_to_relocate=bool(prefs and prefs.willing_to_relocate),
        country=(profile.country if profile and profile.country else (user.country if user else None)),
        city=(profile.city if profile and profile.city else (user.location if user else None)),
        work_authorization_countries=sorted(profile.work_authorization_countries or []) if profile else [],
    )


def build_opportunity_input(opp: Opportunity) -> OpportunityIn:
    return OpportunityIn(
        opportunity_id=str(opp.id),
        opportunity_type=opp.opportunity_type.value,
        requirements=sorted(
            [
                RequirementIn(
                    skill_id=str(r.skill_id), name=r.skill.name, kind=r.kind.value, importance=r.importance,
                    min_proficiency=PROFICIENCY_RANK[r.min_proficiency] if r.min_proficiency else None,
                    mandatory=r.is_mandatory,
                )
                for r in opp.skills
            ],
            key=lambda r: r.skill_id,
        ),
        min_education_rank=EDUCATION_RANK[opp.min_education] if opp.min_education else None,
        preferred_education_rank=EDUCATION_RANK[opp.preferred_education] if opp.preferred_education else None,
        education_mandatory=opp.education_mandatory,
        required_degree_field=opp.required_degree_field,
        min_experience_years=EXPERIENCE_MIN_YEARS[opp.experience_level],
        mandatory_certifications=list(opp.mandatory_certifications or []),
        work_authorization_country=opp.work_authorization_country,
        onsite_required=opp.onsite_availability_required,
        work_arrangement=opp.work_arrangement.value,
        country=opp.country,
        city=opp.city,
    )


def relation_map(db: Session, req_ids: list[str]) -> dict[str, dict[str, float]]:
    """For each requirement skill, which other skills provide partial (related) evidence, and how strongly."""
    if not req_ids:
        return {}
    ids = [uuid.UUID(x) for x in req_ids]
    out: dict[str, dict[str, float]] = {}
    rows = db.execute(select(RelatedSkill.skill_id, RelatedSkill.related_skill_id, RelatedSkill.strength, RelatedSkill.relation_type)
                      .where(or_(RelatedSkill.skill_id.in_(ids), RelatedSkill.related_skill_id.in_(ids)))).all()
    for a, b, strength, rtype in rows:
        if rtype == "prerequisite":
            continue  # "A is a prerequisite of B" is learning guidance, not evidence
        # relations are symmetric evidence for matching purposes
        for req, other in ((a, b), (b, a)):
            if str(req) in req_ids:
                d = out.setdefault(str(req), {})
                d[str(other)] = max(d.get(str(other), 0.0), float(strength))
    return out


def _skill_vectors(db: Session, provider, skill_ids: set[str]) -> dict[str, np.ndarray]:
    if not skill_ids:
        return {}
    rows = db.scalars(select(Skill).where(Skill.id.in_([uuid.UUID(s) for s in skill_ids]))).all()
    missing = [s for s in rows if s.embedding is None or s.embedding_model != provider.model_name]
    if missing:
        vecs = provider.encode([f"{s.name}. {s.description or ''}".strip() for s in missing])
        for s, v in zip(missing, vecs):
            s.embedding, s.embedding_model = v.tolist(), provider.model_name
        db.flush()
    return {str(s.id): np.asarray(s.embedding, dtype=np.float32) for s in rows if s.embedding is not None}


def semantic_map(db: Session, student: StudentIn, opp: OpportunityIn) -> dict[str, dict[str, float]]:
    """Cosine similarity between unmatched requirement skills and the student's skills (empty if model unavailable)."""
    provider = semantic.get_provider()
    if provider is None:
        return {}
    have = {s.skill_id for s in student.skills}
    reqs = [r.skill_id for r in opp.requirements if r.skill_id not in have]
    if not reqs or not have:
        return {}
    try:
        vecs = _skill_vectors(db, provider, set(reqs) | have)
    except Exception:
        log.exception("semantic similarity failed; continuing without it")
        return {}
    r_ids = [r for r in reqs if r in vecs]
    s_ids = [s for s in sorted(have) if s in vecs]
    if not r_ids or not s_ids:
        return {}
    sims = semantic.cosine_matrix(np.stack([vecs[r] for r in r_ids]), np.stack([vecs[s] for s in s_ids]))
    out: dict[str, dict[str, float]] = {}
    for i, r in enumerate(r_ids):
        for j, s in enumerate(s_ids):
            v = float(round(sims[i, j], 4))
            if v >= 0.5:  # store only meaningful similarities; threshold applied by the engine
                out.setdefault(r, {})[s] = v
    return out


# ------------------------------------------------------------------ compute + store
def compute_for(db: Session, student_id: uuid.UUID, opp: Opportunity, cfg: MatchingConfiguration | None = None,
                student_in: StudentIn | None = None) -> tuple[MatchingResult, bool]:
    """Compute and upsert the match. Returns (result, changed). Idempotent: same inputs -> no rewrite."""
    cfg = cfg or active_config(db)
    sin = student_in or build_student_input(db, student_id)
    oin = build_opportunity_input(opp)
    rel = relation_map(db, [r.skill_id for r in oin.requirements])
    sem = semantic_map(db, sin, oin)
    conf = engine_config(cfg)
    out = compute_match(sin, oin, conf, rel, sem)
    existing = db.scalar(select(MatchingResult).where(MatchingResult.student_id == student_id,
                                                      MatchingResult.opportunity_id == opp.id))
    if existing and existing.input_hash == out.input_hash and existing.algorithm_version == out.algorithm_version:
        return existing, False
    snap = snapshot(sin, oin, conf, rel, sem)
    if existing is None:
        existing = MatchingResult(student_id=student_id, opportunity_id=opp.id)
        db.add(existing)
    _apply(existing, out, snap, cfg)
    db.flush()
    db.execute(delete(MatchingSkillDetail).where(MatchingSkillDetail.matching_result_id == existing.id))
    for d in out.details:
        db.add(MatchingSkillDetail(
            matching_result_id=existing.id, requirement_skill_id=uuid.UUID(d.requirement_skill_id),
            requirement_skill_name=d.requirement_skill_name, requirement_kind=d.requirement_kind,
            match_type=d.match_type, matched_student_skill=d.matched_student_skill, credit=d.credit,
            similarity=d.similarity, proficiency_met=d.proficiency_met, evidence=d.evidence, note=d.note,
        ))
    db.flush()
    db.expire(existing, ["details"])
    return existing, True


def _apply(r: MatchingResult, out: MatchOutput, snap: dict, cfg: MatchingConfiguration) -> None:
    r.total_score = out.total_score
    r.required_score = out.required_score
    r.preferred_score = out.preferred_score
    r.proficiency_score = out.proficiency_score
    r.education_score = out.education_score
    r.preference_score = out.preference_score
    r.applied_weights = out.applied_weights
    r.matched_skills = out.matched_skills
    r.partial_matches = out.partial_matches
    r.missing_skills = out.missing_skills
    r.additional_skills = out.additional_skills
    r.is_eligible = out.is_eligible
    r.eligibility_issues = [i.__dict__ for i in out.eligibility_issues]
    r.explanation = out.explanation
    r.algorithm_version = out.algorithm_version
    r.configuration_id = cfg.id
    r.semantic_used = out.semantic_used
    r.input_hash = out.input_hash
    r.input_snapshot = snap
    r.calculated_at = now()


def _eligible_students_query():
    return (
        select(User.id)
        .join(StudentProfile, StudentProfile.user_id == User.id)
        .where(User.status == AccountStatus.ACTIVE, User.deleted_at.is_(None))
    )


def candidate_students(db: Session, opp: Opportunity, limit_semantic: int = 500) -> list[uuid.UUID]:
    """Students sharing any required/preferred or related skill, plus nearest neighbours by embedding (pgvector)."""
    req_ids = [r.skill_id for r in opp.skills]
    if not req_ids:
        return []
    related = db.execute(select(RelatedSkill.related_skill_id).where(RelatedSkill.skill_id.in_(req_ids))).scalars().all()
    related += db.execute(select(RelatedSkill.skill_id).where(RelatedSkill.related_skill_id.in_(req_ids))).scalars().all()
    ids = set(req_ids) | set(related)
    q = _eligible_students_query().where(User.id.in_(select(UserSkill.user_id).where(UserSkill.skill_id.in_(ids))))
    students = set(db.scalars(q).all())
    emb = db.scalar(select(OpportunityEmbedding).where(OpportunityEmbedding.opportunity_id == opp.id,
                                                       OpportunityEmbedding.kind == "required_skills"))
    if emb is not None:
        nn = db.scalars(
            select(StudentEmbedding.user_id).where(StudentEmbedding.kind == "skills")
            .order_by(StudentEmbedding.embedding.cosine_distance(emb.embedding)).limit(limit_semantic)
        ).all()
        students.update(set(db.scalars(_eligible_students_query().where(User.id.in_(nn))).all()))
    return sorted(students)


def match_opportunity(db: Session, opp_id: uuid.UUID, notify_students: bool = True) -> dict:
    opp = db.get(Opportunity, opp_id)
    if not opp or opp.status != OpportunityStatus.PUBLISHED:
        return {"skipped": True}
    cfg = active_config(db)
    computed = changed = notified = 0
    for sid in candidate_students(db, opp):
        result, ch = compute_for(db, sid, opp, cfg)
        computed += 1
        changed += int(ch)
        if notify_students:
            notified += int(maybe_notify(db, result, opp, cfg))
        db.commit()
    return {"computed": computed, "changed": changed, "notified": notified}


def match_student(db: Session, student_id: uuid.UUID, notify_student: bool = True) -> dict:
    cfg = active_config(db)
    sin = build_student_input(db, student_id)
    opps = db.scalars(select(Opportunity).where(Opportunity.status == OpportunityStatus.PUBLISHED,
                                                Opportunity.deleted_at.is_(None))).all()
    computed = changed = 0
    results: list[tuple[MatchingResult, Opportunity]] = []
    for o in opps:
        if not o.skills:
            continue
        r, ch = compute_for(db, student_id, o, cfg, sin)
        results.append((r, o))
        computed += 1
        changed += int(ch)
    notified = 0
    if notify_student:
        try:
            with db.begin_nested():
                notified = notify_student_matches(db, student_id, results)
        except Exception:  # scores are already stored; a notification problem must not lose them
            log.exception("match notification failed for student %s", student_id)
    db.commit()
    return {"computed": computed, "changed": changed, "notified": notified}


def recompute_all(db: Session) -> dict:
    total = 0
    for oid in db.scalars(select(Opportunity.id).where(Opportunity.status == OpportunityStatus.PUBLISHED)).all():
        total += match_opportunity(db, oid, notify_students=False).get("computed", 0)
    return {"computed": total}


# ------------------------------------------------------------------ notifications
def match_version(opp: Opportunity) -> str:
    return f"{ALGORITHM_VERSION}:req{opp.requirements_version}"


def _alert_wanted(db: Session, result: MatchingResult, opp: Opportunity, cfg: MatchingConfiguration, prefs) -> bool:
    """Eligible, above both thresholds, type alerts on, and not already notified for this version of the listing."""
    if not result.is_eligible:
        return False
    threshold = max(cfg.notify_min_score, prefs.min_match_score)
    if not prefs.match_alerts_enabled or result.total_score < threshold:
        return False
    t = opp.opportunity_type
    if (t in OPPORTUNITY_GROUP["internship"] and not prefs.internship_alerts) or (
        t in OPPORTUNITY_GROUP["job"] and not prefs.job_alerts) or (
        t in OPPORTUNITY_GROUP["project"] and not prefs.project_alerts):
        return False
    return not db.scalar(select(MatchNotificationHistory.id).where(
        MatchNotificationHistory.student_id == result.student_id, MatchNotificationHistory.opportunity_id == opp.id,
        MatchNotificationHistory.match_version == match_version(opp), MatchNotificationHistory.channel == "in_app"))


def _email_cap_reached(db: Session, student_id: uuid.UUID) -> bool:
    """Admin setting: at most N instant match emails per student per day; further matches still appear in the app."""
    from datetime import timedelta

    from app.services.opportunities import setting

    cap = int(setting(db, "max_daily_match_emails", 20))
    sent_today = db.scalar(select(func.count()).select_from(MatchNotificationHistory).where(
        MatchNotificationHistory.student_id == student_id, MatchNotificationHistory.channel == "email",
        MatchNotificationHistory.created_at >= now() - timedelta(days=1))) or 0
    return sent_today >= cap


def maybe_notify(db: Session, result: MatchingResult, opp: Opportunity, cfg: MatchingConfiguration) -> bool:
    from app.services.notifications import get_prefs, notify

    prefs = get_prefs(db, result.student_id)
    if not _alert_wanted(db, result, opp, cfg, prefs):
        return False
    version = match_version(opp)
    exists = db.scalar(select(MatchNotificationHistory.id).where(
        MatchNotificationHistory.student_id == result.student_id, MatchNotificationHistory.opportunity_id == opp.id,
        MatchNotificationHistory.match_version == version, MatchNotificationHistory.channel == "in_app"))
    if exists:
        return False
    user = db.get(User, result.student_id)
    matched = ", ".join(m["skill"] for m in result.matched_skills[:6])
    missing = ", ".join(m["skill"] for m in result.missing_skills[:6])
    instant = prefs.frequency == "instant"
    if instant and prefs.email_enabled and _email_cap_reached(db, result.student_id):
        instant = False
    n = notify(
        db, user, category="match", title=f"New match: {opp.title} ({result.total_score:.0f}%)",
        body=f"{opp.organization.name} published an opportunity that matches your skills. Matched: {matched or 'none'}.",
        link=f"/student/recommendations/{opp.id}", dedupe_key=f"match:{result.student_id}:{opp.id}:{version}",
        email_template="new_match" if instant else None,
        email_context={"title": opp.title, "org": opp.organization.name, "score": f"{result.total_score:.0f}",
                       "matched": matched, "missing": missing, "opp_id": str(opp.id)},
        pref_field="match_alerts_enabled",
    )
    db.add(MatchNotificationHistory(student_id=result.student_id, opportunity_id=opp.id, match_version=version,
                                    channel="in_app", score=result.total_score))
    if instant and prefs.email_enabled:
        from app.models import EmailLog

        log_id = db.scalar(select(EmailLog.id).where(EmailLog.dedupe_key == f"email:match:{result.student_id}:{opp.id}:{version}"))
        db.add(MatchNotificationHistory(student_id=result.student_id, opportunity_id=opp.id, match_version=version,
                                        channel="email", score=result.total_score, email_log_id=log_id))
    return n is not None


SUMMARY_TOP = 5


def notify_student_matches(db: Session, student_id: uuid.UUID, results: list[tuple[MatchingResult, Opportunity]]) -> int:
    """One summary notification (and, with instant email alerts on, one email) for matches found from the student's side.

    Runs after the student's profile, skills or approved CV skills change, so a student who joins after opportunities
    were published is told about them. Each opportunity is recorded in the match history, so neither this nor a later
    publication of the same listing version notifies twice. Returns the number of opportunities announced.
    """
    from app.services.notifications import get_prefs, notify

    prefs = get_prefs(db, student_id)
    cfg = active_config(db)
    fresh = [(r, o) for r, o in results if _alert_wanted(db, r, o, cfg, prefs)]
    if not fresh:
        return 0
    fresh.sort(key=lambda x: (-x[0].total_score, x[1].title))
    user = db.get(User, student_id)
    top = fresh[:SUMMARY_TOP]
    count = len(fresh)
    email = prefs.frequency == "instant" and prefs.email_enabled and not _email_cap_reached(db, student_id)
    ids = "|".join(sorted(f"{o.id}:{match_version(o)}" for _, o in fresh))
    key = "matches:" + hashlib.sha256(f"{student_id}|{ids}".encode()).hexdigest()[:40]
    best_r, best_o = top[0]
    title = (f"New match: {best_o.title} ({best_r.total_score:.0f}%)" if count == 1
             else f"{count} opportunities match your profile")
    body = ("Based on the skills in your profile and CV. Top matches: "
            + "; ".join(f"{o.title} at {o.organization.name} ({r.total_score:.0f}%)" for r, o in top[:3]) + ".")
    notify(
        db, user, category="match", title=title[:200], body=body,
        link=f"/student/recommendations/{best_o.id}" if count == 1 else "/student/recommendations",
        dedupe_key=key, email_template="new_matches" if email else None,
        email_context={"name": user.full_name, "count": count, "more": max(0, count - SUMMARY_TOP),
                       "matches": [{"title": o.title, "org": o.organization.name, "score": f"{r.total_score:.0f}"}
                                   for r, o in top]},
        pref_field="match_alerts_enabled",
        data={"opportunity_ids": [str(o.id) for _, o in fresh]},
    )
    from app.models import EmailLog

    log_id = db.scalar(select(EmailLog.id).where(EmailLog.dedupe_key == f"email:{key}")) if email else None
    for r, o in fresh:
        v = match_version(o)
        db.add(MatchNotificationHistory(student_id=student_id, opportunity_id=o.id, match_version=v,
                                        channel="in_app", score=r.total_score))
        if log_id:
            db.add(MatchNotificationHistory(student_id=student_id, opportunity_id=o.id, match_version=v,
                                            channel="email", score=r.total_score, email_log_id=log_id))
    return count


# ------------------------------------------------------------------ embeddings
def _hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _upsert_embedding(db: Session, model, key: dict, text: str, provider) -> None:
    if not text.strip():
        return
    h = _hash(text)
    row = db.scalar(select(model).filter_by(**key))
    if row and row.source_hash == h and row.model_name == provider.model_name:
        return
    vec = provider.encode([text])[0].tolist()
    if row is None:
        row = model(**key)
        db.add(row)
    row.embedding, row.source_hash, row.model_name = vec, h, provider.model_name


def embed_student(db: Session, user_id: uuid.UUID) -> bool:
    provider = semantic.get_provider()
    if provider is None:
        return False
    skills = db.scalars(select(UserSkill).where(UserSkill.user_id == user_id)).all()
    projects = db.scalars(select(StudentProject).where(StudentProject.user_id == user_id)).all()
    profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user_id))
    skills_text = ", ".join(sorted(s.skill.name for s in skills))
    proj_text = "\n".join(f"{p.title}: {p.description} ({', '.join(p.technologies or [])})" for p in projects)
    prof_text = " ".join(x for x in [profile.headline if profile else "", profile.about if profile else "", skills_text] if x)
    _upsert_embedding(db, StudentEmbedding, {"user_id": user_id, "kind": "skills"}, skills_text, provider)
    _upsert_embedding(db, StudentEmbedding, {"user_id": user_id, "kind": "projects"}, proj_text, provider)
    _upsert_embedding(db, StudentEmbedding, {"user_id": user_id, "kind": "profile"}, prof_text, provider)
    db.commit()
    return True


def embed_opportunity(db: Session, opp_id: uuid.UUID) -> bool:
    provider = semantic.get_provider()
    opp = db.get(Opportunity, opp_id)
    if provider is None or opp is None:
        return False
    req = ", ".join(sorted(r.skill.name for r in opp.skills if r.kind.value == "required"))
    pref = ", ".join(sorted(r.skill.name for r in opp.skills if r.kind.value == "preferred"))
    desc = f"{opp.title}. {opp.short_description}. {opp.description}. {opp.requirements or ''}"
    _upsert_embedding(db, OpportunityEmbedding, {"opportunity_id": opp.id, "kind": "description"}, desc, provider)
    _upsert_embedding(db, OpportunityEmbedding, {"opportunity_id": opp.id, "kind": "required_skills"}, req, provider)
    _upsert_embedding(db, OpportunityEmbedding, {"opportunity_id": opp.id, "kind": "preferred_skills"}, pref, provider)
    db.commit()
    return True


def similar_opportunities(db: Session, opp: Opportunity, limit: int = 6) -> list[Opportunity]:
    base = select(Opportunity).where(Opportunity.status == OpportunityStatus.PUBLISHED, Opportunity.id != opp.id,
                                     Opportunity.deleted_at.is_(None))
    emb = db.scalar(select(OpportunityEmbedding).where(OpportunityEmbedding.opportunity_id == opp.id,
                                                       OpportunityEmbedding.kind == "description"))
    if emb is not None:
        sub = select(OpportunityEmbedding.opportunity_id, OpportunityEmbedding.embedding.cosine_distance(emb.embedding).label("d")) \
            .where(OpportunityEmbedding.kind == "description").subquery()
        rows = db.scalars(base.join(sub, sub.c.opportunity_id == Opportunity.id).order_by(sub.c.d).limit(limit)).all()
        if rows:
            return list(rows)
    skill_ids = [s.skill_id for s in opp.skills]
    if not skill_ids:
        return list(db.scalars(base.where(Opportunity.opportunity_type == opp.opportunity_type)
                               .order_by(Opportunity.published_at.desc()).limit(limit)))
    from app.models import OpportunitySkill

    overlap = select(OpportunitySkill.opportunity_id, func.count().label("n")).where(
        OpportunitySkill.skill_id.in_(skill_ids)).group_by(OpportunitySkill.opportunity_id).subquery()
    return list(db.scalars(base.join(overlap, overlap.c.opportunity_id == Opportunity.id)
                           .order_by(overlap.c.n.desc(), Opportunity.published_at.desc()).limit(limit)))


def visible_to_org(db: Session, student_id: uuid.UUID, org_verified: bool, has_applied: bool) -> bool:
    vis = db.scalar(select(ProfileVisibilitySetting).where(ProfileVisibilitySetting.user_id == student_id))
    if has_applied:
        return True
    if vis is None:
        return org_verified
    if vis.visibility.value == "public":
        return True
    if vis.visibility.value == "verified_orgs":
        return org_verified and vis.searchable_by_providers
    return False
