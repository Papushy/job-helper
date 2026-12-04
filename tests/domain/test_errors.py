"""Pruebas del catálogo de errores y la rúbrica (escenarios 1 y 2)."""

import pytest

from job_helper.domain.criteria import Rubric
from job_helper.shared.errors import (
    REASONS,
    DomainError,
    Kind,
    domain_error,
    fail,
)


def test_rubric_accepts_example_weights() -> None:
    rubric = Rubric(
        stack_fit=30,
        seniority=15,
        modality_and_location=15,
        salary=15,
        company_trust=15,
        company_size=10,
    )
    assert rubric.stack_fit == 30
    assert rubric.seniority == 15
    assert rubric.modality_and_location == 15
    assert rubric.salary == 15
    assert rubric.company_trust == 15
    assert rubric.company_size == 10


def test_rubric_weights_sum_error() -> None:
    assert {"weights_sum", "no_roles", "unknown_location"} <= set(REASONS)
    spec = REASONS["weights_sum"]
    assert spec.kind == Kind.VALIDATION
    assert spec.message == "Los pesos de la rúbrica no suman 100."

    assert set(Kind) == {Kind.VALIDATION, Kind.NOT_FOUND, Kind.CONFLICT}

    origin = ValueError("origen")
    error = domain_error("rubric", "weights_sum", origin)
    assert isinstance(error, DomainError)
    assert error.kind == Kind.VALIDATION
    assert error.kind == "VALIDATION"
    assert error.code == "rubric.weights_sum"
    assert error.message == "Los pesos de la rúbrica no suman 100."
    assert str(error) == "Los pesos de la rúbrica no suman 100."
    assert error.entity == "rubric"
    assert error.field == ""
    assert error.cause is origin
    assert error.__cause__ is origin

    with pytest.raises(DomainError) as exc_info:
        fail("rubric", "weights_sum")
    raised = exc_info.value
    assert raised.code == "rubric.weights_sum"
    assert raised.message == "Los pesos de la rúbrica no suman 100."

    with pytest.raises(DomainError) as exc_info:
        Rubric(
            stack_fit=30,
            seniority=15,
            modality_and_location=15,
            salary=15,
            company_trust=15,
            company_size=9,
        )
    raised = exc_info.value
    assert raised.kind == Kind.VALIDATION
    assert raised.kind == "VALIDATION"
    assert raised.code == "rubric.weights_sum"
    assert raised.message == "Los pesos de la rúbrica no suman 100."
    assert str(raised) == "Los pesos de la rúbrica no suman 100."
    assert raised.entity == "rubric"
    assert raised.field == ""
