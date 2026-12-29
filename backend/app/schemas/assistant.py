from pydantic import BaseModel, Field
from typing import List, Optional, Any
from uuid import UUID

class AssistantChatRequest(BaseModel):
    message: str = Field(..., description="The user's message to the assistant")
    conversation_id: Optional[UUID] = Field(None, description="Optional conversation ID for continuing a chat thread. If none is provided, uses recent history for the learner.")
    learner_id: Optional[UUID] = Field(None, description="Optional explicit learner ID. If omitted, the learner is resolved from the auth token.")

class AssistantChatResponse(BaseModel):
    message: str = Field(..., description="The assistant's response")
    tool_calls_used: List[str] = Field(default_factory=list, description="List of tools the assistant invoked during this turn")
    action_taken: Optional[str] = Field(None, description="If the assistant performed a mutating action, this describes it")
    conversation_id: Optional[UUID] = Field(None, description="The active conversation ID")
