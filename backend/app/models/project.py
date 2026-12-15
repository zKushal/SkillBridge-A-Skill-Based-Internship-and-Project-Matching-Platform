from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, Uuid, text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamps, UUIDPk, str_enum
from app.models.enums import Compensation, Difficulty, ProjectApplicationStatus, ProjectKind, ProjectStatus, WorkArrangement


class ProjectCategory(UUIDPk, Timestamps, Base):
    __tablename__ = "project_categories"
    name: Mapped[str] = mapped_column(String(100), unique=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str | None] = mapped_column(Text)


class ProjectIdea(UUIDPk, Timestamps, Base):
    """Structured, editable idea in the project-ideas directory. Also used as generator templates."""

    __tablename__ = "project_ideas"
    title: Mapped[str] = mapped_column(String(200))
    problem_statement: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    domain: Mapped[str] = mapped_column(String(80), index=True)
    category_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("project_categories.id", ondelete="SET NULL"))
    difficulty: Mapped[Difficulty] = mapped_column(str_enum(Difficulty, "difficulty"))
    technologies: Mapped[list[str]] = mapped_column(ARRAY(String(120)), default=list)
    required_skills: Mapped[list[str]] = mapped_column(ARRAY(String(120)), default=list)
    objectives: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    modules: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    steps: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    expected_outcome: Mapped[str] = mapped_column(Text)
    skills_learned: Mapped[list[str]] = mapped_column(ARRAY(String(120)), default=list)
    career_objectives: Mapped[list[str]] = mapped_column(ARRAY(String(80)), default=list)
    is_published: Mapped[bool] = mapped_column(Boolean, default=True)
    source: Mapped[str] = mapped_column(String(20), default="curated")  # curated | generated | llm
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    generated_for: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))


class SavedProjectIdea(UUIDPk, Timestamps, Base):
    __tablename__ = "saved_project_ideas"
    __table_args__ = (UniqueConstraint("user_id", "idea_id"),)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    idea_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("project_ideas.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(20), default="saved")  # saved | in_progress | completed
    student_project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("student_projects.id", ondelete="SET NULL")
    )


class ProjectOpportunity(UUIDPk, Timestamps, Base):
    __tablename__ = "project_opportunities"
    owner_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    category_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("project_categories.id", ondelete="SET NULL"))
    kind: Mapped[ProjectKind] = mapped_column(str_enum(ProjectKind, "project_kind"))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    problem_statement: Mapped[str | None] = mapped_column(Text)
    skill_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(Uuid), default=list)
    tech_stack: Mapped[list[str]] = mapped_column(ARRAY(String(120)), default=list)
    difficulty: Mapped[Difficulty] = mapped_column(str_enum(Difficulty, "difficulty"))
    duration: Mapped[str | None] = mapped_column(String(100))
    max_contributors: Mapped[int] = mapped_column(Integer, default=4)
    compensation: Mapped[Compensation] = mapped_column(str_enum(Compensation, "compensation"), default=Compensation.UNPAID)
    compensation_details: Mapped[str | None] = mapped_column(String(200))
    work_arrangement: Mapped[WorkArrangement] = mapped_column(
        str_enum(WorkArrangement, "work_arrangement"), default=WorkArrangement.REMOTE
    )
    location: Mapped[str | None] = mapped_column(String(200))
    mentor_details: Mapped[str | None] = mapped_column(Text)
    application_deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    image_file_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("stored_files.id", ondelete="SET NULL"))
    file_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(Uuid), default=list)
    status: Mapped[ProjectStatus] = mapped_column(str_enum(ProjectStatus, "project_status"), default=ProjectStatus.OPEN)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    extra: Mapped[dict] = mapped_column(JSONB, default=dict)


class ProjectMember(UUIDPk, Timestamps, Base):
    __tablename__ = "project_members"
    __table_args__ = (
        Index("uq_active_project_member", "project_id", "user_id", unique=True, postgresql_where=text("is_active")),
    )
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("project_opportunities.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(60), default="contributor")  # owner | mentor | contributor
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    contribution_status: Mapped[str] = mapped_column(String(30), default="active")  # active | completed | left


class ProjectApplication(UUIDPk, Timestamps, Base):
    __tablename__ = "project_applications"
    __table_args__ = (
        Index(
            "uq_active_project_application",
            "project_id",
            "user_id",
            unique=True,
            postgresql_where=text("status IN ('pending','accepted')"),
        ),
    )
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("project_opportunities.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    motivation: Mapped[str] = mapped_column(Text)
    status: Mapped[ProjectApplicationStatus] = mapped_column(
        str_enum(ProjectApplicationStatus, "project_application_status"), default=ProjectApplicationStatus.PENDING
    )
    decided_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SavedProject(UUIDPk, Timestamps, Base):
    __tablename__ = "saved_projects"
    __table_args__ = (UniqueConstraint("user_id", "project_id"),)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("project_opportunities.id", ondelete="CASCADE"))
