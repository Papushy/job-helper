"""Términos del stack del perfil, leídos de sus secciones «Dominado» y «En aprendizaje».

Dominio sin entrada ni salida; solo biblioteca estándar y `job_helper.domain`.
Las secciones se reconocen por el texto de su encabezado y llegan hasta el
siguiente encabezado. Los términos se separan por comas, saltos de línea y
«y» con espacios alrededor, en minúsculas y sin el punto final. Un perfil sin
estas secciones da dos tuplas vacías.
"""

from __future__ import annotations

import re
from typing import Final

from job_helper.domain.model import DomainModel
from job_helper.domain.text_match import normalize

_DOMINATED_HEADING: Final = normalize("Dominado")
_LEARNING_HEADING: Final = normalize("En aprendizaje")

_HEADING_RE: Final = re.compile(r"^\s*#{1,6}\s+(.*?)\s*#*\s*$")
_SEPARATOR_RE: Final = re.compile(r",|\n|\s+y\s+", re.IGNORECASE)


class ProfileTerms(DomainModel):
    dominated: tuple[str, ...] = ()
    learning: tuple[str, ...] = ()


def _section_bodies(profile: str) -> dict[str, list[str]]:
    bodies: dict[str, list[str]] = {}
    current: str | None = None
    for line in profile.splitlines():
        heading = _HEADING_RE.match(line)
        if heading is not None:
            title = normalize(heading.group(1))
            current = (
                title if title in (_DOMINATED_HEADING, _LEARNING_HEADING) else None
            )
            if current is not None:
                bodies.setdefault(current, [])
            continue
        if current is not None:
            bodies[current].append(line)
    return bodies


def _split_terms(lines: list[str]) -> tuple[str, ...]:
    text = "\n".join(lines)
    terms: list[str] = []
    for part in _SEPARATOR_RE.split(text):
        term = part.strip().rstrip(".;").strip().lower()
        if term:
            terms.append(term)
    return tuple(terms)


def parse_profile_terms(profile: str) -> ProfileTerms:
    bodies = _section_bodies(profile)
    return ProfileTerms(
        dominated=_split_terms(bodies.get(_DOMINATED_HEADING, [])),
        learning=_split_terms(bodies.get(_LEARNING_HEADING, [])),
    )
