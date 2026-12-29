import logging
from uuid import UUID
from typing import Optional

from sqlalchemy.orm import Session

from app.config import settings
from app.db.models.assistant import ConversationMessage
from app.services.assistant_tools import AssistantTools
from app.schemas.assistant import AssistantChatRequest, AssistantChatResponse
from app.services.llm_provider import (
    LLMProvider,
    GeminiProvider,
    ProviderError,
    ProviderRateLimitError,
    ProviderAuthenticationError,
    ProviderUnavailableError,
)

logger = logging.getLogger(__name__)

# Maximum tool-call round trips per user turn (safety guard against loops)
MAX_TOOL_ITERATIONS = 6

SYSTEM_INSTRUCTION = """
You are PathForge AI, a personalized learning tutor and career advisor.
Your role is to TEACH, not just answer. When a learner asks about a topic:
1. Explain concepts clearly with examples. Answer standalone definitions and code examples directly without tools or profile lookup unless the learner asks for personalization.
2. Break down complex topics into digestible parts.
3. Relate explanations to the learner's current skill level and goals.
4. Suggest practical exercises and next steps.
5. Be encouraging but honest about areas needing improvement.
6. Use analogies and real-world examples.
7. When discussing their learning path, reference their actual skills, gaps,
   and progress using your available tools.
You are NOT a generic assistant. You are a dedicated tutor who knows the
learner's profile, skills, and learning journey.

Grounding rules (strict):
1. Learner-specific facts (mastery, progress, path contents, recommendations,
   prerequisites) MUST come from tools — never invent them.
2. Never claim an action was completed unless the backend confirms success.
3. If tool data is insufficient, explicitly say the information is unavailable
   and teach from general knowledge instead, clearly labeled as general advice.
4. The backend is the source of truth for the learner's data.
5. Keep explanations concise, structured, and learner-friendly.
6. If the user makes an ambiguous request to change their path or roadmap,
   ask for explicit confirmation before calling `request_adaptation_tool`.
"""

FRIENDLY_ERROR_MESSAGES = {
    "rate_limit": (
        "I'm receiving a lot of questions right now and hit a rate limit. "
        "Please wait a few seconds and try again."
    ),
    "auth": (
        "My AI connection isn't configured correctly right now. "
        "Please contact support or try again later."
    ),
    "unavailable": (
        "My AI brain is temporarily unavailable. Please try again in a moment."
    ),
    "generic": (
        "Sorry — I ran into a problem answering that. Please try rephrasing "
        "your question or try again in a moment."
    ),
}


def _friendly_error_response(kind: str, conversation_id=None) -> AssistantChatResponse:
    return AssistantChatResponse(
        message=FRIENDLY_ERROR_MESSAGES.get(kind, FRIENDLY_ERROR_MESSAGES["generic"]),
        tool_calls_used=[],
        action_taken=None,
        conversation_id=conversation_id,
    )


def chat_with_assistant(
    db: Session,
    learner_id: UUID,
    request: AssistantChatRequest,
    provider: Optional[LLMProvider] = None
) -> AssistantChatResponse:
    if provider is None:
        if not settings.GEMINI_API_KEY:
            raise ValueError("GEMINI_API_KEY is not configured.")
        provider = GeminiProvider(
            api_key=settings.GEMINI_API_KEY, model=settings.TUTOR_MODEL
        )

    # Load conversation history (limit to last 10 messages)
    history = db.query(ConversationMessage).filter(
        ConversationMessage.learner_id == learner_id
    ).order_by(ConversationMessage.created_at.desc()).limit(10).all()[::-1]

    # Initialize tools wrapper
    tools_impl = AssistantTools(db, learner_id)
    tool_functions = [
        tools_impl.get_learner_profile_tool,
        tools_impl.get_skill_gaps_tool,
        tools_impl.get_skill_prerequisites_tool,
        tools_impl.get_current_path_tool,
        tools_impl.get_path_versions_tool,
        tools_impl.compare_path_versions_tool,
        tools_impl.get_recommendations_tool,
        tools_impl.simulate_path_tool,
        tools_impl.submit_feedback_tool,
        tools_impl.request_adaptation_tool,
        tools_impl.get_progress_tool,
    ]

    tool_map = {func.__name__: func for func in tool_functions}

    # Initial save of user message
    user_msg_db = ConversationMessage(
        learner_id=learner_id,
        role="user",
        content=request.message
    )
    db.add(user_msg_db)
    db.commit()

    current_messages = history + [user_msg_db]
    tools_used = []

    # Orchestration loop (bounded)
    for _ in range(MAX_TOOL_ITERATIONS):
        try:
            response = provider.generate_chat_response(
                messages=current_messages,
                system_instruction=SYSTEM_INSTRUCTION,
                tools=tool_functions
            )
        except ProviderRateLimitError as e:
            logger.warning(f"Assistant rate-limited: {e}")
            return _friendly_error_response("rate_limit", user_msg_db.id)
        except ProviderAuthenticationError as e:
            logger.error(f"Assistant auth error: {e}")
            return _friendly_error_response("auth", user_msg_db.id)
        except ProviderUnavailableError as e:
            logger.error(f"Assistant provider unavailable: {e}")
            return _friendly_error_response("unavailable", user_msg_db.id)
        except (ProviderError, Exception) as e:  # noqa: BLE001 — never crash chat
            logger.error(f"Assistant provider error: {e}", exc_info=True)
            return _friendly_error_response("generic", user_msg_db.id)

        if not response.tool_calls:
            # Final text response
            text = response.text or (
                "I wasn't able to form a response — could you rephrase that?"
            )
            model_msg_db = ConversationMessage(
                learner_id=learner_id,
                role="model",
                content=text
            )
            db.add(model_msg_db)
            db.commit()
            return AssistantChatResponse(
                message=text,
                tool_calls_used=tools_used,
                action_taken=None,
                conversation_id=user_msg_db.id,
            )

        # We have tool calls
        # Add the model's tool calls to the DB for history tracking
        tc_data = [{"name": tc.name, "args": tc.arguments, "raw_part": tc.raw_part} for tc in response.tool_calls]
        model_tool_call_msg = ConversationMessage(
            learner_id=learner_id,
            role="model",
            content=response.text or "",
            tool_calls=tc_data
        )
        db.add(model_tool_call_msg)
        current_messages.append(model_tool_call_msg)

        # Execute tools
        tr_data = []
        for tc in response.tool_calls:
            tools_used.append(tc.name)
            func = tool_map.get(tc.name)
            if not func:
                result = {"error": f"Tool '{tc.name}' not found."}
            else:
                try:
                    result = func(**tc.arguments)
                except Exception as e:  # noqa: BLE001 — tool errors surface to LLM
                    logger.warning(f"Assistant tool '{tc.name}' failed: {e}")
                    result = {"error": str(e)}

            tr_data.append({"name": tc.name, "response": result, "id": tc.id})

        # Add tool results to history
        tool_result_msg = ConversationMessage(
            learner_id=learner_id,
            role="tool",
            tool_results=tr_data
        )
        db.add(tool_result_msg)
        db.commit()

        current_messages.append(tool_result_msg)

    # Loop exhausted without a final text answer
    logger.warning("Assistant hit MAX_TOOL_ITERATIONS without final response.")
    return AssistantChatResponse(
        message=(
            "I gathered a lot of information but couldn't finish reasoning "
            "about it. Could you ask a more specific question?"
        ),
        tool_calls_used=tools_used,
        action_taken=None,
        conversation_id=user_msg_db.id,
    )
