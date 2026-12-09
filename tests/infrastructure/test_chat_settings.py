"""Lectura de ajustes de Ollama chat."""

from __future__ import annotations

import pytest

from job_helper.infrastructure.ai.chat_settings import ChatSettings, ChatSettingsError

FAKE_BASE = "http://127.0.0.1:11434"


def test_from_env_requires_chat_model() -> None:
    with pytest.raises(ChatSettingsError) as caught:
        ChatSettings.from_env({"OLLAMA_BASE_URL": FAKE_BASE})

    assert "OLLAMA_CHAT_MODEL" in str(caught.value)


def test_from_env_rejects_invalid_base_url() -> None:
    with pytest.raises(ChatSettingsError) as caught:
        ChatSettings.from_env(
            {"OLLAMA_BASE_URL": "ftp://x", "OLLAMA_CHAT_MODEL": "llama3.2"}
        )

    assert "OLLAMA_BASE_URL" in str(caught.value)


def test_from_env_loads_model_and_temperature() -> None:
    settings = ChatSettings.from_env(
        {
            "OLLAMA_BASE_URL": FAKE_BASE,
            "OLLAMA_CHAT_MODEL": "llama3.2",
            "OLLAMA_CHAT_TEMPERATURE": "0.5",
        }
    )

    assert settings.chat_model == "llama3.2"
    assert settings.temperature == 0.5
