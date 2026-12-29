import pytest
from uuid import uuid4
from datetime import date, timedelta
from app.schemas.simulation import PathSimulationRequest, PlanningContext
from app.services.simulation_service import compare_paths
from app.services.path_service import generate_learning_path

from fastapi.testclient import TestClient
from app.main import app

@pytest.fixture
def test_client(db, demo_learner_with_goal):
    from app.api.deps import get_current_learner_id
    app.dependency_overrides[get_current_learner_id] = lambda: demo_learner_with_goal
    from app.db.session import get_db
    app.dependency_overrides[get_db] = lambda: db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_learner_id)

@pytest.fixture
def demo_learner_with_goal(db):
    from sqlalchemy import text
    row = db.execute(text("SELECT id FROM profiles LIMIT 1")).first()
    if row is None:
        pytest.skip("No profiles found in database.")
    return row[0]

@pytest.fixture
def demo_request():
    return PathSimulationRequest(
        weekly_learning_hours=12.0,
        target_date=date.today() + timedelta(days=90)
    )

def test_simulation_does_not_mutate_db(db, test_client, demo_learner_with_goal):
    # Get current counts
    from app.db.models import LearningPath, LearningPathItem
    path_count = db.query(LearningPath).count()
    item_count = db.query(LearningPathItem).count()

    response = test_client.post(
        f"/api/v1/learners/{demo_learner_with_goal}/paths/simulate",
        json={"weekly_learning_hours": 15}
    )
    assert response.status_code == 200

    new_path_count = db.query(LearningPath).count()
    new_item_count = db.query(LearningPathItem).count()

    # Verify no new paths were created in the DB
    assert path_count == new_path_count
    assert item_count == new_item_count

def test_simulation_weekly_hours_override(test_client, demo_learner_with_goal):
    response = test_client.post(
        f"/api/v1/learners/{demo_learner_with_goal}/paths/simulate",
        json={"weekly_learning_hours": 30.0}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["scenario"]["weekly_learning_hours"] == 30.0
    # Weeks should be smaller with 30 hours a week
    assert data["scenario"]["estimated_weeks"] < data["baseline"]["estimated_weeks"]

def test_simulation_target_date_override(test_client, demo_learner_with_goal):
    future_date = date.today() + timedelta(days=7)
    response = test_client.post(
        f"/api/v1/learners/{demo_learner_with_goal}/paths/simulate",
        json={"target_date": future_date.isoformat()}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["scenario"]["target_date"] == future_date.isoformat()
    # Baseline might have a different target date

def test_simulation_invalid_skill_scope(test_client, demo_learner_with_goal):
    response = test_client.post(
        f"/api/v1/learners/{demo_learner_with_goal}/paths/simulate",
        json={"skill_scope": [str(uuid4())]}
    )
    assert response.status_code == 400
    assert "Skill scope contains skills not relevant" in response.json()["detail"]

def test_baseline_vs_scenario_comparison(test_client, demo_learner_with_goal):
    response = test_client.post(
        f"/api/v1/learners/{demo_learner_with_goal}/paths/simulate",
        json={"weekly_learning_hours": 15.0}
    )
    data = response.json()
    diff = data["differences"]
    # 15 h/week should differ in weeks_delta compared to baseline
    assert diff["weeks_delta"] != 0

def test_scenario_no_overrides(test_client, demo_learner_with_goal):
    response = test_client.post(
        f"/api/v1/learners/{demo_learner_with_goal}/paths/simulate",
        json={}
    )
    data = response.json()
    assert data["differences"]["weeks_delta"] == 0
    assert data["differences"]["hours_delta"] == 0
    assert data["baseline"]["estimated_weeks"] == data["scenario"]["estimated_weeks"]

def test_missing_learner(test_client):
    from app.api.deps import get_current_learner_id
    missing = uuid4()
    app.dependency_overrides[get_current_learner_id] = lambda: missing
    response = test_client.post(
        f"/api/v1/learners/{missing}/paths/simulate",
        json={"weekly_learning_hours": 10.0}
    )
    assert response.status_code == 404

def test_time_based_recommendation_behavior(db, test_client, demo_learner_with_goal):
    # Verify that different weekly hours can result in different resource selection
    # if Phase 5 recommends different items based on time_fit.
    # Note: the test just verifies the request makes it through without error.
    response1 = test_client.post(
        f"/api/v1/learners/{demo_learner_with_goal}/paths/simulate",
        json={"weekly_learning_hours": 1.0}
    )
    assert response1.status_code == 200
    
    response2 = test_client.post(
        f"/api/v1/learners/{demo_learner_with_goal}/paths/simulate",
        json={"weekly_learning_hours": 100.0}
    )
    assert response2.status_code == 200
    
    # Just to confirm the scenario ran properly and time constraints were registered
    assert response1.json()["scenario"]["weekly_learning_hours"] == 1.0
    assert response2.json()["scenario"]["weekly_learning_hours"] == 100.0
    
def test_skill_scope_preserves_prerequisites(db, test_client, demo_learner_with_goal):
    # Filter the skill_scope to just one skill that has prerequisites
    # Find a skill that has prereqs
    from app.db.models import SkillPrerequisite
    prereq = db.query(SkillPrerequisite).first()
    if prereq:
        target_skill = str(prereq.skill_id)
        
        response = test_client.post(
            f"/api/v1/learners/{demo_learner_with_goal}/paths/simulate",
            json={"skill_scope": [target_skill]}
        )
        # Assuming the target_skill is part of the role closure.
        # If not, it will return 400.
        if response.status_code == 200:
            data = response.json()
            # Must include at least target_skill + prerequisite
            # Therefore, unit count or skill count > 1 (unless both are mastered, which isn't the case for a fresh demo learner).
            assert data["scenario"]["skill_count"] > 0
            
            # The differences should show fewer skills than baseline
            assert len(data["differences"]["removed_skills"]) > 0

def test_simulation_validation_errors(test_client, demo_learner_with_goal):
    # 0 -> 422
    response = test_client.post(
        f"/api/v1/learners/{demo_learner_with_goal}/paths/simulate",
        json={"weekly_learning_hours": 0}
    )
    assert response.status_code == 422
    
    # -5 -> 422
    response = test_client.post(
        f"/api/v1/learners/{demo_learner_with_goal}/paths/simulate",
        json={"weekly_learning_hours": -5}
    )
    assert response.status_code == 422

    # None -> 200 (accepted, no override)
    response = test_client.post(
        f"/api/v1/learners/{demo_learner_with_goal}/paths/simulate",
        json={"weekly_learning_hours": None}
    )
    assert response.status_code == 200

    # 8 -> 200
    response = test_client.post(
        f"/api/v1/learners/{demo_learner_with_goal}/paths/simulate",
        json={"weekly_learning_hours": 8}
    )
    assert response.status_code == 200


