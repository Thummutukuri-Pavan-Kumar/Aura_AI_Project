
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from fastapi.testclient import TestClient

import app.main as main_module


def _configure_settings(
    monkeypatch,
    *,
    llm_provider="openai",
    embedding_provider="gemini",
    openai_api_key="",
    gemini_api_key="",
):
    monkeypatch.setattr(main_module.settings, "llm_provider", llm_provider)
    monkeypatch.setattr(
        main_module.settings,
        "embedding_provider",
        embedding_provider,
    )
    monkeypatch.setattr(
        main_module.settings,
        "openai_api_key",
        openai_api_key,
    )
    monkeypatch.setattr(
        main_module.settings,
        "gemini_api_key",
        gemini_api_key,
    )


def _create_fake_provider():
    return SimpleNamespace(close=AsyncMock())


def test_embedding_provider_initializes_without_llm_credentials(monkeypatch):
    _configure_settings(
        monkeypatch,
        llm_provider="openai",
        embedding_provider="gemini",
        openai_api_key="",
        gemini_api_key="test-gemini-key",
    )

    llm_factory = Mock()
    embedding_provider = _create_fake_provider()
    embedding_factory = Mock(return_value=embedding_provider)

    monkeypatch.setattr(
        main_module,
        "create_llm_provider",
        llm_factory,
    )
    monkeypatch.setattr(
        main_module,
        "create_embedding_provider",
        embedding_factory,
    )

    app = main_module.create_app(initialize_db=False)

    with TestClient(app):
        assert app.state.llm_provider is None
        assert app.state.embedding_provider is embedding_provider

    llm_factory.assert_not_called()
    embedding_factory.assert_called_once_with(config=main_module.settings)
    embedding_provider.close.assert_awaited_once()


def test_llm_provider_initializes_without_embedding_credentials(monkeypatch):
    _configure_settings(
        monkeypatch,
        llm_provider="openai",
        embedding_provider="gemini",
        openai_api_key="test-openai-key",
        gemini_api_key="",
    )

    llm_provider = _create_fake_provider()
    llm_factory = Mock(return_value=llm_provider)
    embedding_factory = Mock()

    monkeypatch.setattr(
        main_module,
        "create_llm_provider",
        llm_factory,
    )
    monkeypatch.setattr(
        main_module,
        "create_embedding_provider",
        embedding_factory,
    )

    app = main_module.create_app(initialize_db=False)

    with TestClient(app):
        assert app.state.llm_provider is llm_provider
        assert app.state.embedding_provider is None

    llm_factory.assert_called_once_with(config=main_module.settings)
    embedding_factory.assert_not_called()
    llm_provider.close.assert_awaited_once()


def test_embedding_provider_starts_when_llm_initialization_fails(monkeypatch):
    _configure_settings(
        monkeypatch,
        llm_provider="openai",
        embedding_provider="gemini",
        openai_api_key="test-openai-key",
        gemini_api_key="test-gemini-key",
    )

    llm_factory = Mock(side_effect=RuntimeError("LLM initialization failed"))
    embedding_provider = _create_fake_provider()
    embedding_factory = Mock(return_value=embedding_provider)

    monkeypatch.setattr(
        main_module,
        "create_llm_provider",
        llm_factory,
    )
    monkeypatch.setattr(
        main_module,
        "create_embedding_provider",
        embedding_factory,
    )

    app = main_module.create_app(initialize_db=False)

    with TestClient(app):
        assert app.state.llm_provider is None
        assert app.state.embedding_provider is embedding_provider

    llm_factory.assert_called_once_with(config=main_module.settings)
    embedding_factory.assert_called_once_with(config=main_module.settings)
    embedding_provider.close.assert_awaited_once()


def test_providers_remain_unavailable_without_credentials(monkeypatch):
    _configure_settings(
        monkeypatch,
        openai_api_key="",
        gemini_api_key="",
    )

    llm_factory = Mock()
    embedding_factory = Mock()

    monkeypatch.setattr(
        main_module,
        "create_llm_provider",
        llm_factory,
    )
    monkeypatch.setattr(
        main_module,
        "create_embedding_provider",
        embedding_factory,
    )

    app = main_module.create_app(initialize_db=False)

    with TestClient(app):
        assert app.state.llm_provider is None
        assert app.state.embedding_provider is None

    llm_factory.assert_not_called()
    embedding_factory.assert_not_called()


def test_both_providers_are_closed_during_shutdown(monkeypatch):
    _configure_settings(
        monkeypatch,
        openai_api_key="test-openai-key",
        gemini_api_key="test-gemini-key",
    )

    llm_provider = _create_fake_provider()
    embedding_provider = _create_fake_provider()

    monkeypatch.setattr(
        main_module,
        "create_llm_provider",
        Mock(return_value=llm_provider),
    )
    monkeypatch.setattr(
        main_module,
        "create_embedding_provider",
        Mock(return_value=embedding_provider),
    )

    app = main_module.create_app(initialize_db=False)

    with TestClient(app):
        assert app.state.llm_provider is llm_provider
        assert app.state.embedding_provider is embedding_provider

    llm_provider.close.assert_awaited_once()
    embedding_provider.close.assert_awaited_once()

    assert app.state.llm_provider is None
    assert app.state.embedding_provider is None
