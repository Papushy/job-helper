"""Pruebas de OfferState: los tres estados y sus valores de texto."""

from __future__ import annotations

import pytest

from job_helper.domain.offer_state import OfferState


def test_has_exactly_three_states() -> None:
    assert [state.value for state in OfferState] == ["visto", "rechazado", "aplicado"]


@pytest.mark.parametrize(
    ("text", "state"),
    [
        ("visto", OfferState.VISTO),
        ("rechazado", OfferState.RECHAZADO),
        ("aplicado", OfferState.APLICADO),
    ],
)
def test_each_state_is_built_from_its_text_value(text: str, state: OfferState) -> None:
    assert OfferState(text) is state


def test_members_compare_equal_to_their_text_value() -> None:
    assert OfferState.VISTO == "visto"
    assert str(OfferState.APLICADO) == "aplicado"


@pytest.mark.parametrize("text", ["Visto", "APLICADO", "descartado", "", "pendiente"])
def test_rejects_values_outside_the_three_states(text: str) -> None:
    with pytest.raises(ValueError):
        OfferState(text)
