from __future__ import annotations
"""
PathForge AI — Skill and SkillPrerequisite models.
Skill taxonomy and prerequisite DAG.
"""

import uuid
from datetime import datetime

from typing import Optional
from sqlalchemy import CheckConstraint, ForeignKey, Numeric, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Skill(Base):
    __tablename__ = "skills"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    category: Mapped[Optional[str]] = mapped_column(Text)
    difficulty: Mapped[Optional[float]] = mapped_column(Numeric)
    external_source: Mapped[Optional[str]] = mapped_column(Text)
    external_source_id: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    # Relationships
    role_skills: Mapped[list["RoleSkill"]] = relationship(back_populates="skill")  # noqa: F821
    learner_skills: Mapped[list["LearnerSkill"]] = relationship(back_populates="skill")  # noqa: F821
    resource_skills: Mapped[list["ResourceSkill"]] = relationship(back_populates="skill")  # noqa: F821
    assessments: Mapped[list["Assessment"]] = relationship(back_populates="skill")  # noqa: F821

    # Prerequisite relationships
    prerequisites: Mapped[list["SkillPrerequisite"]] = relationship(
        back_populates="skill",
        foreign_keys="SkillPrerequisite.skill_id",
        cascade="all, delete-orphan",
    )
    dependent_skills: Mapped[list["SkillPrerequisite"]] = relationship(
        back_populates="prerequisite_skill",
        foreign_keys="SkillPrerequisite.prerequisite_skill_id",
    )

    def __repr__(self) -> str:
        return f"<Skill(id={self.id}, name={self.name!r})>"


class SkillPrerequisite(Base):
    """
    Prerequisite DAG edge.
    skill_id = the dependent skill (requires the prerequisite).
    prerequisite_skill_id = the prerequisite skill.
    Example: ML requires Statistics → skill_id=ML, prerequisite_skill_id=Statistics
    """

    __tablename__ = "skill_prerequisites"
    __table_args__ = (
        UniqueConstraint(
            "skill_id", "prerequisite_skill_id",
            name="uq_skill_prereqs_skill_prereq",
        ),
        CheckConstraint("strength >= 0 AND strength <= 1", name="ck_skill_prereqs_strength"),
        CheckConstraint("skill_id != prerequisite_skill_id", name="ck_skill_prereqs_no_self_ref"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("skills.id", ondelete="CASCADE"), nullable=False
    )
    prerequisite_skill_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("skills.id", ondelete="CASCADE"), nullable=False
    )
    strength: Mapped[Optional[float]] = mapped_column(Numeric, default=1)
    source: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, nullable=False
    )

    # Relationships
    skill: Mapped["Skill"] = relationship(
        back_populates="prerequisites", foreign_keys=[skill_id]
    )
    prerequisite_skill: Mapped["Skill"] = relationship(
        back_populates="dependent_skills", foreign_keys=[prerequisite_skill_id]
    )

    def __repr__(self) -> str:
        return f"<SkillPrerequisite(skill_id={self.skill_id}, prereq_id={self.prerequisite_skill_id})>"
