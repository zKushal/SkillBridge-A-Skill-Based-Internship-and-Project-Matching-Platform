from __future__ import annotations

import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import settings
from app.models.base import Base, Timestamps, UUIDPk


class StudentEmbedding(UUIDPk, Timestamps, Base):
    __tablename__ = "student_embeddings"
    __table_args__ = (UniqueConstraint("user_id", "kind"),)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(30))  # profile | skills | projects
    model_name: Mapped[str] = mapped_column(String(200))
    source_hash: Mapped[str] = mapped_column(String(64))
    embedding = mapped_column(Vector(settings.EMBEDDING_DIM))


class OpportunityEmbedding(UUIDPk, Timestamps, Base):
    __tablename__ = "opportunity_embeddings"
    __table_args__ = (UniqueConstraint("opportunity_id", "kind"),)
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(30))  # description | required_skills | preferred_skills
    model_name: Mapped[str] = mapped_column(String(200))
    source_hash: Mapped[str] = mapped_column(String(64))
    embedding = mapped_column(Vector(settings.EMBEDDING_DIM))


class MatchingAlgorithmVersion(UUIDPk, Timestamps, Base):
    __tablename__ = "matching_algorithm_versions"
    version: Mapped[str] = mapped_column(String(40), unique=True)
    description: Mapped[str] = mapped_column(Text)
    parameters: Mapped[dict] = mapped_column(JSONB)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)


class MatchingConfiguration(UUIDPk, Timestamps, Base):
    """Configurable weights. Exactly one active row; every change creates a new row (history)."""

    __tablename__ = "matching_configurations"
    required_weight: Mapped[float] = mapped_column(Float, default=60)
    preferred_weight: Mapped[float] = mapped_column(Float, default=15)
    proficiency_weight: Mapped[float] = mapped_column(Float, default=10)
    education_weight: Mapped[float] = mapped_column(Float, default=10)
    preference_weight: Mapped[float] = mapped_column(Float, default=5)
    related_credit: Mapped[float] = mapped_column(Float, default=0.5)
    semantic_credit: Mapped[float] = mapped_column(Float, default=0.4)
    semantic_threshold: Mapped[float] = mapped_column(Float, default=0.72)
    notify_min_score: Mapped[float] = mapped_column(Float, default=40)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class MatchingResult(UUIDPk, Timestamps, Base):
    __tablename__ = "matching_results"
    __table_args__ = (UniqueConstraint("student_id", "opportunity_id"),)
    student_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)
    total_score: Mapped[float] = mapped_column(Float, index=True)
    required_score: Mapped[float | None] = mapped_column(Float)
    preferred_score: Mapped[float | None] = mapped_column(Float)
    proficiency_score: Mapped[float | None] = mapped_column(Float)
    education_score: Mapped[float | None] = mapped_column(Float)
    preference_score: Mapped[float | None] = mapped_column(Float)
    applied_weights: Mapped[dict] = mapped_column(JSONB)
    matched_skills: Mapped[list] = mapped_column(JSONB, default=list)
    partial_matches: Mapped[list] = mapped_column(JSONB, default=list)
    missing_skills: Mapped[list] = mapped_column(JSONB, default=list)
    additional_skills: Mapped[list] = mapped_column(JSONB, default=list)
    is_eligible: Mapped[bool] = mapped_column(Boolean, default=True)
    eligibility_issues: Mapped[list] = mapped_column(JSONB, default=list)
    explanation: Mapped[list] = mapped_column(JSONB, default=list)
    algorithm_version: Mapped[str] = mapped_column(String(40))
    configuration_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("matching_configurations.id", ondelete="SET NULL")
    )
    semantic_used: Mapped[bool] = mapped_column(Boolean, default=False)
    input_hash: Mapped[str] = mapped_column(String(64))
    input_snapshot: Mapped[dict] = mapped_column(JSONB)
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    details: Mapped[list["MatchingSkillDetail"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class MatchingSkillDetail(UUIDPk, Timestamps, Base):
    __tablename__ = "matching_skill_details"
    __table_args__ = (UniqueConstraint("matching_result_id", "requirement_skill_id"),)
    matching_result_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("matching_results.id", ondelete="CASCADE"), index=True)
    requirement_skill_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"))
    requirement_skill_name: Mapped[str] = mapped_column(String(120))
    requirement_kind: Mapped[str] = mapped_column(String(20))
    match_type: Mapped[str] = mapped_column(String(20))  # exact | alias | related | semantic | missing
    matched_student_skill: Mapped[str | None] = mapped_column(String(120))
    credit: Mapped[float] = mapped_column(Float)
    similarity: Mapped[float | None] = mapped_column(Float)
    proficiency_met: Mapped[bool | None] = mapped_column(Boolean)
    evidence: Mapped[str] = mapped_column(String(20), default="self_reported")  # evidenced | self_reported | none
    note: Mapped[str | None] = mapped_column(Text)


class MatchNotificationHistory(UUIDPk, Timestamps, Base):
    __tablename__ = "match_notification_history"
    __table_args__ = (UniqueConstraint("student_id", "opportunity_id", "match_version", "channel"),)
    student_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)
    match_version: Mapped[str] = mapped_column(String(80))
    channel: Mapped[str] = mapped_column(String(20))  # in_app | email | digest
    score: Mapped[float] = mapped_column(Float)
    email_log_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("email_logs.id", ondelete="SET NULL"))


class ModelStatus(UUIDPk, Timestamps, Base):
    __tablename__ = "ai_model_status"
    model_name: Mapped[str] = mapped_column(String(200), unique=True)
    status: Mapped[str] = mapped_column(String(20))  # not_loaded | loading | ready | unavailable | disabled
    last_error: Mapped[str | None] = mapped_column(Text)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    load_attempts: Mapped[int] = mapped_column(Integer, default=0)
