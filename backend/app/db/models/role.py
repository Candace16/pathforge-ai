from __future__ import annotations
"""
PathForge AI — Role and RoleSkill models.
Career/target roles compatible with ESCO/O*NET integration.
"""

import uuid
from datetime import datetime

from typing import Optional
from sqlalchemy import CheckConstraint, ForeignKey, Numeric, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    source: Mapped[Optional[str]] = mapped_column(Text)
    source_version: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    # Relationships
    role_skills: Mapped[list["RoleSkill"]] = relationship(
        back_populates="role", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Role(id={self.id}, name={self.name!r})>"


class RoleSkill(Base):
    __tablename__ = "role_skills"
    __table_args__ = (
        UniqueConstraint("role_id", "skill_id", name="uq_role_skills_role_skill"),
        CheckConstraint("importance >= 0 AND importance <= 1", name="ck_role_skills_importance"),
        CheckConstraint("target_mastery >= 0 AND target_mastery <= 1", name="ck_role_skills_target_mastery"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    role_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("roles.id", ondelete="CASCADE"), nullable=False
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("skills.id", ondelete="CASCADE"), nullable=False
    )
    importance: Mapped[float] = mapped_column(Numeric, nullable=False)
    target_mastery: Mapped[float] = mapped_column(Numeric, nullable=False)

    # Relationships
    role: Mapped["Role"] = relationship(back_populates="role_skills")
    skill: Mapped["Skill"] = relationship(back_populates="role_skills")  # noqa: F821

    def __repr__(self) -> str:
        return f"<RoleSkill(role_id={self.role_id}, skill_id={self.skill_id})>"
