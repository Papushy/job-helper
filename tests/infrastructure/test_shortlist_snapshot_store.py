"""Pruebas de JsonShortlistSnapshotStore."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from job_helper.domain.generate_application import (
    ShortlistSnapshot,
    ShortlistSnapshotEntry,
)
from job_helper.infrastructure.storage.shortlist_snapshot import (
    JsonShortlistSnapshotStore,
)
from job_helper.shared.errors import DomainError

_GENERATED_AT = datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc)


def _snapshot() -> ShortlistSnapshot:
    return ShortlistSnapshot(
        generated_at=_GENERATED_AT,
        offers=(
            ShortlistSnapshotEntry(
                linkedin_id="999",
                title="Oferta ficticia",
                company="Acme",
                url="https://www.linkedin.com/jobs/view/999",
                fit_total=87,
            ),
        ),
    )


def test_save_and_load_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "data" / "last-shortlist.json"
    store = JsonShortlistSnapshotStore(path)

    store.save(_snapshot())
    loaded = store.load()

    assert loaded == _snapshot()


def test_missing_snapshot_raises_not_found(tmp_path: Path) -> None:
    store = JsonShortlistSnapshotStore(tmp_path / "last-shortlist.json")

    with pytest.raises(DomainError) as exc_info:
        store.load()

    assert exc_info.value.code == "shortlist_snapshot.shortlist_missing"


def test_corrupt_json_raises_not_found(tmp_path: Path) -> None:
    path = tmp_path / "last-shortlist.json"
    path.write_text("{no es json", encoding="utf-8")

    with pytest.raises(DomainError) as exc_info:
        JsonShortlistSnapshotStore(path).load()

    assert exc_info.value.code == "shortlist_snapshot.shortlist_missing"


def test_save_writes_utf8_json_with_offers(tmp_path: Path) -> None:
    path = tmp_path / "last-shortlist.json"
    JsonShortlistSnapshotStore(path).save(_snapshot())

    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["generated_at"] in (
        "2026-03-01T12:00:00+00:00",
        "2026-03-01T12:00:00Z",
    )
    assert payload["offers"][0]["linkedin_id"] == "999"
