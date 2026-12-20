from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field, HttpUrl, field_validator, model_validator

from app.models.enums import EducationLevel, OpportunityType, Proficiency, Visibility, WorkArrangement
from app.schemas.common import ORM


def _url(v):
    return str(v) if v else None


class ProfileIn(BaseModel):
    headline: str | None = Field(default=None, max_length=200)
    about: str | None = Field(default=None, max_length=5000)
    date_of_birth: date | None = None
    country: str | None = Field(default=None, max_length=100)
    province: str | None = Field(default=None, max_length=100)
    district: str | None = Field(default=None, max_length=100)
    city: str | None = Field(default=None, max_length=100)
    portfolio_url: HttpUrl | None = None
    github_url: HttpUrl | None = None
    linkedin_url: HttpUrl | None = None
    contact_email_visible: bool | None = None
    contact_phone_visible: bool | None = None
    highest_education: EducationLevel | None = None
    work_authorization_countries: list[str] | None = Field(default=None, max_length=10)
    onboarding_step: int | None = Field(default=None, ge=0, le=20)
    onboarding_completed: bool | None = None

    @field_validator("date_of_birth")
    @classmethod
    def _dob(cls, v):
        if v and (v > date.today() or v.year < 1900):
            raise ValueError("Invalid date of birth")
        return v


class ProfileOut(ORM):
    headline: str | None
    about: str | None
    date_of_birth: date | None
    country: str | None
    province: str | None
    district: str | None
    city: str | None
    portfolio_url: str | None
    github_url: str | None
    linkedin_url: str | None
    contact_email_visible: bool
    contact_phone_visible: bool
    highest_education: str | None
    work_authorization_countries: list[str]
    onboarding_step: int
    onboarding_completed: bool
    photo_file_id: uuid.UUID | None


class VisibilityIn(BaseModel):
    visibility: Visibility
    show_resume_to_applied_orgs: bool = True
    searchable_by_providers: bool = True


class VisibilityOut(ORM):
    visibility: str
    show_resume_to_applied_orgs: bool
    searchable_by_providers: bool


class PreferencesIn(BaseModel):
    opportunity_types: list[OpportunityType] = Field(default_factory=list)
    work_arrangements: list[WorkArrangement] = Field(default_factory=list)
    preferred_locations: list[str] = Field(default_factory=list, max_length=10)
    willing_to_relocate: bool = False
    expected_min_compensation: float | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    career_objective: str | None = Field(default=None, max_length=1000)
    preferred_domains: list[str] = Field(default_factory=list, max_length=10)
    available_from: date | None = None


class PreferencesOut(ORM):
    opportunity_types: list[str]
    work_arrangements: list[str]
    preferred_locations: list[str]
    willing_to_relocate: bool
    expected_min_compensation: float | None
    currency: str | None
    career_objective: str | None
    preferred_domains: list[str]
    available_from: date | None


class EducationIn(BaseModel):
    institution: str = Field(min_length=2, max_length=200)
    degree: str = Field(min_length=2, max_length=150)
    level: EducationLevel
    faculty: str | None = Field(default=None, max_length=150)
    major: str | None = Field(default=None, max_length=150)
    start_date: date | None = None
    end_date: date | None = None
    start_year: int | None = Field(default=None, ge=1950, le=2100)
    end_year: int | None = Field(default=None, ge=1950, le=2100)
    is_current: bool = False
    grade: str | None = Field(default=None, max_length=40)
    achievements: str | None = Field(default=None, max_length=3000)

    @model_validator(mode="after")
    def _years(self):
        if self.start_date and self.start_date > date.today():
            raise ValueError("Start date cannot be in the future")
        if self.end_date and self.start_date and self.end_date < self.start_date:
            raise ValueError("End date must be after start date")
        if self.end_year and self.start_year and self.end_year < self.start_year:
            raise ValueError("End year must be after start year")
        if self.is_current:
            self.end_date = None
            self.end_year = None
        if not self.start_date and self.start_year:
            self.start_date = date(self.start_year, 1, 1)
        if not self.end_date and self.end_year:
            self.end_date = date(self.end_year, 1, 1)
        if self.start_date and not self.start_year:
            self.start_year = self.start_date.year
        if self.end_date and not self.end_year:
            self.end_year = self.end_date.year
        if not self.start_date and not self.start_year:
            raise ValueError("Start date is required")
        return self


class EducationOut(ORM):
    id: uuid.UUID
    institution: str
    degree: str
    level: str
    faculty: str | None
    major: str | None
    start_date: date | None
    end_date: date | None
    start_year: int | None
    end_year: int | None
    is_current: bool
    grade: str | None
    achievements: str | None
    certificate_file_id: uuid.UUID | None


class ExperienceIn(BaseModel):
    organization: str = Field(min_length=2, max_length=200)
    position: str = Field(min_length=2, max_length=150)
    employment_type: str = Field(pattern="^(internship|full_time|part_time|freelance|volunteer|contract|apprenticeship|research)$")
    description: str | None = Field(default=None, max_length=5000)
    start_date: date
    end_date: date | None = None
    is_current: bool = False
    location: str | None = Field(default=None, max_length=200)
    skills: list[str] = Field(default_factory=list, max_length=30)

    @model_validator(mode="after")
    def _dates(self):
        if self.end_date and self.end_date < self.start_date:
            raise ValueError("End date must be after start date")
        if self.start_date > date.today():
            raise ValueError("Start date cannot be in the future")
        if self.end_date and self.end_date > date.today():
            raise ValueError("End date cannot be in the future")
        if self.is_current:
            self.end_date = None
        return self


class SkillRef(BaseModel):
    id: uuid.UUID
    name: str


class ExperienceOut(ORM):
    id: uuid.UUID
    organization: str
    position: str
    employment_type: str
    description: str | None
    start_date: date
    end_date: date | None
    is_current: bool
    location: str | None
    skills: list[SkillRef] = []


class UserSkillIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    proficiency: Proficiency
    years_experience: float | None = Field(default=None, ge=0, le=50)
    notes: str | None = Field(default=None, max_length=500)


class UserSkillUpdate(BaseModel):
    proficiency: Proficiency | None = None
    years_experience: float | None = Field(default=None, ge=0, le=50)
    notes: str | None = Field(default=None, max_length=500)


class UserSkillOut(BaseModel):
    id: uuid.UUID
    skill_id: uuid.UUID
    name: str
    category: str | None
    entered_name: str | None
    proficiency: str
    years_experience: float | None
    source: str
    notes: str | None
    evidence: list[str] = []
    resolution: str | None = None


class ProjectIn(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(min_length=10, max_length=8000)
    technologies: list[str] = Field(default_factory=list, max_length=30)
    github_url: HttpUrl | None = None
    live_url: HttpUrl | None = None
    role: str | None = Field(default=None, max_length=150)
    status: str = Field(default="completed", pattern="^(planned|in_progress|completed)$")
    project_date: date | None = None
    source_idea_id: uuid.UUID | None = None


class ProjectOut(ORM):
    id: uuid.UUID
    title: str
    description: str
    technologies: list[str]
    skills: list[SkillRef] = []
    github_url: str | None
    live_url: str | None
    image_file_ids: list[uuid.UUID]
    role: str | None
    status: str
    project_date: date | None
    created_at: datetime


class CertificationIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    issuer: str | None = Field(default=None, max_length=200)
    issue_date: date | None = None
    credential_url: HttpUrl | None = None
    kind: str = Field(default="certification", pattern="^(certification|training|academic)$")
    skills: list[str] = Field(default_factory=list, max_length=20)


class CertificationOut(ORM):
    id: uuid.UUID
    name: str
    issuer: str | None
    issue_date: date | None
    credential_url: str | None
    kind: str
    skills: list[SkillRef] = []
    file_id: uuid.UUID | None


class ResumeOut(ORM):
    id: uuid.UUID
    title: str
    is_default: bool
    parse_status: str
    parse_message: str | None
    parsed_data: dict | None
    parsed_at: datetime | None
    created_at: datetime
    file_id: uuid.UUID
    file_name: str | None = None
    size_bytes: int | None = None
    content_type: str | None = None


class ApproveSkillsIn(BaseModel):
    skill_ids: list[uuid.UUID] = Field(max_length=100)
    proficiency: Proficiency = Proficiency.BEGINNER
