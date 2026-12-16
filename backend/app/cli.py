"""SkillBridge management commands.

    python -m app.cli create-admin            # interactive, prompts for name/email/password
    python -m app.cli bootstrap-admin         # one-time, from BOOTSTRAP_ADMIN_* env vars (never resets)
    python -m app.cli seed                    # roles, permissions, skills taxonomy, categories, settings, ideas
    python -m app.cli demo-data               # optional sample records (flagged is_demo, removable)
    python -m app.cli demo-data --orgs 50 --students 100   # generated volume: 50 orgs/internships, 100 students
    python -m app.cli remove-demo-data        # delete only demo records
    python -m app.cli init-model              # download / load the embedding model into the local cache
    python -m app.cli expire-opportunities    # run the expiry job once
    python -m app.cli recompute-matches       # recompute all matches
    python -m app.cli send-test-email --to you@example.com   # check the SMTP settings in .env right now
"""
from __future__ import annotations

import argparse
import getpass
import secrets
import sys
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import delete, func, select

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


DEMO_DOMAIN = "skillbridge.example.com"


def cmd_demo_data(args) -> int:
    """Sample data flagged is_demo=true, so remove-demo-data deletes exactly these records and nothing real."""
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

        def mk_user(email, name, role):
            u = create_user(db, email=f"{email}@{DEMO_DOMAIN}", full_name=name, password=password,
                            phone="+977 9800000000", country="Nepal", location="Kathmandu")
            u.status, u.email_verified_at, u.is_demo = AccountStatus.ACTIVE, now, True
            add_role(db, u, role)
            return u

        if args.orgs or args.students or args.jobs or args.per_type:
            return _bulk_demo(db, args, password, now, mk_user)
        if db.scalar(select(User.id).where(User.is_demo.is_(True)).limit(1)):
            print("Demo data already present. Run remove-demo-data first to recreate it.")
            return 0

        owner = mk_user("provider", "Recruiter", RoleName.PROVIDER)
        org = Organization(name="Himalaya Tech Labs", slug="himalaya-tech-labs", org_type="startup",
                           industry="Software", description="Software startup in Kathmandu building web and data products.",
                           official_email=f"hr@{DEMO_DOMAIN}", country="Nepal", city="Kathmandu", address="New Baneshwor, Kathmandu",
                           verification_status=OrgVerificationStatus.VERIFIED, verified_at=now, created_by=owner.id, is_demo=True)
        db.add(org)
        db.flush()
        db.add(OrganizationMember(organization_id=org.id, user_id=owner.id, role="owner"))
        opps = [
            ("Python Developer Internship", "internship", ["Python", "MySQL", "Basic Programming"], ["Git"], 15000),
            ("Junior Frontend Developer", "full_time", ["HTML", "CSS", "JavaScript", "React"], ["TypeScript"], 45000),
            ("Data Analyst Trainee", "training", ["SQL", "Microsoft Excel", "Data Analysis"], ["Python", "Power BI"], 20000),
        ]
        created = []
        for title, typ, req, pref, pay in opps:
            o = Opportunity(organization_id=org.id, created_by=owner.id, title=title, opportunity_type=typ,
                            short_description=f"{title} at Himalaya Tech Labs, Kathmandu.",
                            description=f"Himalaya Tech Labs is hiring for the role of {title}. You will work with our engineering team on real product features.",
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
            ("student1", "Asha Shrestha", {"Python": "intermediate", "MySQL": "intermediate", "HTML": "advanced", "CSS": "intermediate", "Basic Networking": "beginner"}),
            ("student2", "Bikash Thapa", {"JavaScript": "advanced", "React": "intermediate", "HTML": "advanced", "CSS": "advanced", "Git": "intermediate"}),
            ("student3", "Chandra Rai", {"SQL": "advanced", "Excel": "expert", "Python": "beginner", "Statistics": "intermediate"}),
        ]
        for email, name, sk in students:
            u = mk_user(email, name, RoleName.STUDENT)
            db.add(StudentProfile(user_id=u.id, headline="Computer science student", country="Nepal", city="Kathmandu",
                                  highest_education="bachelor", onboarding_completed=True))
            db.add(StudentPreference(user_id=u.id, work_arrangements=["hybrid", "remote"], opportunity_types=["internship", "full_time", "training"]))
            db.add(StudentEducation(user_id=u.id, institution="Bagmati Institute of Technology", degree="BSc CSIT", level="bachelor", start_year=2021, is_current=True))
            ids = []
            for n, prof in sk.items():
                s, _ = resolve_or_create(db, n, "seed")
                ids.append(s.id)
                db.add(UserSkill(user_id=u.id, skill_id=s.id, entered_name=n, proficiency=prof))
            db.add(StudentProject(user_id=u.id, title="Portfolio project", description="Personal project built during studies.",
                                  technologies=list(sk)[:2], skill_ids=ids[:2], status="completed"))
        db.commit()
        for oid in created:
            match_opportunity(db, oid, notify_students=False)
    print(f"Sample data created. All sample accounts use emails @{DEMO_DOMAIN} and the password: {password}")
    print("Demo accounts: provider, student1, student2, student3. Remove with: python -m app.cli remove-demo-data")
    return 0


def _bulk_demo(db, args, password, now, mk_user) -> int:
    """Generated demo data at volume: --orgs verified organizations, one published internship each, --students students."""
    import random

    from app.models import (
        Opportunity,
        OpportunitySkill,
        Organization,
        OrganizationMember,
        StudentEducation,
        StudentPreference,
        StudentProfile,
        User,
        UserSkill,
    )
    from app.models.enums import OpportunityStatus, OrgVerificationStatus, RoleName
    from app.services.demo_bulk import org_specs, student_specs
    from app.services.opportunities import refresh_search_vector
    from app.services.skills import resolve_or_create

    if args.orgs < 0 or args.students < 0 or args.jobs < 0 or args.per_type < 0:
        print("--orgs, --students, --jobs and --per-type must be zero or more.")
        return 1
    if (args.orgs or args.students) and db.scalar(select(User.id).where(User.is_demo.is_(True)).limit(1)):
        print("Demo data already present. Run remove-demo-data first, or pass only --jobs / --per-type to add listings to it.")
        return 0
    rng = random.Random(args.seed)
    skill_cache: dict[str, object] = {}

    def skill(name):
        if name not in skill_cache:
            skill_cache[name], _ = resolve_or_create(db, name, "seed")
        return skill_cache[name]

    created = []
    for spec in org_specs(args.orgs, rng):
        i, role = spec["index"], spec["role"]
        owner = mk_user(f"org{i:02d}", f"{spec['name']} Recruiter", RoleName.PROVIDER)
        org = Organization(
            name=spec["name"], slug=f"{spec['name'].lower().replace(' ', '-')}-{i:02d}",
            org_type=spec["org_type"], industry=role.industry, company_size=spec["size"],
            description=(f"{spec['name']} is a {spec['org_type'].replace('_', ' ')} in {spec['city']} working in "
                         f"{role.industry.lower()}. We offer internships for students who want hands-on experience."),
            official_email=f"hr.org{i:02d}@{DEMO_DOMAIN}", country="Nepal", province=spec["province"], city=spec["city"],
            address=f"Ward {i % 20 + 1}, {spec['city']}", verification_status=OrgVerificationStatus.VERIFIED, verified_at=now,
            created_by=owner.id, is_demo=True)
        db.add(org)
        db.flush()
        db.add(OrganizationMember(organization_id=org.id, user_id=owner.id, role="owner"))
        pay = role.stipend
        o = Opportunity(
            organization_id=org.id, created_by=owner.id, title=role.title, opportunity_type="internship",
            short_description=f"{role.title} position at {spec['name']}, {spec['city']}.",
            description=(f"{spec['name']} is looking for a {role.title.lower()} to join its {role.industry.lower()} team. "
                         "You will work on real projects with mentoring from experienced engineers."),
            requirements="Required: " + ", ".join(role.required) + ". Preferred: " + ", ".join(role.preferred) + ".",
            compensation="paid", compensation_min=pay, compensation_max=round(pay * 1.3), currency="NPR",
            pay_frequency="monthly", duration=f"{spec['duration']} months", duration_months=spec["duration"],
            work_arrangement=spec["arrangement"], location=f"{spec['city']}, Nepal", city=spec["city"], country="Nepal",
            vacancies=rng.randint(1, 3), contact_email=f"hr.org{i:02d}@{DEMO_DOMAIN}",
            application_deadline=now + timedelta(days=30 + i % 30), status=OpportunityStatus.PUBLISHED,
            published_at=now, is_demo=True)
        db.add(o)
        db.flush()
        for kind, names in (("required", role.required), ("preferred", role.preferred)):
            for n in names:
                db.add(OpportunitySkill(opportunity_id=o.id, skill_id=skill(n).id, kind=kind,
                                        importance=4 if kind == "required" else 2))
        db.flush()
        refresh_search_vector(db, o.id)
        created.append(o.id)

    for spec in student_specs(args.students, rng):
        i = spec["index"]
        u = mk_user(f"student{i:03d}", spec["name"], RoleName.STUDENT)
        u.location = spec["city"]
        db.add(StudentProfile(user_id=u.id, headline=spec["headline"], country="Nepal", city=spec["city"],
                              highest_education="bachelor", onboarding_completed=True))
        db.add(StudentPreference(user_id=u.id, work_arrangements=["hybrid", "remote", "onsite"],
                                 opportunity_types=["internship", "training", "full_time"]))
        db.add(StudentEducation(user_id=u.id, institution=spec["university"], degree=spec["degree"], level="bachelor",
                                start_year=spec["start_year"], is_current=True))
        for n, prof in spec["skills"].items():
            db.add(UserSkill(user_id=u.id, skill_id=skill(n).id, entered_name=n, proficiency=prof))
    db.flush()
    from app.services.demo_bulk import PROJECT_TYPES

    types = [t.strip() for t in (args.types or ",".join(PROJECT_TYPES)).split(",") if t.strip()]
    unknown = [t for t in types if t not in PROJECT_TYPES]
    if unknown:
        db.rollback()
        print(f"Unknown --types {', '.join(unknown)}. Choose from: {', '.join(PROJECT_TYPES)}")
        return 1
    jobs = _add_jobs(db, args.jobs, rng, now, skill) if args.jobs else []
    per_type: dict[str, int] = {}
    listing_ids: list = []
    if args.per_type:
        for t in types:
            ids = _add_jobs(db, args.per_type, rng, now, skill, kind=t)
            per_type[t] = len(ids)
            listing_ids += ids
    if (args.jobs or args.per_type) and not (jobs or any(per_type.values())):
        db.rollback()
        print("No demo organizations to add jobs to. Create them first with --orgs.")
        return 1
    db.commit()

    total = _match_quietly(db, created + jobs + listing_ids)
    print(f"Sample data created: {args.orgs} verified organization(s) with {len(created)} internship(s), "
          f"{len(jobs)} additional job(s), " + "".join(f"{v} {k.replace('_', ' ')} listing(s), " for k, v in per_type.items())
          + f"{args.students} student(s) with skills. Match scores computed: {total}.")
    if args.orgs or args.students:
        print(f"Logins use the password: {password}")
    if args.orgs:
        print(f"  Organizations: org01@{DEMO_DOMAIN} ... org{args.orgs:02d}@{DEMO_DOMAIN}")
    if args.students:
        print(f"  Students:      student001@{DEMO_DOMAIN} ... student{args.students:03d}@{DEMO_DOMAIN}")
    print("Remove everything with: python -m app.cli remove-demo-data")
    return 0


def _match_quietly(db, opp_ids) -> int:
    """Match each new opportunity against its candidate students without notifications. Same results as
    match_opportunity, but each student's input is built once and each opportunity is one transaction."""
    from app.matching.service import active_config, build_student_input, candidate_students, compute_for
    from app.models import Opportunity

    cfg = active_config(db)
    students: dict = {}
    total = 0
    for oid in opp_ids:
        opp = db.get(Opportunity, oid)
        for sid in candidate_students(db, opp):
            if sid not in students:
                students[sid] = build_student_input(db, sid)
            compute_for(db, sid, opp, cfg, student_in=students[sid])
            total += 1
        db.commit()
    return total


def _add_jobs(db, n, rng, now, skill, kind: str | None = None) -> list:
    """Create n published listings spread round-robin over the existing demo organizations. Returns their ids.
    kind=None makes jobs of mixed types; otherwise every listing has that opportunity type (projects, hackathons...)."""
    from app.models import Opportunity, OpportunitySkill, Organization, OrganizationMember
    from app.models.enums import OpportunityStatus
    from app.services.demo_bulk import job_spec, project_spec
    from app.services.opportunities import refresh_search_vector

    orgs = db.execute(
        select(Organization, OrganizationMember.user_id)
        .join(OrganizationMember, OrganizationMember.organization_id == Organization.id)
        .where(Organization.is_demo.is_(True), OrganizationMember.role == "owner")
        .order_by(Organization.slug)).all()
    if not orgs:
        return []
    start = db.scalar(select(func.count(Opportunity.id)).where(Opportunity.is_demo.is_(True))) or 0
    ids = []
    for j in range(n):
        org, owner_id = orgs[(start + j) % len(orgs)]
        js = project_spec(rng, org.industry, kind, org.city) if kind else job_spec(rng, org.industry)
        o = Opportunity(
            organization_id=org.id, created_by=owner_id, title=js["title"], opportunity_type=js["type"],
            short_description=f"{js['title']} with {org.name}, {org.city}." if kind else f"{js['title']} at {org.name}, {org.city}.",
            description=js.get("description", "").format(org=org.name, city=org.city) or (
                f"{org.name} is hiring a {js['title'].lower()} for its {js['role'].industry.lower()} team in "
                f"{org.city}. {js['blurb']}"),
            requirements="Required: " + ", ".join(js["role"].required) + ". Preferred: " + ", ".join(js["role"].preferred) + ".",
            experience_level=js["experience"], compensation=js["compensation"], compensation_min=js["pay_min"],
            compensation_max=js["pay_max"], currency="NPR" if js["pay_min"] else None, pay_frequency=js["frequency"],
            duration=js["duration"], duration_months=js["duration_months"], work_arrangement=js["arrangement"],
            location=f"{org.city}, Nepal", city=org.city, country="Nepal", vacancies=js.get("vacancies") or rng.randint(1, 4),
            contact_email=org.official_email, application_deadline=now + timedelta(days=rng.randint(20, 90)),
            status=OpportunityStatus.PUBLISHED, published_at=now - timedelta(hours=(start + j) % 720), is_demo=True)
        db.add(o)
        db.flush()
        for req_kind, names in (("required", js["role"].required), ("preferred", js["role"].preferred)):
            for name in names:
                db.add(OpportunitySkill(opportunity_id=o.id, skill_id=skill(name).id, kind=req_kind,
                                        importance=4 if req_kind == "required" else 2))
        db.flush()
        refresh_search_vector(db, o.id)
        ids.append(o.id)
    return ids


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


def cmd_send_test_email(args) -> int:
    """Send one message straight through SMTP (no queue), so a wrong host or password shows up immediately."""
    from app.services.email import _smtp_send, smtp_summary

    print("Sending through", smtp_summary())
    try:
        _smtp_send(
            args.to,
            "SkillBridge test email",
            "<p>SkillBridge can send email. Verification codes will arrive like this one.</p>",
            "SkillBridge can send email. Verification codes will arrive like this one.",
        )
    except Exception as exc:  # noqa: BLE001 - shown to the operator
        print(f"FAILED: {type(exc).__name__}: {exc}")
        if "535" in str(exc) or "Username and Password not accepted" in str(exc):
            print("The login was refused. For Gmail, SMTP_PASSWORD must be a 16-letter app password, not your normal password.")
        return 1
    print(f"Sent to {args.to}. Check the inbox (and the spam folder).")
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
    dd = sub.add_parser("demo-data", help="Create sample data (flagged is_demo)")
    dd.add_argument("--password", help="Password for all demo accounts (random if omitted)")
    dd.add_argument("--orgs", type=int, default=0,
                    help="Generate this many verified demo organizations, each with one published internship")
    dd.add_argument("--students", type=int, default=0, help="Generate this many demo students with skills")
    dd.add_argument("--jobs", type=int, default=0,
                    help="Add this many published jobs spread over the demo organizations (works on existing demo data)")
    dd.add_argument("--per-type", type=int, default=0,
                    help="Add this many published listings of each project/event type (see --types)")
    dd.add_argument("--types", help="Comma-separated types for --per-type (default: research_project, software_project, "
                                    "open_source, hackathon, competition, collaborative_project)")
    dd.add_argument("--seed", type=int, default=2026, help="Random seed for the generated data (default 2026)")
    sub.add_parser("remove-demo-data", help="Delete demo data")
    sub.add_parser("init-model", help="Download/load the embedding model")
    sub.add_parser("expire-opportunities")
    sub.add_parser("recompute-matches")
    te = sub.add_parser("send-test-email", help="Send one test email with the current SMTP settings")
    te.add_argument("--to", required=True, help="Recipient address")
    args = ap.parse_args(argv)
    return {
        "create-admin": cmd_create_admin, "bootstrap-admin": cmd_bootstrap_admin, "seed": cmd_seed,
        "demo-data": cmd_demo_data, "remove-demo-data": cmd_remove_demo, "init-model": cmd_init_model,
        "expire-opportunities": cmd_expire, "recompute-matches": cmd_recompute,
        "send-test-email": cmd_send_test_email,
    }[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
