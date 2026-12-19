"""Project discovery & collaboration: organizations and students can publish projects; others apply to join."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, File, Form, Query, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.api.deps import DB, CurrentUser, OptionalUser, PageParams, get_membership
from app.core.errors import AppError, BadRequest, Forbidden, NotFound
from app.models.enums import OrgVerificationStatus
from app.models import (
    Organization,
    ProjectApplication,
    ProjectCategory,
    ProjectMember,
    ProjectOpportunity,
    SavedProject,
    User,
)
from app.models.enums import (
    Compensation,
    Difficulty,
    FileKind,
    ProjectApplicationStatus,
    ProjectKind,
    ProjectStatus,
    WorkArrangement,
)
from app.permissions.org import org_can
from app.schemas.common import Message
from app.services.audit import audit
from app.services.files import read_upload, store_bytes
from app.services.notifications import notify
from app.services.skills import names_for, resolve_many
from app.storage.validation import DOC_TYPES, IMAGE_TYPES

router = APIRouter(prefix="/project-opportunities", tags=["projects"])
PS = ProjectStatus
PAS = ProjectApplicationStatus


class ProjectIn(BaseModel):
    organization_id: uuid.UUID | None = None
    category_id: uuid.UUID | None = None
    kind: ProjectKind
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=20, max_length=10000)
    problem_statement: str | None = Field(default=None, max_length=5000)
    skills: list[str] = Field(default_factory=list, max_length=20)
    tech_stack: list[str] = Field(default_factory=list, max_length=20)
    difficulty: Difficulty
    duration: str | None = Field(default=None, max_length=100)
    max_contributors: int = Field(default=4, ge=1, le=100)
    compensation: Compensation = Compensation.UNPAID
    compensation_details: str | None = Field(default=None, max_length=200)
    work_arrangement: WorkArrangement = WorkArrangement.REMOTE
    location: str | None = Field(default=None, max_length=200)
    mentor_details: str | None = Field(default=None, max_length=2000)
    application_deadline: datetime | None = None
    status: ProjectStatus = ProjectStatus.OPEN


class JoinIn(BaseModel):
    motivation: str = Field(min_length=10, max_length=3000)


class DecideIn(BaseModel):
    decision: str = Field(pattern="^(accept|reject)$")


class StatusIn(BaseModel):
    status: ProjectStatus


def now():
    return datetime.now(timezone.utc)


def _can_manage(db, p: ProjectOpportunity, user, *, require_verified: bool = False) -> bool:
    if not user:
        return False
    if p.owner_user_id == user.id or "admin" in user.role_names:
        if require_verified and p.organization_id:
            org = db.get(Organization, p.organization_id)
            return bool(org and org.verification_status == OrgVerificationStatus.VERIFIED)
        return True
    if p.organization_id:
        m = get_membership(db, user.id, p.organization_id)
        if not (m and org_can(m.role, "manage_projects")):
            return False
        if require_verified and m.organization.verification_status != OrgVerificationStatus.VERIFIED:
            return False
        return True
    return False


def _out(db, p: ProjectOpportunity, user=None, detail=False) -> dict:
    org = db.get(Organization, p.organization_id) if p.organization_id else None
    owner = db.get(User, p.owner_user_id)
    members = db.execute(select(ProjectMember, User.full_name).join(User, User.id == ProjectMember.user_id)
                         .where(ProjectMember.project_id == p.id, ProjectMember.is_active.is_(True))).all()
    d = {
        "id": p.id, "kind": p.kind.value, "title": p.title, "description": p.description,
        "problem_statement": p.problem_statement, "skills": names_for(db, p.skill_ids or []), "tech_stack": p.tech_stack,
        "difficulty": p.difficulty.value, "duration": p.duration, "max_contributors": p.max_contributors,
        "compensation": p.compensation.value, "compensation_details": p.compensation_details,
        "work_arrangement": p.work_arrangement.value, "location": p.location, "mentor_details": p.mentor_details,
        "application_deadline": p.application_deadline, "status": p.status.value,
        "image_url": f"/api/v1/uploads/{p.image_file_id}" if p.image_file_id else None,
        "organization": {"id": org.id, "name": org.name, "is_verified": org.is_verified} if org else None,
        "owner": {"id": owner.id, "full_name": owner.full_name} if owner else None,
        "category_id": p.category_id,
        "member_count": len(members), "created_at": p.created_at,
    }
    if detail:
        d["members"] = [{"user_id": m.user_id, "full_name": n, "role": m.role, "contribution_status": m.contribution_status}
                        for m, n in members]
        d["can_manage"] = _can_manage(db, p, user)
        if user:
            my = db.scalar(select(ProjectApplication).where(ProjectApplication.project_id == p.id, ProjectApplication.user_id == user.id)
                           .order_by(ProjectApplication.created_at.desc()).limit(1))
            d["my_application"] = {"id": my.id, "status": my.status.value} if my else None
            d["saved"] = bool(db.scalar(select(SavedProject.id).where(SavedProject.project_id == p.id, SavedProject.user_id == user.id)))
            d["is_member"] = any(m.user_id == user.id for m, _ in members)
        d["files"] = [{"id": f, "url": f"/api/v1/uploads/{f}"} for f in (p.file_ids or [])] if d.get("is_member") or d["can_manage"] else []
    return d


def _visible(p: ProjectOpportunity, org: Organization | None) -> bool:
    return p.status in (PS.OPEN, PS.IN_PROGRESS, PS.COMPLETED) and (org is None or org.is_verified)


@router.get("/categories")
def categories(db: DB):
    return [{"id": c.id, "name": c.name, "slug": c.slug} for c in db.scalars(select(ProjectCategory).order_by(ProjectCategory.name))]


@router.get("")
def browse(db: DB, user: OptionalUser, page: PageParams, q: str | None = Query(None, max_length=100),
           skill: str | None = None, category: str | None = None, difficulty: Difficulty | None = None,
           kind: ProjectKind | None = None, mine: bool = False):
    stmt = select(ProjectOpportunity).outerjoin(Organization, Organization.id == ProjectOpportunity.organization_id)
    if mine and user:
        sub = select(ProjectMember.project_id).where(ProjectMember.user_id == user.id, ProjectMember.is_active.is_(True))
        stmt = stmt.where((ProjectOpportunity.owner_user_id == user.id) | ProjectOpportunity.id.in_(sub))
    else:
        stmt = stmt.where(ProjectOpportunity.status.in_([PS.OPEN, PS.IN_PROGRESS]),
                          (ProjectOpportunity.organization_id.is_(None)) | (Organization.verification_status == "verified"))
    if q:
        stmt = stmt.where(ProjectOpportunity.title.ilike(f"%{q}%") | ProjectOpportunity.description.ilike(f"%{q}%"))
    if skill:
        from app.matching.normalizer import get_index

        r = get_index(db).resolve(skill)
        stmt = stmt.where(ProjectOpportunity.skill_ids.any(r.skill_id if r else uuid.uuid4()))
    if category:
        stmt = stmt.join(ProjectCategory, ProjectCategory.id == ProjectOpportunity.category_id).where(ProjectCategory.slug == category)
    if difficulty:
        stmt = stmt.where(ProjectOpportunity.difficulty == difficulty)
    if kind:
        stmt = stmt.where(ProjectOpportunity.kind == kind)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(ProjectOpportunity.created_at.desc()).offset(page.offset).limit(page.page_size)).all()
    return {"items": [_out(db, p) for p in rows], "total": total, "page": page.page, "page_size": page.page_size}


@router.get("/organization/{org_id}")
def org_projects(org_id: uuid.UUID, user: CurrentUser, db: DB):
    m = get_membership(db, user.id, org_id)
    if not m or m.organization.deleted_at:
        raise NotFound("Organization")
    if m.organization.verification_status != OrgVerificationStatus.VERIFIED:
        raise AppError(403, "org_not_verified", "Organization verification must be approved before this action is available")
    rows = db.scalars(select(ProjectOpportunity).where(ProjectOpportunity.organization_id == org_id)
                      .order_by(ProjectOpportunity.created_at.desc())).all()
    out = []
    for p in rows:
        d = _out(db, p)
        d["pending_applications"] = db.scalar(select(func.count()).select_from(ProjectApplication).where(
            ProjectApplication.project_id == p.id, ProjectApplication.status == PAS.PENDING))
        out.append(d)
    return out


@router.get("/saved")
def saved(user: CurrentUser, db: DB):
    rows = db.scalars(select(ProjectOpportunity).join(SavedProject, SavedProject.project_id == ProjectOpportunity.id)
                      .where(SavedProject.user_id == user.id)).all()
    return [_out(db, p) for p in rows]


@router.post("", status_code=201)
def create(data: ProjectIn, user: CurrentUser, db: DB):
    if not user.email_verified_at:
        raise AppError(403, "email_not_verified", "Verify your email first")
    if data.organization_id:
        m = get_membership(db, user.id, data.organization_id)
        if not m or not org_can(m.role, "manage_projects"):
            raise Forbidden("You cannot publish projects for this organization")
        org = db.get(Organization, data.organization_id)
        if org.verification_status != OrgVerificationStatus.VERIFIED:
            raise AppError(403, "org_not_verified", "Organization verification must be approved before this action is available")
    elif "student" not in user.role_names and "admin" not in user.role_names:
        raise Forbidden("Choose an organization to publish this project")
    d = data.model_dump(exclude={"skills"})
    p = ProjectOpportunity(owner_user_id=user.id, **d, skill_ids=[s.id for s in resolve_many(db, data.skills + data.tech_stack)])
    db.add(p)
    db.flush()
    db.add(ProjectMember(project_id=p.id, user_id=user.id, role="owner"))
    audit(db, user.id, "project.created", "project", p.id)
    db.commit()
    return _out(db, p, user, detail=True)


@router.get("/{project_id}")
def detail(project_id: uuid.UUID, db: DB, user: OptionalUser):
    p = db.get(ProjectOpportunity, project_id)
    org = db.get(Organization, p.organization_id) if p and p.organization_id else None
    if not p or (not _visible(p, org) and not _can_manage(db, p, user)):
        raise NotFound("Project")
    return _out(db, p, user, detail=True)


@router.put("/{project_id}")
def update(project_id: uuid.UUID, data: ProjectIn, user: CurrentUser, db: DB):
    p = db.get(ProjectOpportunity, project_id)
    if not p or not _can_manage(db, p, user, require_verified=True):
        raise NotFound("Project")
    d = data.model_dump(exclude={"skills", "organization_id"})
    for k, v in d.items():
        setattr(p, k, v)
    p.skill_ids = [s.id for s in resolve_many(db, data.skills + data.tech_stack)]
    db.commit()
    return _out(db, p, user, detail=True)


@router.post("/{project_id}/status")
def set_status(project_id: uuid.UUID, data: StatusIn, user: CurrentUser, db: DB):
    p = db.get(ProjectOpportunity, project_id)
    if not p or not _can_manage(db, p, user, require_verified=True):
        raise NotFound("Project")
    p.status = data.status
    db.commit()
    return _out(db, p, user, detail=True)


@router.post("/{project_id}/files")
async def upload_file(project_id: uuid.UUID, user: CurrentUser, db: DB, file: UploadFile = File(...),
                      kind: str = Form("file", pattern="^(file|image)$")):
    p = db.get(ProjectOpportunity, project_id)
    if not p or not _can_manage(db, p, user, require_verified=True):
        raise NotFound("Project")
    data = await read_upload(file)
    if kind == "image":
        f = store_bytes(db, data=data, filename=file.filename or "image", kind=FileKind.PROJECT_IMAGE, allowed=IMAGE_TYPES,
                        owner_user_id=user.id, organization_id=p.organization_id)
        p.image_file_id = f.id
    else:
        f = store_bytes(db, data=data, filename=file.filename or "file", kind=FileKind.PROJECT_FILE, allowed=DOC_TYPES,
                        owner_user_id=user.id, organization_id=p.organization_id)
        p.file_ids = [*(p.file_ids or []), f.id]
    db.commit()
    return _out(db, p, user, detail=True)


@router.post("/{project_id}/save", response_model=Message)
def save(project_id: uuid.UUID, user: CurrentUser, db: DB):
    if not db.get(ProjectOpportunity, project_id):
        raise NotFound("Project")
    if not db.scalar(select(SavedProject.id).where(SavedProject.project_id == project_id, SavedProject.user_id == user.id)):
        db.add(SavedProject(user_id=user.id, project_id=project_id))
        db.commit()
    return {"message": "Saved"}


@router.delete("/{project_id}/save", response_model=Message)
def unsave(project_id: uuid.UUID, user: CurrentUser, db: DB):
    s = db.scalar(select(SavedProject).where(SavedProject.project_id == project_id, SavedProject.user_id == user.id))
    if s:
        db.delete(s)
        db.commit()
    return {"message": "Removed"}


@router.post("/{project_id}/apply", status_code=201)
def join(project_id: uuid.UUID, data: JoinIn, user: CurrentUser, db: DB):
    p = db.get(ProjectOpportunity, project_id)
    org = db.get(Organization, p.organization_id) if p and p.organization_id else None
    if not p or not _visible(p, org):
        raise NotFound("Project")
    if p.status != PS.OPEN:
        raise AppError(409, "not_accepting", "This project is not accepting contributors")
    if p.application_deadline and p.application_deadline < now():
        raise AppError(409, "deadline_passed", "The application deadline has passed")
    if db.scalar(select(ProjectMember.id).where(ProjectMember.project_id == p.id, ProjectMember.user_id == user.id,
                                                ProjectMember.is_active.is_(True))):
        raise AppError(409, "already_member", "You are already a member")
    if db.scalar(select(ProjectApplication.id).where(ProjectApplication.project_id == p.id, ProjectApplication.user_id == user.id,
                                                     ProjectApplication.status.in_([PAS.PENDING.value, PAS.ACCEPTED.value]))):
        raise AppError(409, "duplicate_application", "You already applied to this project")
    a = ProjectApplication(project_id=p.id, user_id=user.id, motivation=data.motivation)
    db.add(a)
    owner = db.get(User, p.owner_user_id)
    notify(db, owner, category="project", title=f"New request to join {p.title}", body=f"{user.full_name} wants to contribute.",
           link=f"/projects/{p.id}", email_template="project_application",
           email_context={"title": p.title, "heading": "New contributor request", "body": f"{user.full_name} applied to join.",
                          "project_id": str(p.id)}, dedupe_key=f"proj_apply:{p.id}:{user.id}:{now():%Y%m%d}")
    db.commit()
    return {"id": a.id, "status": a.status.value}


@router.get("/{project_id}/applications")
def applications(project_id: uuid.UUID, user: CurrentUser, db: DB):
    p = db.get(ProjectOpportunity, project_id)
    if not p or not _can_manage(db, p, user, require_verified=True):
        raise NotFound("Project")
    rows = db.execute(select(ProjectApplication, User.full_name).join(User, User.id == ProjectApplication.user_id)
                      .where(ProjectApplication.project_id == p.id).order_by(ProjectApplication.created_at.desc())).all()
    return [{"id": a.id, "user_id": a.user_id, "full_name": n, "motivation": a.motivation, "status": a.status.value,
             "created_at": a.created_at} for a, n in rows]


@router.post("/{project_id}/applications/{app_id}")
def decide(project_id: uuid.UUID, app_id: uuid.UUID, data: DecideIn, user: CurrentUser, db: DB):
    p = db.get(ProjectOpportunity, project_id)
    if not p or not _can_manage(db, p, user, require_verified=True):
        raise NotFound("Project")
    a = db.get(ProjectApplication, app_id)
    if not a or a.project_id != p.id:
        raise NotFound("Application")
    if a.status != PAS.PENDING:
        raise BadRequest("This request was already decided", "invalid_state")
    if data.decision == "accept":
        count = db.scalar(select(func.count()).select_from(ProjectMember).where(
            ProjectMember.project_id == p.id, ProjectMember.is_active.is_(True), ProjectMember.role == "contributor"))
        if count >= p.max_contributors:
            raise BadRequest("The project has reached its contributor limit")
        a.status = PAS.ACCEPTED
        db.add(ProjectMember(project_id=p.id, user_id=a.user_id, role="contributor"))
        msg = "Your request was accepted. Welcome to the team!"
    else:
        a.status = PAS.REJECTED
        msg = "Your request was not accepted this time."
    a.decided_by, a.decided_at = user.id, now()
    applicant = db.get(User, a.user_id)
    notify(db, applicant, category="project", title=f"Project update: {p.title}", body=msg, link=f"/projects/{p.id}",
           email_template="project_application",
           email_context={"title": p.title, "heading": "Project request update", "body": msg, "project_id": str(p.id)},
           dedupe_key=f"proj_decide:{a.id}")
    db.commit()
    return {"id": a.id, "status": a.status.value}


@router.delete("/{project_id}/members/{user_id}", response_model=Message)
def remove_member(project_id: uuid.UUID, user_id: uuid.UUID, user: CurrentUser, db: DB):
    p = db.get(ProjectOpportunity, project_id)
    if not p:
        raise NotFound("Project")
    if user_id != user.id and not _can_manage(db, p, user, require_verified=True):
        raise NotFound("Project")
    if user_id == p.owner_user_id:
        raise BadRequest("The project owner cannot be removed")
    m = db.scalar(select(ProjectMember).where(ProjectMember.project_id == p.id, ProjectMember.user_id == user_id,
                                              ProjectMember.is_active.is_(True)))
    if not m:
        raise NotFound("Member")
    m.is_active = False
    m.contribution_status = "left"
    db.commit()
    return {"message": "Member removed"}
