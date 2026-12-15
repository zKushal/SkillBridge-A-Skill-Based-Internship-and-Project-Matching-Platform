from __future__ import annotations

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select

from app.api.deps import DB
from app.matching.normalizer import get_index, normalize_text
from app.models import Skill, SkillAlias, SkillCategory

router = APIRouter(prefix="/skills", tags=["skills"])


@router.get("/categories")
def categories(db: DB):
    rows = db.execute(select(SkillCategory, func.count(Skill.id)).outerjoin(Skill, (Skill.category_id == SkillCategory.id)
                      & Skill.is_active.is_(True) & Skill.is_approved.is_(True)).group_by(SkillCategory.id)
                      .order_by(SkillCategory.name)).all()
    return [{"id": c.id, "name": c.name, "slug": c.slug, "is_technical": c.is_technical, "skill_count": n} for c, n in rows]


@router.get("")
def search_skills(db: DB, q: str | None = Query(None, max_length=100), category: str | None = None,
                  limit: int = Query(20, ge=1, le=200)):
    stmt = select(Skill).where(Skill.is_active.is_(True), Skill.is_approved.is_(True), Skill.merged_into_id.is_(None))
    if category:
        stmt = stmt.join(SkillCategory, SkillCategory.id == Skill.category_id).where(SkillCategory.slug == category)
    if q:
        n = f"%{normalize_text(q)}%"
        stmt = stmt.where(or_(Skill.normalized_name.ilike(n), Skill.id.in_(select(SkillAlias.skill_id).where(SkillAlias.normalized_alias.ilike(n)))))
        stmt = stmt.order_by(func.length(Skill.name))
    else:
        stmt = stmt.order_by(Skill.name)
    rows = db.scalars(stmt.limit(limit)).all()
    return [{"id": s.id, "name": s.name, "category": s.category.name if s.category else None, "description": s.description,
             "aliases": [a.alias for a in s.aliases]} for s in rows]


class ResolveIn(BaseModel):
    names: list[str] = Field(max_length=100)


@router.post("/resolve")
def resolve(data: ResolveIn, db: DB):
    """Normalize free-text skill names to canonical taxonomy skills (no writes)."""
    idx = get_index(db)
    out = []
    for n in data.names:
        r = idx.resolve(n)
        out.append({"input": n, "skill_id": r.skill_id if r else None, "name": r.name if r else None,
                    "method": r.method if r else "unknown", "confidence": r.confidence if r else 0})
    return out
