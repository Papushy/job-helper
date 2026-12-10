"""Pruebas de instantánea y resolución de selecciones (escenario 2, CB-02)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from job_helper.domain.generate_application import (
    ShortlistSnapshot,
    ShortlistSnapshotEntry,
    ensure_snapshot_usable,
    resolve_offer_selections,
)
from job_helper.shared.errors import DomainError


def _snapshot(*ids: str) -> ShortlistSnapshot:
    return ShortlistSnapshot(
        generated_at=datetime(2026, 1, 2, 12, 0, tzinfo=timezone.utc),
        offers=tuple(
            ShortlistSnapshotEntry(
                linkedin_id=offer_id,
                title=f"Título {offer_id}",
                company="Empresa ficticia",
                url=f"https://www.linkedin.com/jobs/view/{offer_id}",
                fit_total=80,
            )
            for offer_id in ids
        ),
    )


def test_resolve_mixed_selection() -> None:
    snapshot = _snapshot("111", "222")
    selected = resolve_offer_selections(("2", "111", "222"), snapshot)
    assert [offer.linkedin_id for offer in selected] == ["222", "111"]


def test_resolve_position_out_of_range_fails() -> None:
    snapshot = _snapshot("111")
    with pytest.raises(DomainError) as exc_info:
        resolve_offer_selections(("2",), snapshot)
    assert exc_info.value.code == "offer_selection.selection_invalid"


def test_resolve_id_prefix_for_single_digit_linkedin_id() -> None:
    snapshot = _snapshot("3", "222")
    selected = resolve_offer_selections(("id:3",), snapshot)
    assert selected[0].linkedin_id == "3"
    assert selected[0].position == 1


def test_single_digit_without_prefix_is_position() -> None:
    snapshot = _snapshot("3", "222")
    selected = resolve_offer_selections(("2",), snapshot)
    assert selected[0].linkedin_id == "222"
    assert selected[0].position == 2


def test_resolve_unknown_linkedin_id_fails() -> None:
    snapshot = _snapshot("111")
    with pytest.raises(DomainError) as exc_info:
        resolve_offer_selections(("999999",), snapshot)
    assert exc_info.value.code == "offer_selection.selection_invalid"


def test_empty_snapshot_fails() -> None:
    snapshot = ShortlistSnapshot(
        generated_at=datetime(2026, 1, 2, 12, 0, tzinfo=timezone.utc),
        offers=(),
    )
    with pytest.raises(DomainError) as exc_info:
        ensure_snapshot_usable(snapshot)
    assert exc_info.value.code == "shortlist_snapshot.shortlist_empty"
