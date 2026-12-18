import logging
import math
from collections.abc import Sequence

import httpx
from google import genai
from google.genai import errors, types

from app.core.config import Settings
from app.embeddings.exceptions import (
    EmbeddingAuthenticationError,
    EmbeddingConfigurationError,
    EmbeddingConnectionError,
    EmbeddingInputError,
    EmbeddingProviderError,
    EmbeddingProviderRequestError,
    EmbeddingQuotaExceededError,
    EmbeddingRateLimitError,
    EmbeddingResponseError,
    EmbeddingTimeoutError,
)
from app.embeddings.schemas import EmbeddingResponse

logger = logging.getLogger(__name__)


class GeminiEmbeddingProvider:
    """Asynchronous Google Gemini embedding provider."""

    def __init__(self, config: Settings) -> None:
        model = config.gemini_embedding_model.strip()
        api_key = config.gemini_api_key.strip()

        if not api_key:
            raise EmbeddingAuthenticationError("Gemini API key is not configured.")

        if not model:
            raise EmbeddingConfigurationError("Gemini embedding model cannot be empty.")

        if config.embedding_dimensions <= 0:
            raise EmbeddingConfigurationError(
                "Embedding dimensions must be greater than zero."
            )

        if config.embedding_batch_size <= 0:
            raise EmbeddingConfigurationError(
                "Embedding batch size must be greater than zero."
            )

        self._model = model
        self._dimensions = config.embedding_dimensions
        self._batch_size = config.embedding_batch_size

        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=int(config.embedding_timeout_seconds * 1000),
            ),
        )

    async def embed(
        self,
        texts: Sequence[str],
    ) -> EmbeddingResponse:
        """Generate embeddings while preserving input order."""

        if isinstance(texts, (str, bytes)) or not isinstance(texts, Sequence):
            raise EmbeddingInputError("Embedding input must be a sequence of strings.")

        if not texts:
            raise EmbeddingInputError("At least one text is required for embedding.")

        validated_texts: list[str] = []

        for index, text in enumerate(texts):
            if not isinstance(text, str):
                raise EmbeddingInputError(f"Input at index {index} must be a string.")

            if not text.strip():
                raise EmbeddingInputError(f"Input at index {index} cannot be empty.")

            validated_texts.append(text)

        embeddings: list[tuple[float, ...]] = []

        try:
            for start in range(
                0,
                len(validated_texts),
                self._batch_size,
            ):
                batch = validated_texts[start : start + self._batch_size]

                response = await self._client.aio.models.embed_content(
                    model=self._model,
                    contents=batch,
                    config={
                        "output_dimensionality": self._dimensions,
                    },
                )

                batch_embeddings = getattr(
                    response,
                    "embeddings",
                    None,
                )

                if batch_embeddings is None or len(batch_embeddings) != len(batch):
                    raise EmbeddingResponseError(
                        "Gemini returned an unexpected embedding count."
                    )

                for item in batch_embeddings:
                    values = getattr(item, "values", None)

                    if values is None or len(values) != self._dimensions:
                        raise EmbeddingResponseError(
                            "Gemini returned an invalid embedding dimension."
                        )

                    vector: list[float] = []

                    for value in values:
                        if (
                            isinstance(value, bool)
                            or not isinstance(value, (int, float))
                            or not math.isfinite(value)
                        ):
                            raise EmbeddingResponseError(
                                "Gemini returned an invalid embedding value."
                            )

                        vector.append(float(value))

                    embeddings.append(tuple(vector))

        except errors.APIError as exc:
            self._raise_provider_error(exc)

        except EmbeddingResponseError:
            raise

        except (AttributeError, TypeError, ValueError, OverflowError) as exc:
            raise EmbeddingResponseError(
                "Gemini returned an invalid embedding response."
            ) from exc

        except (httpx.TimeoutException, TimeoutError) as exc:
            raise EmbeddingTimeoutError("Gemini embedding request timed out.") from exc

        except httpx.NetworkError as exc:
            raise EmbeddingConnectionError("Could not connect to Gemini.") from exc

        except ConnectionError as exc:
            raise EmbeddingConnectionError("Could not connect to Gemini.") from exc

        if len(embeddings) != len(validated_texts):
            raise EmbeddingResponseError("Embedding count does not match input count.")

        logger.info(
            "Generated Gemini embeddings: model=%s count=%s dimensions=%s",
            self._model,
            len(embeddings),
            self._dimensions,
        )

        return EmbeddingResponse(
            embeddings=tuple(embeddings),
            model=self._model,
            dimensions=self._dimensions,
            total_tokens=0,
        )

    @staticmethod
    def _raise_provider_error(exc: errors.APIError) -> None:
        """Translate Gemini API errors into application exceptions."""

        status_code = getattr(exc, "code", None)
        error_message = str(exc).lower()

        quota_indicators = (
            "quota",
            "billing",
            "free_tier",
            "free tier",
            "limit: 0",
        )

        if status_code == 429 and any(
            indicator in error_message for indicator in quota_indicators
        ):
            raise EmbeddingQuotaExceededError(
                "Gemini embedding API quota is exhausted."
            ) from exc

        if status_code == 429:
            raise EmbeddingRateLimitError("Gemini API rate limit exceeded.") from exc

        if status_code in (401, 403):
            raise EmbeddingAuthenticationError(
                "Gemini API authentication failed."
            ) from exc

        if status_code == 408:
            raise EmbeddingTimeoutError("Gemini embedding request timed out.") from exc

        if status_code == 400:
            raise EmbeddingProviderRequestError(
                "Gemini rejected the embedding request."
            ) from exc

        raise EmbeddingProviderError(
            f"Gemini embedding request failed with status {status_code}."
        ) from exc

    async def close(self) -> None:
        """Close the asynchronous Gemini client."""

        await self._client.aio.aclose()
