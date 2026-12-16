"""SMTP settings from .env: Gmail app passwords, the From address and the real send path."""
import app.services.email as email_mod
from app.core.config import settings


class FakeSMTP:
    sent: list = []

    def __init__(self, host, port, timeout=None, context=None):
        self.host, self.port = host, port
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def starttls(self, context=None):
        self.calls.append("starttls")

    def login(self, user, pw):
        self.calls.append(("login", user, pw))

    def send_message(self, msg):
        FakeSMTP.sent.append((self, msg))


def _gmail(monkeypatch, **over):
    vals = dict(SMTP_HOST="smtp.gmail.com", SMTP_PORT=587, SMTP_USER="someone@gmail.com",
                SMTP_PASSWORD="abcd efgh ijkl mnop", SMTP_TLS=True, SMTP_SSL=False,
                EMAIL_FROM="SkillBridge <no-reply@skillbridge.local>")
    vals.update(over)
    for k, v in vals.items():
        monkeypatch.setattr(settings, k, v)


def test_gmail_app_password_spaces_removed(monkeypatch):
    _gmail(monkeypatch)
    assert email_mod.smtp_password() == "abcdefghijklmnop"


def test_other_provider_password_kept(monkeypatch):
    _gmail(monkeypatch, SMTP_HOST="smtp.example.org", SMTP_PASSWORD="pass with spaces")
    assert email_mod.smtp_password() == "pass with spaces"


def test_placeholder_from_uses_login(monkeypatch):
    _gmail(monkeypatch)
    assert email_mod.sender_address() == "SkillBridge <someone@gmail.com>"


def test_explicit_from_kept(monkeypatch):
    _gmail(monkeypatch, EMAIL_FROM="Team <team@example.org>")
    assert email_mod.sender_address() == "Team <team@example.org>"


def test_mailpit_default_unchanged(monkeypatch):
    _gmail(monkeypatch, SMTP_HOST="mailpit", SMTP_PORT=1025, SMTP_USER="", SMTP_PASSWORD="", SMTP_TLS=False)
    assert email_mod.sender_address() == "SkillBridge <no-reply@skillbridge.local>"
    assert "password" not in email_mod.smtp_summary().lower()


def test_real_send_path_uses_starttls_and_login(monkeypatch):
    _gmail(monkeypatch)
    import smtplib

    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    FakeSMTP.sent.clear()
    # conftest swaps _smtp_send for an outbox; call the real function captured at import time.
    _REAL_SEND("student@gmail.com", "Code", "<p>123456</p>", "123456")
    server, msg = FakeSMTP.sent[0]
    assert (server.host, server.port) == ("smtp.gmail.com", 587)
    assert server.calls == ["starttls", ("login", "someone@gmail.com", "abcdefghijklmnop")]
    assert msg["From"] == "SkillBridge <someone@gmail.com>"
    assert msg["Message-ID"].endswith("@gmail.com>")


_REAL_SEND = email_mod._smtp_send
