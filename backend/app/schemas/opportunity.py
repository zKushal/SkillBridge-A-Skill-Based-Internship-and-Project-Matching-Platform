from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

from pydantic import BaseModel, EmailStr, Field, model_validator

from app.utils.countries import OptionalCountryName

from app.models.enums import (
    Compensation,
    EducationLevel,
    ExperienceLevel,
    OpportunityType,
    PayFrequency,
    Proficiency,
    SkillRequirementKind,
    WorkArrangement,
)


class SkillReqIn(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    skill_id: uuid.UUID | None = None
    kind: SkillRequirementKind = SkillRequirementKind.REQUIRED
    importance: int = Field(default=3, ge=1, le=5)
    min_proficiency: Proficiency | None = None
    is_mandatory: bool = False
    description: str | None = Field(default=None, max_length=300)
    source: str = Field(default="manual", pattern="^(manual|ai_confirmed)$")

    @model_validator(mode="after")
    def _one(self):
        if not self.name and not self.skill_id:
            raise ValueError("Each skill needs a name or skill_id")
        if self.is_mandatory and self.kind == SkillRequirementKind.PREFERRED:
            raise ValueError("Preferred skills cannot be mandatory")
        return self


class QuestionIn(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    question_type: str = Field(default="text", pattern="^(text|textarea|single_choice|yes_no)$")
    is_required: bool = False
    options: list[str] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def _opts(self):
        if self.question_type == "single_choice" and len(self.options) < 2:
            raise ValueError("Single-choice questions need at least two options")
        return self


class OpportunityIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    opportunity_type: OpportunityType
    category_id: uuid.UUID | None = None
    short_description: str = Field(min_length=10, max_length=500)
    description: str = Field(min_length=30, max_length=20000)
    responsibilities: str | None = Field(default=None, max_length=10000)
    requirements: str | None = Field(default=None, max_length=10000)
    min_education: EducationLevel | None = None
    preferred_education: EducationLevel | None = None
    education_mandatory: bool = False
    required_degree_field: str | None = Field(default=None, max_length=150)
    experience_level: ExperienceLevel = ExperienceLevel.ENTRY
    mandatory_certifications: list[str] = Field(default_factory=list, max_length=10)
    work_authorization_country: OptionalCountryName = Field(default=None, max_length=100)
    onsite_availability_required: bool = False
    vacancies: int = Field(default=1, ge=1, le=10000)
    compensation: Compensation = Compensation.PAID
    compensation_min: float | None = Field(default=None, ge=0)
    compensation_max: float | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    pay_frequency: PayFrequency | None = None
    duration: str | None = Field(default=None, max_length=100)
    duration_months: int | None = Field(default=None, ge=0, le=120)
    work_arrangement: WorkArrangement = WorkArrangement.ONSITE
    location: str | None = Field(default=None, max_length=200)
    country: OptionalCountryName = Field(default=None, max_length=100)
    city: str | None = Field(default=None, max_length=100)
    working_hours: str | None = Field(default=None, max_length=100)
    start_date: date | None = None
    application_deadline: datetime | None = None
    application_instructions: str | None = Field(default=None, max_length=5000)
    source_url: str | None = Field(default=None, max_length=2000)
    source_published_at: datetime | None = None
    contact_person: str | None = Field(default=None, max_length=200)
    contact_email: EmailStr | None = None
    skills: list[SkillReqIn] = Field(default_factory=list, max_length=40)
    questions: list[QuestionIn] = Field(default_factory=list, max_length=15)

    @model_validator(mode="after")
    def _checks(self):
        if self.compensation_min is not None and self.compensation_max is not None and self.compensation_max < self.compensation_min:
            raise ValueError("Maximum compensation must be greater than or equal to minimum")
        if self.compensation == Compensation.UNPAID:
            self.compensation_min = self.compensation_max = None
        if (self.compensation_min or self.compensation_max) and not self.currency:
            raise ValueError("Currency is required when a salary or stipend is given")
        if self.currency:
            self.currency = self.currency.upper()
        if self.application_deadline and self.application_deadline.tzinfo is None:
            self.application_deadline = self.application_deadline.replace(tzinfo=timezone.utc)
        if self.work_arrangement != WorkArrangement.REMOTE and not self.country:
            raise ValueError("Select a country for on-site and hybrid opportunities")
        names = [(s.skill_id or (s.name or "").strip().lower()) for s in self.skills]
        if len(names) != len(set(names)):
            raise ValueError("Each skill can only be listed once")
        return self


class StatusAction(BaseModel):
    reason: str | None = Field(default=None, max_length=2000)


class ExtractIn(BaseModel):
    title: str = Field(default="", max_length=200)
    description: str = Field(min_length=10, max_length=20000)
    requirements: str | None = Field(default=None, max_length=10000)


class AssistIn(BaseModel):
    title: str = Field(default="", max_length=200)
    description: str = Field(default="", max_length=20000)
    requirements: str | None = Field(default=None, max_length=10000)
    responsibilities: str | None = Field(default=None, max_length=10000)
    required_count: int = 0


class SavedSearchIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    params: dict
    alert_enabled: bool = False
