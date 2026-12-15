from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import BadRequest
from app.matching.normalizer import Resolution, get_index, invalidate_index, normalize_text
from app.models import Skill, SkillCategory, SkillSuggestionReview


def resolve(db: Session, name: str) -> Resolution | None:
    return get_index(db).resolve(name)


def resolve_or_create(db: Session, name: str, source: str = "user") -> tuple[Skill, str]:
    """Return a canonical skill for `name`. Unknown names become *unapproved* skills (category Other) and are
    queued for administrator review, so duplicates are never created for different spellings of known skills."""
    clean = " ".join(name.split()).strip()
    if not clean:
        raise BadRequest("Skill name is required")
    r = resolve(db, clean)
    if r:
        return db.get(Skill, r.skill_id), r.method
    norm = normalize_text(clean)
    existing = db.scalar(select(Skill).where(Skill.normalized_name == norm))
    if existing:
        return existing, "exact"
    other = db.scalar(select(SkillCategory).where(SkillCategory.slug == "other-skills"))
    s = Skill(name=clean[:120], normalized_name=norm[:120], category_id=other.id if other else None,
              is_approved=False, source=source)
    db.add(s)
    db.flush()
    rev = db.scalar(select(SkillSuggestionReview).where(SkillSuggestionReview.normalized_name == norm))
    if rev:
        rev.occurrences += 1
    else:
        db.add(SkillSuggestionReview(raw_name=clean[:120], normalized_name=norm[:120], source=source, resolved_skill_id=s.id))
    invalidate_index()
    return s, "new"


def resolve_many(db: Session, names: list[str], source: str = "user") -> list[Skill]:
    out: dict[uuid.UUID, Skill] = {}
    for n in names:
        if n and n.strip():
            s, _ = resolve_or_create(db, n, source)
            out[s.id] = s
    return list(out.values())


def names_for(db: Session, ids: list[uuid.UUID]) -> list[dict]:
    if not ids:
        return []
    rows = db.execute(select(Skill.id, Skill.name).where(Skill.id.in_(ids))).all()
    return [{"id": a, "name": b} for a, b in rows]
