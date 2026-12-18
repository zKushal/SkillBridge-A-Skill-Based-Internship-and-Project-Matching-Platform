from __future__ import annotations

import re
import secrets
import unicodedata
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import Request, Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError, BadRequest
from app.emails.templates import url
from app.models import (
    EmailOtp,
    EmailVerificationToken,
    LoginHistory,
    Organization,
    OrganizationMember,
    PasswordResetToken,
    ProfileVisibilitySetting,
    Role,
    StudentPreference,
    StudentProfile,
    User,
    UserRole,
    UserSession,
)
from app.models.enums import AccountStatus, OrgVerificationStatus, RoleName
from app.security.passwords import DUMMY_HASH, hash_password, needs_rehash, verify_password
from app.security.tokens import hash_token, new_token
from app.services.email import queue_email
from app.services.notifications import get_prefs


def now() -> datetime:
    return datetime.now(timezone.utc)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def slugify(text: str) -> str:
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")[:180] or "org"


def get_role(db: Session, name: RoleName) -> Role:
    r = db.scalar(select(Role).where(Role.name == name.value))
    if not r:
        r = Role(name=name.value, description=name.value)
        db.add(r)
        db.flush()
    return r


def add_role(db: Session, user: User, name: RoleName) -> None:
    role = get_role(db, name)
    if not any(ur.role_id == role.id for ur in user.roles):
        user.roles.append(UserRole(role_id=role.id, role=role))


def ensure_email_free(db: Session, email: str) -> None:
    if db.scalar(select(User.id).where(User.email == email)):
        raise AppError(409, "email_taken", "An account with this email already exists")


# ---------------------------------------------------------------- email one-time codes
OTP_STUDENT = "student_registration"
OTP_PROVIDER = "provider_registration"


def _otp_hash(email: str, purpose: str, code: str) -> str:
    # Keyed with the app secret and bound to the address, so a stored hash is useless for another email.
    return hash_token(f"otp:{purpose}:{email}:{code}")


def send_registration_otp(db: Session, email: str, purpose: str = OTP_STUDENT) -> None:
    """Email a 6-digit code to an address that has no account yet. Older unused codes for it stop working."""
    email = normalize_email(email)
    ensure_email_free(db, email)
    last = db.scalar(
        select(EmailOtp).where(EmailOtp.email == email, EmailOtp.purpose == purpose)
        .order_by(EmailOtp.created_at.desc()).limit(1)
    )
    if last and last.consumed_at is None:
        wait = settings.OTP_RESEND_SECONDS - int((now() - last.created_at).total_seconds())
        if wait > 0:
            raise AppError(429, "otp_cooldown", f"Please wait {wait} seconds before requesting a new code",
                           {"retry_after": wait})
    db.execute(
        update(EmailOtp)
        .where(EmailOtp.email == email, EmailOtp.purpose == purpose, EmailOtp.consumed_at.is_(None))
        .values(consumed_at=now())
    )
    code = f"{secrets.randbelow(10**6):06d}"
    db.add(EmailOtp(email=email, purpose=purpose, code_hash=_otp_hash(email, purpose, code),
                    expires_at=now() + timedelta(minutes=settings.OTP_MINUTES), attempts=0))
    queue_email(db, to=email, template="registration_otp",
                context={"code": code, "minutes": settings.OTP_MINUTES}, secret=True)


def check_registration_otp(db: Session, email: str, code: str, purpose: str = OTP_STUDENT) -> None:
    """Consume the latest code for this address, or raise. A wrong guess is counted even though the request fails."""
    email = normalize_email(email)
    otp = db.scalar(
        select(EmailOtp).where(EmailOtp.email == email, EmailOtp.purpose == purpose, EmailOtp.consumed_at.is_(None))
        .order_by(EmailOtp.created_at.desc()).limit(1)
    )
    if otp is None or otp.expires_at < now():
        raise BadRequest("This code has expired. Request a new code.", "otp_expired")
    if otp.attempts >= settings.OTP_MAX_ATTEMPTS:
        raise BadRequest("Too many wrong codes. Request a new code.", "otp_locked")
    if not secrets.compare_digest(otp.code_hash, _otp_hash(email, purpose, code.strip())):
        otp.attempts += 1
        left = settings.OTP_MAX_ATTEMPTS - otp.attempts
        db.commit()  # keep the failed attempt even though the request is rejected
        if left <= 0:
            raise BadRequest("Too many wrong codes. Request a new code.", "otp_locked")
        raise BadRequest(f"Incorrect code. {left} attempt{'s' if left != 1 else ''} left.", "invalid_otp")
    otp.consumed_at = now()


def create_user(db: Session, *, email: str, full_name: str, password: str, phone=None, country=None, location=None) -> User:
    email = normalize_email(email)
    ensure_email_free(db, email)
    u = User(
        email=email,
        full_name=full_name.strip(),
        password_hash=hash_password(password),
        phone=phone,
        country=country,
        location=location,
        status=AccountStatus.PENDING_VERIFICATION,
    )
    db.add(u)
    db.flush()
    get_prefs(db, u.id)
    return u


def issue_verification(db: Session, user: User) -> None:
    db.execute(
        update(EmailVerificationToken)
        .where(EmailVerificationToken.user_id == user.id, EmailVerificationToken.used_at.is_(None))
        .values(used_at=now())
    )
    token = new_token()
    db.add(
        EmailVerificationToken(
            user_id=user.id, token_hash=hash_token(token), expires_at=now() + timedelta(hours=settings.EMAIL_TOKEN_HOURS)
        )
    )
    queue_email(
        db,
        to=user.email,
        template="verify_email",
        context={"name": user.full_name, "link": url(f"/verify-email?token={token}")},
        user_id=user.id,
        secret=True,
    )


def register_student(db: Session, data) -> User:
    """Create a student account. The email was proven by a one-time code, so the account starts active and verified."""
    ensure_email_free(db, normalize_email(data.email))
    check_registration_otp(db, data.email, data.otp)
    u = create_user(
        db, email=data.email, full_name=data.full_name, password=data.password,
        phone=data.phone, country=data.country, location=data.location,
    )
    u.email_verified_at = now()
    u.status = AccountStatus.ACTIVE
    add_role(db, u, RoleName.STUDENT)
    db.add(StudentProfile(user_id=u.id, country=data.country, city=data.location))
    db.add(StudentPreference(user_id=u.id))
    db.add(ProfileVisibilitySetting(user_id=u.id))
    queue_email(db, to=u.email, template="welcome_student", context={"name": u.full_name}, user_id=u.id,
                dedupe_key=f"welcome_student:{u.id}")
    return u


def unique_org_slug(db: Session, name: str) -> str:
    base = slugify(name)
    slug, i = base, 2
    while db.scalar(select(Organization.id).where(Organization.slug == slug)):
        slug, i = f"{base}-{i}", i + 1
    return slug


def register_provider(db: Session, data) -> tuple[User, Organization]:
    check_registration_otp(db, data.email, data.otp, OTP_PROVIDER)
    u = create_user(db, email=data.email, full_name=data.full_name, password=data.password, phone=data.phone,
                    country=data.country, location=data.city)
    u.email_verified_at = now()
    u.status = AccountStatus.ACTIVE
    add_role(db, u, RoleName.PROVIDER)
    org = Organization(
        name=data.organization_name.strip(),
        slug=unique_org_slug(db, data.organization_name),
        org_type=data.organization_type,
        industry=data.industry,
        description=data.description,
        registration_number=data.registration_number,
        pan_vat_number=data.pan_vat_number,
        website=str(data.website) if data.website else None,
        established_date=data.established_date,
        official_email=normalize_email(data.official_email or data.email),
        contact_phone=data.official_phone or data.phone,
        address=data.address,
        country=data.country,
        province=data.province,
        city=data.city,
        postal_code=data.postal_code,
        verification_status=OrgVerificationStatus.PENDING_EMAIL,
        created_by=u.id,
    )
    org.verification_status = OrgVerificationStatus.EMAIL_VERIFIED
    db.add(org)
    db.flush()
    db.add(OrganizationMember(organization_id=org.id, user_id=u.id, role="owner", job_title=data.job_title))
    queue_email(db, to=u.email, template="welcome_provider", context={"name": u.full_name, "org": org.name}, user_id=u.id)
    return u, org


def verify_email_token(db: Session, token: str) -> User:
    t = db.scalar(select(EmailVerificationToken).where(EmailVerificationToken.token_hash == hash_token(token)))
    if not t or t.used_at or t.expires_at < now():
        raise BadRequest("This verification link is invalid or has expired", "invalid_token")
    t.used_at = now()
    u = db.get(User, t.user_id)
    assert u is not None
    if not u.email_verified_at:
        u.email_verified_at = now()
        if u.status == AccountStatus.PENDING_VERIFICATION:
            u.status = AccountStatus.ACTIVE
        if RoleName.STUDENT.value in u.role_names:
            queue_email(db, to=u.email, template="welcome_student", context={"name": u.full_name}, user_id=u.id,
                        dedupe_key=f"welcome_student:{u.id}")
        for m in db.scalars(select(OrganizationMember).where(OrganizationMember.user_id == u.id, OrganizationMember.role == "owner")):
            org = m.organization
            if org.verification_status in (OrgVerificationStatus.PENDING_EMAIL, OrgVerificationStatus.INCOMPLETE):
                org.verification_status = OrgVerificationStatus.EMAIL_VERIFIED
    return u


# ---------------------------------------------------------------- sessions
def _set_cookies(response: Response, token: str, csrf: str) -> None:
    common = dict(secure=settings.COOKIE_SECURE, samesite=settings.COOKIE_SAMESITE, path="/")
    max_age = settings.SESSION_ABSOLUTE_HOURS * 3600
    response.set_cookie(settings.SESSION_COOKIE_NAME, token, httponly=True, max_age=max_age, **common)
    # CSRF token must be readable by JS (double-submit); it is useless without the HttpOnly session cookie.
    response.set_cookie(settings.CSRF_COOKIE_NAME, csrf, httponly=False, max_age=max_age, **common)


def clear_cookies(response: Response) -> None:
    response.delete_cookie(settings.SESSION_COOKIE_NAME, path="/")
    response.delete_cookie(settings.CSRF_COOKIE_NAME, path="/")


def start_session(db: Session, user: User, request: Request, response: Response) -> str:
    """Create a fresh session (rotation): any session presented with the request is revoked."""
    old = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if old:
        db.execute(update(UserSession).where(UserSession.token_hash == hash_token(old)).values(revoked_at=now()))
    token, csrf = new_token(), new_token()
    n = now()
    db.add(
        UserSession(
            user_id=user.id,
            token_hash=hash_token(token),
            csrf_hash=hash_token(csrf),
            expires_at=n + timedelta(minutes=settings.SESSION_IDLE_MINUTES),
            absolute_expires_at=n + timedelta(hours=settings.SESSION_ABSOLUTE_HOURS),
            last_seen_at=n,
            ip_address=request.client.host if request.client else None,
            user_agent=(request.headers.get("user-agent") or "")[:500],
        )
    )
    _set_cookies(response, token, csrf)
    return csrf


def rotate_csrf(db: Session, session: UserSession, response: Response) -> str:
    csrf = new_token()
    session.csrf_hash = hash_token(csrf)
    response.set_cookie(
        settings.CSRF_COOKIE_NAME, csrf, httponly=False, secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE, path="/", max_age=settings.SESSION_ABSOLUTE_HOURS * 3600,
    )
    return csrf


def revoke_user_sessions(db: Session, user_id: uuid.UUID, except_id: uuid.UUID | None = None) -> None:
    q = update(UserSession).where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
    if except_id:
        q = q.where(UserSession.id != except_id)
    db.execute(q.values(revoked_at=now()))


def authenticate(db: Session, email: str, password: str, request: Request) -> User:
    email = normalize_email(email)
    u = db.scalar(select(User).where(User.email == email, User.deleted_at.is_(None)))
    ip = request.client.host if request.client else None
    ua = (request.headers.get("user-agent") or "")[:500]

    def fail(reason: str, user: User | None, status=401, code="invalid_credentials", msg="Incorrect email or password"):
        db.add(LoginHistory(user_id=user.id if user else None, email_attempted=email, success=False, reason=reason, ip_address=ip, user_agent=ua))
        db.commit()
        raise AppError(status, code, msg)

    if not u:
        verify_password(DUMMY_HASH, password)
        fail("unknown_email", None)
    assert u is not None
    if not verify_password(u.password_hash, password):
        fail("bad_password", u)
    if u.status == AccountStatus.SUSPENDED:
        fail("suspended", u, 403, "account_suspended", "Your account is suspended. Contact support.")
    if u.status == AccountStatus.DEACTIVATED:
        fail("deactivated", u, 403, "account_deactivated", "Your account is deactivated. Contact support.")
    if needs_rehash(u.password_hash):
        u.password_hash = hash_password(password)
    u.last_login_at = now()
    db.add(LoginHistory(user_id=u.id, email_attempted=email, success=True, ip_address=ip, user_agent=ua))
    return u


def request_password_reset(db: Session, email: str) -> None:
    u = db.scalar(select(User).where(User.email == normalize_email(email), User.deleted_at.is_(None)))
    if not u:
        return  # do not reveal whether the email exists
    db.execute(
        update(PasswordResetToken)
        .where(PasswordResetToken.user_id == u.id, PasswordResetToken.used_at.is_(None))
        .values(used_at=now())
    )
    token = new_token()
    db.add(PasswordResetToken(user_id=u.id, token_hash=hash_token(token),
                              expires_at=now() + timedelta(minutes=settings.RESET_TOKEN_MINUTES)))
    queue_email(db, to=u.email, template="password_reset", context={"link": url(f"/reset-password?token={token}")},
                user_id=u.id, secret=True)


def reset_password(db: Session, token: str, password: str) -> User:
    t = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_token(token)))
    if not t or t.used_at or t.expires_at < now():
        raise BadRequest("This reset link is invalid or has expired", "invalid_token")
    t.used_at = now()
    u = db.get(User, t.user_id)
    assert u is not None
    u.password_hash = hash_password(password)
    u.must_change_password = False
    revoke_user_sessions(db, u.id)
    queue_email(db, to=u.email, template="password_changed", context={}, user_id=u.id)
    return u
