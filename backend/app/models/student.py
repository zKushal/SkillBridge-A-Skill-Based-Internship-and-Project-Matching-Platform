from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, Timestamps, UUIDPk, str_enum
from app.models.enums import EducationLevel, Proficiency, Visibility
from app.models.skills import Skill


class StudentProfile(UUIDPk, Timestamps, Base):
    __tablename__ = "student_profiles"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    headline: Mapped[str | None] = mapped_column(String(200))
    about: Mapped[str | None] = mapped_column(Text)
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    country: Mapped[str | None] = mapped_column(String(100))
    province: Mapped[str | None] = mapped_column(String(100))
    district: Mapped[str | None] = mapped_column(String(100))
    city: Mapped[str | None] = mapped_column(String(100))
    portfolio_url: Mapped[str | None] = mapped_column(String(500))
    github_url: Mapped[str | None] = mapped_column(String(500))
    linkedin_url: Mapped[str | None] = mapped_column(String(500))
    photo_file_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("stored_files.id", ondelete="SET NULL"))
    contact_email_visible: Mapped[bool] = mapped_column(Boolean, default=False)
    contact_phone_visible: Mapped[bool] = mapped_column(Boolean, default=False)
    highest_education: Mapped[EducationLevel | None] = mapped_column(str_enum(EducationLevel, "education_level"))
    onboarding_step: Mapped[int] = mapped_column(Integer, default=0)
    onboarding_completed: Mapped[bool] = mapped_column(Boolean, default=False)
    work_authorization_countries: Mapped[list[str]] = mapped_column(ARRAY(String(100)), default=list)
    profile_version: Mapped[int] = mapped_column(Integer, default=1)


class ProfileVisibilitySetting(UUIDPk, Timestamps, Base):
    __tablename__ = "profile_visibility_settings"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    visibility: Mapped[Visibility] = mapped_column(str_enum(Visibility, "visibility"), default=Visibility.VERIFIED_ORGS)
    show_resume_to_applied_orgs: Mapped[bool] = mapped_column(Boolean, default=True)
    searchable_by_providers: Mapped[bool] = mapped_column(Boolean, default=True)


class StudentEducation(UUIDPk, Timestamps, Base):
    __tablename__ = "student_education"
    __table_args__ = (CheckConstraint("end_year IS NULL OR end_year >= start_year", name="years_order"),)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    institution: Mapped[str] = mapped_column(String(200))
    degree: Mapped[str] = mapped_column(String(150))
    level: Mapped[EducationLevel] = mapped_column(str_enum(EducationLevel, "education_level"))
    faculty: Mapped[str | None] = mapped_column(String(150))
    major: Mapped[str | None] = mapped_column(String(150))
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    start_year: Mapped[int | None] = mapped_column(Integer)
    end_year: Mapped[int | None] = mapped_column(Integer)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False)
    grade: Mapped[str | None] = mapped_column(String(40))
    achievements: Mapped[str | None] = mapped_column(Text)
    certificate_file_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("stored_files.id", ondelete="SET NULL"))


class StudentExperience(UUIDPk, Timestamps, Base):
    __tablename__ = "student_experience"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    organization: Mapped[str] = mapped_column(String(200))
    position: Mapped[str] = mapped_column(String(150))
    employment_type: Mapped[str] = mapped_column(String(40))
    description: Mapped[str | None] = mapped_column(Text)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False)
    location: Mapped[str | None] = mapped_column(String(200))
    skill_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(Uuid), default=list)


class UserSkill(UUIDPk, Timestamps, Base):
    __tablename__ = "user_skills"
    __table_args__ = (
        UniqueConstraint("user_id", "skill_id"),
        CheckConstraint("years_experience IS NULL OR years_experience >= 0", name="years_nonneg"),
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    skill_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"), index=True)
    entered_name: Mapped[str | None] = mapped_column(String(120))
    proficiency: Mapped[Proficiency] = mapped_column(str_enum(Proficiency, "proficiency"))
    years_experience: Mapped[float | None] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(30), default="manual")  # manual | cv_extracted | project
    notes: Mapped[str | None] = mapped_column(Text)
    skill: Mapped[Skill] = relationship(lazy="joined")


class StudentProject(UUIDPk, Timestamps, Base):
    __tablename__ = "student_projects"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    technologies: Mapped[list[str]] = mapped_column(ARRAY(String(120)), default=list)
    skill_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(Uuid), default=list)
    github_url: Mapped[str | None] = mapped_column(String(500))
    live_url: Mapped[str | None] = mapped_column(String(500))
    image_file_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(Uuid), default=list)
    role: Mapped[str | None] = mapped_column(String(150))
    status: Mapped[str] = mapped_column(String(30), default="completed")  # planned | in_progress | completed
    project_date: Mapped[date | None] = mapped_column(Date)
    source_idea_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("project_ideas.id", ondelete="SET NULL"))


class StudentCertification(UUIDPk, Timestamps, Base):
    __tablename__ = "student_certifications"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    issuer: Mapped[str | None] = mapped_column(String(200))
    issue_date: Mapped[date | None] = mapped_column(Date)
    expiry_date: Mapped[date | None] = mapped_column(Date)
    credential_url: Mapped[str | None] = mapped_column(String(500))
    kind: Mapped[str] = mapped_column(String(30), default="certification")  # certification | training | academic
    skill_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(Uuid), default=list)
    file_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("stored_files.id", ondelete="SET NULL"))


class Resume(UUIDPk, Timestamps, Base):
    __tablename__ = "resumes"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    file_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("stored_files.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(200))
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    parse_status: Mapped[str] = mapped_column(String(20), default="not_parsed")  # not_parsed|queued|done|failed|partial
    parse_message: Mapped[str | None] = mapped_column(Text)
    parsed_data: Mapped[dict | None] = mapped_column(JSONB)
    parsed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class StudentPreference(UUIDPk, Timestamps, Base):
    __tablename__ = "student_preferences"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    opportunity_types: Mapped[list[str]] = mapped_column(ARRAY(String(40)), default=list)
    work_arrangements: Mapped[list[str]] = mapped_column(ARRAY(String(20)), default=list)
    preferred_locations: Mapped[list[str]] = mapped_column(ARRAY(String(120)), default=list)
    willing_to_relocate: Mapped[bool] = mapped_column(Boolean, default=False)
    expected_min_compensation: Mapped[float | None] = mapped_column(Float)
    currency: Mapped[str | None] = mapped_column(String(3))
    career_objective: Mapped[str | None] = mapped_column(Text)
    preferred_domains: Mapped[list[str]] = mapped_column(ARRAY(String(80)), default=list)
    available_from: Mapped[date | None] = mapped_column(Date)
