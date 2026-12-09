"""Formato y envío de shortlist a Telegram con red sustituida."""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import parse_qs

import pytest

from job_helper.domain.fit_score import FitScore
from job_helper.domain.modality import Modality
from job_helper.domain.shortlist import ScoredOffer, Shortlist
from job_helper.infrastructure.notifications.telegram_notifier import (
    TELEGRAM_LOGGER_NAME,
    TelegramShortlistNotifier,
    format_shortlist_message,
)
from job_helper.infrastructure.notifications.telegram_settings import TelegramSettings

FAKE_TOKEN = "0123456789:ABCDEF_fake_bot_token_for_tests"
FAKE_CHAT_ID = "-1001234567890"


def _fit(total: int) -> FitScore:
    return FitScore(
        stack_fit=total,
        seniority=total,
        modality_and_location=total,
        salary=total,
        company_trust=total,
        company_size=total,
        total=total,
    )


def _offer(
    linkedin_id: str,
    *,
    location: str | None = "Madrid",
    modality: Modality = Modality.HYBRID,
) -> ScoredOffer:
    return ScoredOffer(
        linkedin_id=linkedin_id,
        title=f"Título {linkedin_id}",
        company="Ejemplo Software S.L.",
        modality=modality,
        url=f"https://www.linkedin.com/jobs/view/{linkedin_id}",
        location=location,
        company_trust_signals=(),
        company_size=None,
        fit=_fit(82),
    )


def test_message_lists_each_offer_fields() -> None:
    shortlist = Shortlist(
        offers=(
            _offer("uno", location="Barcelona", modality=Modality.REMOTE),
            _offer("dos", location=None, modality=Modality.ONSITE),
        )
    )
    text = format_shortlist_message(shortlist)

    assert "1. Título uno" in text
    assert "Ejemplo Software S.L." in text
    assert "Modalidad: remote" in text
    assert "Ubicación: Barcelona" in text
    assert "Encaje: 82" in text
    assert "https://www.linkedin.com/jobs/view/uno" in text
    assert "2. Título dos" in text
    assert "Modalidad: onsite" in text
    second_block = text.split("2. Título dos", 1)[1].split("Encaje:", 1)[0]
    assert "Ubicación" not in second_block
    assert "hiring_contact" not in text
    assert "contacto" not in text.lower()


def test_empty_shortlist_message() -> None:
    text = format_shortlist_message(Shortlist(offers=()))
    assert "umbral" in text.lower()
    assert format_shortlist_message(Shortlist(offers=())) == text


class _ResponseDouble:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def __enter__(self) -> _ResponseDouble:
        return self

    def __exit__(self, *args: object) -> None:
        del args

    def read(self) -> bytes:
        return self._body


def test_notify_posts_message_body(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    def fake_urlopen(request: Any, timeout: float) -> _ResponseDouble:
        captured["url"] = request.full_url
        captured["timeout"] = timeout
        captured["body"] = request.data.decode()
        return _ResponseDouble(json.dumps({"ok": True}).encode())

    settings = TelegramSettings(bot_token=FAKE_TOKEN, chat_id=FAKE_CHAT_ID)
    shortlist = Shortlist(offers=(_offer("envio"),))
    notifier = TelegramShortlistNotifier(settings, url_opener=fake_urlopen)

    notifier.notify(shortlist)

    assert FAKE_TOKEN in captured["url"]
    assert captured["timeout"] > 0
    form = parse_qs(captured["body"])
    assert form["chat_id"] == [FAKE_CHAT_ID]
    sent_text = form["text"][0]
    assert "Título envio" in sent_text
    assert FAKE_TOKEN not in sent_text
    assert FAKE_CHAT_ID not in sent_text


def test_network_failure_logs_without_secrets(caplog: pytest.LogCaptureFixture) -> None:
    def refused(request: Any, timeout: float) -> None:
        del request, timeout
        raise ConnectionRefusedError("refused")

    settings = TelegramSettings(bot_token=FAKE_TOKEN, chat_id=FAKE_CHAT_ID)
    notifier = TelegramShortlistNotifier(settings, url_opener=refused)
    shortlist = Shortlist(offers=(_offer("fallo"),))

    with caplog.at_level("WARNING", logger=TELEGRAM_LOGGER_NAME):
        notifier.notify(shortlist)

    assert len(caplog.records) == 1
    message = caplog.records[0].getMessage()
    for fragment in (FAKE_TOKEN, FAKE_CHAT_ID, "refused"):
        assert fragment not in message
    assert "Telegram" in message


def test_api_error_response_logs_without_secrets(
    caplog: pytest.LogCaptureFixture,
) -> None:
    def ok_false(request: Any, timeout: float) -> _ResponseDouble:
        del request, timeout
        return _ResponseDouble(json.dumps({"ok": False, "description": "Bad Request"}))

    settings = TelegramSettings(bot_token=FAKE_TOKEN, chat_id=FAKE_CHAT_ID)
    notifier = TelegramShortlistNotifier(settings, url_opener=ok_false)

    with caplog.at_level("WARNING", logger=TELEGRAM_LOGGER_NAME):
        notifier.notify(Shortlist(offers=(_offer("api"),)))

    assert caplog.records
    combined = " ".join(record.getMessage() for record in caplog.records)
    assert FAKE_TOKEN not in combined
    assert FAKE_CHAT_ID not in combined
