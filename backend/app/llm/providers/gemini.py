import logging
from typing import Any

import httpx
from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from app.core.config import Settings, settings
from app.llm.exceptions import (
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMConnectionError,
    LLMEmptyResponseError,
    LLMProviderError,
    LLMProviderRequestError,
    LLMQuotaExceededError,
    LLMRateLimitError,
    LLMTimeoutError,
)
from app.llm.schemas import LLMRequest, LLMResponse

logger = logging.getLogger(__name__)


class GeminiProvider:
    """Asynchronous Google Gemini implementation of the LLM contract."""

    provider_name = "gemini"

    def __init__(self, config: Settings = settings) -> None:
        if not config.gemini_api_key.strip():
            raise LLMConfigurationError("Gemini API key is not configured.")

        self._model = config.gemini_llm_model
        self._max_output_tokens = config.llm_max_output_tokens

        timeout_milliseconds = int(config.llm_timeout_seconds * 1000)

        self._client = genai.Client(
            api_key=config.gemini_api_key,
            http_options=types.HttpOptions(
                timeout=timeout_milliseconds,
            ),
        )

    @staticmethod
    def _prepare_messages(
        request: LLMRequest,
    ) -> tuple[list[dict[str, Any]], str | None]:
        """Convert normalized messages into Gemini's request format."""

        contents: list[dict[str, Any]] = []
        instructions: list[str] = []

        if request.instructions and request.instructions.strip():
            instructions.append(request.instructions.strip())

        for message in request.messages:
            if message.role in ("system", "developer"):
                instructions.append(message.content)
                continue

            role = "model" if message.role == "assistant" else "user"

            contents.append(
                {
                    "role": role,
                    "parts": [{"text": message.content}],
                }
            )

        system_instruction = "\n\n".join(instructions) if instructions else None

        return contents, system_instruction

    @staticmethod
    def _extract_error_text(value: Any) -> str:
        """Extract searchable text from structured SDK error details."""

        parts: list[str] = []

        def visit(item: Any) -> None:
            if isinstance(item, dict):
                for key, nested_value in item.items():
                    parts.append(str(key).lower())
                    visit(nested_value)
            elif isinstance(item, (list, tuple)):
                for nested_item in item:
                    visit(nested_item)
            elif item is not None:
                parts.append(str(item).lower())

        visit(value)
        return " ".join(parts)

    @classmethod
    def _is_permanent_quota_error(
        cls,
        exception: genai_errors.APIError,
    ) -> bool:
        """Identify exhausted quotas without misclassifying rate limits."""

        error_text = cls._extract_error_text(
            {
                "message": getattr(exception, "message", ""),
                "details": getattr(exception, "details", None),
                "status": getattr(exception, "status", ""),
            }
        )

        permanent_quota_signals = (
            "insufficient_quota",
            "billing",
            "free_tier",
            "free tier",
            "exceeded your current quota",
            "quota exceeded",
            "quota has been exceeded",
            "quota has been exhausted",
            "current quota has been exhausted",
            "check your plan",
            "limit: 0",
            "limit is 0",
        )

        return any(signal in error_text for signal in permanent_quota_signals)

    @classmethod
    def _map_api_error(
        cls,
        exception: genai_errors.APIError,
    ) -> Exception:
        """Translate Gemini API errors into application exceptions."""

        status_code = getattr(exception, "code", None)

        if status_code in (401, 403):
            logger.error(
                "Gemini authentication or authorization failed: status_code=%s",
                status_code,
            )
            return LLMAuthenticationError("The LLM provider authentication failed.")

        if status_code == 429:
            if cls._is_permanent_quota_error(exception):
                logger.error(
                    "Gemini usage quota exhausted: status_code=%s",
                    status_code,
                )
                return LLMQuotaExceededError(
                    "The LLM provider usage quota has been exhausted."
                )

            logger.warning("Gemini temporary rate limit encountered.")
            return LLMRateLimitError("The LLM provider rate limit was exceeded.")

        if status_code in (408, 504):
            logger.warning("Gemini request timed out.")
            return LLMTimeoutError("The LLM provider request timed out.")

        if status_code == 400:
            logger.warning("Gemini rejected the generation request.")
            return LLMProviderRequestError("The LLM provider rejected the request.")

        logger.error(
            "Gemini returned an API error: status_code=%s",
            status_code,
        )
        return LLMProviderError("The LLM provider encountered an API error.")

    async def generate(self, request: LLMRequest) -> LLMResponse:
        """Generate text using Gemini's asynchronous API."""

        contents, system_instruction = self._prepare_messages(request)

        if not contents:
            raise LLMProviderRequestError(
                "The generation request must contain a user or assistant message."
            )

        max_output_tokens = request.max_output_tokens or self._max_output_tokens

        generation_config: dict[str, Any] = {
            "max_output_tokens": max_output_tokens,
        }

        if system_instruction:
            generation_config["system_instruction"] = system_instruction

        try:
            response = await self._client.aio.models.generate_content(
                model=self._model,
                contents=contents,
                config=generation_config,
            )

        except genai_errors.APIError as exc:
            application_error = self._map_api_error(exc)
            raise application_error from exc

        except (httpx.TimeoutException, TimeoutError) as exc:
            logger.warning("Gemini request timed out.")
            raise LLMTimeoutError("The LLM provider request timed out.") from exc

        except httpx.NetworkError as exc:
            logger.warning("Gemini connection failed.")
            raise LLMConnectionError("Unable to connect to the LLM provider.") from exc

        except Exception as exc:
            exception_name = type(exc).__name__.lower()

            if "timeout" in exception_name:
                logger.warning("Gemini request timed out.")
                raise LLMTimeoutError("The LLM provider request timed out.") from exc

            if any(
                keyword in exception_name
                for keyword in (
                    "connect",
                    "network",
                    "transport",
                )
            ):
                logger.warning("Gemini connection failed.")
                raise LLMConnectionError(
                    "Unable to connect to the LLM provider."
                ) from exc

            logger.exception("Unexpected Gemini generation failure.")
            raise LLMProviderError(
                "The LLM provider encountered an unexpected error."
            ) from exc

        try:
            content = (response.text or "").strip()
        except (ValueError, AttributeError, TypeError):
            content = ""

        if not content:
            raise LLMEmptyResponseError("The LLM provider returned no usable text.")

        usage = getattr(response, "usage_metadata", None)

        return LLMResponse(
            content=content,
            provider=self.provider_name,
            model=(getattr(response, "model_version", None) or self._model),
            response_id=(getattr(response, "response_id", None) or "unavailable"),
            input_tokens=(
                getattr(usage, "prompt_token_count", None) if usage else None
            ),
            output_tokens=(
                getattr(usage, "candidates_token_count", None) if usage else None
            ),
        )

    async def close(self) -> None:
        """Close the asynchronous Gemini client."""

        await self._client.aio.aclose()
