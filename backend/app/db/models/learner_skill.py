from __future__ import annotations
"""
PathForge AI — LearnerSkill model.
Tracks the learner's current knowledge state per skill.
Skill gap = target_mastery - mastery (computed at query time, not stored).
"""

import uuid
from datetime import datetime

from typing import Optional
from sqlalchemy import CheckConstraint, ForeignKey, Integer, Numeric, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class LearnerSkill(Base):
    __tablename__ = "learner_skills"
    __table_args__ = (
        UniqueConstraint("learner_id", "skill_id", name="uq_learner_skills_learner_skill"),
        CheckConstraint("mastery >= 0 AND mastery <= 1", name="ck_learner_skills_mastery"),
        CheckConstraint("confidence >= 0 AND confidence <= 1", name="ck_learner_skills_confidence"),
        CheckConstraint(
            "target_mastery IS NULL OR (target_mastery >= 0 AND target_mastery <= 1)",
            name="ck_learner_skills_target_mastery",
        ),
        CheckConstraint("evidence_count >= 0", name="ck_learner_skills_evidence_count"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    learner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("skills.id", ondelete="CASCADE"), nullable=False
    )
    mastery: Mapped[float] = mapped_column(Numeric, nullable=False, default=0)
    confidence: Mapped[float] = mapped_column(Numeric, nullable=False, default=0)
    target_mastery: Mapped[Optional[float]] = mapped_column(Numeric)
    evidence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_assessed_at: Mapped[Optional[datetime]] = mapped_column()
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    # Relationships
    learner: Mapped["Profile"] = relationship(back_populates="learner_skills")  # noqa: F821
    skill: Mapped["Skill"] = relationship(back_populates="learner_skills")  # noqa: F821

    @property
    def skill_gap(self) -> Optional[float]:
        """Computed skill gap: target_mastery - mastery."""
        if self.target_mastery is not None:
            return float(self.target_mastery) - float(self.mastery)
        return None

    def __repr__(self) -> str:
        return f"<LearnerSkill(learner_id={self.learner_id}, skill_id={self.skill_id}, mastery={self.mastery})>"
