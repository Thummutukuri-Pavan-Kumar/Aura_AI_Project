
from app.core.config import Settings, get_settings
from app.embeddings.base import EmbeddingProvider
from app.embeddings.exceptions import EmbeddingConfigurationError
from app.embeddings.providers.gemini import GeminiEmbeddingProvider
from app.embeddings.providers.openai import OpenAIEmbeddingProvider


def create_embedding_provider(
    config: Settings | None = None,
) -> EmbeddingProvider:
    """Create the configured embedding provider."""

    active_config = config or get_settings()
    provider_name = active_config.embedding_provider.strip().lower()

    if provider_name == "openai":
        return OpenAIEmbeddingProvider(config=active_config)

    if provider_name == "gemini":
        return GeminiEmbeddingProvider(config=active_config)

    raise EmbeddingConfigurationError(
        f"Unsupported embedding provider: {provider_name!r}."
    )
