"""Generación de CV adaptado y cartas con el chat de Ollama en local."""

from __future__ import annotations

import json
from typing import Any, Final, Protocol, runtime_checkable

from ollama import Client
from pydantic import ValidationError

from job_helper.domain.application_artifacts import (
    CanonicalCv,
    GeneratedApplicationBundle,
    HonestyChecklist,
    HonestyHighlight,
)
from job_helper.domain.generate_application import (
    RefetchedOfferDescription,
    SelectedOffer,
)
from job_helper.infrastructure.ai.chat_settings import ChatSettings


class OllamaChatGeneratorError(Exception):
    """Error técnico al generar documentos. No incluye CV ni descripción de oferta."""


_SYSTEM_PROMPT: Final = """\
Eres un asistente de redacción para candidaturas de empleo.

Reglas de honestidad (obligatorias):
- Solo puedes usar información explícita del CV canónico y de la descripción del puesto.
- No inventes experiencias, titulaciones, herramientas, idiomas ni certificaciones.
- Si el puesto exige algo que el CV no menciona, no lo afirmes en los textos.
- El checklist debe enlazar cada punto destacado del puesto con una sección del CV \
canónico usando exactamente uno de los identificadores de sección proporcionados.
- No cites ni inventes datos de contacto de contratación.

Devuelve un único objeto JSON con las claves:
adapted_cv_es, adapted_cv_en, cover_letter_es, cover_letter_en, honesty_checklist.
honesty_checklist tiene highlights: lista de objetos con job_point y \
canonical_section_id.
Los cuatro documentos son Markdown completo y listos para revisión humana.
"""

_GENERATION_SCHEMA: Final[dict[str, Any]] = {
    "type": "object",
    "properties": {
        "adapted_cv_es": {"type": "string"},
        "adapted_cv_en": {"type": "string"},
        "cover_letter_es": {"type": "string"},
        "cover_letter_en": {"type": "string"},
        "honesty_checklist": {
            "type": "object",
            "properties": {
                "highlights": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "job_point": {"type": "string"},
                            "canonical_section_id": {"type": "string"},
                        },
                        "required": ["job_point", "canonical_section_id"],
                    },
                },
            },
            "required": ["highlights"],
        },
    },
    "required": [
        "adapted_cv_es",
        "adapted_cv_en",
        "cover_letter_es",
        "cover_letter_en",
        "honesty_checklist",
    ],
}


@runtime_checkable
class _ChatClient(Protocol):
    def chat(self, **kwargs: Any) -> Any: ...


class OllamaChatGenerator:
    """Satisface `ApplicationDocumentGenerator` con Ollama chat y salida JSON."""

    def __init__(
        self,
        settings: ChatSettings,
        *,
        client: _ChatClient | None = None,
    ) -> None:
        self._settings = settings
        self._client = client if client is not None else Client(host=settings.base_url)

    def generate(
        self,
        *,
        cv: CanonicalCv,
        detail: RefetchedOfferDescription,
        offer: SelectedOffer,
    ) -> GeneratedApplicationBundle:
        user_prompt = _build_user_prompt(cv=cv, detail=detail, offer=offer)
        try:
            response = self._client.chat(
                model=self._settings.chat_model,
                messages=[
                    {"role": "system", "content": _SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                format=_GENERATION_SCHEMA,
                stream=False,
                options={"temperature": self._settings.temperature},
            )
        except Exception as cause:
            raise OllamaChatGeneratorError(
                "No se pudo generar los documentos con Ollama."
            ) from cause

        content = _message_content(response)
        try:
            payload = json.loads(content)
            return _bundle_from_payload(payload, linkedin_id=offer.linkedin_id)
        except (json.JSONDecodeError, ValidationError, KeyError, TypeError) as cause:
            raise OllamaChatGeneratorError(
                "La respuesta de Ollama no tiene el formato esperado."
            ) from cause


def _build_user_prompt(
    *,
    cv: CanonicalCv,
    detail: RefetchedOfferDescription,
    offer: SelectedOffer,
) -> str:
    sections = ", ".join(cv.section_ids) if cv.section_ids else "(sin secciones)"
    return (
        f"Oferta: {offer.title} en {offer.company} (ID {offer.linkedin_id})\n"
        f"Puntuación de encaje: {offer.fit_total}\n\n"
        f"Identificadores de sección del CV canónico: {sections}\n\n"
        f"## CV canónico\n{cv.body}\n\n"
        f"## Descripción del puesto (refetch actual)\n{detail.description}\n"
    )


def _message_content(response: Any) -> str:
    message = getattr(response, "message", None)
    if message is None:
        raise OllamaChatGeneratorError(
            "La respuesta de Ollama no tiene el formato esperado."
        )
    content = getattr(message, "content", None)
    if not isinstance(content, str) or not content.strip():
        raise OllamaChatGeneratorError(
            "La respuesta de Ollama no tiene el formato esperado."
        )
    return content


def _bundle_from_payload(
    payload: Any, *, linkedin_id: str
) -> GeneratedApplicationBundle:
    highlights_raw = payload["honesty_checklist"]["highlights"]
    highlights = tuple(
        HonestyHighlight(
            job_point=str(item["job_point"]),
            canonical_section_id=str(item["canonical_section_id"]),
        )
        for item in highlights_raw
    )
    return GeneratedApplicationBundle(
        linkedin_id=linkedin_id,
        adapted_cv_es=str(payload["adapted_cv_es"]),
        adapted_cv_en=str(payload["adapted_cv_en"]),
        cover_letter_es=str(payload["cover_letter_es"]),
        cover_letter_en=str(payload["cover_letter_en"]),
        honesty_checklist=HonestyChecklist(highlights=highlights),
    )
