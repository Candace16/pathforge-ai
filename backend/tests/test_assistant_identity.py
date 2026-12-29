import pytest
from uuid import uuid4, UUID
from unittest.mock import MagicMock, patch
from fastapi import HTTPException

from app.api.deps import get_current_learner_id
from app.services.assistant_tools import AssistantTools

def test_auth_user_resolves_to_profile():
    db = MagicMock()
    mock_profile = MagicMock()
    
    auth_uuid = uuid4()
    profile_uuid = uuid4()
    
    mock_profile.id = profile_uuid
    db.query.return_value.filter.return_value.first.return_value = mock_profile
    
    # 1. auth user UUID resolves to the correct profile UUID
    resolved_id = get_current_learner_id(db=db, auth_user_id=auth_uuid)
    assert resolved_id == profile_uuid

def test_missing_profile_returns_error():
    db = MagicMock()
    auth_uuid = uuid4()
    
    db.query.return_value.filter.return_value.first.return_value = None
    
    # 4. missing profile returns appropriate error
    with pytest.raises(HTTPException) as excinfo:
        get_current_learner_id(db=db, auth_user_id=auth_uuid)
        
    assert excinfo.value.status_code == 404
    assert "Learner profile not found" in excinfo.value.detail

def test_tools_receive_profile_uuid():
    # 2. tool calls receive profile UUID
    db = MagicMock()
    profile_uuid = uuid4()
    
    tools = AssistantTools(db, profile_uuid)
    
    assert tools.learner_id == profile_uuid
    
def test_llm_cannot_supply_rogue_learner_id():
    # 3. LLM cannot supply a rogue learner ID
    import inspect
    db = MagicMock()
    profile_uuid = uuid4()
    tools = AssistantTools(db, profile_uuid)
    
    for name, method in inspect.getmembers(tools, predicate=inspect.ismethod):
        if name.endswith("_tool"):
            sig = inspect.signature(method)
            # The tool wrappers exposed to the LLM must NOT accept learner_id
            assert "learner_id" not in sig.parameters

