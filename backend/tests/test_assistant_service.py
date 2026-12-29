import pytest
from uuid import uuid4
from unittest.mock import MagicMock, patch
import os

from app.services.assistant_service import chat_with_assistant
from app.schemas.assistant import AssistantChatRequest
from app.db.models.assistant import ConversationMessage
from app.services.llm_provider import LLMProvider, LLMResponse, ToolCall

class MockLLMProvider(LLMProvider):
    def __init__(self, responses):
        self.responses = responses
        self.call_count = 0
        self.messages_received = []

    def generate_chat_response(self, messages, system_instruction, tools):
        self.messages_received.append(messages)
        if self.call_count < len(self.responses):
            res = self.responses[self.call_count]
            self.call_count += 1
            return res
        return LLMResponse(text="Default fallback")

def test_chat_with_assistant_grounding():
    db = MagicMock()
    learner_id = uuid4()
    
    # Mock DB history empty
    db.query.return_value.filter.return_value.order_by.return_value.limit.return_value.all.return_value = []
    
    provider = MockLLMProvider([
        LLMResponse(text="Based on your data, Statistics mastery is 0.38.")
    ])
    
    request = AssistantChatRequest(message="What is my mastery in Statistics?")
    response = chat_with_assistant(db, learner_id, request, provider=provider)
    
    assert response.message == "Based on your data, Statistics mastery is 0.38."
    assert db.add.call_count == 2
    assert db.commit.call_count == 2

def test_chat_missing_api_key():
    db = MagicMock()
    learner_id = uuid4()
    
    with patch("app.services.assistant_service.settings") as mock_settings:
        mock_settings.GEMINI_API_KEY = None
        request = AssistantChatRequest(message="Hello")
        
        with pytest.raises(ValueError, match="GEMINI_API_KEY is not configured"):
            chat_with_assistant(db, learner_id, request)

def test_chat_with_tools():
    db = MagicMock()
    learner_id = uuid4()
    db.query.return_value.filter.return_value.order_by.return_value.limit.return_value.all.return_value = []
    
    # Provider returns a tool call first, then text
    provider = MockLLMProvider([
        LLMResponse(tool_calls=[ToolCall(id="1", name="get_skill_gaps_tool", arguments={})]),
        LLMResponse(text="Your Python gap is 0.2")
    ])
    
    # Mock the tool
    with patch("app.services.assistant_service.AssistantTools") as mock_tools_cls:
        mock_tools = MagicMock()
        mock_tools.get_skill_gaps_tool.__name__ = "get_skill_gaps_tool"
        mock_tools.get_skill_gaps_tool.return_value = {"skill_gaps": [{"skill_name": "Python"}]}
        
        # We need to ensure the other tools have names so the dict comprehension works
        mock_tools.get_learner_profile_tool.__name__ = "get_learner_profile_tool"
        mock_tools.get_skill_prerequisites_tool.__name__ = "get_skill_prerequisites_tool"
        mock_tools.get_current_path_tool.__name__ = "get_current_path_tool"
        mock_tools.get_path_versions_tool.__name__ = "get_path_versions_tool"
        mock_tools.compare_path_versions_tool.__name__ = "compare_path_versions_tool"
        mock_tools.get_recommendations_tool.__name__ = "get_recommendations_tool"
        mock_tools.simulate_path_tool.__name__ = "simulate_path_tool"
        mock_tools.submit_feedback_tool.__name__ = "submit_feedback_tool"
        mock_tools.request_adaptation_tool.__name__ = "request_adaptation_tool"
        mock_tools.get_progress_tool.__name__ = "get_progress_tool"
        
        mock_tools_cls.return_value = mock_tools
        
        request = AssistantChatRequest(message="What are my gaps?")
        response = chat_with_assistant(db, learner_id, request, provider=provider)
        
        assert response.message == "Your Python gap is 0.2"
        assert provider.call_count == 2
        assert mock_tools.get_skill_gaps_tool.called
