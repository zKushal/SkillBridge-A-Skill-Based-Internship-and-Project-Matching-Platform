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
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, Timestamps, UUIDPk, str_enum
from app.models.enums import (
    Compensation,
    EducationLevel,
    ExperienceLevel,
    OpportunityStatus,
    OpportunityType,
    PayFrequency,
    Proficiency,
    SkillRequirementKind,
    WorkArrangement,
)
from app.models.organization import Organization
from app.models.skills import Skill


class OpportunityCategory(UUIDPk, Timestamps, Base):
    __tablename__ = "opportunity_categories"
    name: Mapped[str] = mapped_column(String(100), unique=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str | None] = mapped_column(Text)


class Opportunity(UUIDPk, Timestamps, Base):
    __tablename__ = "opportunities"
    __table_args__ = (
        CheckConstraint("vacancies >= 1", name="vacancies_positive"),
        CheckConstraint(
            "compensation_min IS NULL OR compensation_max IS NULL OR compensation_max >= compensation_min",
            name="comp_range",
        ),
        Index("ix_opportunities_search", "search_vector", postgresql_using="gin"),
        Index("ix_opportunities_status_deadline", "status", "application_deadline"),
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(200))
    opportunity_type: Mapped[OpportunityType] = mapped_column(str_enum(OpportunityType, "opportunity_type"), index=True)
    category_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("opportunity_categories.id", ondelete="SET NULL"))
    short_description: Mapped[str] = mapped_column(String(500))
    description: Mapped[str] = mapped_column(Text)
    responsibilities: Mapped[str | None] = mapped_column(Text)
    requirements: Mapped[str | None] = mapped_column(Text)
    min_education: Mapped[EducationLevel | None] = mapped_column(str_enum(EducationLevel, "min_education"))
    preferred_education: Mapped[EducationLevel | None] = mapped_column(str_enum(EducationLevel, "preferred_education"))
    education_mandatory: Mapped[bool] = mapped_column(Boolean, default=False)
    required_degree_field: Mapped[str | None] = mapped_column(String(150))
    experience_level: Mapped[ExperienceLevel] = mapped_column(
        str_enum(ExperienceLevel, "experience_level"), default=ExperienceLevel.ENTRY
    )
    mandatory_certifications: Mapped[list[str]] = mapped_column(ARRAY(String(200)), default=list)
    work_authorization_country: Mapped[str | None] = mapped_column(String(100))
    onsite_availability_required: Mapped[bool] = mapped_column(Boolean, default=False)
    vacancies: Mapped[int] = mapped_column(Integer, default=1)
    compensation: Mapped[Compensation] = mapped_column(str_enum(Compensation, "compensation"), default=Compensation.PAID)
    compensation_min: Mapped[float | None] = mapped_column(Float)
    compensation_max: Mapped[float | None] = mapped_column(Float)
    currency: Mapped[str | None] = mapped_column(String(3))
    pay_frequency: Mapped[PayFrequency | None] = mapped_column(str_enum(PayFrequency, "pay_frequency"))
    duration: Mapped[str | None] = mapped_column(String(100))
    duration_months: Mapped[int | None] = mapped_column(Integer)
    work_arrangement: Mapped[WorkArrangement] = mapped_column(
        str_enum(WorkArrangement, "work_arrangement"), default=WorkArrangement.ONSITE
    )
    location: Mapped[str | None] = mapped_column(String(200))
    country: Mapped[str | None] = mapped_column(String(100))
    city: Mapped[str | None] = mapped_column(String(100))
    working_hours: Mapped[str | None] = mapped_column(String(100))
    start_date: Mapped[date | None] = mapped_column(Date)
    application_deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    application_instructions: Mapped[str | None] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(String(2000))
    source_published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    contact_person: Mapped[str | None] = mapped_column(String(200))
    contact_email: Mapped[str | None] = mapped_column(String(320))
    banner_file_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("stored_files.id", ondelete="SET NULL"))
    image_file_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(Uuid), default=list)
    status: Mapped[OpportunityStatus] = mapped_column(
        str_enum(OpportunityStatus, "opportunity_status"), default=OpportunityStatus.DRAFT, index=True
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    moderation_note: Mapped[str | None] = mapped_column(Text)
    requirements_version: Mapped[int] = mapped_column(Integer, default=1)
    view_count: Mapped[int] = mapped_column(Integer, default=0)
    search_vector = mapped_column(TSVECTOR, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    organization: Mapped[Organization] = relationship(lazy="joined")
    category: Mapped[OpportunityCategory | None] = relationship(lazy="joined")
    skills: Mapped[list["OpportunitySkill"]] = relationship(
        back_populates="opportunity", cascade="all, delete-orphan", lazy="selectin"
    )
    questions: Mapped[list["OpportunityQuestion"]] = relationship(
        back_populates="opportunity", cascade="all, delete-orphan", lazy="selectin", order_by="OpportunityQuestion.position"
    )


class OpportunitySkill(UUIDPk, Timestamps, Base):
    __tablename__ = "opportunity_skills"
    __table_args__ = (
        UniqueConstraint("opportunity_id", "skill_id"),
        CheckConstraint("importance >= 1 AND importance <= 5", name="importance_range"),
    )
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)
    skill_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"), index=True)
    kind: Mapped[SkillRequirementKind] = mapped_column(str_enum(SkillRequirementKind, "skill_requirement_kind"))
    importance: Mapped[int] = mapped_column(Integer, default=3)
    min_proficiency: Mapped[Proficiency | None] = mapped_column(str_enum(Proficiency, "proficiency"))
    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=False)
    description: Mapped[str | None] = mapped_column(String(300))
    source: Mapped[str] = mapped_column(String(20), default="manual")  # manual | ai_confirmed
    opportunity: Mapped[Opportunity] = relationship(back_populates="skills")
    skill: Mapped[Skill] = relationship(lazy="joined")


class OpportunityAttachment(UUIDPk, Timestamps, Base):
    __tablename__ = "opportunity_attachments"
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)
    file_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("stored_files.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(200))


class OpportunityQuestion(UUIDPk, Timestamps, Base):
    __tablename__ = "opportunity_questions"
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)
    question: Mapped[str] = mapped_column(String(500))
    question_type: Mapped[str] = mapped_column(String(20), default="text")  # text | textarea | single_choice | yes_no
    is_required: Mapped[bool] = mapped_column(Boolean, default=False)
    position: Mapped[int] = mapped_column(Integer, default=0)
    opportunity: Mapped[Opportunity] = relationship(back_populates="questions")
    options: Mapped[list["OpportunityQuestionOption"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="OpportunityQuestionOption.position"
    )


class OpportunityQuestionOption(UUIDPk, Timestamps, Base):
    __tablename__ = "opportunity_question_options"
    question_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunity_questions.id", ondelete="CASCADE"), index=True)
    label: Mapped[str] = mapped_column(String(200))
    position: Mapped[int] = mapped_column(Integer, default=0)


class SavedOpportunity(UUIDPk, Timestamps, Base):
    __tablename__ = "saved_opportunities"
    __table_args__ = (UniqueConstraint("user_id", "opportunity_id"),)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)


class SavedSearch(UUIDPk, Timestamps, Base):
    __tablename__ = "saved_searches"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    params: Mapped[dict] = mapped_column(JSONB)
    alert_enabled: Mapped[bool] = mapped_column(Boolean, default=False)


class SearchHistory(UUIDPk, Timestamps, Base):
    __tablename__ = "search_history"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    query: Mapped[str] = mapped_column(String(300))
    params: Mapped[dict] = mapped_column(JSONB, default=dict)


class OpportunityView(UUIDPk, Timestamps, Base):
    __tablename__ = "opportunity_views"
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
