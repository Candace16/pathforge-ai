from __future__ import annotations
"""
PathForge AI — Profile model.
Application-level learner profile linked to Supabase auth.users.
"""

import uuid
from datetime import date, datetime

from typing import Optional
from sqlalchemy import Date, Numeric, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Profile(Base):
    __tablename__ = "profiles"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), unique=True, nullable=False
    )
    display_name: Mapped[Optional[str]] = mapped_column(Text)
    experience_level: Mapped[Optional[str]] = mapped_column(Text)
    weekly_learning_hours: Mapped[Optional[float]] = mapped_column(Numeric)
    target_completion_date: Mapped[Optional[date]] = mapped_column(Date)
    learning_preference: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    # Relationships
    goals: Mapped[list["Goal"]] = relationship(back_populates="learner", cascade="all, delete-orphan")  # noqa: F821
    learner_skills: Mapped[list["LearnerSkill"]] = relationship(back_populates="learner", cascade="all, delete-orphan")  # noqa: F821
    assessment_attempts: Mapped[list["AssessmentAttempt"]] = relationship(back_populates="learner", cascade="all, delete-orphan")  # noqa: F821
    learning_paths: Mapped[list["LearningPath"]] = relationship(back_populates="learner", cascade="all, delete-orphan")  # noqa: F821
    learning_progress: Mapped[list["LearningProgress"]] = relationship(back_populates="learner", cascade="all, delete-orphan")  # noqa: F821
    feedback: Mapped[list["LearnerFeedback"]] = relationship(back_populates="learner", cascade="all, delete-orphan")  # noqa: F821

    def __repr__(self) -> str:
        return f"<Profile(id={self.id}, display_name={self.display_name!r})>"
