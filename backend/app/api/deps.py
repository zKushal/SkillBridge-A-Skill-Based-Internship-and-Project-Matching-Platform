"""Request dependencies: DB session, authentication, CSRF, role and organization authorization."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError, Forbidden
from app.database.session import get_db
from app.models import Organization, OrganizationMember, Permission, RolePermission, User, UserRole, UserSession
from app.models.enums import AccountStatus, OrgMemberRole, OrgVerificationStatus, RoleName
from app.permissions.org import org_can
from app.security.tokens import hash_token, tokens_equal

DB = Annotated[Session, Depends(get_db)]
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def _load_session(request: Request, db: Session) -> UserSession | None:
    token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if not token:
        return None
    s = db.scalar(select(UserSession).where(UserSession.token_hash == hash_token(token)))
    now = datetime.now(timezone.utc)
    if not s or s.revoked_at or s.expires_at < now or s.absolute_expires_at < now:
        return None
    if request.method not in SAFE_METHODS:
        header = request.headers.get("X-CSRF-Token", "")
        if not header or not tokens_equal(hash_token(header), s.csrf_hash):
            raise AppError(403, "csrf_failed", "Missing or invalid CSRF token")
    # sliding idle expiry (bounded by absolute expiry); throttle writes to once a minute
    if (now - s.last_seen_at) > timedelta(minutes=1):
        s.last_seen_at = now
        s.expires_at = min(now + timedelta(minutes=settings.SESSION_IDLE_MINUTES), s.absolute_expires_at)
        db.commit()
    return s


def get_session_optional(request: Request, db: DB) -> UserSession | None:
    return _load_session(request, db)


def get_user_optional(request: Request, db: DB) -> User | None:
    s = _load_session(request, db)
    if not s:
        return None
    u = s.user
    if u.deleted_at or u.status in (AccountStatus.SUSPENDED, AccountStatus.DEACTIVATED):
        return None
    request.state.user = u
    request.state.session = s
    return u


def get_current_user(request: Request, db: DB) -> User:
    s = _load_session(request, db)
    if not s:
        raise AppError(401, "unauthenticated", "Please sign in to continue")
    u = s.user
    if u.deleted_at:
        raise AppError(401, "unauthenticated", "Please sign in to continue")
    if u.status == AccountStatus.SUSPENDED:
        raise AppError(403, "account_suspended", "Your account is suspended")
    if u.status == AccountStatus.DEACTIVATED:
        raise AppError(403, "account_deactivated", "Your account is deactivated")
    request.state.user = u
    request.state.session = s
    return u


CurrentUser = Annotated[User, Depends(get_current_user)]
OptionalUser = Annotated[User | None, Depends(get_user_optional)]


def require_verified_email(user: CurrentUser) -> User:
    if not user.email_verified_at:
        raise AppError(403, "email_not_verified", "Please verify your email address first")
    return user


def require_roles(*roles: RoleName):
    wanted = {r.value for r in roles}

    def dep(user: CurrentUser) -> User:
        if not wanted.intersection(user.role_names):
            raise Forbidden("Your account role cannot access this resource")
        if not user.email_verified_at:
            raise AppError(403, "email_not_verified", "Please verify your email address first")
        if user.must_change_password:
            raise AppError(403, "password_change_required", "You must change your initial password first")
        return user

    return dep


StudentUser = Annotated[User, Depends(require_roles(RoleName.STUDENT))]
ProviderUser = Annotated[User, Depends(require_roles(RoleName.PROVIDER))]
AdminUser = Annotated[User, Depends(require_roles(RoleName.ADMIN))]


def user_permissions(db: Session, user: User) -> set[str]:
    rows = db.execute(
        select(Permission.code)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .join(UserRole, UserRole.role_id == RolePermission.role_id)
        .where(UserRole.user_id == user.id)
    ).scalars()
    return set(rows)


def require_permission(code: str):
    def dep(user: AdminUser, db: DB) -> User:
        if code not in user_permissions(db, user):
            raise Forbidden(f"Missing permission: {code}")
        return user

    return dep


class OrgContext:
    def __init__(self, org: Organization, member: OrganizationMember, user: User):
        self.org, self.member, self.user = org, member, user

    @property
    def role(self) -> OrgMemberRole:
        return self.member.role

    def require(self, action: str) -> None:
        if not org_can(self.member.role, action):
            raise Forbidden(f"Your organization role ({self.member.role.value}) cannot {action.replace('_', ' ')}")

    def require_verified(self) -> None:
        if self.org.verification_status != OrgVerificationStatus.VERIFIED:
            raise AppError(403, "org_not_verified", "Organization verification must be approved before this action is available")


def get_membership(db: Session, user_id: uuid.UUID, org_id: uuid.UUID) -> OrganizationMember | None:
    return db.scalar(
        select(OrganizationMember).where(
            OrganizationMember.user_id == user_id,
            OrganizationMember.organization_id == org_id,
            OrganizationMember.is_active.is_(True),
        )
    )


def get_org_context(org_id: uuid.UUID, user: ProviderUser, db: DB) -> OrgContext:
    """Organization-scoped access: the caller must be an active member of `org_id`."""
    member = get_membership(db, user.id, org_id)
    if not member or member.organization.deleted_at:
        # 404 rather than 403 to avoid revealing other organizations' resources
        raise AppError(404, "not_found", "Organization not found")
    return OrgContext(member.organization, member, user)


def get_verified_org_context(org_id: uuid.UUID, user: ProviderUser, db: DB) -> OrgContext:
    ctx = get_org_context(org_id, user, db)
    ctx.require_verified()
    return ctx


OrgCtx = Annotated[OrgContext, Depends(get_org_context)]
VerifiedOrgCtx = Annotated[OrgContext, Depends(get_verified_org_context)]


class Page:
    def __init__(self, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100)):
        self.page, self.page_size = page, page_size

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


PageParams = Annotated[Page, Depends()]
