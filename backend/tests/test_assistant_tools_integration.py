import pytest
from app.services.assistant_tools import AssistantTools
from app.db.models import Profile

def test_get_skill_gaps_integration(db):
    # Find Alex's profile which we know has the Statistics skill
    profile = db.query(Profile).filter_by(display_name="Alex").first()
    assert profile is not None, "Demo learner Alex not found in DB"
    
    tools = AssistantTools(db, profile.id)
    result = tools.get_skill_gaps_tool()
    
    assert "skill_gaps" in result
    skill_gaps = result["skill_gaps"]
    
    # Ensure Statistics is present with mastery 0.38
    statistics_gap = next((g for g in skill_gaps if g["skill_name"] == "Statistics"), None)
    assert statistics_gap is not None, "Statistics skill not surfaced by get_skill_gaps_tool"
    assert statistics_gap["current_mastery"] == 0.38, f"Expected 0.38 mastery for Statistics, got {statistics_gap['current_mastery']}"
