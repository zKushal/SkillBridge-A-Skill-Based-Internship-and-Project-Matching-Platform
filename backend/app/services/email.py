"""Email queueing and delivery with logging, retry and de-duplication.

Secret-bearing emails (verification / reset links) are stored *redacted* in email_logs;
the real body travels only through the task payload.
"""
from __future__ import annotations

import logging
import smtplib
import ssl
import uuid
from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import formataddr, make_msgid, parseaddr

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.emails.templates import TEMPLATES
from app.models import EmailLog
from app.models.enums import EmailStatus
from app.tasks.dispatch import defer

log = logging.getLogger("skillbridge.email")
SEND_TASK = "app.tasks.jobs.send_email"


def queue_email(
    db: Session,
    *,
    to: str,
    template: str,
    context: dict,
    user_id: uuid.UUID | None = None,
    dedupe_key: str | None = None,
    secret: bool = False,
) -> EmailLog | None:
    if dedupe_key and db.scalar(select(EmailLog.id).where(EmailLog.dedupe_key == dedupe_key)):
        return None
    subject, html, text = TEMPLATES[template](context)
    entry = EmailLog(
        user_id=user_id,
        to_email=to,
        subject=subject,
        template=template,
        body_html="[redacted: contains a one-time link]" if secret else html,
        body_text="[redacted: contains a one-time link]" if secret else text,
        status=EmailStatus.QUEUED,
        dedupe_key=dedupe_key,
        contains_secret=secret,
    )
    db.add(entry)
    db.flush()
    if secret:
        defer(db, SEND_TASK, str(entry.id), html, text)
    else:
        defer(db, SEND_TASK, str(entry.id))
    return entry


def smtp_password() -> str:
    """Gmail shows app passwords as four groups ("abcd efgh ijkl mnop"); accept them pasted with spaces."""
    pw = settings.SMTP_PASSWORD.strip()
    if settings.SMTP_HOST.strip().lower().endswith(("gmail.com", "googlemail.com")):
        pw = pw.replace(" ", "")
    return pw


def sender_address() -> str:
    """The From header. Real providers (Gmail, Outlook, ...) reject or rewrite a From address the login does
    not own, so while EMAIL_FROM is still the local placeholder, send as the SMTP login instead."""
    name, addr = parseaddr(settings.EMAIL_FROM)
    user = settings.SMTP_USER.strip()
    if user and "@" in user and (not addr or addr.lower().endswith("@skillbridge.local")):
        return formataddr((name or settings.APP_NAME, user))
    return settings.EMAIL_FROM


def smtp_summary() -> str:
    """Where email goes, for logs and the test command. Never includes the password."""
    mode = "SSL" if settings.SMTP_SSL else ("STARTTLS" if settings.SMTP_TLS else "plain")
    login = f"as {settings.SMTP_USER}" if settings.SMTP_USER else "without login"
    return f"{settings.SMTP_HOST}:{settings.SMTP_PORT} ({mode}, {login}), From: {sender_address()}"


def _smtp_send(to: str, subject: str, html: str, text: str) -> None:
    sender = sender_address()
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = to
    domain = parseaddr(sender)[1].rpartition("@")[2] or "skillbridge.local"
    msg["Message-ID"] = make_msgid(domain=domain)
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")
    if settings.SMTP_SSL:
        server: smtplib.SMTP = smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15, context=ssl.create_default_context())
    else:
        server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15)
    with server:
        if settings.SMTP_TLS and not settings.SMTP_SSL:
            server.starttls(context=ssl.create_default_context())
        if settings.SMTP_USER:
            server.login(settings.SMTP_USER.strip(), smtp_password())
        server.send_message(msg)


def deliver(db: Session, log_id: uuid.UUID, html: str | None = None, text: str | None = None) -> bool:
    """Attempt delivery once. Returns True on success. Never deletes anything on failure."""
    entry = db.get(EmailLog, log_id)
    if entry is None or entry.status in (EmailStatus.SENT, EmailStatus.SKIPPED):
        return True
    entry.attempts += 1
    entry.status = EmailStatus.SENDING
    db.commit()
    try:
        _smtp_send(entry.to_email, entry.subject, html or entry.body_html, text or entry.body_text)
    except Exception as exc:
        entry.last_error = f"{type(exc).__name__}: {exc}"[:2000]
        entry.status = EmailStatus.FAILED if entry.attempts >= settings.EMAIL_MAX_RETRIES else EmailStatus.RETRYING
        db.commit()
        log.warning("Email %s failed (attempt %s): %s", entry.id, entry.attempts, exc)
        return False
    entry.status = EmailStatus.SENT
    entry.sent_at = datetime.now(timezone.utc)
    entry.last_error = None
    db.commit()
    return True
