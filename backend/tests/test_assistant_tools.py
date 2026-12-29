import pytest
from uuid import uuid4
from unittest.mock import MagicMock, patch

from app.services.assistant_tools import AssistantTools

def test_learner_id_injection():
    # Test that the AssistantTools class injects the learner_id 
    # and individual tools don't accept it.
    db = MagicMock()
    learner_id = uuid4()
    tools = AssistantTools(db, learner_id)
    
    # Check that tools don't accept learner_id parameter (implicit in their signature)
    import inspect
    for name, method in inspect.getmembers(tools, predicate=inspect.ismethod):
        if name.endswith("_tool"):
            sig = inspect.signature(method)
            assert "learner_id" not in sig.parameters

@patch("app.services.assistant_tools.calculate_skill_gaps")
def test_get_skill_gaps_tool(mock_calculate):
    db = MagicMock()
    learner_id = uuid4()
    tools = AssistantTools(db, learner_id)
    
    mock_gap = MagicMock()
    mock_gap.skill_id = uuid4()
    mock_gap.skill_name = "Python"
    mock_gap.current_mastery = 0.5
    mock_gap.target_mastery = 0.8
    mock_gap.priority_v2 = 0.9
    
    mock_response = MagicMock()
    mock_response.skill_gaps = [mock_gap]
    
    mock_calculate.return_value = mock_response
    
    result = tools.get_skill_gaps_tool()
    
    assert "skill_gaps" in result
    assert len(result["skill_gaps"]) == 1
    assert result["skill_gaps"][0]["skill_name"] == "Python"
    
@patch("app.services.assistant_tools.generate_learning_path")
def test_simulate_path_tool(mock_simulate):
    db = MagicMock()
    learner_id = uuid4()
    tools = AssistantTools(db, learner_id)
    
    mock_sim = MagicMock()
    mock_sim.feasibility.status = "feasible"
    mock_sim.feasibility.estimated_hours = 10.0
    mock_sim.feasibility.estimated_weeks = 2.0
    
    mock_simulate.return_value = mock_sim
    
    result = tools.simulate_path_tool(weekly_hours=5.0)
    
    assert result["is_feasible"] is True
    assert result["estimated_weeks"] == 2.0
    mock_simulate.assert_called_once_with(db, learner_id, weekly_learning_hours=5.0, target_date=None, persist=False)

@patch("app.services.assistant_tools.replan_active_path")
def test_request_adaptation_tool(mock_replan):
    db = MagicMock()
    learner_id = uuid4()
    tools = AssistantTools(db, learner_id)
    
    mock_path = MagicMock()
    mock_path.version = 3
    mock_replan.return_value = mock_path
    
    result = tools.request_adaptation_tool()
    
    assert result["status"] == "success"
    assert result["new_version"] == 3
    mock_replan.assert_called_once_with(db, learner_id)

