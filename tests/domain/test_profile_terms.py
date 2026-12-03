"""Pruebas de parse_profile_terms: secciones, separadores, normalización y CB-07."""

from __future__ import annotations

import pytest

from job_helper.domain.profile_terms import ProfileTerms, parse_profile_terms

_PROFILE = """# Perfil

## Dominado
Python, SQL y Docker

## En aprendizaje
Kubernetes, Terraform
Go

## Otros
Ruby, Perl
"""


def test_reads_dominated_and_learning_sections() -> None:
    terms = parse_profile_terms(_PROFILE)

    assert terms == ProfileTerms(
        dominated=("python", "sql", "docker"),
        learning=("kubernetes", "terraform", "go"),
    )


def test_terms_outside_the_two_sections_are_ignored() -> None:
    terms = parse_profile_terms(_PROFILE)

    assert "ruby" not in terms.dominated + terms.learning
    assert "perl" not in terms.dominated + terms.learning


@pytest.mark.parametrize(
    "body",
    [
        "Python,SQL,Docker",
        "Python, SQL, Docker",
        "Python\nSQL\nDocker",
        "Python y SQL y Docker",
        "Python,\nSQL y Docker",
    ],
)
def test_separates_by_commas_newlines_and_y(body: str) -> None:
    profile = f"## Dominado\n{body}\n"

    assert parse_profile_terms(profile).dominated == ("python", "sql", "docker")


def test_y_inside_a_word_is_not_a_separator() -> None:
    profile = "## Dominado\nHaskell, Yocto, Ayuda\n"

    assert parse_profile_terms(profile).dominated == ("haskell", "yocto", "ayuda")


def test_lowercases_terms_and_drops_trailing_punctuation() -> None:
    profile = "## Dominado\nPython, SQL, Docker.\n"

    assert parse_profile_terms(profile).dominated == ("python", "sql", "docker")


def test_keeps_accents_inside_terms() -> None:
    profile = "## En aprendizaje\nAnálisis de datos, Diseño\n"

    assert parse_profile_terms(profile).learning == ("análisis de datos", "diseño")


def test_matches_headings_regardless_of_case_and_accents() -> None:
    profile = "## DOMINADO\nPython\n\n### en Aprendizaje\nGo\n"

    terms = parse_profile_terms(profile)

    assert terms.dominated == ("python",)
    assert terms.learning == ("go",)


def test_section_ends_at_next_heading_of_any_level() -> None:
    profile = "## Dominado\nPython\n### Notas\nSQL\n"

    assert parse_profile_terms(profile).dominated == ("python",)


def test_profile_without_terms_gives_empty_tuples() -> None:
    profile = "# Perfil\n\nTexto libre sin secciones de stack.\n"

    terms = parse_profile_terms(profile)

    assert terms == ProfileTerms(dominated=(), learning=())


def test_empty_sections_give_empty_tuples() -> None:
    profile = "## Dominado\n\n## En aprendizaje\n\n"

    terms = parse_profile_terms(profile)

    assert terms.dominated == ()
    assert terms.learning == ()


def test_empty_profile_gives_empty_tuples() -> None:
    assert parse_profile_terms("") == ProfileTerms(dominated=(), learning=())


def test_missing_learning_section_keeps_dominated_terms() -> None:
    profile = "## Dominado\nPython\n"

    terms = parse_profile_terms(profile)

    assert terms.dominated == ("python",)
    assert terms.learning == ()
