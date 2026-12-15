"""Repeatable reference-data initialization (roles, permissions, taxonomy, categories, settings, ideas)."""
from __future__ import annotations

import logging

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.ai.project_ideas_seed import IDEAS
from app.ai.taxonomy_seed import CATEGORIES, OPPORTUNITY_CATEGORIES, PROJECT_CATEGORIES, RELATIONS, SKILLS
from app.matching.engine import ALGORITHM_VERSION
from app.matching.normalizer import invalidate_index, normalize_text
from app.models import (
    MatchingAlgorithmVersion,
    MatchingConfiguration,
    OpportunityCategory,
    Permission,
    PlatformSetting,
    ProjectCategory,
    ProjectIdea,
    RelatedSkill,
    Role,
    RolePermission,
    Skill,
    SkillAlias,
    SkillCategory,
)
from app.permissions.roles import PERMISSIONS, ROLE_DESCRIPTIONS, ROLE_PERMISSIONS

log = logging.getLogger("skillbridge.seed")

DEFAULT_SETTINGS = {
    "opportunity_moderation_required": (False, "Require admin approval before opportunities go live"),
    "application_withdrawal_allowed": (True, "Allow students to withdraw applications"),
    "deadline_reminder_days": (3, "Days before deadline to remind students who saved an opportunity"),
    "default_match_notify_threshold": (40, "Default minimum score for match notifications"),
    "max_daily_match_emails": (20, "Maximum instant match emails per student per day"),
    "maintenance_banner": ("", "Banner text shown to all users"),
    "support_email": ("support@skillbridge.local", "Support contact"),
}


def seed_all(db: Session) -> dict:
    db.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    stats = {}
    # roles & permissions
    perms = {}
    for code, desc in PERMISSIONS.items():
        p = db.scalar(select(Permission).where(Permission.code == code))
        if not p:
            p = Permission(code=code, description=desc)
            db.add(p)
            db.flush()
        perms[code] = p
    for name, codes in ROLE_PERMISSIONS.items():
        r = db.scalar(select(Role).where(Role.name == name))
        if not r:
            r = Role(name=name, description=ROLE_DESCRIPTIONS[name])
            db.add(r)
            db.flush()
        have = {rp.permission_id for rp in r.permissions}
        for c in codes:
            if perms[c].id not in have:
                db.add(RolePermission(role_id=r.id, permission_id=perms[c].id))
    db.flush()
    # categories
    cats = {}
    for name, slug, tech in CATEGORIES:
        c = db.scalar(select(SkillCategory).where(SkillCategory.slug == slug))
        if not c:
            c = SkillCategory(name=name, slug=slug, is_technical=tech)
            db.add(c)
            db.flush()
        cats[slug] = c
    # skills & aliases
    created = 0
    skills: dict[str, Skill] = {}
    for name, cat, desc, aliases in SKILLS:
        norm = normalize_text(name)
        s = db.scalar(select(Skill).where(Skill.normalized_name == norm))
        if not s:
            s = Skill(name=name, normalized_name=norm, category_id=cats[cat].id, description=desc, source="seed")
            db.add(s)
            db.flush()
            created += 1
        else:
            s.description = s.description or desc
            s.category_id = s.category_id or cats[cat].id
        skills[name] = s
        for a in aliases:
            na = normalize_text(a)
            if na == norm:
                continue
            if not db.scalar(select(SkillAlias.id).where(SkillAlias.normalized_alias == na)) and \
                    not db.scalar(select(Skill.id).where(Skill.normalized_name == na)):
                db.add(SkillAlias(skill_id=s.id, alias=a, normalized_alias=na))
        db.flush()
    stats["skills_created"] = created
    for a, b, strength, rtype in RELATIONS:
        sa, sb = skills.get(a), skills.get(b)
        if not sa or not sb:
            continue
        if not db.scalar(select(RelatedSkill.id).where(RelatedSkill.skill_id == sa.id, RelatedSkill.related_skill_id == sb.id,
                                                       RelatedSkill.relation_type == rtype)):
            db.add(RelatedSkill(skill_id=sa.id, related_skill_id=sb.id, strength=strength, relation_type=rtype))
    for model, rows in ((OpportunityCategory, OPPORTUNITY_CATEGORIES), (ProjectCategory, PROJECT_CATEGORIES)):
        for name, slug in rows:
            if not db.scalar(select(model.id).where(model.slug == slug)):
                db.add(model(name=name, slug=slug))
    for key, (value, desc) in DEFAULT_SETTINGS.items():
        if not db.scalar(select(PlatformSetting.id).where(PlatformSetting.key == key)):
            db.add(PlatformSetting(key=key, value={"value": value}, description=desc))
    if not db.scalar(select(MatchingConfiguration.id).where(MatchingConfiguration.is_active.is_(True))):
        db.add(MatchingConfiguration(is_active=True))
    if not db.scalar(select(MatchingAlgorithmVersion.id).where(MatchingAlgorithmVersion.version == ALGORITHM_VERSION)):
        db.add(MatchingAlgorithmVersion(
            version=ALGORITHM_VERSION, is_active=True,
            description="Hybrid exact/alias/related/semantic skill matching with weighted components and separate hard eligibility.",
            parameters={"components": ["required_skills", "preferred_skills", "proficiency", "education_experience",
                                       "location_preferences"], "self_reported_factor": 0.9}))
    pcats = {c.slug: c for c in db.scalars(select(ProjectCategory))}
    db.flush()
    pcats = {c.slug: c for c in db.scalars(select(ProjectCategory))}
    ideas = 0
    for idea in IDEAS:
        if db.scalar(select(ProjectIdea.id).where(ProjectIdea.title == idea["title"], ProjectIdea.generated_for.is_(None))):
            continue
        d = dict(idea)
        cat = d.pop("category")
        db.add(ProjectIdea(**d, category_id=pcats[cat].id if cat in pcats else None, source="curated"))
        ideas += 1
    stats["project_ideas_created"] = ideas
    db.commit()
    invalidate_index()
    return stats
