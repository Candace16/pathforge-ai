# PathForge AI Assistant Architecture

The AI Assistant is designed as a conversational overlay on top of the PathForge backend services. It operates by orchestrating a series of function calls to retrieve learner data and perform actions on their behalf.

## LLM Provider Abstraction

The assistant core uses a provider interface.
This is achieved via the `LLMProvider` interface.

**Core Principles**:
- **Manual Orchestration**: The core loop in `assistant_service.py` manages sending the conversation history to the provider, catching `tool_calls` in the `LLMResponse`, securely executing the local `AssistantTools` on the backend, appending the tool results, and querying the provider again. This ensures no SDK auto-executes Python code unchecked.
- **Generic Types**: The provider deals strictly with `LLMResponse` and `ToolCall` domain objects, not provider-specific objects like `FunctionCall` or `ChatCompletion`.
- **Error Normalization**: Provider-specific network/SDK exceptions (e.g., rate limits, invalid keys) are caught inside the provider and mapped to domain exceptions (`ProviderRateLimitError`, `ProviderAuthenticationError`, `ProviderUnavailableError`). This isolates the API layer from knowing about underlying LLM implementation details.
- **Dependency Injection**: The `LLMProvider` can be injected into `chat_with_assistant()`, which is used heavily in `pytest` to inject `MockLLMProvider` for complete offline unit testing.

### Supported Providers
- **`GeminiProvider`**: Integrates the Google Gemini SDK. Converts standard `ConversationMessage` structs into `google.genai.types.Content` objects. Uses `automatic_function_calling=disable` to force Gemini to yield tool calls for manual backend orchestration.

## Identity Flow
Identity is handled at the controller boundary. 
The LLM never generates or handles the learner UUID.
1. `get_current_learner_id()` retrieves the profile UUID from the Supabase JWT.
2. The UUID is passed into `AssistantTools(learner_id)`.
3. All tool executions are strictly bound to this UUID.
