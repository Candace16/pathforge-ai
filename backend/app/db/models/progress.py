from __future__ import annotations
"""
PathForge AI — LearningProgress model.
Tracks resource completion status, percentage, and time spent.
"""

import uuid
from datetime import datetime

from typing import Optional
from sqlalchemy import CheckConstraint, ForeignKey, Integer, Numeric, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class LearningProgress(Base):
    __tablename__ = "learning_progress"
    __table_args__ = (
        UniqueConstraint("learner_id", "resource_id", name="uq_learning_progress_learner_resource"),
        CheckConstraint(
            "status IN ('not_started', 'in_progress', 'completed', 'abandoned')",
            name="ck_learning_progress_status",
        ),
        CheckConstraint(
            "progress_percent IS NULL OR (progress_percent >= 0 AND progress_percent <= 100)",
            name="ck_learning_progress_percent",
        ),
        CheckConstraint("time_spent_minutes IS NULL OR time_spent_minutes >= 0", name="ck_learning_progress_time"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    learner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    resource_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("resources.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(Text, nullable=False, default="not_started")
    progress_percent: Mapped[Optional[float]] = mapped_column(Numeric, default=0)
    time_spent_minutes: Mapped[Optional[int]] = mapped_column(Integer, default=0)
    started_at: Mapped[Optional[datetime]] = mapped_column()
    completed_at: Mapped[Optional[datetime]] = mapped_column()
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    # Relationships
    learner: Mapped["Profile"] = relationship(back_populates="learning_progress")  # noqa: F821
    resource: Mapped["Resource"] = relationship(back_populates="learning_progress")  # noqa: F821

    def __repr__(self) -> str:
        return f"<LearningProgress(learner_id={self.learner_id}, resource_id={self.resource_id}, pct={self.progress_percent})>"
