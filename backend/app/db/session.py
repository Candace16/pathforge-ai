"""
PathForge AI — Database session management.

Uses Supabase Session Pooler (port 5432) for the FastAPI application.
The session pooler supports prepared statements and session-level state,
which is required for SQLAlchemy's connection pool.
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings

db_url = settings.DATABASE_URL or "postgresql://postgres:dummy@localhost:5432/dummy"

engine = create_engine(
    db_url,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """FastAPI dependency that yields a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
