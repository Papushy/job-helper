"""Catálogo de errores de dominio y fábrica única."""

from __future__ import annotations

from enum import StrEnum
from typing import Never

from pydantic import BaseModel, ConfigDict


class Kind(StrEnum):
    VALIDATION = "VALIDATION"
    NOT_FOUND = "NOT_FOUND"
    CONFLICT = "CONFLICT"


class ReasonSpec(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Kind
    message: str


REASONS: dict[str, ReasonSpec] = {
    "weights_sum": ReasonSpec(
        kind=Kind.VALIDATION,
        message="Los pesos de la rúbrica no suman 100.",
    ),
    "no_roles": ReasonSpec(
        kind=Kind.VALIDATION,
        message="La búsqueda no tiene roles.",
    ),
    "unknown_location": ReasonSpec(
        kind=Kind.VALIDATION,
        message="La ubicación no tiene un identificador verificado.",
    ),
    "several_locations": ReasonSpec(
        kind=Kind.VALIDATION,
        message=(
            "Una búsqueda admite una sola ubicación; sepárala en búsquedas distintas."
        ),
    ),
    "geo_mismatch": ReasonSpec(
        kind=Kind.VALIDATION,
        message="La ubicación elegida no coincide con su identificador verificado.",
    ),
    "invalid_posted_within": ReasonSpec(
        kind=Kind.VALIDATION,
        message="La antigüedad de la publicación no es un valor válido.",
    ),
    "shortlist_missing": ReasonSpec(
        kind=Kind.NOT_FOUND,
        message="No hay una instantánea guardada de la shortlist.",
    ),
    "shortlist_empty": ReasonSpec(
        kind=Kind.NOT_FOUND,
        message="La instantánea de la shortlist no tiene ofertas.",
    ),
    "selection_invalid": ReasonSpec(
        kind=Kind.VALIDATION,
        message="La selección de ofertas no es válida.",
    ),
    "canonical_cv_missing": ReasonSpec(
        kind=Kind.NOT_FOUND,
        message="No se encontró el CV canónico.",
    ),
    "canonical_cv_empty": ReasonSpec(
        kind=Kind.VALIDATION,
        message="El CV canónico está vacío.",
    ),
    "checklist_unknown_section": ReasonSpec(
        kind=Kind.VALIDATION,
        message="El checklist referencia una sección ausente del CV canónico.",
    ),
}


class DomainError(Exception):
    def __init__(
        self,
        *,
        kind: Kind,
        code: str,
        message: str,
        entity: str,
        field: str,
        cause: BaseException | None = None,
    ) -> None:
        super().__init__(message)
        self.kind = kind
        self.code = code
        self.message = message
        self.entity = entity
        self.field = field
        self.cause = cause
        if cause is not None:
            self.__cause__ = cause

    def __str__(self) -> str:
        return self.message


def domain_error(
    label: str,
    reason: str,
    cause: BaseException | None = None,
) -> DomainError:
    spec = REASONS[reason]
    entity, _, field = label.partition(".")
    return DomainError(
        kind=spec.kind,
        code=f"{label}.{reason}",
        message=spec.message,
        entity=entity,
        field=field,
        cause=cause,
    )


def fail(label: str, reason: str, cause: BaseException | None = None) -> Never:
    raise domain_error(label, reason, cause)
