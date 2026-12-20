from __future__ import annotations

import json
import uuid

from fastapi import APIRouter, File, Form, Request, Response, UploadFile
from pydantic import ValidationError
from sqlalchemy import desc, select

from app.api.deps import DB, CurrentUser, client_ip, get_membership
from app.core.config import settings
from app.core.errors import AppError, BadRequest, NotFound, ValidationFailed
from app.core.ratelimit import hit
from app.models import LoginHistory, OrganizationMember, StudentProfile, User, UserSession
from app.models.enums import AccountStatus, FileKind
from app.schemas.auth import (
    ChangePasswordIn,
    EmailIn,
    LoginHistoryOut,
    LoginIn,
    MeOut,
    ProviderRegister,
    ResetPasswordIn,
    SessionOut,
    StudentRegister,
    TokenIn,
    UserUpdate,
)
from app.schemas.common import Message
from app.security.passwords import hash_password, verify_password
from app.services import auth as svc
from app.services.audit import audit
from app.services.files import read_upload, store_bytes
from app.services.organizations import attach_org_document
from app.storage.validation import DOC_TYPES, IMAGE_TYPES

router = APIRouter(prefix="/auth", tags=["auth"])


def build_me(db, user: User) -> MeOut:
    memberships = []
    for m in db.scalars(
        select(OrganizationMember).where(OrganizationMember.user_id == user.id, OrganizationMember.is_active.is_(True))
    ):
        memberships.append(
            {
                "organization_id": m.organization_id,
                "organization_name": m.organization.name,
                "role": m.role.value,
                "verification_status": m.organization.verification_status.value,
            }
        )
    onboarding = None
    if "student" in user.role_names:
        p = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user.id))
        onboarding = bool(p and p.onboarding_completed)
    return MeOut(
        id=user.id, email=user.email, full_name=user.full_name, phone=user.phone, country=user.country,
        location=user.location, status=user.status.value, roles=user.role_names,
        email_verified=user.email_verified_at is not None, must_change_password=user.must_change_password,
        memberships=memberships, onboarding_completed=onboarding, created_at=user.created_at,
    )


def _limit(request: Request, name: str, limit: int, window: int, extra: str = "") -> None:
    hit(f"{name}:{client_ip(request)}:{extra}", limit, window)


@router.post("/register/student/send-otp", response_model=Message)
def send_student_otp(data: EmailIn, request: Request, db: DB):
    """Step 1 of student registration: email a one-time code to prove the address is real."""
    _limit(request, "otp", settings.RATE_LIMIT_SENSITIVE_PER_HOUR, 3600)
    _limit(request, "otp-email", 6, 3600, svc.normalize_email(data.email))
    svc.send_registration_otp(db, data.email)
    db.commit()
    return {"message": f"We sent a 6-digit code to {svc.normalize_email(data.email)}. It expires in {settings.OTP_MINUTES} minutes."}


@router.post("/register/provider/send-otp", response_model=Message)
def send_provider_otp(data: EmailIn, request: Request, db: DB):
    """Step 1 of provider registration: email a one-time code to the work email."""
    _limit(request, "otp", settings.RATE_LIMIT_SENSITIVE_PER_HOUR, 3600)
    _limit(request, "otp-email", 6, 3600, svc.normalize_email(data.email))
    svc.send_registration_otp(db, data.email, svc.OTP_PROVIDER)
    db.commit()
    return {"message": f"We sent a 6-digit code to {svc.normalize_email(data.email)}. It expires in {settings.OTP_MINUTES} minutes."}


@router.post("/register/student", response_model=MeOut, status_code=201)
def register_student(data: StudentRegister, request: Request, response: Response, db: DB):
    _limit(request, "register", settings.RATE_LIMIT_SENSITIVE_PER_HOUR, 3600)
    user = svc.register_student(db, data)
    svc.start_session(db, user, request, response)
    audit(db, user.id, "user.register", "user", user.id, {"role": "student"}, client_ip(request))
    db.commit()
    return build_me(db, user)


@router.post("/register/provider", response_model=MeOut, status_code=201)
async def register_provider(
    request: Request,
    response: Response,
    db: DB,
    data: str = Form(..., description="JSON matching ProviderRegister"),
    registration_certificate: UploadFile = File(...),
    logo: UploadFile | None = File(None),
    supporting_documents: list[UploadFile] = File(default_factory=list),
):
    _limit(request, "register", settings.RATE_LIMIT_SENSITIVE_PER_HOUR, 3600)
    try:
        payload = ProviderRegister.model_validate(json.loads(data))
    except (ValidationError, json.JSONDecodeError) as exc:
        if isinstance(exc, ValidationError):
            raise ValidationFailed(exc.errors()) from None
        raise AppError(422, "validation_error", "We couldn't read the registration form. Please try again.") from None
    if len(supporting_documents) > 5:
        raise BadRequest("At most 5 supporting documents are allowed")
    cert_bytes = await read_upload(registration_certificate)
    logo_bytes = await read_upload(logo) if logo and logo.filename else None
    support = [(f.filename or "document", await read_upload(f)) for f in supporting_documents if f.filename]
    user, org = svc.register_provider(db, payload)
    attach_org_document(db, org, user, cert_bytes, registration_certificate.filename or "certificate", "registration_certificate")
    for name, content in support:
        attach_org_document(db, org, user, content, name, "supporting")
    if logo_bytes:
        f = store_bytes(db, data=logo_bytes, filename=logo.filename, kind=FileKind.ORG_LOGO, allowed=IMAGE_TYPES,
                        owner_user_id=user.id, organization_id=org.id)
        org.logo_file_id = f.id
    svc.start_session(db, user, request, response)
    audit(db, user.id, "user.register", "user", user.id, {"role": "provider", "organization_id": str(org.id)}, client_ip(request))
    db.commit()
    return build_me(db, user)


@router.post("/login", response_model=MeOut)
def login(data: LoginIn, request: Request, response: Response, db: DB):
    _limit(request, "login", settings.RATE_LIMIT_LOGIN_PER_15MIN, 900, svc.normalize_email(data.email))
    user = svc.authenticate(db, data.email, data.password, request)
    if data.expected_role and data.expected_role not in user.role_names:
        raise AppError(401, "invalid_credentials", "Invalid credentials")
    svc.start_session(db, user, request, response)
    db.commit()
    return build_me(db, user)


@router.post("/logout", response_model=Message)
def logout(request: Request, response: Response, db: DB, user: CurrentUser):
    s: UserSession = request.state.session
    s.revoked_at = svc.now()
    db.commit()
    svc.clear_cookies(response)
    return {"message": "Signed out"}


@router.get("/me", response_model=MeOut)
def me(user: CurrentUser, db: DB):
    return build_me(db, user)


@router.patch("/me", response_model=MeOut)
def update_me(data: UserUpdate, user: CurrentUser, db: DB):
    # Registration details are locked after signup; only password change is allowed.
    if data.model_dump(exclude_unset=True):
        raise AppError(403, "profile_locked", "Registration details cannot be changed after signup. Only password can be changed.")
    return build_me(db, user)


@router.get("/csrf", response_model=dict)
def refresh_csrf(request: Request, response: Response, user: CurrentUser, db: DB):
    token = svc.rotate_csrf(db, request.state.session, response)
    db.commit()
    return {"csrf_token": token}


@router.post("/verify-email", response_model=Message)
def verify_email(data: TokenIn, request: Request, db: DB):
    _limit(request, "verify", 30, 3600)
    user = svc.verify_email_token(db, data.token)
    audit(db, user.id, "user.email_verified", "user", user.id, ip=client_ip(request))
    db.commit()
    return {"message": "Email verified"}


@router.post("/resend-verification", response_model=Message)
def resend_verification(request: Request, user: CurrentUser, db: DB):
    _limit(request, "resend", 5, 3600, str(user.id))
    if user.email_verified_at:
        return {"message": "Email already verified"}
    svc.issue_verification(db, user)
    db.commit()
    return {"message": "Verification email sent"}


@router.post("/forgot-password", response_model=Message)
def forgot_password(data: EmailIn, request: Request, db: DB):
    _limit(request, "forgot", 5, 3600, svc.normalize_email(data.email))
    svc.request_password_reset(db, data.email)
    db.commit()
    return {"message": "If an account exists for that email, a reset link has been sent"}


@router.post("/reset-password", response_model=Message)
def reset_password(data: ResetPasswordIn, request: Request, db: DB):
    _limit(request, "reset", 10, 3600)
    user = svc.reset_password(db, data.token, data.password)
    audit(db, user.id, "user.password_reset", "user", user.id, ip=client_ip(request))
    db.commit()
    return {"message": "Password updated. Please sign in."}


@router.post("/change-password", response_model=Message)
def change_password(data: ChangePasswordIn, request: Request, response: Response, user: CurrentUser, db: DB):
    _limit(request, "change_pw", 10, 3600, str(user.id))
    if not verify_password(user.password_hash, data.current_password):
        raise BadRequest("Current password is incorrect", "invalid_password")
    if verify_password(user.password_hash, data.password):
        raise BadRequest("New password must differ from the current password")
    user.password_hash = hash_password(data.password)
    user.must_change_password = False
    svc.revoke_user_sessions(db, user.id)
    svc.start_session(db, user, request, response)
    svc.queue_email(db, to=user.email, template="password_changed", context={}, user_id=user.id)
    audit(db, user.id, "user.password_changed", "user", user.id, ip=client_ip(request))
    db.commit()
    return {"message": "Password changed. Other sessions were signed out."}


@router.get("/sessions", response_model=list[SessionOut])
def list_sessions(request: Request, user: CurrentUser, db: DB):
    now = svc.now()
    rows = db.scalars(
        select(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None), UserSession.expires_at > now)
        .order_by(desc(UserSession.last_seen_at))
    ).all()
    cur = request.state.session.id
    return [SessionOut.model_validate(s).model_copy(update={"current": s.id == cur}) for s in rows]


@router.delete("/sessions/{session_id}", response_model=Message)
def revoke_session(session_id: uuid.UUID, user: CurrentUser, db: DB):
    s = db.get(UserSession, session_id)
    if not s or s.user_id != user.id:
        raise NotFound("Session")
    s.revoked_at = svc.now()
    db.commit()
    return {"message": "Session revoked"}


@router.get("/login-history", response_model=list[LoginHistoryOut])
def login_history(user: CurrentUser, db: DB):
    return db.scalars(
        select(LoginHistory).where(LoginHistory.user_id == user.id).order_by(desc(LoginHistory.created_at)).limit(50)
    ).all()


@router.post("/deactivate", response_model=Message)
def deactivate_self(data: dict, request: Request, response: Response, user: CurrentUser, db: DB):
    if not verify_password(user.password_hash, str(data.get("password", ""))):
        raise BadRequest("Password is incorrect", "invalid_password")
    user.status = AccountStatus.DEACTIVATED
    svc.revoke_user_sessions(db, user.id)
    audit(db, user.id, "user.self_deactivated", "user", user.id, ip=client_ip(request))
    db.commit()
    svc.clear_cookies(response)
    return {"message": "Account deactivated"}
