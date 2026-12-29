from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Callable
from pydantic import BaseModel
import inspect

# We define structured types that our app understands.
class ToolCall(BaseModel):
    id: str
    name: str
    arguments: Dict[str, Any]
    raw_part: Optional[Dict[str, Any]] = None

class LLMResponse(BaseModel):
    text: Optional[str] = None
    tool_calls: List[ToolCall] = []
    finish_reason: Optional[str] = None

# Generic Exceptions
class ProviderError(Exception):
    pass
class ProviderRateLimitError(ProviderError):
    pass
class ProviderAuthenticationError(ProviderError):
    pass
class ProviderUnavailableError(ProviderError):
    pass
class ProviderInvalidResponseError(ProviderError):
    pass

class LLMProvider(ABC):
    @abstractmethod
    def generate_chat_response(
        self, 
        messages: list, 
        system_instruction: str, 
        tools: List[Callable]
    ) -> LLMResponse:
        pass


class GeminiProvider(LLMProvider):
    def __init__(self, api_key: str, model: str):
        self.api_key = api_key
        self.model = model
        
        from google import genai
        self.client = genai.Client(api_key=self.api_key, http_options={"timeout": 20000, "retry_options": {"attempts": 1}})

    def _convert_messages(self, messages: list) -> list:
        from google.genai import types
        contents = []
        for msg in messages:
            if msg.role == "user":
                contents.append(types.Content(role="user", parts=[types.Part.from_text(text=msg.content)]))
            elif msg.role == "model":
                parts = []
                if msg.content:
                    parts.append(types.Part.from_text(text=msg.content))
                if getattr(msg, "tool_calls", None):
                    import base64
                    for tc in msg.tool_calls:
                        if "raw_part" in tc and tc["raw_part"]:
                            raw = dict(tc["raw_part"])
                            if raw.get("thought_signature"):
                                raw["thought_signature"] = base64.b64decode(raw["thought_signature"])
                            parts.append(types.Part(**raw))
                        else:
                            parts.append(types.Part.from_function_call(
                                name=tc["name"],
                                args=tc["args"]
                            ))
                contents.append(types.Content(role="model", parts=parts))
            elif msg.role == "tool":
                parts = []
                if getattr(msg, "tool_results", None):
                    for tr in msg.tool_results:
                        part = types.Part.from_function_response(
                            name=tr["name"],
                            response=tr["response"]
                        )
                        if tr.get("id"):
                            part.function_response.id = tr["id"]
                        parts.append(part)
                contents.append(types.Content(role="user", parts=parts))
        return contents

    def _map_errors(self, e: Exception) -> Exception:
        from google.genai import errors
        if isinstance(e, errors.APIError):
            if e.code == 429 or "RESOURCE_EXHAUSTED" in str(e):
                return ProviderRateLimitError(str(e))
            elif e.code in (401, 403) or "API_KEY_INVALID" in str(e):
                return ProviderAuthenticationError(str(e))
            elif e.code in (500, 502, 503, 504):
                return ProviderUnavailableError(str(e))
        return ProviderError(str(e))

    def generate_chat_response(
        self, 
        messages: list, 
        system_instruction: str, 
        tools: List[Callable]
    ) -> LLMResponse:
        from google.genai import types
        try:
            contents = self._convert_messages(messages)
            
            # Using disable=True for automatic function calling so the manual orchestration loop runs.
            config = types.GenerateContentConfig(
                system_instruction=system_instruction,
                tools=tools,
                automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
                temperature=0.0,
            )

            response = self.client.models.generate_content(
                model=self.model,
                contents=contents,
                config=config
            )
            
            tool_calls = []
            if response.candidates and response.candidates[0].content.parts:
                import base64
                for p in response.candidates[0].content.parts:
                    if p.function_call:
                        fc = p.function_call
                        args = fc.args
                        if hasattr(args, "items"):
                            args_dict = dict(args)
                        else:
                            args_dict = args if isinstance(args, dict) else {}
                        
                        raw = p.model_dump()
                        if raw.get("thought_signature"):
                            raw["thought_signature"] = base64.b64encode(raw["thought_signature"]).decode("utf-8")
                            
                        tool_calls.append(ToolCall(
                            id=getattr(fc, "id", None) or fc.name,
                            name=fc.name,
                            arguments=args_dict,
                            raw_part=raw
                        ))

            # Gemini usually populates response.text, but sometimes it's None if it only returns a function call
            text = None
            try:
                text = response.text
            except Exception:
                pass # ValueError is raised by google-genai if no text is present

            return LLMResponse(
                text=text,
                tool_calls=tool_calls,
                finish_reason=str(response.candidates[0].finish_reason) if response.candidates else None
            )
        except Exception as e:
            raise self._map_errors(e)

