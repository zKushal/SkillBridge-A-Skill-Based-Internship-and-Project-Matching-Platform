"""Authorized file downloads. Internal storage paths are never exposed; access is checked per request."""
from __future__ import annotations

import uuid
from urllib.parse import quote

from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select

from app.api.deps import DB, OptionalUser, get_membership
from app.core.errors import NotFound
from app.models import (
    Application,
    ApplicationDocument,
    Opportunity,
    OpportunityAttachment,
    OrganizationDocument,
    ProfileVisibilitySetting,
    ProjectMember,
    ProjectOpportunity,
    Resume,
    StoredFile,
)
from app.models.enums import FileKind, OpportunityStatus
from app.permissions.org import org_can
from app.storage import get_storage

router = APIRouter(prefix="/uploads", tags=["uploads"])


def _member_can(db, user, org_id, action="view") -> bool:
    if not user or not org_id:
        return False
    m = get_membership(db, user.id, org_id)
    return bool(m and org_can(m.role, action))


def authorized(db, f: StoredFile, user, application_id: uuid.UUID | None) -> bool:
    if f.is_public:
        return True
    if user is None:
        kind = f.kind
        if kind == FileKind.OPPORTUNITY_ATTACHMENT.value:
            att = db.scalar(select(OpportunityAttachment).where(OpportunityAttachment.file_id == f.id))
            opp = db.get(Opportunity, att.opportunity_id) if att else None
            return bool(opp and opp.status == OpportunityStatus.PUBLISHED and not opp.deleted_at)
        return False
    if f.owner_user_id == user.id:
        return True
    if "admin" in user.role_names:
        return True
    kind = f.kind
    if kind == FileKind.ORG_DOCUMENT.value:
        doc = db.scalar(select(OrganizationDocument).where(OrganizationDocument.file_id == f.id))
        return bool(doc and _member_can(db, user, doc.organization_id, "view"))
    if kind == FileKind.OPPORTUNITY_ATTACHMENT.value:
        att = db.scalar(select(OpportunityAttachment).where(OpportunityAttachment.file_id == f.id))
        opp = db.get(Opportunity, att.opportunity_id) if att else None
        return bool(opp and (opp.status == OpportunityStatus.PUBLISHED or _member_can(db, user, opp.organization_id)))
    if kind in (FileKind.RESUME.value, FileKind.APPLICATION_DOCUMENT.value) and application_id:
        app = db.get(Application, application_id)
        if not app or not _member_can(db, user, app.organization_id, "view") or not app.consent_share_resume:
            return False
        vis = db.scalar(select(ProfileVisibilitySetting).where(ProfileVisibilitySetting.user_id == app.student_id))
        if vis is not None and not vis.show_resume_to_applied_orgs:
            return False
        if kind == FileKind.RESUME.value:
            r = db.get(Resume, app.resume_id) if app.resume_id else None
            return bool(r and r.file_id == f.id)
        return bool(db.scalar(select(ApplicationDocument.id).where(ApplicationDocument.application_id == app.id,
                                                                   ApplicationDocument.file_id == f.id)))
    if kind == FileKind.PROJECT_FILE.value:
        proj = db.scalar(select(ProjectOpportunity).where(ProjectOpportunity.file_ids.any(f.id)))
        if not proj:
            return False
        if proj.owner_user_id == user.id or _member_can(db, user, proj.organization_id):
            return True
        return bool(db.scalar(select(ProjectMember.id).where(ProjectMember.project_id == proj.id, ProjectMember.user_id == user.id,
                                                             ProjectMember.is_active.is_(True))))
    return False


@router.get("/{file_id}")
def download(file_id: uuid.UUID, db: DB, user: OptionalUser, application_id: uuid.UUID | None = None,
             thumb: bool = Query(False), download: bool = Query(False)):
    f = db.get(StoredFile, file_id)
    if not f or f.deleted_at or not authorized(db, f, user, application_id):
        raise NotFound("File")  # 404 for both missing and forbidden: do not reveal existence
    key = f.thumbnail_key if (thumb and f.thumbnail_key) else f.storage_key
    storage = get_storage()
    if not storage.exists(key):
        raise NotFound("File")
    ctype = "image/jpeg" if key == f.thumbnail_key else f.content_type
    inline = not download and (ctype.startswith("image/") or ctype == "application/pdf")
    disp = "inline" if inline else "attachment"
    headers = {
        "Content-Disposition": f"{disp}; filename*=UTF-8''{quote(f.original_name)}",
        "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; sandbox",
        "Cache-Control": "public, max-age=86400" if f.is_public else "private, no-store",
    }
    return StreamingResponse(storage.iter_chunks(key), media_type=ctype, headers=headers)
