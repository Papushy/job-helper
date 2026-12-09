"""Pruebas de la raíz de composición `job_helper.bootstrap` (issue #20, TASK-22).

Escenario 5: con una página doble y rutas ficticias, `build_daily_shortlist_service`
devuelve un caso de uso invocable sin abrir red ni navegador. El estado va a
`data_dir / "offer-state.sqlite"`, y la raíz no lee `.env` ni el entorno.

Todo es ficticio: la página no se usa, la red se corta con un socket que falla y
los directorios son `tmp_path`.
"""

from __future__ import annotations

import ast
import socket
from pathlib import Path
from typing import Any

import pytest

from job_helper.application.build_daily_shortlist import BuildDailyShortlistCommand
from job_helper.bootstrap import build_daily_shortlist_service
from job_helper.bootstrap import daily_shortlist as bootstrap_module
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.modality import Modality
from job_helper.domain.offer_state import OfferState
from job_helper.domain.shortlist import Shortlist
from job_helper.infrastructure.ai.offer_state import SqliteOfferStateStore

REPO_ROOT = Path(__file__).resolve().parents[1]


class FakePage:
    """Página doble: cualquier uso (navegar, leer, evaluar) falla la prueba."""

    def __init__(self) -> None:
        self.used: list[str] = []

    def __getattr__(self, name: str) -> Any:
        self.used.append(name)
        raise AssertionError(f"La raíz no debe usar la página: {name}")


class _NoNetworkSocket:
    def __init__(self, *_: Any, **__: Any) -> None:
        raise AssertionError("La raíz no debe abrir sockets")


@pytest.fixture
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(socket, "socket", _NoNetworkSocket)
    monkeypatch.setattr(socket, "create_connection", _NoNetworkSocket)


def _build(tmp_path: Path, page: Any) -> Any:
    return build_daily_shortlist_service(
        page=page,
        profile_path=tmp_path / "profile.md",
        criteria_path=tmp_path / "criteria.yaml",
        data_dir=tmp_path / "data",
    )


def test_builds_use_case_without_network(tmp_path: Path, no_network: None) -> None:
    page = FakePage()

    service = _build(tmp_path, page)

    assert callable(service)
    assert page.used == []


def test_state_file_is_under_data_dir(tmp_path: Path, no_network: None) -> None:
    data_dir = tmp_path / "data"

    _build(tmp_path, FakePage())

    assert (data_dir / "offer-state.sqlite").is_file()
    assert not (data_dir / "runs.jsonl").exists()
    assert not (data_dir / "run-block").exists()


def test_module_has_no_environment_or_dotenv_access() -> None:
    """La raíz no importa ni lee el entorno ni `.env` (RF-13).

    Se mira el código, no los docstrings: nombres, atributos, imports y literales.
    """
    tree = ast.parse(Path(bootstrap_module.__file__).read_text(encoding="utf-8"))
    docstrings = {
        id(node.body[0].value)
        for node in ast.walk(tree)
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef))
        and node.body
        and isinstance(node.body[0], ast.Expr)
        and isinstance(node.body[0].value, ast.Constant)
    }
    words: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import | ast.ImportFrom):
            words += [alias.name for alias in node.names]
            words += [node.module or ""]
        elif isinstance(node, ast.Name):
            words.append(node.id)
        elif isinstance(node, ast.Attribute):
            words.append(node.attr)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if id(node) not in docstrings:
                words.append(node.value)

    joined = " ".join(words)
    for token in ("environ", "getenv", "dotenv", ".env"):
        assert token not in joined


def test_la_ejecucion_diaria_lista_y_marca_visto(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    no_network: None,
) -> None:
    """Escenario 4: lista y marca `visto`, sin memoria semántica."""
    offer = JobOffer(
        linkedin_id="1001",
        title="Oferta ficticia",
        company="Empresa Ficticia S.L.",
        modality=Modality.REMOTE,
        url="https://www.linkedin.com/jobs/view/1001",
        location="Madrid",
        description="Descripción ficticia.",
    )

    class FakeOffers:
        def __init__(self, page: Any) -> None:
            pass

        def collect_offers(
            self, steps: Any, *, budget: Any, **_: Any
        ) -> tuple[tuple[JobOffer, ...], Any]:
            return (offer,), budget

    monkeypatch.setattr(bootstrap_module, "LinkedInJobSearch", FakeOffers)
    marks: list[tuple[str, OfferState]] = []
    mark_state = SqliteOfferStateStore.mark_state

    def spy_mark(store: Any, linkedin_id: str, state: OfferState) -> None:
        marks.append((linkedin_id, state))
        mark_state(store, linkedin_id, state)

    monkeypatch.setattr(SqliteOfferStateStore, "mark_state", spy_mark)
    criteria = (REPO_ROOT / "criteria.example.yaml").read_text(encoding="utf-8")
    (tmp_path / "criteria.yaml").write_text(
        criteria.replace("fit_threshold: 70", "fit_threshold: 0"), encoding="utf-8"
    )
    (tmp_path / "profile.md").write_text(
        "## Dominado\nPython\n\n## En aprendizaje\nGo\n\n## Notas\nFicticio.\n",
        encoding="utf-8",
    )
    data_dir = tmp_path / "data"
    service = build_daily_shortlist_service(
        page=FakePage(),
        profile_path=tmp_path / "profile.md",
        criteria_path=tmp_path / "criteria.yaml",
        data_dir=data_dir,
    )

    result = service(BuildDailyShortlistCommand())

    assert isinstance(result, Shortlist)
    assert [entry.linkedin_id for entry in result.offers] == ["1001"]
    assert marks == [(offer.linkedin_id, OfferState.VISTO)]
    states = SqliteOfferStateStore(data_dir / "offer-state.sqlite")
    assert states.load_known_ids() == frozenset({offer.linkedin_id})
    states.close()
