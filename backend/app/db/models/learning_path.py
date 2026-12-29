from __future__ import annotations
"""
PathForge AI — LearningPath and LearningPathItem models.
Versioned learning paths supporting the adaptive re-generation workflow:
  Path v1 → assessment → mastery update → Path v2 (supersedes v1).
"""

import uuid
from datetime import datetime

from typing import Optional
from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, Numeric, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class LearningPath(Base):
    __tablename__ = "learning_paths"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'active', 'completed', 'superseded')",
            name="ck_learning_paths_status",
        ),
        CheckConstraint("estimated_hours IS NULL OR estimated_hours >= 0", name="ck_learning_paths_est_hours"),
        CheckConstraint("estimated_weeks IS NULL OR estimated_weeks >= 0", name="ck_learning_paths_est_weeks"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    learner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    goal_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("goals.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    estimated_hours: Mapped[Optional[float]] = mapped_column(Numeric)
    estimated_weeks: Mapped[Optional[float]] = mapped_column(Numeric)
    created_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    # Relationships
    learner: Mapped["Profile"] = relationship(back_populates="learning_paths")  # noqa: F821
    goal: Mapped["Goal"] = relationship(back_populates="learning_paths")  # noqa: F821
    items: Mapped[list["LearningPathItem"]] = relationship(
        back_populates="path", cascade="all, delete-orphan",
        order_by="LearningPathItem.sequence_number",
    )

    def __repr__(self) -> str:
        return f"<LearningPath(id={self.id}, version={self.version}, status={self.status!r})>"


class LearningPathItem(Base):
    __tablename__ = "learning_path_items"
    __table_args__ = (
        CheckConstraint(
            "item_type IN ('resource', 'project', 'assessment', 'milestone')",
            name="ck_learning_path_items_type",
        ),
        CheckConstraint(
            "status IN ('pending', 'in_progress', 'completed', 'skipped')",
            name="ck_learning_path_items_status",
        ),
        CheckConstraint("sequence_number > 0", name="ck_learning_path_items_seq"),
        CheckConstraint("estimated_hours IS NULL OR estimated_hours >= 0", name="ck_learning_path_items_est_hours"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    path_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("learning_paths.id", ondelete="CASCADE"), nullable=False
    )
    skill_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("skills.id", ondelete="SET NULL")
    )
    resource_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("resources.id", ondelete="SET NULL")
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    item_type: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="pending")
    estimated_hours: Mapped[Optional[float]] = mapped_column(Numeric)
    milestone: Mapped[Optional[bool]] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, nullable=False
    )

    # Relationships
    path: Mapped["LearningPath"] = relationship(back_populates="items")
    skill: Mapped["Optional[Skill]"] = relationship()  # noqa: F821
    resource: Mapped["Optional[Resource]"] = relationship()  # noqa: F821

    def __repr__(self) -> str:
        return f"<LearningPathItem(path_id={self.path_id}, seq={self.sequence_number})>"
