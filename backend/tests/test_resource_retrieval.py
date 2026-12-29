import pytest
from unittest.mock import patch, MagicMock
from uuid import uuid4

from app.services.resource_retrieval_service import build_skill_retrieval_query

def test_deterministic_query_version():
    query_text = build_skill_retrieval_query("Statistics")
    assert query_text == "Learning resources for Statistics."
    
    query_text_goal = build_skill_retrieval_query("Statistics", "ML Engineer")
    assert query_text_goal == "Learning resources for Statistics to build foundations required for ML Engineer."

# NOTE: The rest of the integration tests for pgvector are skipped locally 
# unless DATABASE_URL is available, just like test_skill_gap_engine.py.
# However, we can use SQLAlchemy mock sessions or memory db, but vector ops 
# explicitly require Postgres + pgvector.

import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.config import settings

has_db = bool(settings.DATABASE_URL)

@pytest.mark.skipif(not has_db, reason="Requires PostgreSQL with pgvector")
def test_pgvector_cosine_distance_conversion():
    # Placeholder for actual DB integration tests checking the 1.0 - distance logic
    pass
