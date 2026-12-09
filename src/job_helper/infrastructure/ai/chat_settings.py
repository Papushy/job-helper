"""Lectura de `OLLAMA_BASE_URL` y `OLLAMA_CHAT_MODEL` para redacción con chat."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from urllib.parse import urlparse


class ChatSettingsError(Exception):
    """Una variable de Ollama chat falta o no es válida. No incluye su valor."""


_DEFAULT_TEMPERATURE = 0.2


@dataclass(frozen=True, slots=True)
class ChatSettings:
    """Ajustes del cliente de chat Ollama para generar candidaturas."""

    base_url: str
    chat_model: str
    temperature: float = _DEFAULT_TEMPERATURE

    def __post_init__(self) -> None:
        if not _is_http_url(self.base_url):
            raise ChatSettingsError(
                "OLLAMA_BASE_URL no es una URL http o https válida."
            )
        if not self.chat_model.strip():
            raise ChatSettingsError("Falta la variable OLLAMA_CHAT_MODEL.")
        if self.temperature < 0 or self.temperature > 2:
            raise ChatSettingsError(
                "OLLAMA_CHAT_TEMPERATURE no es un valor válido entre 0 y 2."
            )

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> ChatSettings:
        """Exige `OLLAMA_BASE_URL` y `OLLAMA_CHAT_MODEL`; sin modelo por defecto."""
        env = os.environ if environ is None else environ
        base_url = _required(env, "OLLAMA_BASE_URL")
        chat_model = _required(env, "OLLAMA_CHAT_MODEL")
        raw_temp = env.get("OLLAMA_CHAT_TEMPERATURE", "").strip()
        if not raw_temp:
            temperature = _DEFAULT_TEMPERATURE
        else:
            try:
                temperature = float(raw_temp)
            except ValueError as cause:
                raise ChatSettingsError(
                    "OLLAMA_CHAT_TEMPERATURE no es un valor válido entre 0 y 2."
                ) from cause
        return cls(base_url=base_url, chat_model=chat_model, temperature=temperature)


def _required(env: Mapping[str, str], name: str) -> str:
    value = env.get(name, "").strip()
    if not value:
        raise ChatSettingsError(f"Falta la variable {name}.")
    return value


def _is_http_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.hostname)
