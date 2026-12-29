from __future__ import annotations
"""
PathForge AI — SQLAlchemy declarative base.
All models inherit from this base class.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""
    pass
