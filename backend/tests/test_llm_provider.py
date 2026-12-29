import pytest
from unittest.mock import MagicMock, patch

from app.services.llm_provider import (
    GeminiProvider, 
    ToolCall, 
    ProviderRateLimitError, 
    ProviderAuthenticationError,
    ProviderUnavailableError,
    ProviderError
)
from app.db.models.assistant import ConversationMessage

@patch("google.genai.Client")
def test_gemini_provider_success(mock_client_class):
    mock_client = MagicMock()
    mock_client_class.return_value = mock_client
    
    mock_response = MagicMock()
    mock_response.text = "Hello there"
    mock_response.function_calls = None
    mock_response.candidates = [MagicMock(finish_reason="STOP")]
    mock_client.models.generate_content.return_value = mock_response
    
    provider = GeminiProvider(api_key="fake", model="gemini-fake")
    messages = [ConversationMessage(role="user", content="Hi")]
    
    response = provider.generate_chat_response(messages, "System", [])
    
    assert response.text == "Hello there"
    assert response.finish_reason == "STOP"
    assert len(response.tool_calls) == 0

@patch("google.genai.Client")
def test_gemini_provider_tool_calls(mock_client_class):
    mock_client = MagicMock()
    mock_client_class.return_value = mock_client
    
    mock_response = MagicMock()
    # Mock text property to raise ValueError like the real SDK does sometimes
    type(mock_response).text = property(lambda self: _raise_value_error())
    def _raise_value_error(): raise ValueError("No text")
    
    mock_fc = MagicMock()
    mock_fc.name = "my_tool"
    mock_fc.args = {"arg1": "val"}
    mock_response.function_calls = [mock_fc]
    mock_response.candidates = [MagicMock(finish_reason="TOOL_CALL")]
    mock_fc.id = None
    part = MagicMock(function_call=mock_fc)
    part.model_dump.return_value = {"function_call": {"name": mock_fc.name, "args": mock_fc.args}}
    mock_response.candidates[0].content.parts = [part]
    
    mock_client.models.generate_content.return_value = mock_response
    
    provider = GeminiProvider(api_key="fake", model="gemini-fake")
    response = provider.generate_chat_response([], "System", [])
    
    assert response.text is None
    assert len(response.tool_calls) == 1
    assert response.tool_calls[0].name == "my_tool"
    assert response.tool_calls[0].arguments == {"arg1": "val"}

def test_gemini_provider_error_mapping():
    from google.genai import errors
    provider = GeminiProvider(api_key="fake", model="gemini-fake")

    # 429 Error
    err = errors.APIError(429, {"error": {"message": "RESOURCE_EXHAUSTED"}})
    mapped = provider._map_errors(err)
    assert isinstance(mapped, ProviderRateLimitError)

    # 401 Error
    err = errors.APIError(401, {"error": {"message": "API_KEY_INVALID"}})
    mapped = provider._map_errors(err)
    assert isinstance(mapped, ProviderAuthenticationError)

    # 500 Error
    err = errors.APIError(500, {"error": {"message": "Internal error"}})
    mapped = provider._map_errors(err)
    assert isinstance(mapped, ProviderUnavailableError)

    # Other Error
    err = Exception("Generic")
    mapped = provider._map_errors(err)
    assert type(mapped) is ProviderError

