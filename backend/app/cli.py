"""SkillBridge management commands.

    python -m app.cli create-admin            # interactive, prompts for name/email/password
    python -m app.cli bootstrap-admin         # one-time, from BOOTSTRAP_ADMIN_* env vars (never resets)
    python -m app.cli seed                    # roles, permissions, skills taxonomy, categories, settings, ideas
    python -m app.cli demo-data               # optional fictional demo records (clearly marked [DEMO])
    python -m app.cli remove-demo-data        # delete only demo records
    python -m app.cli init-model              # download / load the embedding model into the local cache
    python -m app.cli expire-opportunities    # run the expiry job once
    python -m app.cli recompute-matches       # recompute all matches
"""
from __future__ import annotations

import argparse
import getpass
import secrets
import sys
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import delete, select

from app.database.session import SessionLocal


def _create_admin(email: str, name: str, password: str, must_change: bool) -> str:
    from app.models import User
    from app.models.enums import AccountStatus, RoleName
    from app.security.password_policy import validate_password_strength
    from app.services.auth import add_role, create_user, normalize_email

    validate_password_strength(password)
    with SessionLocal() as db:
        existing = db.scalar(select(User).where(User.email == normalize_email(email)))
        if existing:
            if "admin" in existing.role_names:
                return f"User {email} is already an administrator. Nothing changed."
            add_role(db, existing, RoleName.ADMIN)
            db.commit()
            return f"Granted administrator role to existing user {email}."
        u = create_user(db, email=email, full_name=name, password=password)
        u.status = AccountStatus.ACTIVE
        u.email_verified_at = datetime.now(timezone.utc)
        u.must_change_password = must_change
        add_role(db, u, RoleName.ADMIN)
        db.commit()
        return f"Administrator {email} created."


def cmd_create_admin(args) -> int:
    from app.services.seed import seed_all

    with SessionLocal() as db:
        seed_all(db)
    email = args.email or input("Admin email: ").strip()
    name = args.name or input("Full name: ").strip() or "Platform Administrator"
    if args.password_stdin:
        password = sys.stdin.readline().rstrip("\n")
    else:
        password = getpass.getpass("Password (min 10 chars, 3 of: lower/upper/digit/symbol): ")
        if getpass.getpass("Confirm password: ") != password:
            print("Passwords do not match.")
            return 1
    try:
        print(_create_admin(email, name, password, must_change=False))
    except ValueError as e:
        print(f"Error: {e}")
        return 1
    return 0


def cmd_bootstrap_admin(args) -> int:
    """Create the first admin from env vars ONLY if no administrator exists yet. Never resets an account."""
    from app.core.config import settings
    from app.models import Role, User, UserRole

    if not settings.BOOTSTRAP_ADMIN_EMAIL or not settings.BOOTSTRAP_ADMIN_PASSWORD:
        print("Bootstrap admin not configured (BOOTSTRAP_ADMIN_EMAIL / BOOTSTRAP_ADMIN_PASSWORD); skipping.")
        return 0
    with SessionLocal() as db:
        has_admin = db.scalar(select(UserRole.user_id).join(Role, Role.id == UserRole.role_id).where(Role.name == "admin").limit(1))
        if has_admin:
            print("An administrator already exists; bootstrap skipped (no account was changed).")
            return 0
        if db.scalar(select(User.id).where(User.email == settings.BOOTSTRAP_ADMIN_EMAIL.lower())):
            print("A user with the bootstrap email exists; bootstrap skipped. Use create-admin instead.")
            return 0
    try:
        print(_create_admin(settings.BOOTSTRAP_ADMIN_EMAIL, settings.BOOTSTRAP_ADMIN_NAME, settings.BOOTSTRAP_ADMIN_PASSWORD,
                            must_change=True))
        print("The administrator must change this password at first login. Remove BOOTSTRAP_ADMIN_PASSWORD from .env now.")
    except ValueError as e:
        print(f"Bootstrap password rejected: {e}")
        return 1
    return 0


def cmd_seed(args) -> int:
    from app.services.seed import seed_all

    with SessionLocal() as db:
        print(seed_all(db))
    return 0


DEMO_DOMAIN = "demo.skillbridge.example.com"


def cmd_demo_data(args) -> int:
    """Fictional demonstration data, marked [DEMO] and is_demo=true. Never mixed with real records."""
    from app.matching.service import match_opportunity
    from app.models import (
        Opportunity,
        OpportunitySkill,
        Organization,
        OrganizationMember,
        StudentEducation,
        StudentPreference,
        StudentProfile,
        StudentProject,
        User,
        UserSkill,
    )
    from app.models.enums import AccountStatus, OpportunityStatus, OrgVerificationStatus, RoleName
    from app.services.auth import add_role, create_user
    from app.services.opportunities import refresh_search_vector
    from app.services.seed import seed_all
    from app.services.skills import resolve_or_create

    password = args.password or (secrets.token_urlsafe(9) + "A1!")
    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        seed_all(db)
        if db.scalar(select(User.id).where(User.is_demo.is_(True)).limit(1)):
            print("Demo data already present. Run remove-demo-data first to recreate it.")
            return 0

        def mk_user(email, name, role):
            u = create_user(db, email=f"{email}@{DEMO_DOMAIN}", full_name=f"[DEMO] {name}", password=password,
                            phone="+977 9800000000", country="Nepal", location="Kathmandu")
            u.status, u.email_verified_at, u.is_demo = AccountStatus.ACTIVE, now, True
            add_role(db, u, role)
            return u

        owner = mk_user("provider", "Demo Recruiter", RoleName.PROVIDER)
        org = Organization(name="[DEMO] Himalaya Tech Labs", slug="demo-himalaya-tech-labs", org_type="startup",
                           industry="Software", description="Fictional demonstration organization. Not a real company.",
                           official_email=f"hr@{DEMO_DOMAIN}", country="Nepal", city="Kathmandu", address="Demo Street 1",
                           verification_status=OrgVerificationStatus.VERIFIED, verified_at=now, created_by=owner.id, is_demo=True)
        db.add(org)
        db.flush()
        db.add(OrganizationMember(organization_id=org.id, user_id=owner.id, role="owner"))
        opps = [
            ("[DEMO] Python Developer Internship", "internship", ["Python", "MySQL", "Basic Programming"], ["Git"], 15000),
            ("[DEMO] Junior Frontend Developer", "full_time", ["HTML", "CSS", "JavaScript", "React"], ["TypeScript"], 45000),
            ("[DEMO] Data Analyst Trainee", "training", ["SQL", "Microsoft Excel", "Data Analysis"], ["Python", "Power BI"], 20000),
        ]
        created = []
        for title, typ, req, pref, pay in opps:
            o = Opportunity(organization_id=org.id, created_by=owner.id, title=title, opportunity_type=typ,
                            short_description="Fictional demonstration listing.",
                            description="This is demonstration data for exploring SkillBridge. It is not a real vacancy.",
                            compensation="paid", compensation_min=pay, compensation_max=pay * 1.3, currency="NPR",
                            pay_frequency="monthly", duration="6 months", duration_months=6, work_arrangement="hybrid",
                            location="Kathmandu, Nepal", city="Kathmandu", country="Nepal",
                            application_deadline=now + timedelta(days=30), status=OpportunityStatus.PUBLISHED,
                            published_at=now, is_demo=True)
            db.add(o)
            db.flush()
            for kind, names in (("required", req), ("preferred", pref)):
                for n in names:
                    s, _ = resolve_or_create(db, n, "seed")
                    db.add(OpportunitySkill(opportunity_id=o.id, skill_id=s.id, kind=kind, importance=4 if kind == "required" else 2))
            db.flush()
            refresh_search_vector(db, o.id)
            created.append(o.id)
        students = [
            ("student1", "Asha Demo", {"Python": "intermediate", "MySQL": "intermediate", "HTML": "advanced", "CSS": "intermediate", "Basic Networking": "beginner"}),
            ("student2", "Bikash Demo", {"JavaScript": "advanced", "React": "intermediate", "HTML": "advanced", "CSS": "advanced", "Git": "intermediate"}),
            ("student3", "Chandra Demo", {"SQL": "advanced", "Excel": "expert", "Python": "beginner", "Statistics": "intermediate"}),
        ]
        for email, name, sk in students:
            u = mk_user(email, name, RoleName.STUDENT)
            db.add(StudentProfile(user_id=u.id, headline="Demo student profile", country="Nepal", city="Kathmandu",
                                  highest_education="bachelor", onboarding_completed=True))
            db.add(StudentPreference(user_id=u.id, work_arrangements=["hybrid", "remote"], opportunity_types=["internship", "full_time", "training"]))
            db.add(StudentEducation(user_id=u.id, institution="Demo University", degree="BSc CSIT", level="bachelor", start_year=2021, is_current=True))
            ids = []
            for n, prof in sk.items():
                s, _ = resolve_or_create(db, n, "seed")
                ids.append(s.id)
                db.add(UserSkill(user_id=u.id, skill_id=s.id, entered_name=n, proficiency=prof))
            db.add(StudentProject(user_id=u.id, title="Demo portfolio project", description="Fictional project for demonstration.",
                                  technologies=list(sk)[:2], skill_ids=ids[:2], status="completed"))
        db.commit()
        for oid in created:
            match_opportunity(db, oid, notify_students=False)
    print(f"Demo data created. All demo accounts use emails @{DEMO_DOMAIN} and the password: {password}")
    print("Demo accounts: provider, student1, student2, student3. Remove with: python -m app.cli remove-demo-data")
    return 0


def cmd_remove_demo(args) -> int:
    from app.models import Organization, User

    with SessionLocal() as db:
        orgs = db.execute(delete(Organization).where(Organization.is_demo.is_(True))).rowcount
        users = db.execute(delete(User).where(User.is_demo.is_(True))).rowcount
        db.commit()
    print(f"Removed {orgs} demo organization(s) and {users} demo user(s) (and their dependent records).")
    return 0


def cmd_init_model(args) -> int:
    from app.matching import semantic

    p = semantic.load(force=True)
    print(semantic.status())
    return 0 if p else 2


def cmd_expire(args) -> int:
    from app.tasks.jobs import expire_opportunities

    print("expired:", expire_opportunities())
    return 0


def cmd_recompute(args) -> int:
    from app.matching.service import recompute_all

    with SessionLocal() as db:
        print(recompute_all(db))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m app.cli", description="SkillBridge management commands")
    sub = ap.add_subparsers(dest="cmd", required=True)
    ca = sub.add_parser("create-admin", help="Create an administrator interactively")
    ca.add_argument("--email")
    ca.add_argument("--name")
    ca.add_argument("--password-stdin", action="store_true", help="Read the password from standard input")
    sub.add_parser("bootstrap-admin", help="One-time admin from BOOTSTRAP_ADMIN_* env vars")
    sub.add_parser("seed", help="Seed reference data (safe to repeat)")
    dd = sub.add_parser("demo-data", help="Create fictional demo data")
    dd.add_argument("--password", help="Password for all demo accounts (random if omitted)")
    sub.add_parser("remove-demo-data", help="Delete demo data")
    sub.add_parser("init-model", help="Download/load the embedding model")
    sub.add_parser("expire-opportunities")
    sub.add_parser("recompute-matches")
    args = ap.parse_args(argv)
    return {
        "create-admin": cmd_create_admin, "bootstrap-admin": cmd_bootstrap_admin, "seed": cmd_seed,
        "demo-data": cmd_demo_data, "remove-demo-data": cmd_remove_demo, "init-model": cmd_init_model,
        "expire-opportunities": cmd_expire, "recompute-matches": cmd_recompute,
    }[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
