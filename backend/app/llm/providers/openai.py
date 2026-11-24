
import logging
from typing import Any

from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AsyncOpenAI,
    AuthenticationError,
    BadRequestError,
    RateLimitError,
)

from app.core.config import Settings, settings
from app.llm.exceptions import (
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMConnectionError,
    LLMEmptyResponseError,
    LLMProviderError,
    LLMProviderRequestError,
    LLMRateLimitError,
    LLMTimeoutError,
)
from app.llm.schemas import LLMRequest, LLMResponse

logger = logging.getLogger(__name__)


class OpenAIProvider:
    """Asynchronous OpenAI implementation of the LLM provider contract."""

    provider_name = "openai"

    def __init__(self, config: Settings = settings) -> None:
        if not config.openai_api_key.strip():
            raise LLMConfigurationError(
                "OpenAI API key is not configured."
            )

        self._model = config.openai_model
        self._max_output_tokens = config.llm_max_output_tokens

        self._client = AsyncOpenAI(
            api_key=config.openai_api_key,
            timeout=config.llm_timeout_seconds,
            max_retries=2,
        )

    async def generate(self, request: LLMRequest) -> LLMResponse:
        """Generate text using the OpenAI Responses API."""

        input_messages: list[dict[str, str]] = [
            {
                "role": message.role,
                "content": message.content,
            }
            for message in request.messages
        ]

        max_output_tokens = (
            request.max_output_tokens or self._max_output_tokens
        )

        request_arguments: dict[str, Any] = {
            "model": self._model,
            "input": input_messages,
            "max_output_tokens": max_output_tokens,
        }

        if request.instructions:
            request_arguments["instructions"] = request.instructions

        try:
            response = await self._client.responses.create(
                **request_arguments
            )

        except AuthenticationError as exc:
            logger.error("OpenAI authentication failed.")
            raise LLMAuthenticationError(
                "The LLM provider authentication failed."
            ) from exc

        except RateLimitError as exc:
            logger.warning("OpenAI rate limit exceeded.")
            raise LLMRateLimitError(
                "The LLM provider rate limit was exceeded."
            ) from exc

        except APITimeoutError as exc:
            logger.warning("OpenAI request timed out.")
            raise LLMTimeoutError(
                "The LLM provider request timed out."
            ) from exc

        except APIConnectionError as exc:
            logger.warning("OpenAI connection failed.")
            raise LLMConnectionError(
                "Unable to connect to the LLM provider."
            ) from exc

        except BadRequestError as exc:
            logger.warning("OpenAI rejected the generation request.")
            raise LLMProviderRequestError(
                "The LLM provider rejected the request."
            ) from exc

        except APIStatusError as exc:
            logger.error(
                "OpenAI returned an API error: status_code=%s",
                exc.status_code,
            )
            raise LLMProviderError(
                "The LLM provider encountered an API error."
            ) from exc

        content = response.output_text.strip()

        if not content:
            raise LLMEmptyResponseError(
                "The LLM provider returned no usable text."
            )

        usage = response.usage

        return LLMResponse(
            content=content,
            provider=self.provider_name,
            model=response.model,
            response_id=response.id,
            input_tokens=usage.input_tokens if usage else None,
            output_tokens=usage.output_tokens if usage else None,
        )

    async def close(self) -> None:
        """Close the asynchronous OpenAI client."""

        await self._client.close()
