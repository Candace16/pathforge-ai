from app.api.deps import get_current_learner_id, require_owner
from fastapi import APIRouter, Depends, HTTPException, status

from sqlalchemy.orm import Session
from typing import Optional
from uuid import UUID
import logging

from app.db.session import get_db
from app.schemas.assistant import AssistantChatRequest, AssistantChatResponse
from app.services.assistant_service import chat_with_assistant
from app.db.models.profile import Profile

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/assistant", tags=["Assistant"])

@router.post("/chat", response_model=AssistantChatResponse)
def chat_endpoint(
    request: AssistantChatRequest,
    db: Session = Depends(get_db),
    learner_id: UUID = Depends(get_current_learner_id),
):
    """
    Chat with the PathForge AI Learning Tutor.

    The tutor teaches (explains, breaks down, suggests exercises) and grounds
    learner-specific facts in backend tools.
    """
    if request.learner_id is not None:
        require_owner(request.learner_id, learner_id)
    try:
        return chat_with_assistant(db, learner_id, request)
    except HTTPException:
        raise
    except Exception as e:  # noqa: BLE001 — chat must degrade gracefully
        logger.error(f"Assistant endpoint error: {e}", exc_info=True)
        return AssistantChatResponse(
            message=(
                "Sorry — I hit an unexpected problem while thinking about that. "
                "Please try again in a moment."
            ),
            tool_calls_used=[],
            action_taken=None,
            conversation_id=None,
        )
