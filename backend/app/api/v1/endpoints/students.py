"""Student profile management: profile, visibility, preferences, education, experience, skills, projects,
certifications. Every route is scoped to the authenticated student (no IDs from the client are trusted)."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, File, UploadFile
from sqlalchemy import select

from app.api.deps import DB, StudentUser
from app.core.errors import Conflict, NotFound
from app.models import (
    ProfileVisibilitySetting,
    StoredFile,
    StudentCertification,
    StudentEducation,
    StudentExperience,
    StudentPreference,
    StudentProfile,
    StudentProject,
    UserSkill,
)
from app.models.enums import FileKind
from app.schemas.common import Message
from app.schemas.student import (
    CertificationIn,
    CertificationOut,
    EducationIn,
    EducationOut,
    ExperienceIn,
    ExperienceOut,
    PreferencesIn,
    PreferencesOut,
    ProfileIn,
    ProfileOut,
    ProjectIn,
    ProjectOut,
    UserSkillIn,
    UserSkillOut,
    UserSkillUpdate,
    VisibilityIn,
    VisibilityOut,
)
from app.services.files import read_upload, soft_delete_file, store_bytes
from app.services.skills import names_for, resolve_many, resolve_or_create
from app.services.students import profile_completion, student_changed
from app.storage.validation import CERTIFICATE_TYPES, DOC_TYPES, IMAGE_TYPES

router = APIRouter(tags=["student-profiles"])


def _profile(db, user) -> StudentProfile:
    p = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user.id))
    if not p:
        p = StudentProfile(user_id=user.id)
        db.add(p)
        db.flush()
    return p


def _own(db, model, obj_id, user):
    obj = db.get(model, obj_id)
    if not obj or obj.user_id != user.id:
        raise NotFound(model.__name__.replace("Student", ""))
    return obj


# ---------------------------------------------------------------- profile
@router.get("/student-profiles/me", response_model=ProfileOut)
def get_profile(user: StudentUser, db: DB):
    p = _profile(db, user)
    db.commit()
    return p


@router.put("/student-profiles/me", response_model=ProfileOut)
def update_profile(data: ProfileIn, user: StudentUser, db: DB):
    p = _profile(db, user)
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(p, k, str(v) if k.endswith("_url") and v is not None else v)
    p.profile_version += 1
    student_changed(db, user.id, reason="profile")
    db.commit()
    return p


@router.post("/student-profiles/me/photo", response_model=ProfileOut)
async def upload_photo(user: StudentUser, db: DB, file: UploadFile = File(...)):
    data = await read_upload(file)
    p = _profile(db, user)
    f = store_bytes(db, data=data, filename=file.filename or "photo", kind=FileKind.PROFILE_PHOTO, allowed=IMAGE_TYPES,
                    owner_user_id=user.id)
    if p.photo_file_id:
        old = db.get(StoredFile, p.photo_file_id)
        if old:
            soft_delete_file(db, old)
    p.photo_file_id = f.id
    db.commit()
    return p


@router.get("/student-profiles/me/completion", response_model=dict)
def completion(user: StudentUser, db: DB):
    return profile_completion(db, user)


@router.get("/student-profiles/me/visibility", response_model=VisibilityOut)
def get_visibility(user: StudentUser, db: DB):
    v = db.scalar(select(ProfileVisibilitySetting).where(ProfileVisibilitySetting.user_id == user.id))
    if not v:
        v = ProfileVisibilitySetting(user_id=user.id)
        db.add(v)
        db.commit()
    return v


@router.put("/student-profiles/me/visibility", response_model=VisibilityOut)
def set_visibility(data: VisibilityIn, user: StudentUser, db: DB):
    v = db.scalar(select(ProfileVisibilitySetting).where(ProfileVisibilitySetting.user_id == user.id))
    if not v:
        v = ProfileVisibilitySetting(user_id=user.id)
        db.add(v)
    v.visibility = data.visibility
    v.show_resume_to_applied_orgs = data.show_resume_to_applied_orgs
    v.searchable_by_providers = data.searchable_by_providers
    db.commit()
    return v


@router.get("/student-profiles/me/preferences", response_model=PreferencesOut)
def get_prefs(user: StudentUser, db: DB):
    p = db.scalar(select(StudentPreference).where(StudentPreference.user_id == user.id))
    if not p:
        p = StudentPreference(user_id=user.id)
        db.add(p)
        db.commit()
    return p


@router.put("/student-profiles/me/preferences", response_model=PreferencesOut)
def set_prefs(data: PreferencesIn, user: StudentUser, db: DB):
    p = db.scalar(select(StudentPreference).where(StudentPreference.user_id == user.id))
    if not p:
        p = StudentPreference(user_id=user.id)
        db.add(p)
    d = data.model_dump()
    d["opportunity_types"] = [x.value for x in data.opportunity_types]
    d["work_arrangements"] = [x.value for x in data.work_arrangements]
    for k, v in d.items():
        setattr(p, k, v)
    student_changed(db, user.id, reason="preferences")
    db.commit()
    return p


# ---------------------------------------------------------------- education
@router.get("/education", response_model=list[EducationOut])
def list_education(user: StudentUser, db: DB):
    return db.scalars(select(StudentEducation).where(StudentEducation.user_id == user.id)
                      .order_by(StudentEducation.start_year.desc())).all()


@router.post("/education", response_model=EducationOut, status_code=201)
def add_education(data: EducationIn, user: StudentUser, db: DB):
    e = StudentEducation(user_id=user.id, **data.model_dump())
    db.add(e)
    student_changed(db, user.id, reason="education")
    db.commit()
    return e


@router.put("/education/{item_id}", response_model=EducationOut)
def update_education(item_id: uuid.UUID, data: EducationIn, user: StudentUser, db: DB):
    e = _own(db, StudentEducation, item_id, user)
    for k, v in data.model_dump().items():
        setattr(e, k, v)
    student_changed(db, user.id, reason="education")
    db.commit()
    return e


@router.post("/education/{item_id}/certificate", response_model=EducationOut)
async def upload_education_certificate(item_id: uuid.UUID, user: StudentUser, db: DB, file: UploadFile = File(...)):
    e = _own(db, StudentEducation, item_id, user)
    data = await read_upload(file)
    f = store_bytes(db, data=data, filename=file.filename or "certificate", kind=FileKind.EDUCATION_CERTIFICATE,
                    allowed=DOC_TYPES, owner_user_id=user.id)
    e.certificate_file_id = f.id
    db.commit()
    return e


@router.delete("/education/{item_id}", response_model=Message)
def delete_education(item_id: uuid.UUID, user: StudentUser, db: DB):
    db.delete(_own(db, StudentEducation, item_id, user))
    student_changed(db, user.id, reason="education")
    db.commit()
    return {"message": "Deleted"}


# ---------------------------------------------------------------- experience
def _exp_out(db, e: StudentExperience) -> ExperienceOut:
    out = ExperienceOut.model_validate(e)
    out.skills = names_for(db, e.skill_ids or [])
    return out


@router.get("/experience", response_model=list[ExperienceOut])
def list_experience(user: StudentUser, db: DB):
    rows = db.scalars(select(StudentExperience).where(StudentExperience.user_id == user.id)
                      .order_by(StudentExperience.start_date.desc())).all()
    return [_exp_out(db, e) for e in rows]


@router.post("/experience", response_model=ExperienceOut, status_code=201)
def add_experience(data: ExperienceIn, user: StudentUser, db: DB):
    d = data.model_dump(exclude={"skills"})
    e = StudentExperience(user_id=user.id, **d, skill_ids=[s.id for s in resolve_many(db, data.skills)])
    db.add(e)
    student_changed(db, user.id, reason="experience")
    db.commit()
    return _exp_out(db, e)


@router.put("/experience/{item_id}", response_model=ExperienceOut)
def update_experience(item_id: uuid.UUID, data: ExperienceIn, user: StudentUser, db: DB):
    e = _own(db, StudentExperience, item_id, user)
    for k, v in data.model_dump(exclude={"skills"}).items():
        setattr(e, k, v)
    e.skill_ids = [s.id for s in resolve_many(db, data.skills)]
    student_changed(db, user.id, reason="experience")
    db.commit()
    return _exp_out(db, e)


@router.delete("/experience/{item_id}", response_model=Message)
def delete_experience(item_id: uuid.UUID, user: StudentUser, db: DB):
    db.delete(_own(db, StudentExperience, item_id, user))
    student_changed(db, user.id, reason="experience")
    db.commit()
    return {"message": "Deleted"}


# ---------------------------------------------------------------- skills
def _evidence_map(db, user_id) -> dict[uuid.UUID, list[str]]:
    ev: dict[uuid.UUID, list[str]] = {}
    for p in db.scalars(select(StudentProject).where(StudentProject.user_id == user_id)):
        for sid in p.skill_ids or []:
            ev.setdefault(sid, []).append(f"Project: {p.title}")
    for c in db.scalars(select(StudentCertification).where(StudentCertification.user_id == user_id)):
        for sid in c.skill_ids or []:
            ev.setdefault(sid, []).append(f"Certificate: {c.name}")
    for e in db.scalars(select(StudentExperience).where(StudentExperience.user_id == user_id)):
        for sid in e.skill_ids or []:
            ev.setdefault(sid, []).append(f"Experience: {e.position} at {e.organization}")
    return ev


def _skill_out(us: UserSkill, ev: dict, resolution: str | None = None) -> UserSkillOut:
    return UserSkillOut(
        id=us.id, skill_id=us.skill_id, name=us.skill.name,
        category=us.skill.category.name if us.skill.category else None, entered_name=us.entered_name,
        proficiency=us.proficiency.value, years_experience=us.years_experience, source=us.source, notes=us.notes,
        evidence=ev.get(us.skill_id, []), resolution=resolution,
    )


@router.get("/skills/me", response_model=list[UserSkillOut])
def my_skills(user: StudentUser, db: DB):
    ev = _evidence_map(db, user.id)
    rows = db.scalars(select(UserSkill).where(UserSkill.user_id == user.id)).all()
    return sorted([_skill_out(r, ev) for r in rows], key=lambda s: s.name.lower())


@router.post("/skills/me", response_model=UserSkillOut, status_code=201)
def add_skill(data: UserSkillIn, user: StudentUser, db: DB):
    skill, method = resolve_or_create(db, data.name)
    existing = db.scalar(select(UserSkill).where(UserSkill.user_id == user.id, UserSkill.skill_id == skill.id))
    if existing:
        db.rollback()
        raise Conflict(f"{skill.name} is already in your profile. Edit its proficiency instead.", code="skill_exists")
    us = UserSkill(user_id=user.id, skill_id=skill.id, entered_name=data.name.strip(), proficiency=data.proficiency,
                   years_experience=data.years_experience, notes=data.notes, source="manual")
    db.add(us)
    student_changed(db, user.id, reason="skills")
    db.commit()
    db.refresh(us)
    return _skill_out(us, _evidence_map(db, user.id), method)


@router.patch("/skills/me/{item_id}", response_model=UserSkillOut)
def update_skill(item_id: uuid.UUID, data: UserSkillUpdate, user: StudentUser, db: DB):
    us = _own(db, UserSkill, item_id, user)
    for k, v in data.model_dump(exclude_unset=True).items():
        if v is not None or k != "proficiency":
            setattr(us, k, v)
    student_changed(db, user.id, reason="skills")
    db.commit()
    return _skill_out(us, _evidence_map(db, user.id))


@router.delete("/skills/me/{item_id}", response_model=Message)
def delete_skill(item_id: uuid.UUID, user: StudentUser, db: DB):
    db.delete(_own(db, UserSkill, item_id, user))
    student_changed(db, user.id, reason="skills")
    db.commit()
    return {"message": "Removed"}


# ---------------------------------------------------------------- projects
def _proj_out(db, p: StudentProject) -> ProjectOut:
    o = ProjectOut.model_validate(p)
    o.skills = names_for(db, p.skill_ids or [])
    return o


@router.get("/student-projects", response_model=list[ProjectOut])
def list_projects(user: StudentUser, db: DB):
    rows = db.scalars(select(StudentProject).where(StudentProject.user_id == user.id)
                      .order_by(StudentProject.created_at.desc())).all()
    return [_proj_out(db, p) for p in rows]


def _apply_project(db, p: StudentProject, data: ProjectIn) -> None:
    d = data.model_dump()
    d["github_url"] = str(data.github_url) if data.github_url else None
    d["live_url"] = str(data.live_url) if data.live_url else None
    for k, v in d.items():
        setattr(p, k, v)
    p.skill_ids = [s.id for s in resolve_many(db, data.technologies)]


@router.post("/student-projects", response_model=ProjectOut, status_code=201)
def add_project(data: ProjectIn, user: StudentUser, db: DB):
    p = StudentProject(user_id=user.id, title=data.title, description=data.description)
    _apply_project(db, p, data)
    db.add(p)
    if data.source_idea_id:
        from app.models import SavedProjectIdea

        saved = db.scalar(select(SavedProjectIdea).where(SavedProjectIdea.user_id == user.id,
                                                         SavedProjectIdea.idea_id == data.source_idea_id))
        if saved:
            db.flush()
            saved.status = "completed" if data.status == "completed" else "in_progress"
            saved.student_project_id = p.id
    student_changed(db, user.id, reason="projects")
    db.commit()
    return _proj_out(db, p)


@router.put("/student-projects/{item_id}", response_model=ProjectOut)
def update_project(item_id: uuid.UUID, data: ProjectIn, user: StudentUser, db: DB):
    p = _own(db, StudentProject, item_id, user)
    _apply_project(db, p, data)
    student_changed(db, user.id, reason="projects")
    db.commit()
    return _proj_out(db, p)


@router.post("/student-projects/{item_id}/images", response_model=ProjectOut)
async def add_project_image(item_id: uuid.UUID, user: StudentUser, db: DB, file: UploadFile = File(...)):
    p = _own(db, StudentProject, item_id, user)
    if len(p.image_file_ids or []) >= 6:
        from app.core.errors import BadRequest

        raise BadRequest("A project can have at most 6 images")
    data = await read_upload(file)
    f = store_bytes(db, data=data, filename=file.filename or "image", kind=FileKind.PROJECT_IMAGE, allowed=IMAGE_TYPES,
                    owner_user_id=user.id)
    p.image_file_ids = [*(p.image_file_ids or []), f.id]
    db.commit()
    return _proj_out(db, p)


@router.delete("/student-projects/{item_id}/images/{file_id}", response_model=ProjectOut)
def remove_project_image(item_id: uuid.UUID, file_id: uuid.UUID, user: StudentUser, db: DB):
    p = _own(db, StudentProject, item_id, user)
    if file_id in (p.image_file_ids or []):
        p.image_file_ids = [x for x in p.image_file_ids if x != file_id]
        f = db.get(StoredFile, file_id)
        if f and f.owner_user_id == user.id:
            soft_delete_file(db, f)
    db.commit()
    return _proj_out(db, p)


@router.delete("/student-projects/{item_id}", response_model=Message)
def delete_project(item_id: uuid.UUID, user: StudentUser, db: DB):
    db.delete(_own(db, StudentProject, item_id, user))
    student_changed(db, user.id, reason="projects")
    db.commit()
    return {"message": "Deleted"}


# ---------------------------------------------------------------- certifications
def _cert_out(db, c) -> CertificationOut:
    o = CertificationOut.model_validate(c)
    o.skills = names_for(db, c.skill_ids or [])
    f = db.get(StoredFile, c.file_id) if c.file_id else None
    if f and not f.deleted_at:
        o.file_name = f.original_name
        o.file_content_type = f.content_type
        o.file_size_bytes = f.size_bytes
        o.file_has_preview = bool(f.thumbnail_key)
    else:
        o.file_id = None
    return o


def _remove_cert_file(db, c) -> None:
    if c.file_id:
        f = db.get(StoredFile, c.file_id)
        if f and not f.deleted_at:
            soft_delete_file(db, f)
        c.file_id = None


@router.get("/certifications", response_model=list[CertificationOut])
def list_certs(user: StudentUser, db: DB):
    return [_cert_out(db, c) for c in db.scalars(select(StudentCertification).where(StudentCertification.user_id == user.id)
                                                 .order_by(StudentCertification.created_at.desc()))]


@router.post("/certifications", response_model=CertificationOut, status_code=201)
def add_cert(data: CertificationIn, user: StudentUser, db: DB):
    d = data.model_dump(exclude={"skills"})
    d["credential_url"] = str(data.credential_url) if data.credential_url else None
    c = StudentCertification(user_id=user.id, **d, skill_ids=[s.id for s in resolve_many(db, data.skills)])
    db.add(c)
    student_changed(db, user.id, reason="certifications")
    db.commit()
    return _cert_out(db, c)


@router.put("/certifications/{item_id}", response_model=CertificationOut)
def update_cert(item_id: uuid.UUID, data: CertificationIn, user: StudentUser, db: DB):
    c = _own(db, StudentCertification, item_id, user)
    d = data.model_dump(exclude={"skills"})
    d["credential_url"] = str(data.credential_url) if data.credential_url else None
    for k, v in d.items():
        setattr(c, k, v)
    c.skill_ids = [s.id for s in resolve_many(db, data.skills)]
    student_changed(db, user.id, reason="certifications")
    db.commit()
    return _cert_out(db, c)


@router.post("/certifications/{item_id}/file", response_model=CertificationOut)
async def upload_cert_file(item_id: uuid.UUID, user: StudentUser, db: DB, file: UploadFile = File(...)):
    """Upload (or replace) the certificate image or PDF. The file is private to the student and admins."""
    c = _own(db, StudentCertification, item_id, user)
    data = await read_upload(file)
    f = store_bytes(db, data=data, filename=file.filename or "certificate", kind=FileKind.CERTIFICATE,
                    allowed=CERTIFICATE_TYPES, owner_user_id=user.id)
    _remove_cert_file(db, c)  # replacing: the old file is deleted from storage only after the new one is saved
    c.file_id = f.id
    db.commit()
    return _cert_out(db, c)


@router.delete("/certifications/{item_id}/file", response_model=CertificationOut)
def delete_cert_file(item_id: uuid.UUID, user: StudentUser, db: DB):
    c = _own(db, StudentCertification, item_id, user)
    _remove_cert_file(db, c)
    db.commit()
    return _cert_out(db, c)


@router.delete("/certifications/{item_id}", response_model=Message)
def delete_cert(item_id: uuid.UUID, user: StudentUser, db: DB):
    c = _own(db, StudentCertification, item_id, user)
    _remove_cert_file(db, c)
    db.delete(c)
    student_changed(db, user.id, reason="certifications")
    db.commit()
    return {"message": "Deleted"}
