
from app.core.config import Settings, get_settings
from app.embeddings.base import EmbeddingProvider
from app.embeddings.providers.openai import OpenAIEmbeddingProvider


def create_embedding_provider(
    config: Settings | None = None,
) -> EmbeddingProvider:
    """Create the configured embedding provider."""

    active_config = config or get_settings()

    return OpenAIEmbeddingProvider(config=active_config)
