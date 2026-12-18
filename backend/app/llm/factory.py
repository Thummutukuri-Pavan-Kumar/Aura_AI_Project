
from app.core.config import Settings, get_settings
from app.llm.base import LLMProvider
from app.llm.exceptions import LLMConfigurationError
from app.llm.providers.gemini import GeminiProvider
from app.llm.providers.openai import OpenAIProvider


def create_llm_provider(
    config: Settings | None = None,
) -> LLMProvider:
    """Create the configured LLM provider."""

    active_config = config or get_settings()
    provider_name = active_config.llm_provider.strip().lower()

    if provider_name == "openai":
        return OpenAIProvider(config=active_config)

    if provider_name == "gemini":
        return GeminiProvider(config=active_config)

    raise LLMConfigurationError(
        f"Unsupported LLM provider: {provider_name!r}."
    )
