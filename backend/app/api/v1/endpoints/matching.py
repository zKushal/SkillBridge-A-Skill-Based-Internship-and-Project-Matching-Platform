"""Recommendations, match explanations, matching candidates, skill gap, roadmap and project ideas."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.ai import guidance, llm
from app.api.deps import DB, OrgCtx, PageParams, StudentUser, VerifiedOrgCtx
from app.core.errors import BadRequest, NotFound
from app.matching import semantic
from app.matching.engine import replay
from app.matching.service import compute_for, match_student
from app.models import (
    Application,
    MatchingResult,
    Opportunity,
    OrganizationMember,
    ProfileVisibilitySetting,
    ProjectIdea,
    SavedProjectIdea,
    StudentProfile,
    User,
    UserSkill,
)
from app.models.enums import Difficulty, OpportunityStatus, Visibility
from app.schemas.common import Message
from app.services import opportunities as opp_svc
from app.services.profile_view import can_org_view, student_profile_for_org
from app.api.v1.endpoints.applications import _match_dict

router = APIRouter(tags=["matching"])


# ------------------------------------------------------------------ student recommendations
@router.get("/recommendations")
def recommendations(user: StudentUser, db: DB, page: PageParams, min_score: float = Query(0, ge=0, le=100),
                    eligible_only: bool = False, type: str | None = None):
    stmt = (select(MatchingResult, Opportunity).join(Opportunity, Opportunity.id == MatchingResult.opportunity_id)
            .where(MatchingResult.student_id == user.id, Opportunity.status == OpportunityStatus.PUBLISHED,
                   Opportunity.deleted_at.is_(None), MatchingResult.total_score >= min_score))
    if eligible_only:
        stmt = stmt.where(MatchingResult.is_eligible.is_(True))
    if type:
        stmt = stmt.where(Opportunity.opportunity_type == type)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.execute(stmt.order_by(MatchingResult.is_eligible.desc(), MatchingResult.total_score.desc())
                      .offset(page.offset).limit(page.page_size)).all()
    saved = opp_svc.saved_ids(db, user.id, [o.id for _, o in rows])
    items = []
    for m, o in rows:
        d = opp_svc.serialize(o, saved=o.id in saved, match=m)
        d["match"].update({"partial": [p["skill"] for p in m.partial_matches], "calculated_at": m.calculated_at})
        items.append(d)
    return {"items": items, "total": total, "page": page.page, "page_size": page.page_size,
            "notice": "Compatibility scores are advisory and based on your profile. They do not guarantee selection."}


@router.post("/recommendations/refresh", response_model=dict)
def refresh(user: StudentUser, db: DB):
    """Recalculate the current student's matches now (also runs automatically in the background)."""
    return match_student(db, user.id)


@router.get("/matching/opportunities/{opp_id}")
def explanation(opp_id: uuid.UUID, user: StudentUser, db: DB):
    o = db.get(Opportunity, opp_id)
    if not o or o.deleted_at or o.status not in (OpportunityStatus.PUBLISHED, OpportunityStatus.CLOSED, OpportunityStatus.EXPIRED):
        raise NotFound("Opportunity")
    m, _ = compute_for(db, user.id, o)
    db.commit()
    d = _match_dict(m)
    d["details"] = [{"skill": x.requirement_skill_name, "kind": x.requirement_kind, "match_type": x.match_type,
                     "student_skill": x.matched_student_skill, "credit": x.credit, "similarity": x.similarity,
                     "proficiency_met": x.proficiency_met, "evidence": x.evidence, "note": x.note} for x in m.details]
    d["opportunity"] = opp_svc.serialize(o)
    d["reproducible"] = replay(m.input_snapshot).input_hash == m.input_hash
    d["notice"] = "This score is advisory. It summarises how your profile compares with the listed requirements and is not a hiring decision."
    return d


@router.get("/matching/status")
def model_status(user: StudentUser):
    return semantic.status()


# ------------------------------------------------------------------ provider: matching candidates & search
def _candidate(db, m: MatchingResult, u: User, org, applied: set) -> dict:
    p = db.scalar(select(StudentProfile).where(StudentProfile.user_id == u.id))
    return {"student_id": u.id, "full_name": u.full_name, "headline": p.headline if p else None,
            "city": p.city if p else None, "score": m.total_score, "is_eligible": m.is_eligible,
            "matched_skills": [x["skill"] for x in m.matched_skills], "missing_skills": [x["skill"] for x in m.missing_skills],
            "partial_matches": [x["skill"] for x in m.partial_matches], "has_applied": u.id in applied}


@router.get("/organizations/{org_id}/opportunities/{opp_id}/matching-candidates")
def matching_candidates(opp_id: uuid.UUID, ctx: VerifiedOrgCtx, db: DB, page: PageParams,
                        min_score: float = Query(40, ge=0, le=100), eligible_only: bool = False):
    o = db.get(Opportunity, opp_id)
    if not o or o.organization_id != ctx.org.id:
        raise NotFound("Opportunity")
    applied = set(db.scalars(select(Application.student_id).where(Application.opportunity_id == o.id)))
    stmt = (select(MatchingResult, User).join(User, User.id == MatchingResult.student_id)
            .outerjoin(ProfileVisibilitySetting, ProfileVisibilitySetting.user_id == User.id)
            .where(MatchingResult.opportunity_id == o.id, MatchingResult.total_score >= min_score))
    if eligible_only:
        stmt = stmt.where(MatchingResult.is_eligible.is_(True))
    rows = db.execute(stmt.order_by(MatchingResult.total_score.desc())).all()
    visible = [(m, u) for m, u in rows if can_org_view(db, u.id, ctx.org, u.id in applied)]
    total = len(visible)
    chunk = visible[page.offset: page.offset + page.page_size]
    return {"items": [_candidate(db, m, u, ctx.org, applied) for m, u in chunk], "total": total, "page": page.page,
            "page_size": page.page_size, "hidden_by_privacy": len(rows) - total,
            "notice": "Scores are advisory. Review each candidate's evidence; a high score does not establish suitability."}


@router.get("/organizations/{org_id}/candidates")
def search_candidates(ctx: VerifiedOrgCtx, db: DB, page: PageParams, skill: list[str] = Query(default_factory=list),
                      q: str | None = Query(None, max_length=100), location: str | None = None):
    """Search students who allow discovery by verified organizations (or are public)."""
    from app.matching.normalizer import get_index

    if not ctx.org.is_verified:
        raise BadRequest("Candidate search is available to verified organizations only", "organization_not_verified")
    stmt = (select(User, StudentProfile).join(StudentProfile, StudentProfile.user_id == User.id)
            .outerjoin(ProfileVisibilitySetting, ProfileVisibilitySetting.user_id == User.id)
            .where(User.status == "active",
                   (ProfileVisibilitySetting.visibility.is_(None)) |
                   (ProfileVisibilitySetting.visibility == Visibility.PUBLIC) |
                   ((ProfileVisibilitySetting.visibility == Visibility.VERIFIED_ORGS) & ProfileVisibilitySetting.searchable_by_providers)))
    idx = get_index(db)
    for s in skill:
        r = idx.resolve(s)
        sid = r.skill_id if r else uuid.uuid4()
        stmt = stmt.where(User.id.in_(select(UserSkill.user_id).where(UserSkill.skill_id == sid)))
    if q:
        stmt = stmt.where((User.full_name.ilike(f"%{q}%")) | (StudentProfile.headline.ilike(f"%{q}%")))
    if location:
        stmt = stmt.where((StudentProfile.city.ilike(f"%{location}%")) | (StudentProfile.country.ilike(f"%{location}%")))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.execute(stmt.order_by(User.created_at.desc()).offset(page.offset).limit(page.page_size)).all()
    items = []
    for u, p in rows:
        sk = db.scalars(select(UserSkill).where(UserSkill.user_id == u.id)).all()
        items.append({"student_id": u.id, "full_name": u.full_name, "headline": p.headline, "city": p.city,
                      "country": p.country, "skills": [{"name": s.skill.name, "proficiency": s.proficiency.value} for s in sk]})
    return {"items": items, "total": total, "page": page.page, "page_size": page.page_size}


@router.get("/organizations/{org_id}/candidates/{student_id}")
def candidate_profile(student_id: uuid.UUID, ctx: VerifiedOrgCtx, db: DB):
    applied = bool(db.scalar(select(Application.id).where(Application.student_id == student_id,
                                                          Application.organization_id == ctx.org.id)))
    prof = student_profile_for_org(db, student_id, ctx.org, applied)
    if prof is None:
        raise NotFound("Candidate")
    return prof


# ------------------------------------------------------------------ skill gap & roadmap
class GapIn(BaseModel):
    career_path: str | None = None
    opportunity_ids: list[uuid.UUID] = Field(default_factory=list, max_length=10)


@router.get("/skill-gap/career-paths")
def career_paths():
    return [{"key": k, "title": v["title"], "skills": v["required"] + v["preferred"]} for k, v in guidance.CAREER_PATHS.items()]


@router.post("/skill-gap")
def skill_gap(data: GapIn, user: StudentUser, db: DB):
    if not data.career_path and not data.opportunity_ids:
        raise BadRequest("Choose a career path or at least one opportunity")
    try:
        return guidance.skill_gap(db, user.id, career_path=data.career_path, opportunity_ids=data.opportunity_ids)
    except ValueError as e:
        raise BadRequest(str(e)) from None


@router.post("/skill-gap/roadmap")
def learning_roadmap(data: GapIn, user: StudentUser, db: DB):
    gap = skill_gap(data, user, db)
    return {"gap": gap, "roadmap": guidance.roadmap(db, user.id, gap)}


# ------------------------------------------------------------------ profile assistant
@router.get("/student-profiles/me/assistant")
def profile_assistant(user: StudentUser, db: DB):
    return {"suggestions": guidance.profile_suggestions(db, user.id),
            "note": "Suggestions only. Nothing changes on your profile until you edit and save it yourself."}


# ------------------------------------------------------------------ project ideas
class GenerateIn(BaseModel):
    skills: list[str] = Field(default_factory=list, max_length=20)
    domain: str | None = Field(default=None, max_length=50)
    difficulty: Difficulty | None = None
    career_objective: str | None = Field(default=None, max_length=100)
    technologies: list[str] = Field(default_factory=list, max_length=20)
    learning_goals: list[str] = Field(default_factory=list, max_length=20)
    use_llm: bool = False


def _idea(i: ProjectIdea, saved: SavedProjectIdea | None = None) -> dict:
    return {"id": i.id, "title": i.title, "problem_statement": i.problem_statement, "description": i.description,
            "domain": i.domain, "difficulty": i.difficulty.value, "technologies": i.technologies,
            "required_skills": i.required_skills, "objectives": i.objectives, "modules": i.modules,
            "development_steps": i.steps, "expected_outcome": i.expected_outcome, "skills_learned": i.skills_learned,
            "career_objectives": i.career_objectives, "source": i.source,
            "saved": saved is not None, "saved_status": saved.status if saved else None,
            "student_project_id": saved.student_project_id if saved else None}


@router.get("/project-ideas")
def list_ideas(db: DB, page: PageParams, q: str | None = None, domain: str | None = None,
               difficulty: Difficulty | None = None):
    stmt = select(ProjectIdea).where(ProjectIdea.is_published.is_(True), ProjectIdea.generated_for.is_(None))
    if q:
        stmt = stmt.where(ProjectIdea.title.ilike(f"%{q}%") | ProjectIdea.description.ilike(f"%{q}%"))
    if domain:
        stmt = stmt.where(ProjectIdea.domain == domain)
    if difficulty:
        stmt = stmt.where(ProjectIdea.difficulty == difficulty)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(ProjectIdea.title).offset(page.offset).limit(page.page_size)).all()
    return {"items": [_idea(i) for i in rows], "total": total, "page": page.page, "page_size": page.page_size}


@router.post("/project-ideas/generate")
def generate(data: GenerateIn, user: StudentUser, db: DB):
    result = guidance.generate_project_ideas(
        db, user.id, skills=data.skills, domain=data.domain, difficulty=data.difficulty.value if data.difficulty else None,
        career_objective=data.career_objective, technologies=data.technologies, learning_goals=data.learning_goals)
    result["llm_used"] = False
    if data.use_llm and llm.available():
        out = llm.complete_json(
            "You generate realistic student software project ideas. Reply with JSON {\"ideas\": [...]} where each idea has "
            "title, problem_statement, description, technologies, required_skills, difficulty (beginner|intermediate|advanced), "
            "objectives, modules, steps, expected_outcome, skills_learned.",
            f"Skills: {data.skills}. Domain: {data.domain}. Difficulty: {data.difficulty}. Career goal: {data.career_objective}. "
            f"Technologies: {data.technologies}. Learning goals: {data.learning_goals}. Give 3 ideas.")
        for raw in (out or {}).get("ideas", [])[:3]:
            try:
                idea = ProjectIdea(
                    title=str(raw["title"])[:200], problem_statement=str(raw["problem_statement"]), description=str(raw["description"]),
                    domain=(data.domain or "software")[:80], difficulty=Difficulty(raw.get("difficulty", "intermediate")),
                    technologies=[str(x)[:120] for x in raw.get("technologies", [])][:12],
                    required_skills=[str(x)[:120] for x in raw.get("required_skills", [])][:12],
                    objectives=[str(x) for x in raw.get("objectives", [])][:8], modules=[str(x) for x in raw.get("modules", [])][:10],
                    steps=[str(x) for x in raw.get("steps", [])][:12], expected_outcome=str(raw.get("expected_outcome", "")),
                    skills_learned=[str(x)[:120] for x in raw.get("skills_learned", [])][:12], source="llm",
                    generated_for=user.id, is_published=False)
                db.add(idea)
                db.flush()
                result["levels"].setdefault(idea.difficulty.value, []).insert(0, {**_idea(idea), "personalization": {"llm": True}})
                result["llm_used"] = True
            except Exception:
                continue
        db.commit()
    return result


@router.get("/project-ideas/generated")
def generated_ideas_history(user: StudentUser, db: DB):
    rows = db.scalars(
        select(ProjectIdea)
        .where(ProjectIdea.generated_for == user.id)
        .order_by(ProjectIdea.created_at.desc())
        .limit(50)
    ).all()
    return [_idea(i) for i in rows]


@router.get("/project-ideas/saved")
def saved_ideas(user: StudentUser, db: DB):
    rows = db.execute(select(SavedProjectIdea, ProjectIdea).join(ProjectIdea, ProjectIdea.id == SavedProjectIdea.idea_id)
                      .where(SavedProjectIdea.user_id == user.id).order_by(SavedProjectIdea.created_at.desc())).all()
    return [_idea(i, s) for s, i in rows]


@router.get("/project-ideas/{idea_id}")
def get_idea(idea_id: uuid.UUID, db: DB):
    i = db.get(ProjectIdea, idea_id)
    if not i or (not i.is_published and i.generated_for is None):
        raise NotFound("Project idea")
    return _idea(i)


@router.post("/project-ideas/{idea_id}/save")
def save_idea(idea_id: uuid.UUID, user: StudentUser, db: DB):
    i = db.get(ProjectIdea, idea_id)
    if not i or (i.generated_for not in (None, user.id)):
        raise NotFound("Project idea")
    s = db.scalar(select(SavedProjectIdea).where(SavedProjectIdea.user_id == user.id, SavedProjectIdea.idea_id == idea_id))
    if not s:
        s = SavedProjectIdea(user_id=user.id, idea_id=idea_id)
        db.add(s)
        db.commit()
    return _idea(i, s)


class IdeaStatusIn(BaseModel):
    status: str = Field(pattern="^(saved|in_progress|completed)$")


@router.patch("/project-ideas/{idea_id}/save")
def update_saved_idea(idea_id: uuid.UUID, data: IdeaStatusIn, user: StudentUser, db: DB):
    s = db.scalar(select(SavedProjectIdea).where(SavedProjectIdea.user_id == user.id, SavedProjectIdea.idea_id == idea_id))
    if not s:
        raise NotFound("Saved idea")
    s.status = data.status
    db.commit()
    return _idea(db.get(ProjectIdea, idea_id), s)


@router.delete("/project-ideas/{idea_id}/save", response_model=Message)
def unsave_idea(idea_id: uuid.UUID, user: StudentUser, db: DB):
    s = db.scalar(select(SavedProjectIdea).where(SavedProjectIdea.user_id == user.id, SavedProjectIdea.idea_id == idea_id))
    if s:
        db.delete(s)
        db.commit()
    return {"message": "Removed"}
