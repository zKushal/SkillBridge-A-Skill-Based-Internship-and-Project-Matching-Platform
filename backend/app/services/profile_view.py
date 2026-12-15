"""What an organization may see of a student profile, according to the student's visibility settings."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    ProfileVisibilitySetting,
    StudentCertification,
    StudentEducation,
    StudentExperience,
    StudentProfile,
    StudentProject,
    User,
    UserSkill,
)
from app.models.enums import Visibility


def can_org_view(db: Session, student_id: uuid.UUID, org, has_applied: bool) -> bool:
    if has_applied:
        return True
    vis = db.scalar(select(ProfileVisibilitySetting).where(ProfileVisibilitySetting.user_id == student_id))
    v = vis.visibility if vis else Visibility.VERIFIED_ORGS
    if v == Visibility.PUBLIC:
        return True
    if v == Visibility.VERIFIED_ORGS:
        return bool(org and org.is_verified and (vis is None or vis.searchable_by_providers))
    return False


def student_profile_for_org(db: Session, student_id: uuid.UUID, org, has_applied: bool) -> dict | None:
    if not can_org_view(db, student_id, org, has_applied):
        return None
    u = db.get(User, student_id)
    p = db.scalar(select(StudentProfile).where(StudentProfile.user_id == student_id))
    skills = db.scalars(select(UserSkill).where(UserSkill.user_id == student_id)).all()
    edu = db.scalars(select(StudentEducation).where(StudentEducation.user_id == student_id).order_by(StudentEducation.start_year.desc())).all()
    exp = db.scalars(select(StudentExperience).where(StudentExperience.user_id == student_id).order_by(StudentExperience.start_date.desc())).all()
    projects = db.scalars(select(StudentProject).where(StudentProject.user_id == student_id)).all()
    certs = db.scalars(select(StudentCertification).where(StudentCertification.user_id == student_id)).all()
    return {
        "id": u.id, "full_name": u.full_name,
        "email": u.email if (p and p.contact_email_visible and has_applied) else None,
        "phone": u.phone if (p and p.contact_phone_visible and has_applied) else None,
        "headline": p.headline if p else None, "about": p.about if p else None,
        "city": p.city if p else None, "country": p.country if p else None,
        "photo_url": f"/api/v1/uploads/{p.photo_file_id}" if p and p.photo_file_id else None,
        "github_url": p.github_url if p else None, "linkedin_url": p.linkedin_url if p else None,
        "portfolio_url": p.portfolio_url if p else None,
        "skills": [{"name": s.skill.name, "proficiency": s.proficiency.value, "years": s.years_experience} for s in skills],
        "education": [{"institution": e.institution, "degree": e.degree, "major": e.major, "start_year": e.start_year,
                       "end_year": e.end_year, "is_current": e.is_current} for e in edu],
        "experience": [{"organization": e.organization, "position": e.position, "employment_type": e.employment_type,
                        "start_date": e.start_date, "end_date": e.end_date, "is_current": e.is_current,
                        "description": e.description} for e in exp],
        "projects": [{"title": x.title, "description": x.description, "technologies": x.technologies,
                      "github_url": x.github_url, "live_url": x.live_url} for x in projects],
        "certifications": [{"name": c.name, "issuer": c.issuer, "issue_date": c.issue_date} for c in certs],
    }
