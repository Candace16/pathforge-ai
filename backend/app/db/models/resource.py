from __future__ import annotations
"""
PathForge AI — Resource and ResourceSkill models.
Learning resources with optional vector embedding for similarity search.

Embedding dimension: 384 for the local BGE model.
Do NOT generate embeddings until the embedding model is selected and locked.
To migrate dimension: ALTER TABLE resources ALTER COLUMN embedding TYPE vector(<new_dim>);
"""

import uuid
from datetime import datetime

from typing import Optional
from sqlalchemy import CheckConstraint, ForeignKey, Numeric, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from pgvector.sqlalchemy import Vector

from app.db.base import Base

# Embedding dimension — must match the selected embedding model.
EMBEDDING_DIMENSION = 384


class Resource(Base):
    __tablename__ = "resources"
    __table_args__ = (
        CheckConstraint(
            "resource_type IN ('course', 'video', 'article', 'book', 'project', "
            "'documentation', 'tutorial', 'assessment')",
            name="ck_resources_type",
        ),
        CheckConstraint("difficulty IS NULL OR (difficulty >= 0 AND difficulty <= 1)", name="ck_resources_difficulty"),
        CheckConstraint("estimated_hours IS NULL OR estimated_hours >= 0", name="ck_resources_estimated_hours"),
        CheckConstraint("quality_score IS NULL OR (quality_score >= 0 AND quality_score <= 1)", name="ck_resources_quality_score"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    resource_type: Mapped[str] = mapped_column(Text, nullable=False)
    provider: Mapped[Optional[str]] = mapped_column(Text)
    url: Mapped[Optional[str]] = mapped_column(Text)
    difficulty: Mapped[Optional[float]] = mapped_column(Numeric)
    estimated_hours: Mapped[Optional[float]] = mapped_column(Numeric)
    quality_score: Mapped[Optional[float]] = mapped_column(Numeric)
    embedding = mapped_column(Vector(EMBEDDING_DIMENSION), nullable=True)
    metadata_: Mapped[Optional[dict]] = mapped_column("metadata", JSONB)
    created_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    # Relationships
    resource_skills: Mapped[list["ResourceSkill"]] = relationship(
        back_populates="resource", cascade="all, delete-orphan"
    )
    learning_progress: Mapped[list["LearningProgress"]] = relationship(back_populates="resource")  # noqa: F821

    def __repr__(self) -> str:
        return f"<Resource(id={self.id}, title={self.title!r})>"


class ResourceSkill(Base):
    __tablename__ = "resource_skills"
    __table_args__ = (
        UniqueConstraint("resource_id", "skill_id", name="uq_resource_skills_resource_skill"),
        CheckConstraint("coverage >= 0 AND coverage <= 1", name="ck_resource_skills_coverage"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    resource_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("resources.id", ondelete="CASCADE"), nullable=False
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("skills.id", ondelete="CASCADE"), nullable=False
    )
    coverage: Mapped[float] = mapped_column(Numeric, nullable=False)

    # Relationships
    resource: Mapped["Resource"] = relationship(back_populates="resource_skills")
    skill: Mapped["Skill"] = relationship(back_populates="resource_skills")  # noqa: F821

    def __repr__(self) -> str:
        return f"<ResourceSkill(resource_id={self.resource_id}, skill_id={self.skill_id})>"
