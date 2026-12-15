from __future__ import annotations

import uuid

from fastapi import APIRouter, File, Form, UploadFile
from sqlalchemy import select, update

from app.api.deps import DB, StudentUser
from app.core.errors import BadRequest, NotFound
from app.models import Resume, StoredFile, UserSkill
from app.models.enums import FileKind
from app.schemas.common import Message
from app.schemas.student import ApproveSkillsIn, ResumeOut
from app.services.files import read_upload, soft_delete_file, store_bytes
from app.services.students import student_changed
from app.storage.validation import validate_upload
from app.tasks.dispatch import defer

router = APIRouter(prefix="/resumes", tags=["resumes"])
RESUME_TYPES = {"pdf", "docx"}


def _out(db, r: Resume) -> ResumeOut:
    o = ResumeOut.model_validate(r)
    f = db.get(StoredFile, r.file_id)
    if f:
        o.file_name, o.size_bytes, o.content_type = f.original_name, f.size_bytes, f.content_type
    return o


def _own(db, rid, user) -> Resume:
    r = db.get(Resume, rid)
    if not r or r.user_id != user.id:
        raise NotFound("Resume")
    return r


@router.get("", response_model=list[ResumeOut])
def list_resumes(user: StudentUser, db: DB):
    return [_out(db, r) for r in db.scalars(select(Resume).where(Resume.user_id == user.id).order_by(Resume.created_at.desc()))]


@router.post("", response_model=ResumeOut, status_code=201)
async def upload_resume(user: StudentUser, db: DB, file: UploadFile = File(...), title: str = Form("My CV"),
                        parse: bool = Form(True)):
    if db.scalar(select(Resume.id).where(Resume.user_id == user.id).limit(10).offset(9)):
        raise BadRequest("You can store at most 10 resumes. Delete one first.")
    data = await read_upload(file)
    validate_upload(file.filename or "", data, RESUME_TYPES)
    f = store_bytes(db, data=data, filename=file.filename or "resume", kind=FileKind.RESUME, allowed=RESUME_TYPES,
                    owner_user_id=user.id)
    first = not db.scalar(select(Resume.id).where(Resume.user_id == user.id))
    r = Resume(user_id=user.id, file_id=f.id, title=title[:200] or "My CV", is_default=first,
               parse_status="queued" if parse else "not_parsed")
    db.add(r)
    db.flush()
    if parse:
        defer(db, "app.tasks.jobs.parse_resume", str(r.id))
    db.commit()
    return _out(db, r)


@router.post("/{resume_id}/parse", response_model=ResumeOut)
def reparse(resume_id: uuid.UUID, user: StudentUser, db: DB):
    r = _own(db, resume_id, user)
    r.parse_status = "queued"
    defer(db, "app.tasks.jobs.parse_resume", str(r.id))
    db.commit()
    db.refresh(r)
    return _out(db, r)


@router.post("/{resume_id}/default", response_model=ResumeOut)
def make_default(resume_id: uuid.UUID, user: StudentUser, db: DB):
    r = _own(db, resume_id, user)
    db.execute(update(Resume).where(Resume.user_id == user.id).values(is_default=False))
    r.is_default = True
    db.commit()
    return _out(db, r)


@router.post("/{resume_id}/approve-skills", response_model=dict)
def approve_extracted_skills(resume_id: uuid.UUID, data: ApproveSkillsIn, user: StudentUser, db: DB):
    """Add only the extracted skills the student explicitly selected. Existing skills are never overwritten."""
    r = _own(db, resume_id, user)
    suggested = {s["skill_id"] for s in (r.parsed_data or {}).get("skills", [])}
    added, skipped = [], []
    for sid in data.skill_ids:
        if str(sid) not in suggested:
            skipped.append(str(sid))
            continue
        if db.scalar(select(UserSkill.id).where(UserSkill.user_id == user.id, UserSkill.skill_id == sid)):
            skipped.append(str(sid))
            continue
        db.add(UserSkill(user_id=user.id, skill_id=sid, proficiency=data.proficiency, source="cv_extracted"))
        added.append(str(sid))
    if added:
        student_changed(db, user.id, reason="cv_skills")
    db.commit()
    return {"added": added, "skipped": skipped}


@router.delete("/{resume_id}", response_model=Message)
def delete_resume(resume_id: uuid.UUID, user: StudentUser, db: DB):
    r = _own(db, resume_id, user)
    f = db.get(StoredFile, r.file_id)
    was_default = r.is_default
    db.delete(r)
    if f:
        soft_delete_file(db, f)
    db.flush()
    if was_default:
        nxt = db.scalar(select(Resume).where(Resume.user_id == user.id).order_by(Resume.created_at.desc()).limit(1))
        if nxt:
            nxt.is_default = True
    db.commit()
    return {"message": "Resume deleted"}
