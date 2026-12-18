
import logging
import math
from collections.abc import Sequence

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
from app.embeddings.exceptions import (
    EmbeddingAuthenticationError,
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

def _is_quota_exceeded(error: RateLimitError) -> bool:
    """Identify permanent OpenAI quota exhaustion."""

    error_body = getattr(error, "body", None)

    if not isinstance(error_body, dict):
        error_body = {}

    nested_error = error_body.get("error")

    if not isinstance(nested_error, dict):
        nested_error = {}

    error_codes = {
        getattr(error, "code", None),
        error_body.get("code"),
        error_body.get("type"),
        nested_error.get("code"),
        nested_error.get("type"),
    }

    return any(
        isinstance(code, str)
        and code.strip().lower() in {
            "insufficient_quota",
            "billing_hard_limit_reached",
        }
        for code in error_codes
    )
class OpenAIEmbeddingProvider:
    """Generate text embeddings using the OpenAI Embeddings API."""

    def __init__(self, config: Settings = settings) -> None:
        api_key = config.openai_api_key.strip()
        model = config.embedding_model.strip()

        if not api_key:
            raise EmbeddingAuthenticationError(
                "OpenAI API key is not configured."
            )

        if not model:
            raise EmbeddingInputError(
                "Embedding model configuration cannot be empty."
            )

        if config.embedding_dimensions <= 0:
            raise EmbeddingInputError(
                "Embedding dimensions must be greater than zero."
            )

        if config.embedding_batch_size <= 0:
            raise EmbeddingInputError(
                "Embedding batch size must be greater than zero."
            )

        self._model = model
        self._dimensions = config.embedding_dimensions
        self._batch_size = config.embedding_batch_size

        self._client = AsyncOpenAI(
            api_key=api_key,
            timeout=config.embedding_timeout_seconds,
            max_retries=2,
        )

    async def embed(
        self,
        texts: Sequence[str],
    ) -> EmbeddingResponse:
        """Generate embeddings while preserving the input order."""

        if isinstance(texts, (str, bytes)) or not isinstance(
            texts, Sequence
        ):
            raise EmbeddingInputError(
                "Embedding input must be a sequence of text strings."
            )

        if not texts:
            raise EmbeddingInputError(
                "At least one text is required for embedding."
            )

        validated_texts: list[str] = []

        for index, text in enumerate(texts):
            if not isinstance(text, str):
                raise EmbeddingInputError(
                    f"Input at index {index} must be a string."
                )

            if not text.strip():
                raise EmbeddingInputError(
                    f"Input at index {index} cannot be empty."
                )

            validated_texts.append(text)

        all_embeddings: list[tuple[float, ...]] = []
        total_tokens = 0
        returned_model: str | None = None

        total_batches = math.ceil(
            len(validated_texts) / self._batch_size
        )

        for batch_number, start in enumerate(
            range(0, len(validated_texts), self._batch_size),
            start=1,
        ):
            batch = validated_texts[
                start : start + self._batch_size
            ]

            try:
                response = await self._client.embeddings.create(
                    model=self._model,
                    input=batch,
                    dimensions=self._dimensions,
                )

            except AuthenticationError as exc:
                logger.exception("OpenAI embedding authentication failed.")
                raise EmbeddingAuthenticationError(
                    "OpenAI embedding authentication failed."
                ) from exc

            except RateLimitError as exc:
                if _is_quota_exceeded(exc):
                    logger.error(
                        "OpenAI embedding quota exhausted."
                    )
                    raise EmbeddingQuotaExceededError(
                        "OpenAI embedding API quota is exhausted."
                    ) from exc

                logger.warning(
                    "OpenAI embedding rate limit exceeded."
                )
                raise EmbeddingRateLimitError(
                    "OpenAI embedding rate limit exceeded."
                ) from exc

            except APITimeoutError as exc:
                logger.warning("OpenAI embedding request timed out.")
                raise EmbeddingTimeoutError(
                    "OpenAI embedding request timed out."
                ) from exc

            except APIConnectionError as exc:
                logger.warning("OpenAI embedding connection failed.")
                raise EmbeddingConnectionError(
                    "Unable to connect to the OpenAI embedding service."
                ) from exc

            except BadRequestError as exc:
                logger.warning("OpenAI rejected the embedding request.")
                raise EmbeddingProviderRequestError(
                    "OpenAI rejected the embedding request."
                ) from exc

            except APIStatusError as exc:
                logger.exception(
                    "OpenAI embedding API returned status %s.",
                    exc.status_code,
                )
                raise EmbeddingProviderError(
                    "OpenAI embedding service returned an API error."
                ) from exc

            batch_embeddings: list[
                tuple[float, ...] | None
            ] = [None] * len(batch)

            try:
                for item in response.data:
                    item_index = item.index

                    if (
                        not isinstance(item_index, int)
                        or isinstance(item_index, bool)
                        or not 0 <= item_index < len(batch)
                    ):
                        raise EmbeddingResponseError(
                            "Embedding response contains an invalid index."
                        )

                    if batch_embeddings[item_index] is not None:
                        raise EmbeddingResponseError(
                            "Embedding response contains a duplicate index."
                        )

                    vector: list[float] = []

                    for value in item.embedding:
                        if (
                            isinstance(value, bool)
                            or not isinstance(value, (int, float))
                            or not math.isfinite(value)
                        ):
                            raise EmbeddingResponseError(
                                "Embedding response contains an invalid "
                                "vector value."
                            )

                        vector.append(float(value))

                    if len(vector) != self._dimensions:
                        raise EmbeddingResponseError(
                            "Embedding vector dimensions do not match "
                            "the configured dimensions."
                        )

                    batch_embeddings[item_index] = tuple(vector)

                if any(
                    embedding is None
                    for embedding in batch_embeddings
                ):
                    raise EmbeddingResponseError(
                        "Embedding response is missing one or more vectors."
                    )

                batch_model = response.model or self._model

                if returned_model is None:
                    returned_model = batch_model
                elif returned_model != batch_model:
                    raise EmbeddingResponseError(
                        "Embedding model changed between batches."
                    )

                usage = getattr(response, "usage", None)
                batch_tokens = getattr(
                    usage,
                    "total_tokens",
                    0,
                )

                if (
                    not isinstance(batch_tokens, int)
                    or isinstance(batch_tokens, bool)
                    or batch_tokens < 0
                ):
                    raise EmbeddingResponseError(
                        "Embedding response contains invalid token usage."
                    )

            except EmbeddingResponseError:
                raise

            except (AttributeError, TypeError, ValueError) as exc:
                raise EmbeddingResponseError(
                    "OpenAI returned an invalid embedding response."
                ) from exc

            all_embeddings.extend(
                embedding
                for embedding in batch_embeddings
                if embedding is not None
            )

            total_tokens += batch_tokens

            logger.info(
                "Embedding batch completed: batch=%s/%s, "
                "texts=%s, model=%s, tokens=%s.",
                batch_number,
                total_batches,
                len(batch),
                batch_model,
                batch_tokens,
            )

        if len(all_embeddings) != len(validated_texts):
            raise EmbeddingResponseError(
                "Embedding response count does not match input count."
            )

        logger.info(
            "Embedding generation completed: texts=%s, "
            "batches=%s, dimensions=%s, total_tokens=%s.",
            len(validated_texts),
            total_batches,
            self._dimensions,
            total_tokens,
        )

        return EmbeddingResponse(
            embeddings=tuple(all_embeddings),
            model=returned_model or self._model,
            dimensions=self._dimensions,
            total_tokens=total_tokens,
        )

    async def close(self) -> None:
        """Release the underlying OpenAI client resources."""

        await self._client.close()
