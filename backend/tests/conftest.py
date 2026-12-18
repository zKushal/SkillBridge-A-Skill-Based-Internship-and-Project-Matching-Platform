"""Test fixtures. Tests run against a real PostgreSQL+pgvector database (TEST_DATABASE_URL), migrated with Alembic.

Background jobs run eagerly (TASKS_EAGER=true); SMTP is captured in-memory except where a test opts out.
"""
from __future__ import annotations

import os
import re
import uuid

os.environ.setdefault(
    "TEST_DATABASE_URL", "postgresql+psycopg://skillbridge:skillbridge_dev_password@localhost:5432/skillbridge_test"
)
os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
os.environ["TASKS_EAGER"] = "true"
os.environ["EMBEDDINGS_ENABLED"] = "false"
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/15")
os.environ["UPLOAD_DIR"] = os.environ.get("TEST_UPLOAD_DIR", "/tmp/skillbridge-test-uploads")
os.environ["JWT_SECRET_OR_SESSION_SECRET"] = "test-secret-" + "x" * 32
os.environ["APP_ENV"] = "test"

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402

from app.core import ratelimit  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.database.session import SessionLocal  # noqa: E402
from app.matching import semantic  # noqa: E402

BACKEND = os.path.dirname(os.path.dirname(__file__))
OUTBOX: list[dict] = []


def _alembic_cfg() -> Config:
    cfg = Config(os.path.join(BACKEND, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(BACKEND, "migrations"))
    return cfg


@pytest.fixture(scope="session", autouse=True)
def database():
    eng = create_engine(settings.DATABASE_URL)
    with eng.begin() as c:
        c.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        c.execute(text("CREATE SCHEMA public"))
    command.upgrade(_alembic_cfg(), "head")
    from app.services.seed import seed_all

    with SessionLocal() as db:
        seed_all(db)
    yield eng
    eng.dispose()


RESET_SQL = """
TRUNCATE users, organizations, stored_files, email_logs, email_otps, audit_logs, reports, content_moderation, admin_reviews,
         skill_suggestion_reviews, login_history, matching_configurations, ai_model_status CASCADE;
DELETE FROM skills WHERE source <> 'seed';
UPDATE platform_settings SET value = '{"value": false}' WHERE key = 'opportunity_moderation_required';
INSERT INTO matching_configurations (id, required_weight, preferred_weight, proficiency_weight, education_weight,
       preference_weight, related_credit, semantic_credit, semantic_threshold, notify_min_score, is_active, created_at, updated_at)
VALUES (gen_random_uuid(), 60, 15, 10, 10, 5, 0.5, 0.4, 0.72, 40, true, now(), now());
"""


@pytest.fixture(autouse=True)
def clean(database, monkeypatch):
    with database.begin() as c:
        for stmt in RESET_SQL.split(";"):
            if stmt.strip():
                c.execute(text(stmt))
    # TRUNCATE ... CASCADE also clears tables that reference users (e.g. curated project ideas); re-seed them.
    from app.database.session import SessionLocal
    from app.services.seed import seed_all

    with SessionLocal() as s:
        seed_all(s)
        s.commit()
    from app.matching.normalizer import invalidate_index

    invalidate_index()
    ratelimit.reset_memory()
    try:
        import redis

        redis.Redis.from_url(settings.REDIS_URL).flushdb()
    except Exception:
        pass
    semantic.set_provider(None, status="disabled")
    OUTBOX.clear()

    def fake_send(to, subject, html, text_):
        OUTBOX.append({"to": to, "subject": subject, "html": html, "text": text_})

    monkeypatch.setattr("app.services.email._smtp_send", fake_send)
    yield


@pytest.fixture
def outbox():
    return OUTBOX


@pytest.fixture
def db():
    s = SessionLocal()
    yield s
    s.close()


class Api:
    """TestClient wrapper that sends the CSRF header from the sb_csrf cookie (like the frontend does)."""

    def __init__(self):
        from app.main import app

        self.c = TestClient(app, base_url="http://testserver")

    def _h(self, headers=None):
        h = dict(headers or {})
        tok = self.c.cookies.get(settings.CSRF_COOKIE_NAME)
        if tok:
            h["X-CSRF-Token"] = tok
        return h

    def get(self, url, **kw):
        return self.c.get("/api/v1" + url, **kw)

    def post(self, url, json=None, headers=None, **kw):
        return self.c.post("/api/v1" + url, json=json, headers=self._h(headers), **kw)

    def put(self, url, json=None, headers=None, **kw):
        return self.c.put("/api/v1" + url, json=json, headers=self._h(headers), **kw)

    def patch(self, url, json=None, headers=None, **kw):
        return self.c.patch("/api/v1" + url, json=json, headers=self._h(headers), **kw)

    def delete(self, url, headers=None, **kw):
        return self.c.delete("/api/v1" + url, headers=self._h(headers), **kw)


@pytest.fixture
def api_factory():
    return Api


@pytest.fixture
def api():
    return Api()


PASSWORD = "Str0ng!Passw0rd"


def token_from(outbox, kind: str, to: str) -> str:
    for m in reversed(outbox):
        if m["to"] == to:
            found = re.search(rf"/{kind}\?token=([A-Za-z0-9_\-]+)", m["text"])
            if found:
                return found.group(1)
    raise AssertionError(f"No {kind} email for {to}: {[x['subject'] for x in outbox]}")


def otp_from(outbox, to: str) -> str:
    for m in reversed(outbox):
        if m["to"] == to:
            found = re.search(r"^\s+(\d{6})\s*$", m["text"], re.M)
            if found:
                return found.group(1)
    raise AssertionError(f"No verification code email for {to}: {[x['subject'] for x in outbox]}")


def register_student(api: Api, outbox, email: str | None = None, name="Test Student", **extra) -> dict:
    """Student registration: request the emailed code, then register with it (the account starts verified)."""
    email = email or f"student-{uuid.uuid4().hex[:8]}@example.com"
    r = api.post("/auth/register/student/send-otp", json={"email": email})
    assert r.status_code == 200, r.text
    payload = {"full_name": name, "email": email, "phone": "+977 9800000001", "password": PASSWORD,
               "confirm_password": PASSWORD, "country": "Nepal", "location": "Kathmandu", "accept_terms": True,
               "otp": otp_from(outbox, email.lower())}
    payload.update(extra)
    r = api.post("/auth/register/student", json=payload)
    assert r.status_code == 201, r.text
    return {"email": email, **r.json()}


def tiny_pdf(text_: str = "Certificate of registration") -> bytes:
    """Build a minimal valid PDF containing `text_` (extractable by pypdf)."""
    content = f"BT /F1 12 Tf 72 720 Td ({text_}) Tj ET".encode()
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = b"%PDF-1.4\n"
    offsets = []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs)+1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    return out


def tiny_png() -> bytes:
    import io

    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (8, 8), (40, 80, 200)).save(buf, "PNG")
    return buf.getvalue()


def register_provider(api: Api, outbox, email: str | None = None, org_name="Acme Software Pvt Ltd", verify=True) -> dict:
    import json

    email = email or f"hr-{uuid.uuid4().hex[:8]}@acme.example"
    send = api.post("/auth/register/provider/send-otp", json={"email": email})
    assert send.status_code == 200, send.text
    code = otp_from(outbox, email)
    data = {"full_name": "Hari Recruiter", "email": email, "phone": "+977 9800000002", "password": PASSWORD,
            "confirm_password": PASSWORD, "organization_name": org_name, "organization_type": "company",
            "registration_number": "REG-12345", "pan_vat_number": "600000001", "website": "https://acme.example",
            "description": "Acme builds software products for local businesses and NGOs.", "address": "Baneshwor", "otp": code,
            "country": "Nepal", "province": "Bagmati", "city": "Kathmandu", "industry": "Software", "accept_terms": True}
    files = {"registration_certificate": ("certificate.pdf", tiny_pdf(), "application/pdf"),
             "logo": ("logo.png", tiny_png(), "image/png")}
    r = api.c.post("/api/v1/auth/register/provider", data={"data": json.dumps(data)}, files=files)
    assert r.status_code == 201, r.text
    me = r.json()
    return {"email": email, "org_id": me["memberships"][0]["organization_id"], **me}


def make_admin(api: Api, email="admin@skillbridge.example.com") -> None:
    from app.cli import _create_admin

    _create_admin(email, "Admin User", PASSWORD, must_change=False)
    r = api.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text


def verified_provider(api_factory, outbox, org_name="Acme Software Pvt Ltd"):
    """Provider whose organization has been approved by an administrator."""
    prov = api_factory()
    p = register_provider(prov, outbox, org_name=org_name)
    assert prov.post(f"/organization-verification/{p['org_id']}/submit", json={"note": "Please review"}).status_code == 200
    admin = api_factory()
    make_admin(admin, email=f"admin-{uuid.uuid4().hex[:6]}@skillbridge.example.com")
    r = admin.post(f"/admin/organizations/{p['org_id']}/decision", json={"decision": "approve", "notes": "Docs valid"})
    assert r.status_code == 200, r.text
    return prov, p, admin


def opportunity_payload(**over) -> dict:
    from datetime import datetime, timedelta, timezone

    d = {
        "title": "Python Developer Internship", "opportunity_type": "internship",
        "short_description": "Work with our backend team on Python services.",
        "description": "You will build internal tools with Python and MySQL, write tests and learn code review practices.",
        "responsibilities": "Write Python code\nWrite SQL queries\nTest features", "requirements": "Python and MySQL basics",
        "experience_level": "entry", "vacancies": 2, "compensation": "paid", "compensation_min": 15000,
        "compensation_max": 20000, "currency": "NPR", "pay_frequency": "monthly", "duration": "6 months",
        "duration_months": 6, "work_arrangement": "hybrid", "location": "Kathmandu, Nepal", "city": "Kathmandu",
        "country": "Nepal", "application_deadline": (datetime.now(timezone.utc) + timedelta(days=20)).isoformat(),
        "skills": [
            {"name": "Python", "kind": "required", "importance": 5},
            {"name": "MySQL", "kind": "required", "importance": 4},
            {"name": "Basic Programming", "kind": "required", "importance": 3},
            {"name": "Git", "kind": "preferred", "importance": 2},
        ],
        "questions": [{"question": "Why are you interested?", "question_type": "textarea", "is_required": True}],
    }
    d.update(over)
    return d


def add_skills(api: Api, skills: dict[str, str]) -> None:
    for name, prof in skills.items():
        r = api.post("/skills/me", json={"name": name, "proficiency": prof})
        assert r.status_code == 201, r.text
