from __future__ import annotations
"""
PathForge AI — LearnerFeedback model.
Event-like record of learner feedback on resources.
No updated_at trigger — feedback is write-once.
"""

import uuid
from datetime import datetime

from typing import Optional
from sqlalchemy import CheckConstraint, ForeignKey, Numeric, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class LearnerFeedback(Base):
    __tablename__ = "learner_feedback"
    __table_args__ = (
        CheckConstraint(
            "feedback_type IN ('helpful', 'not_helpful', 'too_easy', 'too_hard', "
            "'already_known', 'not_relevant')",
            name="ck_learner_feedback_type",
        ),
        CheckConstraint(
            "rating IS NULL OR (rating >= 0 AND rating <= 5)",
            name="ck_learner_feedback_rating",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    learner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    resource_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("resources.id", ondelete="SET NULL")
    )
    feedback_type: Mapped[str] = mapped_column(Text, nullable=False)
    rating: Mapped[Optional[float]] = mapped_column(Numeric)
    comment: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, nullable=False
    )

    # Relationships
    learner: Mapped["Profile"] = relationship(back_populates="feedback")  # noqa: F821

    def __repr__(self) -> str:
        return f"<LearnerFeedback(id={self.id}, type={self.feedback_type!r})>"
