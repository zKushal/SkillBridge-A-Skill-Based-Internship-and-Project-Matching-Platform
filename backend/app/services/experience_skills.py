"""Keep a student's skills in step with their Experience entries.

When an experience is added or edited, skills are found in its position title and description with the local,
taxonomy-driven extractor (no external AI). They are attached to the entry as evidence and added to the student's
skills with ``source="experience"``. Students can remove any of them; a removed skill is only added back if it is
newly written into an entry that did not already mention it.
"""
from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.extraction import find_skills
from app.matching.normalizer import get_index
from app.models import Skill, StudentExperience, UserSkill
from app.models.enums import Proficiency

SOURCE = "experience"


def detect_skill_ids(db: Session, e: StudentExperience) -> list[uuid.UUID]:
    text = "\n".join(x for x in [e.position, e.description or ""] if x)
    if not text.strip():
        return []
    return [uuid.UUID(h.skill_id) for h in find_skills(text, get_index(db))]


def _years(e: StudentExperience) -> float:
    end = e.end_date or date.today()
    months = max(0, (end.year - e.start_date.year) * 12 + end.month - e.start_date.month)
    return round(months / 12 * 2) / 2  # nearest half year


def sync_experience(db: Session, e: StudentExperience, previous_ids: set[uuid.UUID]) -> list[Skill]:
    """Add detected skills to the entry, then add the entry's *new* skills to the student's skills.
    Returns the skills that were newly added to the student's profile."""
    ids = list(dict.fromkeys([*(e.skill_ids or []), *detect_skill_ids(db, e)]))
    e.skill_ids = ids
    new = [sid for sid in ids if sid not in previous_ids]
    if not new:
        return []
    have = set(db.scalars(select(UserSkill.skill_id).where(UserSkill.user_id == e.user_id, UserSkill.skill_id.in_(new))))
    years = _years(e)
    prof = Proficiency.INTERMEDIATE if years >= 1 else Proficiency.BEGINNER
    added: list[Skill] = []
    for sid in new:
        if sid in have:
            continue
        skill = db.get(Skill, sid)
        if skill is None:
            continue
        db.add(UserSkill(user_id=e.user_id, skill_id=sid, proficiency=prof, years_experience=years or None,
                         source=SOURCE, notes=f"Added from experience: {e.position} at {e.organization}"[:500]))
        added.append(skill)
    db.flush()
    return added


def prune_orphans(db: Session, user_id: uuid.UUID) -> int:
    """Remove skills that were added from experience but no longer appear in any experience entry."""
    still = {sid for row in db.scalars(select(StudentExperience.skill_ids).where(StudentExperience.user_id == user_id))
             for sid in (row or [])}
    removed = 0
    for us in db.scalars(select(UserSkill).where(UserSkill.user_id == user_id, UserSkill.source == SOURCE)).all():
        if us.skill_id not in still:
            db.delete(us)
            removed += 1
    return removed
