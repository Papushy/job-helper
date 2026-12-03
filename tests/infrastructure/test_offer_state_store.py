"""Pruebas del estado de ofertas con un `SqliteStore` real en un directorio temporal."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from langgraph.store.sqlite import SqliteStore

from job_helper.domain.offer_state import OfferState
from job_helper.infrastructure.ai.offer_state import SqliteOfferStateStore

_NAMESPACE = ("offer_state",)


def _open(path: Path) -> SqliteOfferStateStore:
    return SqliteOfferStateStore(path=path)


def test_visto_persists_between_opens(tmp_path: Path) -> None:
    db = tmp_path / "offer-state.sqlite"
    first = _open(db)
    first.mark_state("1001", OfferState.VISTO)
    first.close()

    second = _open(db)
    try:
        assert "1001" in second.load_known_ids()
    finally:
        second.close()


def test_stored_value_is_visto(tmp_path: Path) -> None:
    db = tmp_path / "offer-state.sqlite"
    store = _open(db)
    store.mark_state("1002", OfferState.VISTO)
    store.close()

    conn = sqlite3.connect(db)
    try:
        raw = SqliteStore(conn)
        item = raw.get(_NAMESPACE, "1002")
    finally:
        conn.close()
    assert item is not None
    assert item.value == {"state": "visto"}


def test_known_ids_cover_every_page(tmp_path: Path) -> None:
    store = _open(tmp_path / "offer-state.sqlite")
    try:
        ids = [str(2000 + i) for i in range(250)]
        for linkedin_id in ids:
            store.mark_state(linkedin_id, OfferState.VISTO)

        known = store.load_known_ids()
    finally:
        store.close()

    assert known == frozenset(ids)


def test_known_ids_when_page_is_exactly_full(tmp_path: Path) -> None:
    store = _open(tmp_path / "offer-state.sqlite")
    try:
        ids = [str(3000 + i) for i in range(100)]
        for linkedin_id in ids:
            store.mark_state(linkedin_id, OfferState.VISTO)

        known = store.load_known_ids()
    finally:
        store.close()

    assert known == frozenset(ids)


def test_empty_store_returns_empty_set(tmp_path: Path) -> None:
    store = _open(tmp_path / "offer-state.sqlite")
    try:
        assert store.load_known_ids() == frozenset()
    finally:
        store.close()


@pytest.mark.parametrize("state", [OfferState.RECHAZADO, OfferState.APLICADO])
def test_other_states_are_not_written(tmp_path: Path, state: OfferState) -> None:
    store = _open(tmp_path / "offer-state.sqlite")
    try:
        with pytest.raises(ValueError):
            store.mark_state("4001", state)
        assert store.load_known_ids() == frozenset()
    finally:
        store.close()


def test_close_is_idempotent(tmp_path: Path) -> None:
    store = _open(tmp_path / "offer-state.sqlite")
    store.close()
    store.close()
