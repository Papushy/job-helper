"""Pruebas del catálogo en shared (escenarios 2 y 3)."""

from pathlib import Path

import pytest

from job_helper.shared.errors import (
    REASONS,
    DomainError,
    Kind,
    domain_error,
    fail,
)


def test_catalog_is_shared() -> None:
    errors_path = (
        Path(__file__).resolve().parents[2]
        / "src"
        / "job_helper"
        / "shared"
        / "errors.py"
    )
    import job_helper.shared.errors as errors_module

    assert Path(errors_module.__file__).resolve() == errors_path.resolve()
    assert not (
        Path(__file__).resolve().parents[2]
        / "src"
        / "job_helper"
        / "domain"
        / "errors.py"
    ).exists()
    assert {
        "weights_sum",
        "no_roles",
        "unknown_location",
        "several_locations",
        "geo_mismatch",
        "invalid_posted_within",
        "shortlist_missing",
        "shortlist_empty",
        "selection_invalid",
        "canonical_cv_missing",
        "canonical_cv_empty",
        "checklist_unknown_section",
    } <= set(REASONS)
    assert REASONS["weights_sum"].kind == Kind.VALIDATION
    assert REASONS["shortlist_missing"].kind == Kind.NOT_FOUND


def test_domain_error_factory() -> None:
    origin = RuntimeError("causa")
    error = domain_error("entity", "weights_sum", origin)
    assert isinstance(error, DomainError)
    assert error.code == "entity.weights_sum"
    assert error.kind == Kind.VALIDATION
    assert error.cause is origin

    with pytest.raises(DomainError) as exc_info:
        fail("rubric", "weights_sum")
    assert exc_info.value.code == "rubric.weights_sum"
