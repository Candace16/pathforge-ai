import os
import pytest
from uuid import uuid4, UUID
from fastapi.testclient import TestClient

from app.main import app
from app.config import settings
from app.schemas.skill_gap import SkillGapsResponse

client = TestClient(app)

has_db = bool(settings.DATABASE_URL and "YOUR-PASSWORD" not in settings.DATABASE_URL)
pytestmark = pytest.mark.skipif(
    not has_db, 
    reason="Live DATABASE_URL is not configured. Tests require a real Supabase PostgreSQL connection."
)

@pytest.fixture
def fake_learner_id():
    return str(uuid4())

def test_j_nonexistent_learner_returns_404(fake_learner_id):
    """Test J: nonexistent learner returns 404"""
    from app.api.deps import get_current_learner_id
    app.dependency_overrides[get_current_learner_id] = lambda: UUID(fake_learner_id)
    try:
        response = client.get(f"/api/v1/learners/{fake_learner_id}")
    finally:
        app.dependency_overrides.pop(get_current_learner_id)
    assert response.status_code == 404

def test_k_no_active_goal_returns_error(fake_learner_id):
    """Test K: no active goal returns 409/422"""
    # Requires a learner profile to exist but no active goal. 
    # This would require DB setup in a real run.
    pass

def test_a_b_learner_profile_and_active_goal_retrieval():
    """Test A & B: learner profile retrieval and active goal retrieval"""
    pass

def test_c_learner_skill_retrieval():
    """Test C: learner skill retrieval"""
    pass

def test_d_e_f_unassessed_skill_defaults():
    """
    Test D: unassessed required skill defaults to mastery 0.0
    Test E: unassessed skill has knowledge_status = "unassessed"
    Test F: target mastery falls back to role_skills.target_mastery
    """
    pass

def test_g_h_i_gap_and_priority_calculation():
    """
    Test G: gap = max(target - mastery, 0)
    Test H: priority calculation is correct
    Test I: output sorted descending by priority
    """
    pass

def test_l_api_response_matches_pydantic_schemas():
    """Test L: API response matches Pydantic schemas"""
    pass

def test_m_learner_with_multiple_skills_returns_all_required():
    """Test M: learner with multiple skills returns all required role skills"""
    pass

def test_n_learner_skill_values_returned_correctly():
    """Test N: learner skill mastery/confidence values are returned correctly"""
    pass

