"""Composición y CLI de generate_application_documents."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

from job_helper.application.generate_application_documents import (
    GenerateApplicationDocumentsCommand,
)
from job_helper.bootstrap.generate_application_documents import (
    GenerateApplicationDocumentsError,
    build_generate_application_documents_service,
    main,
    run_generate_application_documents,
)
from job_helper.domain.application_artifacts import ADAPTED_CV_ES_NAME
from job_helper.domain.generate_application import (
    ShortlistSnapshot,
    ShortlistSnapshotEntry,
)
from job_helper.infrastructure.ai.chat_settings import ChatSettings, ChatSettingsError
from job_helper.infrastructure.storage.canonical_cv import FileCanonicalCvSource
from job_helper.infrastructure.storage.shortlist_snapshot import (
    JsonShortlistSnapshotStore,
)
from job_helper.shared.errors import DomainError

FAKE_BASE = "http://127.0.0.1:11434"
REPO_ROOT = Path(__file__).resolve().parents[1]


class FakePage:
    def __init__(self) -> None:
        self.used: list[str] = []

    def __getattr__(self, name: str) -> Any:
        self.used.append(name)
        raise AssertionError(f"No debe usarse la página: {name}")


def _chat_settings() -> ChatSettings:
    return ChatSettings(base_url=FAKE_BASE, chat_model="llama3.2")


def _write_snapshot(data_dir: Path) -> None:
    JsonShortlistSnapshotStore(data_dir / "last-shortlist.json").save(
        ShortlistSnapshot(
            generated_at=datetime(2026, 3, 2, 10, 0, tzinfo=timezone.utc),
            offers=(
                ShortlistSnapshotEntry(
                    linkedin_id="555",
                    title="Oferta ficticia",
                    company="Empresa Ficticia",
                    url="https://www.linkedin.com/jobs/view/555",
                    fit_total=88,
                ),
            ),
        )
    )


def test_build_service_fails_before_page_without_cv(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    _write_snapshot(data_dir)
    (tmp_path / "profile.md").write_text(
        (REPO_ROOT / "profile.example.md").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    (tmp_path / "criteria.yaml").write_text(
        (REPO_ROOT / "criteria.example.yaml").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    page = FakePage()
    service = build_generate_application_documents_service(
        page=page,
        profile_path=tmp_path / "profile.md",
        criteria_path=tmp_path / "criteria.yaml",
        data_dir=data_dir,
        cv_path=tmp_path / "cv.md",
        chat_settings=_chat_settings(),
    )

    with pytest.raises(DomainError):
        service(GenerateApplicationDocumentsCommand(selections=("1",)))

    assert page.used == []


def test_missing_cv_before_chrome(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data_dir = tmp_path / "data"
    _write_snapshot(data_dir)

    monkeypatch.setattr(
        "job_helper.bootstrap.generate_application_documents.ChromeSession",
        lambda: pytest.fail("No debe conectar con Chrome"),
    )

    with pytest.raises(DomainError) as caught:
        run_generate_application_documents(
            environ={
                "OLLAMA_BASE_URL": FAKE_BASE,
                "OLLAMA_CHAT_MODEL": "llama3.2",
            },
            selections=("1",),
            profile_path=REPO_ROOT / "profile.example.md",
            criteria_path=REPO_ROOT / "criteria.example.yaml",
            data_dir=data_dir,
            cv_path=tmp_path / "cv.md",
            skip_overwrite_prompt=True,
        )

    assert caught.value.code == "canonical_cv.canonical_cv_missing"


def test_missing_chat_model_before_chrome(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data_dir = tmp_path / "data"
    _write_snapshot(data_dir)

    monkeypatch.setattr(
        "job_helper.bootstrap.generate_application_documents.ChromeSession",
        lambda: pytest.fail("No debe conectar con Chrome"),
    )

    with pytest.raises(ChatSettingsError) as caught:
        run_generate_application_documents(
            environ={"OLLAMA_BASE_URL": FAKE_BASE},
            selections=("1",),
            profile_path=REPO_ROOT / "profile.example.md",
            criteria_path=REPO_ROOT / "criteria.example.yaml",
            data_dir=data_dir,
            cv_path=REPO_ROOT / "cv.example.md",
            skip_overwrite_prompt=True,
        )

    assert "OLLAMA_CHAT_MODEL" in str(caught.value)


def test_overwrite_prompt_declined(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    _write_snapshot(data_dir)
    offer_dir = data_dir / "applications" / "555"
    offer_dir.mkdir(parents=True)
    (offer_dir / ADAPTED_CV_ES_NAME).write_text("viejo", encoding="utf-8")

    with pytest.raises(GenerateApplicationDocumentsError) as caught:
        run_generate_application_documents(
            environ={
                "OLLAMA_BASE_URL": FAKE_BASE,
                "OLLAMA_CHAT_MODEL": "llama3.2",
            },
            selections=("1",),
            profile_path=REPO_ROOT / "profile.example.md",
            criteria_path=REPO_ROOT / "criteria.example.yaml",
            data_dir=data_dir,
            cv_path=REPO_ROOT / "cv.example.md",
            input_func=lambda _: "n",
        )

    assert "cancelada" in caught.value.message.lower()


def test_main_requires_offer_flag(capsys: pytest.CaptureFixture[str]) -> None:
    code = main([])

    assert code == 2
    assert "offer" in capsys.readouterr().err.lower()


def test_canonical_cv_loads_from_example() -> None:
    cv = FileCanonicalCvSource(REPO_ROOT / "cv.example.md").load()

    assert "experiencia" in cv.section_ids
