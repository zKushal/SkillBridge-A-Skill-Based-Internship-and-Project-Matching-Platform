from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update

from app.core.config import settings
from app.models import EmailLog, EmailOtp, LoginHistory, User, UserSession
from tests.conftest import PASSWORD, make_admin, otp_from, register_provider, register_student, token_from


def test_student_registration_requires_emailed_code(api, outbox, db):
    base = {"full_name": "Asha Student", "email": "Asha@Example.com", "phone": "+977 9811111111", "password": PASSWORD,
            "confirm_password": PASSWORD, "country": "Nepal", "location": "Pokhara", "accept_terms": True}
    # no code at all -> validation error; a made-up code before any was sent -> refused, nothing created
    assert api.post("/auth/register/student", json=base).status_code == 422
    r = api.post("/auth/register/student", json=base | {"otp": "123456"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "otp_expired"
    assert db.scalar(select(User.id)) is None
    assert api.post("/auth/register/student/send-otp", json={"email": "Asha@Example.com"}).status_code == 200
    code = otp_from(outbox, "asha@example.com")
    # the code is stored hashed and redacted from the email log
    log = db.scalar(select(EmailLog).where(EmailLog.template == "registration_otp"))
    assert log.contains_secret and code not in log.body_text and code not in log.subject and log.status.value == "sent"
    assert db.scalar(select(EmailOtp.code_hash)) != code
    wrong = "000000" if code != "000000" else "111111"
    r = api.post("/auth/register/student", json=base | {"otp": wrong})
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_otp" and "4 attempts left" in r.json()["error"]["message"]
    assert db.scalar(select(User.id)) is None
    r = api.post("/auth/register/student", json=base | {"otp": code})
    assert r.status_code == 201, r.text
    me = r.json()
    assert me["email"] == "asha@example.com" and me["roles"] == ["student"]
    assert me["email_verified"] is True and me["status"] == "active" and me["onboarding_completed"] is False
    assert api.get("/student-profiles/me").status_code == 200
    assert any("Welcome" in m["subject"] for m in outbox)
    assert not any("verify-email?token=" in m["text"] for m in outbox)  # no second verification step
    # the code is single-use
    api.post("/auth/logout")
    r = api.post("/auth/register/student", json=base | {"email": "other@example.com", "otp": code})
    assert r.status_code == 400


def test_otp_lockout_cooldown_and_expiry(api_factory, outbox, db, monkeypatch):
    a = api_factory()
    base = {"full_name": "Bina", "email": "bina@example.com", "phone": "+977 9811111111", "password": PASSWORD,
            "confirm_password": PASSWORD, "country": "Nepal", "location": "Pokhara", "accept_terms": True}
    assert a.post("/auth/register/student/send-otp", json={"email": "bina@example.com"}).status_code == 200
    code = otp_from(outbox, "bina@example.com")
    # a second code within the cooldown is refused
    r = a.post("/auth/register/student/send-otp", json={"email": "bina@example.com"})
    assert r.status_code == 429 and r.json()["error"]["code"] == "otp_cooldown"
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(settings.OTP_MAX_ATTEMPTS):
        assert a.post("/auth/register/student", json=base | {"otp": wrong}).status_code == 400
    # after too many wrong guesses even the right code is refused
    r = a.post("/auth/register/student", json=base | {"otp": code})
    assert r.status_code == 400 and r.json()["error"]["code"] == "otp_locked"
    # a new code (after the cooldown) works, and replaces the old one
    db.execute(update(EmailOtp).values(created_at=datetime.now(timezone.utc) - timedelta(minutes=2)))
    db.commit()
    assert a.post("/auth/register/student/send-otp", json={"email": "bina@example.com"}).status_code == 200
    code2 = otp_from(outbox, "bina@example.com")
    # expired codes are refused
    db.execute(update(EmailOtp).where(EmailOtp.consumed_at.is_(None)).values(expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)))
    db.commit()
    r = a.post("/auth/register/student", json=base | {"otp": code2})
    assert r.status_code == 400 and r.json()["error"]["code"] == "otp_expired"


def test_otp_not_sent_for_registered_email(api, outbox):
    register_student(api, outbox, email="taken@example.com")
    outbox.clear()
    r = api.post("/auth/register/student/send-otp", json={"email": "TAKEN@example.com"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "email_taken"
    assert outbox == []


def test_registration_validation_errors(api):
    r = api.post("/auth/register/student", json={
        "full_name": "A", "email": "not-an-email", "phone": "abc", "password": "short", "confirm_password": "x",
        "country": "Nepal", "location": "KTM", "accept_terms": False})
    assert r.status_code == 422
    fields = {d["field"] for d in r.json()["error"]["details"]}
    assert {"full_name", "email", "phone", "password", "accept_terms"} <= fields


def test_duplicate_email_rejected(api, outbox):
    register_student(api, outbox, email="dup@example.com")
    r = api.post("/auth/register/student", json={
        "full_name": "Another", "email": "DUP@example.com", "phone": "+977 98", "password": PASSWORD,
        "confirm_password": PASSWORD, "country": "Nepal", "location": "KTM", "accept_terms": True, "otp": "123456"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "email_taken"


def test_provider_registration_creates_org_and_private_document(api, outbox, db):
    p = register_provider(api, outbox, verify=False)
    assert p["roles"] == ["provider"]
    m = p["memberships"][0]
    assert m["role"] == "owner" and m["verification_status"] == "pending_email_verification"
    docs = api.get(f"/organizations/{p['org_id']}/documents")
    assert docs.status_code == 403  # email not verified yet
    tok = token_from(outbox, "verify-email", p["email"])
    api.post("/auth/verify-email", json={"token": tok})
    me = api.get("/auth/me").json()
    assert me["memberships"][0]["verification_status"] == "email_verified"
    docs = api.get(f"/organizations/{p['org_id']}/documents").json()
    assert len(docs) == 1 and docs[0]["document_type"] == "registration_certificate"
    assert "storage_key" not in str(docs) and "/" not in docs[0]["file_name"]


def test_login_logout_and_login_history(api_factory, outbox, db):
    a = api_factory()
    s = register_student(a, outbox, email="login@example.com")
    b = api_factory()
    assert b.post("/auth/login", json={"email": "login@example.com", "password": "wrong-Password1"}).status_code == 401
    r = b.post("/auth/login", json={"email": "LOGIN@example.com", "password": PASSWORD})
    assert r.status_code == 200
    cookie = r.headers.get("set-cookie", "")
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie
    assert b.get("/auth/me").status_code == 200
    assert b.post("/auth/logout").status_code == 200
    assert b.get("/auth/me").status_code == 401
    rows = db.scalars(select(LoginHistory).where(LoginHistory.email_attempted == "login@example.com")).all()
    assert sorted(r.success for r in rows) == [False, True]


def test_session_rotation_and_expiry(api_factory, outbox, db):
    a = api_factory()
    register_student(a, outbox, email="sess@example.com")
    old = a.c.cookies.get(settings.SESSION_COOKIE_NAME)
    a.post("/auth/login", json={"email": "sess@example.com", "password": PASSWORD})
    assert a.c.cookies.get(settings.SESSION_COOKIE_NAME) != old  # rotated on login
    assert a.get("/auth/me").status_code == 200
    # expire all sessions in the database -> unauthenticated
    db.execute(update(UserSession).values(expires_at=datetime.now(timezone.utc) - timedelta(minutes=1)))
    db.commit()
    assert a.get("/auth/me").status_code == 401


def test_csrf_required_for_unsafe_requests(api, outbox):
    register_student(api, outbox)
    r = api.c.put("/api/v1/student-profiles/me", json={"headline": "x"})  # no X-CSRF-Token header
    assert r.status_code == 403 and r.json()["error"]["code"] == "csrf_failed"
    r = api.c.put("/api/v1/student-profiles/me", json={"headline": "x"}, headers={"X-CSRF-Token": "forged"})
    assert r.status_code == 403
    assert api.put("/student-profiles/me", json={"headline": "Aspiring developer"}).status_code == 200


def test_password_reset_flow(api_factory, outbox, db):
    a = api_factory()
    register_student(a, outbox, email="reset@example.com")
    b = api_factory()
    # unknown emails get the same response (no account enumeration)
    assert b.post("/auth/forgot-password", json={"email": "nobody@example.com"}).status_code == 200
    assert b.post("/auth/forgot-password", json={"email": "reset@example.com"}).status_code == 200
    tok = token_from(outbox, "reset-password", "reset@example.com")
    new = "N3w!Password99"
    assert b.post("/auth/reset-password", json={"token": tok, "password": new, "confirm_password": new}).status_code == 200
    assert b.post("/auth/reset-password", json={"token": tok, "password": new, "confirm_password": new}).status_code == 400
    assert a.get("/auth/me").status_code == 401  # existing sessions invalidated
    assert b.post("/auth/login", json={"email": "reset@example.com", "password": PASSWORD}).status_code == 401
    assert b.post("/auth/login", json={"email": "reset@example.com", "password": new}).status_code == 200


def test_change_password_revokes_other_sessions(api_factory, outbox):
    a = api_factory()
    register_student(a, outbox, email="chg@example.com")
    b = api_factory()
    b.post("/auth/login", json={"email": "chg@example.com", "password": PASSWORD})
    new = "Ch4nged!Password"
    r = a.post("/auth/change-password", json={"current_password": PASSWORD, "password": new, "confirm_password": new})
    assert r.status_code == 200
    assert a.get("/auth/me").status_code == 200  # current session rotated, still signed in
    assert b.get("/auth/me").status_code == 401


def test_login_rate_limited(api_factory, outbox):
    a = api_factory()
    codes = [a.post("/auth/login", json={"email": "rl@example.com", "password": "Wrong!Pass123"}).status_code
             for _ in range(settings.RATE_LIMIT_LOGIN_PER_15MIN + 1)]
    assert codes[-1] == 429 and codes[0] == 401


def test_suspended_user_cannot_login(api_factory, outbox, db):
    a = api_factory()
    s = register_student(a, outbox, email="sus@example.com")
    admin = api_factory()
    make_admin(admin)
    r = admin.post(f"/admin/users/{s['id']}/status", json={"action": "suspend", "reason": "Spam"})
    assert r.status_code == 200
    assert a.get("/auth/me").status_code in (401, 403)
    r = api_factory().post("/auth/login", json={"email": "sus@example.com", "password": PASSWORD})
    assert r.status_code == 403 and r.json()["error"]["code"] == "account_suspended"


def test_bootstrap_admin_is_one_time_and_requires_password_change(api_factory, monkeypatch, db):
    from app import cli

    monkeypatch.setattr(settings, "BOOTSTRAP_ADMIN_EMAIL", "boot@skillbridge.example.com")
    monkeypatch.setattr(settings, "BOOTSTRAP_ADMIN_PASSWORD", "B00tstrap!Pass")
    assert cli.cmd_bootstrap_admin(None) == 0
    u = db.scalar(select(User).where(User.email == "boot@skillbridge.example.com"))
    assert u.must_change_password and "admin" in u.role_names
    first_hash = u.password_hash
    monkeypatch.setattr(settings, "BOOTSTRAP_ADMIN_PASSWORD", "Different!Pass1")
    assert cli.cmd_bootstrap_admin(None) == 0  # skipped: an admin exists
    db.expire_all()
    assert db.get(User, u.id).password_hash == first_hash
    a = api_factory()
    assert a.post("/auth/login", json={"email": "boot@skillbridge.example.com", "password": "B00tstrap!Pass"}).status_code == 200
    assert a.get("/admin/stats").json()["error"]["code"] == "password_change_required"
    new = "Admin!Secure123"
    a.post("/auth/change-password", json={"current_password": "B00tstrap!Pass", "password": new, "confirm_password": new})
    assert a.get("/admin/stats").status_code == 200


def test_passwords_are_hashed_with_argon2id(db, api, outbox):
    register_student(api, outbox, email="hash@example.com")
    u = db.scalar(select(User).where(User.email == "hash@example.com"))
    assert u.password_hash.startswith("$argon2id$") and PASSWORD not in u.password_hash
