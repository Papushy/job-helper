"""Generación con Ollama chat: prompts y parseo de la respuesta."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

import pytest

from job_helper.domain.application_artifacts import CanonicalCv
from job_helper.domain.generate_application import (
    RefetchedOfferDescription,
    SelectedOffer,
)
from job_helper.infrastructure.ai.chat_settings import ChatSettings
from job_helper.infrastructure.ai.ollama_chat_generator import (
    _SYSTEM_PROMPT,
    OllamaChatGenerator,
    OllamaChatGeneratorError,
)

FAKE_BASE = "http://127.0.0.1:11434"


@dataclass
class _FakeMessage:
    content: str


@dataclass
class _FakeChatResponse:
    message: _FakeMessage


class _RecordingClient:
    def __init__(self, content: str) -> None:
        self.calls: list[dict[str, Any]] = []
        self._content = content

    def chat(self, **kwargs: Any) -> _FakeChatResponse:
        self.calls.append(kwargs)
        return _FakeChatResponse(message=_FakeMessage(content=self._content))


def _settings() -> ChatSettings:
    return ChatSettings(base_url=FAKE_BASE, chat_model="llama3.2")


def _cv() -> CanonicalCv:
    return CanonicalCv(
        body="# Titular\n\n## Experiencia\nPython ficticio.",
        section_ids=("titular", "experiencia"),
    )


def _offer() -> SelectedOffer:
    return SelectedOffer(
        linkedin_id="999",
        title="Dev ficticio",
        company="Empresa Ficticia",
        url="https://www.linkedin.com/jobs/view/999",
        fit_total=80,
        position=1,
    )


def _detail() -> RefetchedOfferDescription:
    return RefetchedOfferDescription(
        linkedin_id="999",
        title="Dev ficticio",
        company="Empresa Ficticia",
        url="https://www.linkedin.com/jobs/view/999",
        description="Se busca experiencia en Python.",
    )


def _payload() -> dict[str, Any]:
    return {
        "adapted_cv_es": "CV ES ficticio.",
        "adapted_cv_en": "CV EN fictitious.",
        "cover_letter_es": "Carta ES ficticia.",
        "cover_letter_en": "Cover EN fictitious.",
        "honesty_checklist": {
            "highlights": [
                {
                    "job_point": "Python",
                    "canonical_section_id": "experiencia",
                }
            ]
        },
    }


def test_prompt_includes_honesty_rules() -> None:
    assert "No inventes" in _SYSTEM_PROMPT
    assert "CV canónico" in _SYSTEM_PROMPT


def test_generate_sends_honesty_prompt_and_parses_bundle() -> None:
    client = _RecordingClient(json.dumps(_payload()))
    generator = OllamaChatGenerator(_settings(), client=client)

    bundle = generator.generate(cv=_cv(), detail=_detail(), offer=_offer())

    assert bundle.linkedin_id == "999"
    assert bundle.adapted_cv_es.startswith("CV ES")
    assert client.calls[0]["model"] == "llama3.2"
    assert client.calls[0]["format"] is not None
    messages = client.calls[0]["messages"]
    assert messages[0]["content"] == _SYSTEM_PROMPT
    user_text = messages[1]["content"]
    assert "Descripción del puesto" in user_text
    assert "Python ficticio" in user_text
    assert "hiring" not in user_text.lower()


def test_generate_raises_on_invalid_json() -> None:
    client = _RecordingClient("not-json")
    generator = OllamaChatGenerator(_settings(), client=client)

    with pytest.raises(OllamaChatGeneratorError):
        generator.generate(cv=_cv(), detail=_detail(), offer=_offer())
