from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, EmailStr, Field, HttpUrl, field_validator, model_validator

from app.models.enums import OrgType
from app.schemas.common import ORM
from app.security.password_policy import validate_password_strength


class _PasswordPair(BaseModel):
    password: str = Field(min_length=1, max_length=128)
    confirm_password: str

    @field_validator("password")
    @classmethod
    def _strength(cls, v: str) -> str:
        return validate_password_strength(v)

    @model_validator(mode="after")
    def _match(self):
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match")
        return self


class StudentRegister(_PasswordPair):
    full_name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    phone: str = Field(min_length=5, max_length=40, pattern=r"^[0-9+()\-\s]+$")
    country: str = Field(min_length=2, max_length=100)
    location: str = Field(min_length=2, max_length=200)
    otp: str = Field(pattern=r"^\s*\d{6}\s*$", description="6-digit code emailed by /auth/register/student/send-otp")
    accept_terms: bool

    @field_validator("accept_terms")
    @classmethod
    def _terms(cls, v: bool) -> bool:
        if not v:
            raise ValueError("You must accept the terms of use and privacy policy")
        return v


class ProviderRegister(_PasswordPair):
    full_name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    otp: str = Field(pattern=r"^\s*\d{6}\s*$", description="6-digit code emailed by /auth/register/provider/send-otp")
    phone: str = Field(min_length=5, max_length=40, pattern=r"^[0-9+()\-\s]+$")
    job_title: str | None = Field(default=None, max_length=120)
    organization_name: str = Field(min_length=2, max_length=200)
    organization_type: OrgType
    registration_number: str | None = Field(default=None, max_length=100)
    pan_vat_number: str | None = Field(default=None, max_length=100)
    website: HttpUrl | None = None
    established_date: date | None = None
    description: str = Field(min_length=20, max_length=5000)
    address: str = Field(min_length=2, max_length=300)
    country: str = Field(min_length=2, max_length=100)
    province: str | None = Field(default=None, max_length=100)
    city: str = Field(min_length=2, max_length=100)
    postal_code: str | None = Field(default=None, max_length=20)
    official_email: EmailStr | None = None
    official_phone: str | None = Field(default=None, max_length=40)
    industry: str | None = Field(default=None, max_length=120)
    accept_terms: bool

    @field_validator("accept_terms")
    @classmethod
    def _terms(cls, v: bool) -> bool:
        if not v:
            raise ValueError("You must accept the terms of use and privacy policy")
        return v

    @field_validator("established_date")
    @classmethod
    def _past(cls, v: date | None) -> date | None:
        if v and v > date.today():
            raise ValueError("Established date cannot be in the future")
        return v


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    expected_role: str | None = Field(default=None, pattern="^(student|provider|admin)$")


class TokenIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)


class EmailIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(_PasswordPair):
    token: str = Field(min_length=10, max_length=200)


class ChangePasswordIn(_PasswordPair):
    current_password: str


class MembershipOut(BaseModel):
    organization_id: uuid.UUID
    organization_name: str
    role: str
    verification_status: str


class MeOut(ORM):
    id: uuid.UUID
    email: str
    full_name: str
    phone: str | None
    country: str | None
    location: str | None
    status: str
    roles: list[str]
    email_verified: bool
    must_change_password: bool
    memberships: list[MembershipOut] = []
    onboarding_completed: bool | None = None
    created_at: datetime


class SessionOut(ORM):
    id: uuid.UUID
    created_at: datetime
    last_seen_at: datetime
    expires_at: datetime
    ip_address: str | None
    user_agent: str | None
    current: bool = False


class LoginHistoryOut(ORM):
    id: uuid.UUID
    created_at: datetime
    success: bool
    reason: str | None
    ip_address: str | None
    user_agent: str | None


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=200)
    phone: str | None = Field(default=None, max_length=40, pattern=r"^[0-9+()\-\s]*$")
    country: str | None = Field(default=None, max_length=100)
    location: str | None = Field(default=None, max_length=200)
