"""Persist uploads: random server-side key, metadata row, optional thumbnail."""
from __future__ import annotations

import hashlib
import io
import re
import uuid
from datetime import datetime, timezone

from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.core.errors import BadRequest
from app.models import StoredFile
from app.models.enums import PUBLIC_FILE_KINDS, FileKind
from app.storage import get_storage
from app.storage.validation import IMAGE_TYPES, validate_upload


def _safe_name(name: str) -> str:
    base = name.replace("\\", "/").rsplit("/", 1)[-1]
    return re.sub(r"[^A-Za-z0-9._ -]", "_", base)[:200] or "file"


async def read_upload(upload: UploadFile, max_bytes: int = 25 * 1024 * 1024) -> bytes:
    data = await upload.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise BadRequest("File too large", "file_too_large")
    return data


# Top-level folders inside the private data directory (UPLOAD_DIR). Keys are generated server-side only.
_FOLDER = {
    FileKind.RESUME: "resumes",
    FileKind.ORG_DOCUMENT: "organization_documents",
    FileKind.OPPORTUNITY_IMAGE: "opportunity_images",
}


def store_bytes(
    db: Session,
    *,
    data: bytes,
    filename: str,
    kind: FileKind,
    allowed: set[str],
    owner_user_id: uuid.UUID | None,
    organization_id: uuid.UUID | None = None,
) -> StoredFile:
    ext, ctype = validate_upload(filename, data, allowed)
    now = datetime.now(timezone.utc)
    key = f"{_FOLDER.get(kind, 'uploads')}/{kind.value}/{now:%Y/%m}/{uuid.uuid4().hex}.{ext}"
    storage = get_storage()
    storage.save(key, data)
    thumb_key = None
    if ext in IMAGE_TYPES:
        try:
            from PIL import Image

            with Image.open(io.BytesIO(data)) as im:
                im.thumbnail((400, 400))
                buf = io.BytesIO()
                im.convert("RGB").save(buf, "JPEG", quality=85)
            thumb_key = key.rsplit(".", 1)[0] + "_thumb.jpg"
            storage.save(thumb_key, buf.getvalue())
        except Exception:
            thumb_key = None
    f = StoredFile(
        owner_user_id=owner_user_id,
        organization_id=organization_id,
        kind=kind.value,
        storage_key=key,
        original_name=_safe_name(filename),
        content_type=ctype,
        size_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        is_public=kind in PUBLIC_FILE_KINDS,
        thumbnail_key=thumb_key,
    )
    db.add(f)
    db.flush()
    return f


def soft_delete_file(db: Session, f: StoredFile) -> None:
    f.deleted_at = datetime.now(timezone.utc)
    storage = get_storage()
    for k in (f.storage_key, f.thumbnail_key):
        if k:
            try:
                storage.delete(k)
            except Exception:
                pass
