"""Estado de las ofertas en SQLite, sobre el `SqliteStore` de LangGraph."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from langgraph.store.sqlite import SqliteStore

from job_helper.domain.offer_state import OfferState

_NAMESPACE = ("offer_state",)
_PAGE_SIZE = 100


class SqliteOfferStateStore:
    """Satisface el puerto `OfferStateStore` de forma estructural.

    El estado vive en `data/offer-state.sqlite`. `load_known_ids` recorre todas
    las páginas del store. Esta entrega solo escribe `visto`; los demás estados
    se rechazan hasta una issue posterior.
    """

    def __init__(self, path: str | Path = "data/offer-state.sqlite") -> None:
        file_path = Path(path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(
            file_path,
            check_same_thread=False,
            isolation_level=None,
        )
        self._store = SqliteStore(self._conn)
        self._store.setup()

    def load_known_ids(self) -> frozenset[str]:
        """Devuelve los IDs de LinkedIn de todos los estados guardados."""
        known: set[str] = set()
        offset = 0
        while True:
            page = self._store.search(_NAMESPACE, limit=_PAGE_SIZE, offset=offset)
            known.update(item.key for item in page)
            if len(page) < _PAGE_SIZE:
                return frozenset(known)
            offset += _PAGE_SIZE

    def mark_state(self, linkedin_id: str, state: OfferState) -> None:
        """Guarda el estado de una oferta. Esta entrega solo acepta `visto`."""
        if state is not OfferState.VISTO:
            raise ValueError(
                f"Esta entrega solo escribe el estado '{OfferState.VISTO.value}'."
            )
        self._store.put(_NAMESPACE, linkedin_id, {"state": state.value})

    def close(self) -> None:
        """Cierra la conexión con el fichero de estado. Es idempotente."""
        self._conn.close()
