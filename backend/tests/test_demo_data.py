"""Bulk demo data: verified orgs with published internships, students with taxonomy skills, matching, full removal."""
from sqlalchemy import func, select

from app import cli
from app.models import Opportunity, OpportunitySkill, Organization, Skill, User, UserSkill
from app.models.matching import MatchingResult


def _count(db, stmt):
    return db.scalar(select(func.count()).select_from(stmt.subquery()))


def test_bulk_demo_data_created_matched_and_removed(db):
    skills_before = db.scalar(select(func.count(Skill.id)))
    assert cli.main(["demo-data", "--orgs", "6", "--students", "12", "--password", "DemoPass123!"]) == 0

    orgs = db.scalars(select(Organization).where(Organization.is_demo.is_(True))).all()
    assert len(orgs) == 6 and all(o.verification_status == "verified" and "DEMO" not in o.name for o in orgs)
    opps = db.scalars(select(Opportunity).where(Opportunity.is_demo.is_(True))).all()
    assert len(opps) == 6 and all(o.status == "published" and o.opportunity_type == "internship" for o in opps)
    assert all("DEMO" not in o.title and "demonstration" not in o.short_description for o in opps)
    assert all(_count(db, select(OpportunitySkill.id).where(OpportunitySkill.opportunity_id == o.id)) >= 3 for o in opps)
    students = db.scalars(select(User).where(User.is_demo.is_(True), User.email.like("student%"))).all()
    assert len(students) == 12
    assert all(_count(db, select(UserSkill.id).where(UserSkill.user_id == s.id)) >= 4 for s in students)
    # every generated skill name resolves to the seeded taxonomy: nothing new was created
    assert db.scalar(select(func.count(Skill.id))) == skills_before
    assert db.scalar(select(func.count(MatchingResult.id))) > 0

    # --jobs alone adds published jobs to the existing demo organizations, with no demo wording
    assert cli.main(["demo-data", "--jobs", "12"]) == 0
    opps = db.scalars(select(Opportunity).where(Opportunity.is_demo.is_(True))).all()
    assert len(opps) == 18 and all(o.status == "published" for o in opps)
    assert len({o.opportunity_type for o in opps}) > 1
    assert all("demo" not in (o.title + o.description).lower() for o in opps)

    # --per-type adds that many listings of each project/event type
    assert cli.main(["demo-data", "--per-type", "2", "--types", "hackathon,open_source"]) == 0
    for t in ("hackathon", "open_source"):
        rows = db.scalars(select(Opportunity).where(Opportunity.opportunity_type == t)).all()
        assert len(rows) == 2 and all(r.status == "published" and "demo" not in (r.title + r.description).lower()
                                      and "{" not in r.description for r in rows)
    assert cli.main(["demo-data", "--per-type", "1", "--types", "nonsense"]) == 1

    # a second run refuses rather than duplicating
    assert cli.main(["demo-data", "--orgs", "6", "--students", "12"]) == 0
    assert db.scalar(select(func.count(Opportunity.id)).where(Opportunity.is_demo.is_(True))) == 22
    assert db.scalar(select(func.count(User.id)).where(User.is_demo.is_(True))) == 18

    assert cli.main(["remove-demo-data"]) == 0
    db.expire_all()
    assert db.scalar(select(func.count(User.id)).where(User.is_demo.is_(True))) == 0
    assert db.scalar(select(func.count(Opportunity.id))) == 0
    assert db.scalar(select(func.count(MatchingResult.id))) == 0
