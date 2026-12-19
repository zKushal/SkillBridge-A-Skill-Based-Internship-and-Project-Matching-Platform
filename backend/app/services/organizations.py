from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError, BadRequest
from app.models import (
    Organization,
    OrganizationDocument,
    OrganizationVerification,
    OrganizationVerificationHistory,
    User,
    UserRole,
    Role,
)
from app.models.enums import FileKind, OrgVerificationStatus, RoleName
from app.services.auth import now
from app.services.files import store_bytes
from app.services.notifications import notify
from app.storage.validation import DOC_TYPES

S = OrgVerificationStatus


def attach_org_document(db: Session, org: Organization, user: User, data: bytes, filename: str, doc_type: str,
                        description: str | None = None) -> OrganizationDocument:
    f = store_bytes(db, data=data, filename=filename, kind=FileKind.ORG_DOCUMENT, allowed=DOC_TYPES,
                    owner_user_id=user.id, organization_id=org.id)
    d = OrganizationDocument(organization_id=org.id, file_id=f.id, document_type=doc_type, description=description,
                             uploaded_by=user.id)
    db.add(d)
    db.flush()
    return d


def record(db: Session, org: Organization, actor_id, action: str, to_status: S, note: str | None = None, verification_id=None):
    db.add(OrganizationVerificationHistory(
        organization_id=org.id, verification_id=verification_id, actor_id=actor_id, action=action,
        from_status=org.verification_status.value, to_status=to_status.value, note=note,
    ))
    org.verification_status = to_status


def admins(db: Session) -> list[User]:
    return list(db.scalars(
        select(User).join(UserRole, UserRole.user_id == User.id).join(Role, Role.id == UserRole.role_id)
        .where(Role.name == RoleName.ADMIN.value, User.status == "active")
    ))


def latest_request(db: Session, org_id) -> OrganizationVerification | None:
    return db.scalar(select(OrganizationVerification).where(OrganizationVerification.organization_id == org_id)
                     .order_by(OrganizationVerification.submitted_at.desc()).limit(1))


def submit_for_review(db: Session, org: Organization, user: User, note: str | None) -> OrganizationVerification:
    if not user.email_verified_at:
        raise AppError(403, "email_not_verified", "Verify your email before submitting for review")
    if org.verification_status not in (S.EMAIL_VERIFIED, S.REJECTED, S.CORRECTIONS_REQUESTED, S.INCOMPLETE, S.PENDING_EMAIL):
        raise BadRequest(f"Organization cannot be submitted while status is {org.verification_status.value}", "invalid_state")
    has_cert = db.scalar(select(OrganizationDocument.id).where(
        OrganizationDocument.organization_id == org.id, OrganizationDocument.deleted_at.is_(None),
        OrganizationDocument.document_type == "registration_certificate"))
    if not has_cert:
        raise BadRequest("Upload a registration certificate before submitting", "missing_document")
    missing = [f for f in ("name", "description", "address", "country", "city", "official_email") if not getattr(org, f)]
    if missing:
        raise BadRequest("Complete the organization profile before submitting", "incomplete_profile", missing)
    v = OrganizationVerification(organization_id=org.id, submitted_by=user.id, submitted_at=now(), submission_note=note)
    db.add(v)
    db.flush()
    record(db, org, user.id, "submitted", S.UNDER_REVIEW, note, v.id)
    for a in admins(db):
        notify(db, a, category="organization", title=f"Verification request: {org.name}",
               body=f"{org.name} submitted documents for review.", link=f"/admin/verification/{org.id}",
               dedupe_key=f"org_submitted:{v.id}:{a.id}", email_template="org_submitted_admin",
               email_context={"org": org.name, "org_id": str(org.id)})
    return v


def owners(db: Session, org: Organization) -> list[User]:
    from app.models import OrganizationMember

    return list(db.scalars(select(User).join(OrganizationMember, OrganizationMember.user_id == User.id).where(
        OrganizationMember.organization_id == org.id, OrganizationMember.is_active.is_(True),
        OrganizationMember.role.in_(["owner", "hr_manager"]))))


def decide(db: Session, org: Organization, admin: User, decision: str, reason: str | None, notes: str | None) -> None:
    v = latest_request(db, org.id)
    if decision in ("approve", "reject", "request_corrections"):
        if org.verification_status not in (S.UNDER_REVIEW, S.EMAIL_VERIFIED, S.CORRECTIONS_REQUESTED):
            raise BadRequest("There is no reviewable verification request for this organization", "invalid_state")
        if v is None or v.status != "under_review":
            v = OrganizationVerification(organization_id=org.id, submitted_by=org.created_by, submitted_at=now(),
                                         submission_note="Created by administrator review")
            db.add(v)
            db.flush()
    if decision in ("reject", "request_corrections", "suspend", "revoke") and not (reason and reason.strip()):
        raise BadRequest("A reason is required for this decision", "reason_required")
    vid = v.id if v else None
    if decision == "approve":
        v.status, v.decided_at, v.reviewer_id, v.review_notes = "approved", now(), admin.id, notes
        record(db, org, admin.id, "approved", S.VERIFIED, notes, vid)
        org.verified_at = now()
        tmpl, title, body = "org_approved", "Organization verified", f"{org.name} is now verified. You can publish opportunities."
    elif decision == "reject":
        v.status, v.decided_at, v.reviewer_id, v.decision_reason, v.review_notes = "rejected", now(), admin.id, reason, notes
        record(db, org, admin.id, "rejected", S.REJECTED, reason, vid)
        tmpl, title, body = "org_rejected", "Verification not approved", f"Reason: {reason}"
    elif decision == "request_corrections":
        v.status, v.decided_at, v.reviewer_id, v.decision_reason, v.review_notes = "corrections_requested", now(), admin.id, reason, notes
        record(db, org, admin.id, "corrections_requested", S.CORRECTIONS_REQUESTED, reason, vid)
        tmpl, title, body = "org_corrections", "Corrections requested", f"Requested changes: {reason}"
    elif decision in ("suspend", "revoke"):
        if org.verification_status == S.SUSPENDED:
            raise BadRequest("Organization is already suspended", "invalid_state")
        record(db, org, admin.id, "suspended" if decision == "suspend" else "verification_revoked", S.SUSPENDED, reason, vid)
        org.verified_at = None
        _pause_org_opportunities(db, org)
        tmpl, title, body = "org_suspended", "Organization suspended", f"Reason: {reason}"
    elif decision == "reinstate":
        if org.verification_status != S.SUSPENDED:
            raise BadRequest("Only suspended organizations can be reinstated", "invalid_state")
        record(db, org, admin.id, "reinstated", S.UNDER_REVIEW, reason, vid)
        v2 = OrganizationVerification(organization_id=org.id, submitted_by=admin.id, submitted_at=now(),
                                      submission_note="Reinstated by administrator for re-review")
        db.add(v2)
        return
    else:
        raise BadRequest("Unknown decision")
    from app.models import AdminReview

    db.add(AdminReview(reviewer_id=admin.id, subject_type="organization", subject_id=org.id, decision=decision,
                       notes=reason or notes))
    for u in owners(db, org):
        notify(db, u, category="organization", title=title, body=body, link="/provider/verification",
               email_template=tmpl, email_context={"org": org.name, "reason": reason or ""}, force_email=True,
               dedupe_key=f"org_decision:{org.id}:{decision}:{vid}:{u.id}:{now().timestamp()}")


def _pause_org_opportunities(db: Session, org: Organization) -> None:
    from app.models import Opportunity
    from app.models.enums import OpportunityStatus

    for o in db.scalars(select(Opportunity).where(Opportunity.organization_id == org.id,
                                                  Opportunity.status == OpportunityStatus.PUBLISHED)):
        o.status = OpportunityStatus.PAUSED
        o.moderation_note = "Paused automatically: organization suspended"
