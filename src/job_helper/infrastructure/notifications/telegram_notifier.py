"""Notificación de shortlist por la API HTTPS de Telegram (stdlib)."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from job_helper.domain.shortlist import ScoredOffer, Shortlist
from job_helper.infrastructure.notifications.telegram_settings import TelegramSettings

TELEGRAM_LOGGER_NAME = "job_helper.telegram"
TELEGRAM_TIMEOUT_SECONDS = 30.0
_EMPTY_SHORTLIST_MESSAGE = (
    "Hoy no hay ofertas que superen el umbral de encaje en la shortlist."
)


def format_shortlist_message(shortlist: Shortlist) -> str:
    """Arma el cuerpo del mensaje solo con campos de `ScoredOffer`."""
    if not shortlist.offers:
        return _EMPTY_SHORTLIST_MESSAGE
    blocks: list[str] = ["Shortlist de hoy:", ""]
    for index, offer in enumerate(shortlist.offers, start=1):
        blocks.extend(_format_offer_block(index, offer))
        blocks.append("")
    return "\n".join(blocks).rstrip("\n")


def _format_offer_block(index: int, offer: ScoredOffer) -> list[str]:
    lines = [
        f"{index}. {offer.title}",
        f"   Empresa: {offer.company}",
        f"   Modalidad: {offer.modality}",
    ]
    if offer.location is not None:
        lines.append(f"   Ubicación: {offer.location}")
    lines.append(f"   Encaje: {offer.fit.total}")
    lines.append(f"   URL: {offer.url}")
    return lines


class TelegramShortlistNotifier:
    """Satisface `ShortlistNotifier` enviando la shortlist a un chat de Telegram."""

    def __init__(
        self,
        settings: TelegramSettings,
        *,
        url_opener: Callable[..., Any] | None = None,
        logger: logging.Logger | None = None,
    ) -> None:
        self._settings = settings
        self._urlopen = urlopen if url_opener is None else url_opener
        self._logger = (
            logger if logger is not None else logging.getLogger(TELEGRAM_LOGGER_NAME)
        )

    def notify(self, shortlist: Shortlist) -> None:
        """Envía el mensaje; ante fallo registra sin credenciales y no relanza."""
        text = format_shortlist_message(shortlist)
        try:
            _post_send_message(self._settings, text, urlopen=self._urlopen)
        except (
            HTTPError,
            URLError,
            OSError,
            ValueError,
            json.JSONDecodeError,
        ) as error:
            self._logger.warning(
                "No se pudo enviar la shortlist a Telegram (%s).",
                error.__class__.__name__,
            )


def _post_send_message(
    settings: TelegramSettings,
    text: str,
    *,
    urlopen: Callable[..., Any],
) -> None:
    url = f"https://api.telegram.org/bot{settings.bot_token}/sendMessage"
    body = urlencode({"chat_id": settings.chat_id, "text": text}).encode()
    request = Request(
        url,
        data=body,
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    with urlopen(request, timeout=TELEGRAM_TIMEOUT_SECONDS) as response:
        payload = json.loads(response.read())
    if not payload.get("ok"):
        raise ValueError("respuesta no exitosa de Telegram")
