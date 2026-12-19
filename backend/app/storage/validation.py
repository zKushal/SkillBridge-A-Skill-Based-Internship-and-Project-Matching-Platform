"""Validate uploads by extension AND actual content (magic bytes)."""
from __future__ import annotations

import io
import zipfile

from app.core.config import settings
from app.core.errors import BadRequest

DOC_TYPES = {"pdf", "jpg", "jpeg", "png", "docx"}
IMAGE_TYPES = {"jpg", "jpeg", "png", "webp"}
# Certificates: a photo/scan of the certificate or the PDF the issuer sent.
CERTIFICATE_TYPES = {"pdf", "jpg", "jpeg", "png", "webp"}

CONTENT_TYPES = {
    "pdf": "application/pdf",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def sniff(data: bytes) -> str | None:
    if data.startswith(b"%PDF-"):
        return "pdf"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data[:3] == b"\xff\xd8\xff":
        return "jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data.startswith(b"PK\x03\x04"):
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                names = set(z.namelist())
                if "[Content_Types].xml" in names and any(n.startswith("word/") for n in names):
                    return "docx"
        except zipfile.BadZipFile:
            return None
    return None


def validate_upload(filename: str, data: bytes, allowed: set[str]) -> tuple[str, str]:
    """Return (extension, content_type) or raise 400."""
    if not filename or "." not in filename:
        raise BadRequest("File must have an extension", "invalid_file")
    ext = filename.rsplit(".", 1)[1].lower()
    if ext not in allowed:
        raise BadRequest(f"File type .{ext} is not allowed. Allowed: {', '.join(sorted(allowed))}", "invalid_file_type")
    limit_mb = settings.MAX_IMAGE_MB if allowed <= IMAGE_TYPES else settings.MAX_UPLOAD_MB
    if len(data) == 0:
        raise BadRequest("File is empty", "invalid_file")
    if len(data) > limit_mb * 1024 * 1024:
        raise BadRequest(f"File exceeds the {limit_mb} MB limit", "file_too_large")
    actual = sniff(data)
    norm = "jpg" if ext == "jpeg" else ext
    if actual != norm:
        raise BadRequest("File content does not match its extension", "invalid_file_content")
    if actual in IMAGE_TYPES:
        try:
            from PIL import Image

            with Image.open(io.BytesIO(data)) as im:
                im.verify()
        except Exception:
            raise BadRequest("Image file is corrupted or invalid", "invalid_file_content") from None
    return ext, CONTENT_TYPES[ext]
