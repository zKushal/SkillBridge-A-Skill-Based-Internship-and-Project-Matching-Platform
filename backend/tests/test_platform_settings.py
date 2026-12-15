"""Every admin platform setting has a real effect (no settings that do nothing)."""
from sqlalchemy import func, select

from app.models import EmailLog
from tests.conftest import add_skills, make_admin, opportunity_payload, register_student, verified_provider
from tests.test_applications import _apply, _published


def _set(admin, key, value):
    r = admin.put("/admin/settings", json={"key": key, "value": value})
    assert r.status_code == 200, r.text


def test_withdrawal_setting_is_enforced(api_factory, outbox):
    prov, p, admin = verified_provider(api_factory, outbox)
    o = _published(prov, p["org_id"])
    stu = api_factory()
    register_student(stu, outbox, email="withdraw@example.com")
    a = _apply(stu, o).json()
    _set(admin, "application_withdrawal_allowed", False)
    r = stu.post(f"/applications/mine/{a['id']}/withdraw", json={"reason": "Changed my mind"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "withdrawal_disabled"
    _set(admin, "application_withdrawal_allowed", True)
    assert stu.post(f"/applications/mine/{a['id']}/withdraw", json={"reason": "Changed my mind"}).status_code == 200


def test_default_match_threshold_applies_to_new_preferences(api_factory, outbox):
    admin = api_factory()
    make_admin(admin, email="settings-admin@skillbridge.example.com")
    _set(admin, "default_match_notify_threshold", 65)
    stu = api_factory()
    register_student(stu, outbox, email="threshold@example.com")
    assert stu.get("/notifications/preferences").json()["min_match_score"] == 65


def test_daily_match_email_cap(api_factory, outbox, db):
    prov, p, admin = verified_provider(api_factory, outbox)
    _set(admin, "max_daily_match_emails", 1)
    stu = api_factory()
    s = register_student(stu, outbox, email="cap@example.com")
    add_skills(stu, {"Python": "intermediate", "MySQL": "intermediate", "C": "beginner", "Git": "beginner"})
    _published(prov, p["org_id"], title="Python Intern A")
    _published(prov, p["org_id"], title="Python Intern B")
    emails = db.scalar(select(func.count()).select_from(EmailLog).where(EmailLog.to_email == s["email"], EmailLog.template == "new_match"))
    assert emails == 1
    # both matches are still visible in the app
    titles = [n["title"] for n in stu.get("/notifications").json()["items"] if n["title"].startswith("New match")]
    assert len(titles) == 2


def test_public_settings_expose_banner_and_support_email(api_factory, outbox, api):
    admin = api_factory()
    make_admin(admin, email="banner-admin@skillbridge.example.com")
    _set(admin, "maintenance_banner", "Scheduled maintenance on Saturday 22:00")
    _set(admin, "support_email", "help@skillbridge.example.com")
    d = api.get("/settings/public").json()
    assert d["maintenance_banner"].startswith("Scheduled maintenance")
    assert d["support_email"] == "help@skillbridge.example.com"
