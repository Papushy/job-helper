"""Validación de variables de Telegram sin red."""

from __future__ import annotations

import pytest

from job_helper.infrastructure.notifications.telegram_settings import (
    TelegramSettings,
    TelegramSettingsError,
)

FAKE_TOKEN = "token-ficticio-solo-tests"
FAKE_CHAT_ID = "987654321"


@pytest.mark.parametrize(
    "env",
    [
        {},
        {"TELEGRAM_BOT_TOKEN": "", "TELEGRAM_CHAT_ID": ""},
        {"TELEGRAM_BOT_TOKEN": "  ", "TELEGRAM_CHAT_ID": "   "},
    ],
)
def test_optional_from_env_sin_variables_devuelve_none(env: dict[str, str]) -> None:
    assert TelegramSettings.optional_from_env(env) is None


def test_optional_from_env_con_ambas_devuelve_ajustes() -> None:
    env = {"TELEGRAM_BOT_TOKEN": FAKE_TOKEN, "TELEGRAM_CHAT_ID": FAKE_CHAT_ID}
    settings = TelegramSettings.optional_from_env(env)
    assert settings == TelegramSettings(bot_token=FAKE_TOKEN, chat_id=FAKE_CHAT_ID)


@pytest.mark.parametrize(
    ("env", "missing"),
    [
        ({"TELEGRAM_BOT_TOKEN": FAKE_TOKEN}, "TELEGRAM_CHAT_ID"),
        ({"TELEGRAM_CHAT_ID": FAKE_CHAT_ID}, "TELEGRAM_BOT_TOKEN"),
        (
            {"TELEGRAM_BOT_TOKEN": FAKE_TOKEN, "TELEGRAM_CHAT_ID": "  "},
            "TELEGRAM_CHAT_ID",
        ),
        (
            {"TELEGRAM_BOT_TOKEN": "  ", "TELEGRAM_CHAT_ID": FAKE_CHAT_ID},
            "TELEGRAM_BOT_TOKEN",
        ),
    ],
)
def test_partial_env_names_missing_variable(env: dict[str, str], missing: str) -> None:
    with pytest.raises(TelegramSettingsError, match=missing):
        TelegramSettings.optional_from_env(env)
