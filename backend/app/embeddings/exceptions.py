
class EmbeddingError(Exception):
    """Base exception for embedding integration errors."""


class EmbeddingConfigurationError(EmbeddingError):
    """Raised when embedding provider configuration is invalid."""


class EmbeddingInputError(EmbeddingError):
    """Raised when embedding input is invalid."""


class EmbeddingAuthenticationError(EmbeddingError):
    """Raised when embedding provider authentication fails."""


class EmbeddingQuotaExceededError(EmbeddingError):
    """Raised when the provider's available API quota is exhausted."""


class EmbeddingRateLimitError(EmbeddingError):
    """Raised when embedding provider rate limits are temporarily exceeded."""


class EmbeddingTimeoutError(EmbeddingError):
    """Raised when an embedding request times out."""


class EmbeddingConnectionError(EmbeddingError):
    """Raised when the embedding provider cannot be reached."""


class EmbeddingProviderRequestError(EmbeddingError):
    """Raised when the provider rejects an embedding request."""


class EmbeddingProviderError(EmbeddingError):
    """Raised for other embedding provider failures."""


class EmbeddingResponseError(EmbeddingError):
    """Raised when the provider returns invalid embedding data."""
