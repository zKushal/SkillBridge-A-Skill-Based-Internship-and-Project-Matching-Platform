from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, EmailStr, Field, HttpUrl, model_validator

from app.models.enums import OrgMemberRole, OrgType
from app.schemas.common import ORM
from app.utils.countries import OptionalCountryName, OptionalPhoneNumber


class OrgUpdate(BaseModel):
    # name, org_type, official_email are locked after registration
    industry: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=5000)
    registration_number: str | None = Field(default=None, max_length=100)
    pan_vat_number: str | None = Field(default=None, max_length=100)
    website: HttpUrl | None = None
    established_date: date | None = None
    contact_phone: OptionalPhoneNumber = Field(default=None, max_length=40)
    address: str | None = Field(default=None, max_length=300)
    country: OptionalCountryName = Field(default=None, max_length=100)
    province: str | None = Field(default=None, max_length=100)
    city: str | None = Field(default=None, max_length=100)
    postal_code: str | None = Field(default=None, max_length=20)
    company_size: str | None = Field(default=None, pattern="^(1-10|11-50|51-200|201-500|501-1000|1000\\+)$")
    social_links: dict[str, HttpUrl] | None = None

    @model_validator(mode="after")
    def _keep_required(self):
        # Needed for verification: an update may change these but not clear them.
        for f in ("description", "address", "city", "country"):
            if f in self.model_fields_set and not (getattr(self, f) or "").strip():
                raise ValueError(f"{f.capitalize()} is required")
        return self


class OrgPublic(ORM):
    id: uuid.UUID
    name: str
    slug: str
    org_type: str
    industry: str | None
    description: str | None
    website: str | None
    established_date: date | None
    city: str | None
    country: str | None
    company_size: str | None
    social_links: dict
    logo_file_id: uuid.UUID | None
    cover_file_id: uuid.UUID | None
    verification_status: str
    is_verified: bool
    verified_at: datetime | None


class OrgPrivate(OrgPublic):
    registration_number: str | None
    pan_vat_number: str | None
    official_email: str | None
    contact_phone: str | None
    address: str | None
    province: str | None
    postal_code: str | None
    created_at: datetime


class DocumentOut(BaseModel):
    id: uuid.UUID
    document_type: str
    description: str | None
    review_status: str
    file_name: str
    content_type: str
    size_bytes: int
    created_at: datetime
    file_id: uuid.UUID | None = None


class VerificationOut(ORM):
    id: uuid.UUID
    status: str
    submitted_at: datetime
    decided_at: datetime | None
    decision_reason: str | None
    submission_note: str | None


class HistoryOut(ORM):
    id: uuid.UUID
    action: str
    from_status: str | None
    to_status: str
    note: str | None
    created_at: datetime
    actor_id: uuid.UUID | None


class SubmitIn(BaseModel):
    note: str | None = Field(default=None, max_length=2000)


class MemberOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    full_name: str
    email: str
    role: str
    job_title: str | None
    is_active: bool
    created_at: datetime


class InviteIn(BaseModel):
    email: EmailStr
    role: OrgMemberRole

    def model_post_init(self, _):
        if self.role == OrgMemberRole.OWNER:
            raise ValueError("Ownership cannot be granted by invitation")


class InviteOut(ORM):
    id: uuid.UUID
    email: str
    role: str
    expires_at: datetime
    accepted_at: datetime | None
    revoked_at: datetime | None
    created_at: datetime


class MemberRoleIn(BaseModel):
    role: OrgMemberRole


class AcceptInviteIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)
