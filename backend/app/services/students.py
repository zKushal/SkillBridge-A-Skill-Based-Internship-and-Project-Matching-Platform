from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Resume,
    StudentEducation,
    StudentExperience,
    StudentPreference,
    StudentProfile,
    StudentProject,
    User,
    UserSkill,
)
from app.tasks.dispatch import defer


def student_changed(db: Session, user_id: uuid.UUID, reason: str) -> None:
    """Queue embedding + matching recalculation after the transaction commits (deduplicated per transaction)."""
    key = "_student_changed"
    seen = db.info.setdefault(key, set())
    if user_id in seen:
        return
    seen.add(user_id)
    defer(db, "app.tasks.jobs.student_changed", str(user_id), reason)


def _clear_seen(db: Session) -> None:
    db.info.pop("_student_changed", None)


def profile_completion(db: Session, user: User) -> dict:
    p = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user.id))
    prefs = db.scalar(select(StudentPreference).where(StudentPreference.user_id == user.id))
    count = lambda m: db.scalar(select(func.count()).select_from(m).where(m.user_id == user.id)) or 0  # noqa: E731
    checks = [
        ("basic_info", "Basic information", bool(user.full_name and user.phone and (p and (p.city or p.country)))),
        ("headline", "Professional headline", bool(p and p.headline)),
        ("about", "About me", bool(p and p.about and len(p.about) >= 50)),
        ("education", "Education", count(StudentEducation) > 0),
        ("skills", "At least 3 skills", count(UserSkill) >= 3),
        ("experience_or_projects", "Experience or projects", count(StudentExperience) + count(StudentProject) > 0),
        ("resume", "CV uploaded", count(Resume) > 0),
        ("preferences", "Opportunity preferences", bool(prefs and (prefs.opportunity_types or prefs.work_arrangements))),
        ("photo", "Profile photo", bool(p and p.photo_file_id)),
        ("links", "GitHub, LinkedIn or portfolio", bool(p and (p.github_url or p.linkedin_url or p.portfolio_url))),
    ]
    done = sum(1 for c in checks if c[2])
    return {
        "percent": round(100 * done / len(checks)),
        "items": [{"key": k, "label": label, "done": ok} for k, label, ok in checks],
    }
