
class LLMError(Exception):
    """Base exception for LLM integration errors."""


class LLMConfigurationError(LLMError):
    """Raised when provider configuration is invalid."""


class LLMAuthenticationError(LLMError):
    """Raised when provider authentication fails."""


class LLMQuotaExceededError(LLMError):
    """Raised when the provider's usage quota is exhausted."""


class LLMRateLimitError(LLMError):
    """Raised when provider rate limits are exceeded."""


class LLMTimeoutError(LLMError):
    """Raised when a provider request times out."""


class LLMConnectionError(LLMError):
    """Raised when a provider cannot be reached."""


class LLMProviderRequestError(LLMError):
    """Raised when a provider rejects a generation request."""


class LLMProviderError(LLMError):
    """Raised for other provider-side failures."""


class LLMEmptyResponseError(LLMError):
    """Raised when the provider returns no usable text."""
