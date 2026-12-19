from __future__ import annotations

import uuid
from datetime import timedelta

from fastapi import APIRouter, File, Form, Query, Request, Response, UploadFile
from pydantic import Field

from app.schemas.auth import _PasswordPair
from sqlalchemy import func, or_, select

from app.api.deps import DB, CurrentUser, OrgCtx, ProviderUser, client_ip, get_membership
from app.core.errors import AppError, BadRequest, Forbidden, NotFound
from app.emails.templates import url
from app.models import (
    Opportunity,
    Organization,
    OrganizationDocument,
    OrganizationInvite,
    OrganizationMember,
    OrganizationVerification,
    OrganizationVerificationHistory,
    StoredFile,
    User,
)
from app.models.enums import FileKind, OpportunityStatus, OrgMemberRole, OrgVerificationStatus, RoleName
from app.schemas.common import Message
from app.schemas.organization import (
    AcceptInviteIn,
    DocumentOut,
    HistoryOut,
    InviteIn,
    InviteOut,
    MemberOut,
    MemberRoleIn,
    OrgPrivate,
    OrgPublic,
    OrgUpdate,
    SubmitIn,
    VerificationOut,
)
from app.security.tokens import hash_token, new_token
from app.services import organizations as org_svc
from app.services.audit import audit
from app.services.auth import add_role, now
from app.services.email import queue_email
from app.services.files import read_upload, soft_delete_file, store_bytes
from app.storage.validation import IMAGE_TYPES
from app.utils.countries import OptionalPhoneNumber

router = APIRouter(tags=["organizations"])
S = OrgVerificationStatus


def doc_out(db, d: OrganizationDocument) -> DocumentOut:
    f = db.get(StoredFile, d.file_id)
    return DocumentOut(id=d.id, document_type=d.document_type, description=d.description, review_status=d.review_status,
                       file_name=f.original_name if f else "", content_type=f.content_type if f else "",
                       size_bytes=f.size_bytes if f else 0, created_at=d.created_at, file_id=d.file_id)


# ------------------------------------------------------------------ public
@router.get("/organizations/public", response_model=list[OrgPublic])
def verified_orgs(db: DB, q: str | None = Query(None, max_length=100), limit: int = Query(12, ge=1, le=50)):
    stmt = select(Organization).where(Organization.verification_status == S.VERIFIED, Organization.deleted_at.is_(None))
    if q:
        stmt = stmt.where(Organization.name.ilike(f"%{q}%"))
    return db.scalars(stmt.order_by(Organization.verified_at.desc()).limit(limit)).all()


@router.get("/organizations/public/{slug_or_id}")
def public_org(slug_or_id: str, db: DB):
    try:
        cond = Organization.id == uuid.UUID(slug_or_id)
    except ValueError:
        cond = Organization.slug == slug_or_id
    org = db.scalar(select(Organization).where(cond, Organization.deleted_at.is_(None)))
    if not org or org.verification_status != S.VERIFIED:
        raise NotFound("Organization")
    opps = db.scalars(select(Opportunity).where(Opportunity.organization_id == org.id,
                                                Opportunity.status == OpportunityStatus.PUBLISHED,
                                                Opportunity.deleted_at.is_(None)).order_by(Opportunity.published_at.desc()).limit(20)).all()
    return {"organization": OrgPublic.model_validate(org),
            "opportunities": [{"id": o.id, "title": o.title, "opportunity_type": o.opportunity_type.value,
                               "work_arrangement": o.work_arrangement.value, "location": o.location,
                               "application_deadline": o.application_deadline} for o in opps]}


# ------------------------------------------------------------------ provider: own organizations
@router.get("/organizations/mine", response_model=list[dict])
def my_orgs(user: ProviderUser, db: DB):
    rows = db.scalars(select(OrganizationMember).where(OrganizationMember.user_id == user.id,
                                                       OrganizationMember.is_active.is_(True))).all()
    return [{"organization": OrgPrivate.model_validate(m.organization), "role": m.role.value} for m in rows]


@router.get("/organizations/{org_id}", response_model=OrgPrivate)
def get_org(ctx: OrgCtx):
    return ctx.org


@router.patch("/organizations/{org_id}", response_model=OrgPrivate)
def update_org(data: OrgUpdate, ctx: OrgCtx, db: DB):
    ctx.require("edit_profile")
    org = ctx.org
    d = data.model_dump(exclude_unset=True)
    legal = {"name", "registration_number", "pan_vat_number", "org_type"}
    if org.verification_status == S.VERIFIED and legal.intersection(k for k, v in d.items() if v != getattr(org, k)):
        raise BadRequest("Legal details of a verified organization can only be changed by contacting an administrator",
                         "verified_locked")
    if org.verification_status == S.UNDER_REVIEW and legal.intersection(d):
        raise BadRequest("Legal details cannot change while under review", "under_review_locked")
    for k, v in d.items():
        if k == "website":
            v = str(v) if v else None
        if k == "social_links" and v is not None:
            v = {a: str(b) for a, b in v.items()}
        setattr(org, k, v)
    audit(db, ctx.user.id, "organization.updated", "organization", org.id, {"fields": sorted(d)})
    db.commit()
    return org


@router.post("/organizations/{org_id}/logo", response_model=OrgPrivate)
async def upload_logo(ctx: OrgCtx, db: DB, file: UploadFile = File(...), kind: str = Form("logo")):
    ctx.require("edit_profile")
    data = await read_upload(file)
    fk = FileKind.ORG_COVER if kind == "cover" else FileKind.ORG_LOGO
    f = store_bytes(db, data=data, filename=file.filename or "logo", kind=fk, allowed=IMAGE_TYPES,
                    owner_user_id=ctx.user.id, organization_id=ctx.org.id)
    if fk == FileKind.ORG_COVER:
        ctx.org.cover_file_id = f.id
    else:
        ctx.org.logo_file_id = f.id
    db.commit()
    return ctx.org


@router.delete("/organizations/{org_id}/logo", response_model=OrgPrivate)
def remove_logo(ctx: OrgCtx, db: DB, kind: str = "logo"):
    ctx.require("edit_profile")
    if ctx.org.verification_status == S.UNDER_REVIEW:
        raise BadRequest("Logo cannot be changed while the organization is under review", "under_review_locked")
    if kind == "cover":
        ctx.org.cover_file_id = None
    else:
        ctx.org.logo_file_id = None
    audit(db, ctx.user.id, "organization.image_removed", "organization", ctx.org.id, {"kind": kind})
    db.commit()
    return ctx.org


# ------------------------------------------------------------------ documents (private)
@router.get("/organizations/{org_id}/documents", response_model=list[DocumentOut])
def list_docs(ctx: OrgCtx, db: DB):
    ctx.require("view")
    rows = db.scalars(select(OrganizationDocument).where(OrganizationDocument.organization_id == ctx.org.id,
                                                         OrganizationDocument.deleted_at.is_(None))
                      .order_by(OrganizationDocument.created_at.desc())).all()
    return [doc_out(db, d) for d in rows]


@router.post("/organizations/{org_id}/documents", response_model=DocumentOut, status_code=201)
async def upload_doc(ctx: OrgCtx, db: DB, file: UploadFile = File(...),
                     document_type: str = Form(..., pattern="^(registration_certificate|pan_vat|supporting|other)$"),
                     description: str | None = Form(None, max_length=300)):
    ctx.require("manage_documents")
    if ctx.org.verification_status == S.UNDER_REVIEW:
        raise BadRequest("Documents cannot be changed while the organization is under review", "under_review_locked")
    data = await read_upload(file)
    d = org_svc.attach_org_document(db, ctx.org, ctx.user, data, file.filename or "document", document_type, description)
    audit(db, ctx.user.id, "organization.document_uploaded", "organization", ctx.org.id, {"document_id": str(d.id)})
    db.commit()
    return doc_out(db, d)


@router.delete("/organizations/{org_id}/documents/{doc_id}", response_model=Message)
def delete_doc(doc_id: uuid.UUID, ctx: OrgCtx, db: DB):
    ctx.require("manage_documents")
    d = db.get(OrganizationDocument, doc_id)
    if not d or d.organization_id != ctx.org.id or d.deleted_at:
        raise NotFound("Document")
    if ctx.org.verification_status in (S.UNDER_REVIEW, S.VERIFIED):
        raise BadRequest("Documents of an organization under review or verified cannot be deleted", "locked")
    d.deleted_at = now()
    f = db.get(StoredFile, d.file_id)
    if f:
        soft_delete_file(db, f)
    audit(db, ctx.user.id, "organization.document_deleted", "organization", ctx.org.id, {"document_id": str(d.id)})
    db.commit()
    return {"message": "Document deleted"}


# ------------------------------------------------------------------ verification
@router.post("/organization-verification/{org_id}/submit", response_model=VerificationOut)
def submit(org_id: uuid.UUID, data: SubmitIn, ctx: OrgCtx, db: DB):
    ctx.require("submit_verification")
    v = org_svc.submit_for_review(db, ctx.org, ctx.user, data.note)
    audit(db, ctx.user.id, "organization.verification_submitted", "organization", ctx.org.id)
    db.commit()
    return v


@router.get("/organization-verification/{org_id}")
def verification_status(org_id: uuid.UUID, ctx: OrgCtx, db: DB):
    reqs = db.scalars(select(OrganizationVerification).where(OrganizationVerification.organization_id == ctx.org.id)
                      .order_by(OrganizationVerification.submitted_at.desc())).all()
    hist = db.scalars(select(OrganizationVerificationHistory).where(OrganizationVerificationHistory.organization_id == ctx.org.id)
                      .order_by(OrganizationVerificationHistory.created_at.desc())).all()
    has_cert = bool(db.scalar(select(OrganizationDocument.id).where(
        OrganizationDocument.organization_id == ctx.org.id, OrganizationDocument.deleted_at.is_(None),
        OrganizationDocument.document_type == "registration_certificate")))
    return {
        "status": ctx.org.verification_status.value,
        "email_verified": ctx.user.email_verified_at is not None,
        "has_registration_certificate": has_cert,
        "can_submit": ctx.org.verification_status in (S.EMAIL_VERIFIED, S.REJECTED, S.CORRECTIONS_REQUESTED, S.INCOMPLETE, S.PENDING_EMAIL)
                      and has_cert and ctx.user.email_verified_at is not None,
        "can_publish": ctx.org.verification_status == S.VERIFIED,
        "requests": [VerificationOut.model_validate(r) for r in reqs],
        "history": [HistoryOut.model_validate(h) for h in hist],
        "notice": "Verification reflects an administrator review of submitted documents. Email verification alone does not establish legal authenticity.",
    }


# ------------------------------------------------------------------ members & invites
@router.get("/organization-members/{org_id}", response_model=list[MemberOut])
def list_members(ctx: OrgCtx, db: DB):
    rows = db.execute(select(OrganizationMember, User).join(User, User.id == OrganizationMember.user_id)
                      .where(OrganizationMember.organization_id == ctx.org.id).order_by(OrganizationMember.created_at)).all()
    return [MemberOut(id=m.id, user_id=u.id, full_name=u.full_name, email=u.email, role=m.role.value, job_title=m.job_title,
                      is_active=m.is_active, created_at=m.created_at) for m, u in rows]


@router.get("/organization-members/{org_id}/invites", response_model=list[InviteOut])
def list_invites(ctx: OrgCtx, db: DB):
    ctx.require("manage_members")
    ctx.require_verified()
    return db.scalars(select(OrganizationInvite).where(OrganizationInvite.organization_id == ctx.org.id)
                      .order_by(OrganizationInvite.created_at.desc())).all()


@router.post("/organization-members/{org_id}/invites", response_model=InviteOut, status_code=201)
def invite(data: InviteIn, ctx: OrgCtx, db: DB):
    ctx.require("manage_members")
    ctx.require_verified()
    email = data.email.lower()
    existing_user = db.scalar(select(User).where(User.email == email))
    if existing_user and get_membership(db, existing_user.id, ctx.org.id):
        raise AppError(409, "already_member", "This person is already a member")
    pending = db.scalar(select(OrganizationInvite).where(OrganizationInvite.organization_id == ctx.org.id,
                        OrganizationInvite.email == email, OrganizationInvite.accepted_at.is_(None),
                        OrganizationInvite.revoked_at.is_(None), OrganizationInvite.expires_at > now()))
    if pending:
        pending.revoked_at = now()
    token = new_token()
    inv = OrganizationInvite(organization_id=ctx.org.id, email=email, role=data.role, token_hash=hash_token(token),
                             invited_by=ctx.user.id, expires_at=now() + timedelta(days=7))
    db.add(inv)
    queue_email(db, to=email, template="org_invite",
                context={"org": ctx.org.name, "inviter": ctx.user.full_name, "role": data.role.value.replace("_", " "),
                         "link": url(f"/invite?token={token}")}, secret=True)
    audit(db, ctx.user.id, "organization.member_invited", "organization", ctx.org.id, {"email": email, "role": data.role.value})
    db.commit()
    return inv


@router.delete("/organization-members/{org_id}/invites/{invite_id}", response_model=Message)
def revoke_invite(invite_id: uuid.UUID, ctx: OrgCtx, db: DB):
    ctx.require("manage_members")
    ctx.require_verified()
    inv = db.get(OrganizationInvite, invite_id)
    if not inv or inv.organization_id != ctx.org.id:
        raise NotFound("Invitation")
    inv.revoked_at = now()
    db.commit()
    return {"message": "Invitation revoked"}


@router.post("/organization-invites/accept", response_model=dict)
def accept_invite(data: AcceptInviteIn, user: CurrentUser, db: DB):
    inv = db.scalar(select(OrganizationInvite).where(OrganizationInvite.token_hash == hash_token(data.token)))
    if not inv or inv.accepted_at or inv.revoked_at or inv.expires_at < now():
        raise BadRequest("This invitation is invalid or has expired", "invalid_token")
    if inv.email != user.email:
        raise Forbidden("This invitation was sent to a different email address")
    if not user.email_verified_at:
        raise AppError(403, "email_not_verified", "Verify your email before joining an organization")
    if not get_membership(db, user.id, inv.organization_id):
        db.add(OrganizationMember(organization_id=inv.organization_id, user_id=user.id, role=inv.role))
    add_role(db, user, RoleName.PROVIDER)
    inv.accepted_at = now()
    audit(db, user.id, "organization.invite_accepted", "organization", inv.organization_id)
    db.commit()
    return {"organization_id": str(inv.organization_id), "role": inv.role.value}


class InviteRegisterIn(_PasswordPair):
    token: str = Field(min_length=10, max_length=200)
    full_name: str = Field(min_length=2, max_length=200)
    phone: OptionalPhoneNumber = Field(default=None, max_length=40)


@router.get("/organization-invites/lookup", response_model=dict)
def lookup_invite(token: str, db: DB):
    inv = db.scalar(select(OrganizationInvite).where(OrganizationInvite.token_hash == hash_token(token)))
    if not inv or inv.accepted_at or inv.revoked_at or inv.expires_at < now():
        raise BadRequest("This invitation is invalid or has expired", "invalid_token")
    org = db.get(Organization, inv.organization_id)
    return {"email": inv.email, "organization": org.name if org else "", "role": inv.role.value,
            "has_account": bool(db.scalar(select(User.id).where(User.email == inv.email)))}


@router.post("/organization-invites/register", response_model=dict, status_code=201)
def register_from_invite(data: InviteRegisterIn, request: Request, response: Response, db: DB):
    """Create an account for an invited team member. The email is trusted because the invite link was emailed to it."""
    from app.services import auth as auth_svc

    inv = db.scalar(select(OrganizationInvite).where(OrganizationInvite.token_hash == hash_token(data.token)))
    if not inv or inv.accepted_at or inv.revoked_at or inv.expires_at < now():
        raise BadRequest("This invitation is invalid or has expired", "invalid_token")
    u = auth_svc.create_user(db, email=inv.email, full_name=data.full_name, password=data.password, phone=data.phone)
    u.email_verified_at = now()
    u.status = "active"
    add_role(db, u, RoleName.PROVIDER)
    db.add(OrganizationMember(organization_id=inv.organization_id, user_id=u.id, role=inv.role))
    inv.accepted_at = now()
    auth_svc.start_session(db, u, request, response)
    audit(db, u.id, "organization.invite_registered", "organization", inv.organization_id)
    db.commit()
    return {"organization_id": str(inv.organization_id), "role": inv.role.value}


@router.patch("/organization-members/{org_id}/{member_id}", response_model=Message)
def change_role(member_id: uuid.UUID, data: MemberRoleIn, ctx: OrgCtx, db: DB):
    ctx.require("manage_members")
    ctx.require_verified()
    m = db.get(OrganizationMember, member_id)
    if not m or m.organization_id != ctx.org.id or not m.is_active:
        raise NotFound("Member")
    if m.role == OrgMemberRole.OWNER and data.role != OrgMemberRole.OWNER:
        owners = db.scalar(select(func.count()).select_from(OrganizationMember).where(
            OrganizationMember.organization_id == ctx.org.id, OrganizationMember.role == OrgMemberRole.OWNER,
            OrganizationMember.is_active.is_(True)))
        if owners <= 1:
            raise BadRequest("An organization must keep at least one owner")
    m.role = data.role
    audit(db, ctx.user.id, "organization.member_role_changed", "organization", ctx.org.id,
          {"member_id": str(m.id), "role": data.role.value})
    db.commit()
    return {"message": "Role updated"}


@router.delete("/organization-members/{org_id}/{member_id}", response_model=Message)
def remove_member(member_id: uuid.UUID, ctx: OrgCtx, db: DB):
    m = db.get(OrganizationMember, member_id)
    if not m or m.organization_id != ctx.org.id or not m.is_active:
        raise NotFound("Member")
    if m.user_id != ctx.user.id:
        ctx.require("manage_members")
        ctx.require_verified()
    if m.role == OrgMemberRole.OWNER:
        owners = db.scalar(select(func.count()).select_from(OrganizationMember).where(
            OrganizationMember.organization_id == ctx.org.id, OrganizationMember.role == OrgMemberRole.OWNER,
            OrganizationMember.is_active.is_(True)))
        if owners <= 1:
            raise BadRequest("The last owner cannot be removed")
    m.is_active = False
    audit(db, ctx.user.id, "organization.member_removed", "organization", ctx.org.id, {"member_id": str(m.id)})
    db.commit()
    return {"message": "Member removed"}
