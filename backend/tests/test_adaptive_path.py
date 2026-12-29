import pytest
from uuid import uuid4
from unittest.mock import MagicMock, patch

from app.services.path_service import replan_active_path
from app.schemas.path import LearningPathResponse, PathUnit
from app.db.models import LearningPath, LearningPathItem, Profile

@pytest.fixture
def mock_generate():
    with patch("app.services.path_service.generate_learning_path") as mock_gen:
        yield mock_gen

def test_replan_active_path(mock_generate):
    db = MagicMock()
    learner_id = uuid4()
    goal_id = uuid4()
    
    # Items
    skill_1 = uuid4()
    skill_2 = uuid4()
    res_1 = uuid4()
    res_2 = uuid4()
    
    active_path = LearningPath(
        id=uuid4(),
        learner_id=learner_id,
        goal_id=goal_id,
        version=1,
        status="active",
        estimated_hours=10
    )
    
    item1 = LearningPathItem(
        path_id=active_path.id,
        skill_id=skill_1,
        resource_id=res_1,
        sequence_number=1,
        item_type="resource",
        status="completed",
        estimated_hours=2.0
    )
    item2 = LearningPathItem(
        path_id=active_path.id,
        skill_id=skill_2,
        resource_id=res_2,
        sequence_number=2,
        item_type="resource",
        status="in_progress",
        estimated_hours=3.0
    )
    active_path.items = [item1, item2]
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = active_path
    
    # We also need to return the new path when queried at the end.
    new_path_id = uuid4()
    new_path = LearningPath(
        id=new_path_id,
        learner_id=learner_id,
        goal_id=goal_id,
        version=2,
        status="active",
        estimated_hours=1.0
    )
    new_item_completed = LearningPathItem(
        path_id=new_path_id,
        skill_id=skill_1,
        resource_id=res_1,
        sequence_number=1,
        status="completed"
    )
    new_item_pending = LearningPathItem(
        path_id=new_path_id,
        skill_id=uuid4(),
        resource_id=uuid4(),
        sequence_number=2,
        status="pending"
    )
    new_path.items = [new_item_completed, new_item_pending]
    
    mock_result_new = MagicMock()
    mock_result_profile = MagicMock()
    mock_result_profile.scalar_one_or_none.return_value = Profile(id=learner_id, user_id=uuid4(), display_name="Test User", weekly_learning_hours=10)
    
    db.execute.side_effect = [mock_result, mock_result_profile, mock_result_new, mock_result_new, mock_result_new, mock_result_new]
    
    # Mock future path response
    future_unit = PathUnit(
        sequence=1,
        item_type="resource",
        skill_id=uuid4(),
        skill_name="Future Skill",
        resource_id=uuid4(),
        resource_title="Future Res",
        resource_type="video",
        estimated_hours=1.0,
        is_milestone=False
    )
    mock_generate.return_value = LearningPathResponse(
        path_id=uuid4(),
        learner_id=learner_id,
        goal_id=goal_id,
        goal_title="Test Goal",
        version=2,
        status="active",
        feasibility={"status": "feasible", "estimated_hours": 1.0, "estimated_weeks": 1.0, "message": "ok"},
        milestone_count=0,
        unit_count=1,
        units=[future_unit],
        skills_mastered=[],
        skills_learning=[],
        skills_unavailable=[]
    )
    
    # Mock compute_feasibility
    with patch("app.services.path_service.compute_feasibility") as mock_feasibility:
        mock_feasibility.return_value = MagicMock(estimated_weeks=2.0)
        with patch("app.services.path_service._path_to_response") as mock_ptr:
            mock_ptr.return_value = LearningPathResponse(
                path_id=uuid4(),
                learner_id=learner_id,
                goal_id=goal_id,
                goal_title="Test Goal",
                version=2,
                status="active",
                feasibility={"status": "feasible", "estimated_hours": 1.0, "estimated_weeks": 1.0, "message": "ok"},
                milestone_count=0,
                unit_count=2,
                units=[future_unit, future_unit],
                skills_mastered=[],
                skills_learning=[],
                skills_unavailable=[]
            )
            new_path_resp = replan_active_path(db, learner_id)
    
    assert new_path_resp is not None
    assert new_path_resp.version == 2

def test_feedback_shifts_difficulty():
    db = MagicMock()
    from app.services.recommendation_service import recommend_resources_for_skills
    learner_id = uuid4()
    skill_id = uuid4()
    resource_id = uuid4()
    
    with patch("app.services.recommendation_service._load_learner_context") as mock_load:
        # Mock feedback map with too_easy
        mock_load.return_value = (
            None, {}, {}, MagicMock(), {resource_id: ["too_easy"]}
        )
        with patch("app.services.recommendation_service.retrieve_resources_for_skills_batch") as mock_ret:
            # Mock candidate
            mock_cand = MagicMock()
            mock_cand.resource_id = resource_id
            mock_ret.return_value = {
                skill_id: MagicMock(candidates=[mock_cand], target_skill=MagicMock(skill_id=skill_id, skill_name="Test Skill"))
            }
            
            with patch("app.services.recommendation_service.compute_features") as mock_feat:
                mock_feat.return_value = MagicMock()
                
                with patch("app.services.recommendation_service.rank_by_hybrid_score") as mock_rank:
                    mock_rank.return_value = []
                    
                    with patch("app.services.recommendation_service._load_resource_quality_map") as mock_qm:
                        mock_qm.return_value = {}
                        with patch("app.services.recommendation_service._load_resource_embeddings") as mock_re:
                            mock_re.return_value = {}
                            recommend_resources_for_skills(db, learner_id, [skill_id])
                    
                    # Verify difficulty_shift is > 0
                    called_kwargs = mock_feat.call_args.kwargs
                    assert called_kwargs["difficulty_shift"] > 0.0
