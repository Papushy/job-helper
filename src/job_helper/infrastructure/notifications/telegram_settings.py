"""Lectura de `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID` sin red."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass


class TelegramSettingsError(Exception):
    """Una variable de Telegram falta o está en blanco. No incluye su valor."""


@dataclass(frozen=True, slots=True)
class TelegramSettings:
    """Credenciales de Telegram en memoria para el envío HTTPS."""

    bot_token: str
    chat_id: str

    @classmethod
    def optional_from_env(
        cls, environ: Mapping[str, str] | None = None
    ) -> TelegramSettings | None:
        """Devuelve `None` si las dos variables faltan o están en blanco.

        Si solo una tiene valor, lanza `TelegramSettingsError` nombrando la que
        falta.
        """
        env = os.environ if environ is None else environ
        token = env.get("TELEGRAM_BOT_TOKEN", "").strip()
        chat_id = env.get("TELEGRAM_CHAT_ID", "").strip()
        if not token and not chat_id:
            return None
        if not token:
            raise TelegramSettingsError("Falta la variable TELEGRAM_BOT_TOKEN.")
        if not chat_id:
            raise TelegramSettingsError("Falta la variable TELEGRAM_CHAT_ID.")
        return cls(bot_token=token, chat_id=chat_id)
