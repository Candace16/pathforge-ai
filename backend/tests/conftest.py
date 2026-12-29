"""
PathForge AI — Test configuration and fixtures.

Tests connect to the real Supabase database via DATABASE_URL or DATABASE_URL_DIRECT.
The postgres role is a superuser and bypasses RLS — RLS tests simulate
authenticated/anon roles using SET LOCAL to test policies accurately.
"""

import os
import sys
import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session
from dotenv import load_dotenv

# Ensure app modules are importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

load_dotenv()
# Refuse to run integration fixtures against the live PathForge instance.
if any("dvetorniraessczjyxue" in os.getenv(key, "") for key in ("DATABASE_URL", "DATABASE_URL_DIRECT")):
    raise pytest.UsageError("Provide isolated DATABASE_URL and DATABASE_URL_DIRECT test databases before running pytest.")


@pytest.fixture(scope="session")
def db_url():
    """Get the database URL for tests — prefer direct connection."""
    url = os.getenv("DATABASE_URL_DIRECT") or os.getenv("DATABASE_URL")
    if not url:
        pytest.skip("DATABASE_URL not configured — set DATABASE_URL or DATABASE_URL_DIRECT in .env")
    return url


@pytest.fixture(scope="session")
def engine(db_url):
    """Create a SQLAlchemy engine for the test session."""
    return create_engine(db_url, pool_pre_ping=True)


@pytest.fixture(scope="session")
def session_factory(engine):
    """Create a session factory for the test session."""
    return sessionmaker(bind=engine)


@pytest.fixture
def db(session_factory) -> Session:
    """Provide a transactional database session that rolls back after each test."""
    session = session_factory()
    # Start a SAVEPOINT so we can rollback test changes
    session.begin_nested()
    yield session
    session.rollback()
    session.close()


@pytest.fixture
def raw_conn(engine):
    """Provide a raw DBAPI connection for RLS testing with SET LOCAL."""
    conn = engine.connect()
    yield conn
    conn.close()


# ============================================================
# RLS testing helpers
# ============================================================

def simulate_authenticated_user(conn, user_id: str):
    """
    Simulate an authenticated Supabase user for RLS testing.
    Sets the role to 'authenticated' and the JWT claims to contain the user_id.
    Must be called within a transaction.
    """
    conn.execute(text("SET LOCAL role = 'authenticated'"))
    conn.execute(text(f"SET LOCAL request.jwt.claims = '{json_claims(user_id)}'"))


def simulate_anon(conn):
    """Simulate an anonymous Supabase user for RLS testing."""
    conn.execute(text("SET LOCAL role = 'anon'"))
    conn.execute(text("SET LOCAL request.jwt.claims = '{}'"))


def simulate_service_role(conn):
    """Simulate service-role access (superuser) — resets to postgres role."""
    conn.execute(text("RESET role"))


def json_claims(user_id: str) -> str:
    """Generate a JWT claims JSON string for RLS testing."""
    return f'{{"sub": "{user_id}", "role": "authenticated"}}'

