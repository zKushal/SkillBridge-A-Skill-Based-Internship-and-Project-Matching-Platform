import uuid

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.database.session import SessionLocal
from app.models import AuditLog, EmailLog, Skill, UserSkill
from app.models.enums import EmailStatus
from app.services.email import deliver, queue_email
from app.storage.local import LocalStorage
from tests.conftest import PASSWORD, add_skills, make_admin, otp_from, register_provider, register_student, tiny_png


# ----------------------------------------------------------------- role / route protection
def test_role_based_route_denial(api_factory, outbox):
    anon, stu, prov = api_factory(), api_factory(), api_factory()
    register_student(stu, outbox)
    p = register_provider(prov, outbox)
    assert anon.get("/admin/stats").status_code == 401
    assert stu.get("/admin/stats").status_code == 403
    assert prov.get("/admin/users").status_code == 403
    assert stu.post(f"/organizations/{p['org_id']}/opportunities", json={}).status_code in (403, 404, 422)
    assert prov.get("/student-profiles/me").status_code == 403
    assert prov.get("/recommendations").status_code == 403
    assert anon.get("/skills/me").status_code == 401


def test_role_in_request_body_is_ignored(api, outbox):
    s = register_student(api, outbox, roles=["admin"], role="admin", is_admin=True)
    me = api.get("/auth/me").json()
    assert me["roles"] == ["student"], me
    assert api.get("/admin/stats").status_code == 403
    assert s["roles"] == ["student"]


def test_csrf_required_for_unsafe_methods(api, outbox):
    register_student(api, outbox)
    r = api.c.put("/api/v1/student-profiles/me", json={"headline": "x"})  # no CSRF header
    assert r.status_code == 403 and r.json()["error"]["code"] == "csrf_failed"
    r = api.c.put("/api/v1/student-profiles/me", json={"headline": "x"}, headers={"X-CSRF-Token": "wrong"})
    assert r.status_code == 403


def test_security_headers_and_cookie_flags(api, outbox):
    register_student(api, outbox, email="headers@example.com")
    r = api.post("/auth/login", json={"email": "headers@example.com", "password": PASSWORD})
    cookie = r.headers.get("set-cookie", "")
    assert "HttpOnly" in cookie and "SameSite" in cookie
    h = api.get("/health").headers
    assert h["x-content-type-options"] == "nosniff" and h["x-frame-options"] == "DENY"


def test_storage_rejects_path_traversal(tmp_path):
    st = LocalStorage(tmp_path)
    for bad in ("../etc/passwd", "/etc/passwd", "a/../../b", "../../tmp/x"):
        with pytest.raises(Exception):
            st.save(bad, b"x")


def test_upload_size_and_type_limits(api, outbox, monkeypatch):
    register_student(api, outbox)
    monkeypatch.setattr(settings, "MAX_IMAGE_MB", 0.0001)
    r = api.c.post("/api/v1/student-profiles/me/photo", files={"file": ("me.png", tiny_png() + b"\0" * 2000, "image/png")},
                   headers=api._h())
    assert r.status_code in (400, 413)
    r = api.c.post("/api/v1/student-profiles/me/photo", files={"file": ("x.svg", b"<svg onload=alert(1)>", "image/svg+xml")},
                   headers=api._h())
    assert r.status_code == 400


def test_sql_injection_like_input_is_harmless(api_factory, outbox):
    anon = api_factory()
    r = anon.get("/opportunity-search", params={"q": "'; DROP TABLE users; --"})
    assert r.status_code == 200 and r.json()["total"] == 0
    r = anon.get("/skills", params={"q": "%' OR 1=1 --"})
    assert r.status_code == 200


def test_unknown_file_returns_404(api):
    assert api.get(f"/uploads/{uuid.uuid4()}").status_code == 404


# ----------------------------------------------------------------- admin
def test_admin_suspends_user_and_sessions_are_revoked(api_factory, outbox, db):
    stu, admin = api_factory(), api_factory()
    s = register_student(stu, outbox)
    make_admin(admin)
    assert admin.post(f"/admin/users/{s['id']}/status", json={"action": "suspend"}).status_code == 400  # reason required
    r = admin.post(f"/admin/users/{s['id']}/status", json={"action": "suspend", "reason": "Spam"})
    assert r.status_code == 200 and r.json()["status"] == "suspended"
    assert stu.get("/auth/me").status_code == 401
    login = api_factory().post("/auth/login", json={"email": s["email"], "password": PASSWORD})
    assert login.status_code == 403
    assert db.scalar(select(AuditLog).where(AuditLog.action == "admin.user.suspend"))
    assert admin.post(f"/admin/users/{s['id']}/status", json={"action": "unsuspend"}).json()["status"] == "active"


def test_admin_cannot_suspend_self(api):
    make_admin(api)
    me = api.get("/auth/me").json()
    assert api.post(f"/admin/users/{me['id']}/status", json={"action": "suspend", "reason": "x"}).status_code == 400


def test_matching_weights_validation(api):
    make_admin(api)
    bad = {"required_weight": 50, "preferred_weight": 15, "proficiency_weight": 10, "education_weight": 10, "preference_weight": 5}
    assert api.put("/admin/matching/config", json=bad).status_code == 422
    low = {"required_weight": 20, "preferred_weight": 40, "proficiency_weight": 20, "education_weight": 10, "preference_weight": 10}
    assert api.put("/admin/matching/config", json=low).status_code == 422
    ok = {"required_weight": 65, "preferred_weight": 10, "proficiency_weight": 10, "education_weight": 10,
          "preference_weight": 5, "recompute": False}
    r = api.put("/admin/matching/config", json=ok)
    assert r.status_code == 200 and r.json()["active"]["required_weight"] == 65


def test_admin_skill_merge_keeps_higher_proficiency(api_factory, outbox, db):
    admin, stu = api_factory(), api_factory()
    make_admin(admin)
    register_student(stu, outbox)
    a = admin.post("/admin/skills", json={"name": "FooLang", "aliases": ["foo-lang"]}).json()
    b = admin.post("/admin/skills", json={"name": "Foo Language"}).json()
    add_skills(stu, {"FooLang": "advanced", "Foo Language": "beginner"})
    r = admin.post("/admin/skills/merge", json={"source_id": a["id"], "target_id": b["id"]})
    assert r.status_code == 200, r.text
    skills = stu.get("/skills/me").json()
    assert [(s["name"], s["proficiency"]) for s in skills] == [("Foo Language", "advanced")]
    # source name and alias now resolve to the target
    res = stu.post("/skills/resolve", json={"names": ["foo-lang", "FooLang"]}).json()
    assert [x["name"] for x in res] == ["Foo Language", "Foo Language"]
    assert db.get(Skill, uuid.UUID(a["id"])).merged_into_id is not None
    assert admin.post("/admin/skills/merge", json={"source_id": b["id"], "target_id": b["id"]}).status_code == 422


def test_skill_suggestion_review(api_factory, outbox, db):
    admin, stu = api_factory(), api_factory()
    make_admin(admin)
    register_student(stu, outbox)
    add_skills(stu, {"Zyxwv Framework": "beginner"})
    sug = admin.get("/admin/skill-suggestions").json()
    assert any(s["raw_name"] == "Zyxwv Framework" for s in sug)
    target = db.scalar(select(Skill).where(Skill.name == "Python"))
    sid = next(s["id"] for s in sug if s["raw_name"] == "Zyxwv Framework")
    r = admin.post(f"/admin/skill-suggestions/{sid}", json={"action": "map", "target_skill_id": str(target.id)})
    assert r.status_code == 200, r.text
    assert {s["name"] for s in stu.get("/skills/me").json()} == {"Python"}


def test_admin_settings_whitelist_and_audit(api):
    make_admin(api)
    assert api.put("/admin/settings", json={"key": "not_a_setting", "value": True}).status_code == 400
    settings_ = api.get("/admin/settings").json()
    key = next(s["key"] for s in settings_ if s["type"] == "bool")
    assert api.put("/admin/settings", json={"key": key, "value": "yes"}).status_code == 400
    r = api.put("/admin/settings", json={"key": key, "value": True})
    assert r.status_code == 200, r.text
    assert next(s for s in r.json() if s["key"] == key)["value"] is True
    logs = api.get("/admin/audit-logs").json()["items"]
    assert any(l["action"].startswith("admin.setting") for l in logs)


def test_admin_stats_reflect_real_data(api_factory, outbox):
    admin = api_factory()
    make_admin(admin)
    before = admin.get("/admin/stats").json()
    register_student(api_factory(), outbox)
    after = admin.get("/admin/stats").json()
    assert after["users"]["students"] == before["users"]["students"] + 1


# ----------------------------------------------------------------- email
def test_email_retry_then_success(monkeypatch, outbox):
    calls = {"n": 0}

    def flaky(to, subject, html, text_):
        calls["n"] += 1
        if calls["n"] < 3:
            raise ConnectionError("SMTP down")
        outbox.append({"to": to, "subject": subject, "html": html, "text": text_})

    monkeypatch.setattr("app.services.email._smtp_send", flaky)
    with SessionLocal() as db:
        e = queue_email(db, to="retry@example.com", template="new_match",
                        context={"title": "T", "org": "O", "score": "80", "matched": "Python", "missing": "", "opp_id": "x"})
        db.commit()  # eager task runs after commit: attempt 1 fails
        db.refresh(e)
        assert e.status == EmailStatus.RETRYING and e.attempts == 1 and "SMTP down" in e.last_error
        assert deliver(db, e.id) is False
        assert deliver(db, e.id) is True
        db.refresh(e)
        assert e.status == EmailStatus.SENT and e.attempts == 3 and e.sent_at
    assert [m["to"] for m in outbox] == ["retry@example.com"]


def test_email_fails_after_max_retries(monkeypatch):
    def down(*a):
        raise ConnectionError("SMTP down")

    monkeypatch.setattr("app.services.email._smtp_send", down)
    with SessionLocal() as db:
        e = queue_email(db, to="fail@example.com", template="new_match",
                        context={"title": "T", "org": "O", "score": "80", "matched": "", "missing": "", "opp_id": "x"})
        db.commit()
        for _ in range(settings.EMAIL_MAX_RETRIES):
            deliver(db, e.id)
        db.refresh(e)
        assert e.status == EmailStatus.FAILED and e.attempts == settings.EMAIL_MAX_RETRIES


def test_email_dedupe_and_secret_redaction(api, outbox):
    with SessionLocal() as db:
        ctx = {"title": "T", "org": "O", "score": "80", "matched": "", "missing": "", "opp_id": "x"}
        assert queue_email(db, to="d@example.com", template="new_match", context=ctx, dedupe_key="k1")
        db.commit()
        assert queue_email(db, to="d@example.com", template="new_match", context=ctx, dedupe_key="k1") is None
        db.commit()
    s = register_student(api, outbox)
    with SessionLocal() as db:
        log = db.scalar(select(EmailLog).where(EmailLog.to_email == s["email"], EmailLog.template == "registration_otp"))
        code = otp_from(outbox, s["email"])
        assert log.contains_secret and code not in log.body_html and code not in log.body_text
    assert any(code in m["text"] for m in outbox if m["to"] == s["email"])  # but the real email had the code


def test_passwords_are_hashed(api, outbox, db):
    from app.models import User

    s = register_student(api, outbox)
    u = db.get(User, uuid.UUID(str(s["id"])))
    assert u.password_hash.startswith("$argon2id$") and PASSWORD not in u.password_hash


def test_unknown_user_skill_rows_cannot_be_injected(api_factory, outbox, db):
    # approving a skill id that was not extracted from the resume is skipped
    stu = api_factory()
    register_student(stu, outbox)
    py = db.scalar(select(Skill).where(Skill.name == "Python"))
    r = stu.post(f"/resumes/{uuid.uuid4()}/approve-skills", json={"skill_ids": [str(py.id)]})
    assert r.status_code == 404
    assert db.scalar(select(UserSkill.id)) is None
