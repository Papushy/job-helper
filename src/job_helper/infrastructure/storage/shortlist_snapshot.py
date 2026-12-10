"""Instantánea JSON de la última shortlist en `data/last-shortlist.json`."""

from __future__ import annotations

import json
import os
from pathlib import Path

from pydantic import ValidationError

from job_helper.domain.generate_application import ShortlistSnapshot
from job_helper.infrastructure.storage.no_follow import open_no_follow
from job_helper.shared.errors import fail


class JsonShortlistSnapshotStore:
    """Carga o guarda la instantánea persistida bajo `data/`."""

    def __init__(self, path: str | Path = "data/last-shortlist.json") -> None:
        self._path = Path(path)

    def load(self) -> ShortlistSnapshot:
        if not self._path.is_file():
            fail("shortlist_snapshot", "shortlist_missing")
        try:
            text = self._path.read_text(encoding="utf-8")
            document = json.loads(text)
            return ShortlistSnapshot.model_validate(document)
        except (
            OSError,
            UnicodeDecodeError,
            json.JSONDecodeError,
            ValidationError,
        ) as cause:
            fail("shortlist_snapshot", "shortlist_missing", cause=cause)

    def save(self, snapshot: ShortlistSnapshot) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(
            snapshot.model_dump(mode="json"),
            ensure_ascii=False,
            indent=2,
        )
        flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
        descriptor = open_no_follow(self._path, flags)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write(payload)
            stream.write("\n")
