from __future__ import annotations

import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import settings
from app.models.base import Base, Timestamps, UUIDPk


class SkillCategory(UUIDPk, Timestamps, Base):
    __tablename__ = "skill_categories"
    name: Mapped[str] = mapped_column(String(100), unique=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    is_technical: Mapped[bool] = mapped_column(Boolean, default=True)


class Skill(UUIDPk, Timestamps, Base):
    __tablename__ = "skills"
    name: Mapped[str] = mapped_column(String(120), unique=True)
    normalized_name: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    category_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("skill_categories.id", ondelete="SET NULL"))
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_approved: Mapped[bool] = mapped_column(Boolean, default=True)
    source: Mapped[str] = mapped_column(String(30), default="seed")  # seed | admin | user | ai_extracted
    merged_into_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("skills.id", ondelete="SET NULL"))
    embedding = mapped_column(Vector(settings.EMBEDDING_DIM), nullable=True)
    embedding_model: Mapped[str | None] = mapped_column(String(200))

    category: Mapped[SkillCategory | None] = relationship(lazy="joined")
    aliases: Mapped[list["SkillAlias"]] = relationship(
        back_populates="skill", cascade="all, delete-orphan", lazy="selectin"
    )


class SkillAlias(UUIDPk, Timestamps, Base):
    __tablename__ = "skill_aliases"
    skill_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"), index=True)
    alias: Mapped[str] = mapped_column(String(120))
    normalized_alias: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    skill: Mapped[Skill] = relationship(back_populates="aliases")


class RelatedSkill(UUIDPk, Timestamps, Base):
    """Directed relation. relation_type: related | prerequisite | parent.
    strength (0..1) is how much evidence of `related_skill` suggests `skill` (partial credit, never exact)."""

    __tablename__ = "related_skills"
    __table_args__ = (
        UniqueConstraint("skill_id", "related_skill_id", "relation_type"),
        CheckConstraint("strength >= 0 AND strength <= 1", name="strength_range"),
        CheckConstraint("skill_id <> related_skill_id", name="no_self_relation"),
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"), index=True)
    related_skill_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"), index=True)
    relation_type: Mapped[str] = mapped_column(String(20), default="related")
    strength: Mapped[float] = mapped_column(Float, default=0.5)


class SkillSuggestionReview(UUIDPk, Timestamps, Base):
    """Unknown skill names seen in CVs / vacancies / user input, queued for admin taxonomy review."""

    __tablename__ = "skill_suggestion_reviews"
    raw_name: Mapped[str] = mapped_column(String(120))
    normalized_name: Mapped[str] = mapped_column(String(120), unique=True)
    source: Mapped[str] = mapped_column(String(40))
    occurrences: Mapped[int] = mapped_column(default=1)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending | approved | rejected | mapped
    resolved_skill_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("skills.id", ondelete="SET NULL"))
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    context: Mapped[dict | None] = mapped_column(JSONB)
