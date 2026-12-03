"""Pruebas de Seniority, el nivel de seniority de oferta y preferencias."""

from __future__ import annotations

import pytest

from job_helper.domain.seniority import Seniority


def test_has_exactly_three_levels_with_lowercase_values() -> None:
    assert [level.value for level in Seniority] == ["junior", "mid", "senior"]


@pytest.mark.parametrize(
    ("text", "level"),
    [
        ("junior", Seniority.JUNIOR),
        ("mid", Seniority.MID),
        ("senior", Seniority.SENIOR),
    ],
)
def test_parses_each_level_from_its_value(text: str, level: Seniority) -> None:
    assert Seniority(text) is level


@pytest.mark.parametrize("text", ["Junior", "SENIOR", "jr", "sr", "", "principal"])
def test_rejects_values_outside_the_three_levels(text: str) -> None:
    with pytest.raises(ValueError):
        Seniority(text)


def test_is_a_string_so_it_compares_with_plain_text() -> None:
    assert Seniority.MID == "mid"
    assert str(Seniority.SENIOR) == "senior"
