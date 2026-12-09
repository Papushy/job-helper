"""Pruebas de la raíz de composición `job_helper.bootstrap` .

Escenario 5: con una página doble y rutas ficticias, `build_daily_shortlist_service`
devuelve un caso de uso invocable sin abrir red ni navegador. El estado va a
`data_dir / "offer-state.sqlite"`, y la raíz no lee `.env` ni el entorno.

Todo es ficticio: la página no se usa, Mem0 se sustituye por un doble, la red
se corta con un socket que falla y los directorios son `tmp_path`. El doble de
`build_mem0_memory` registra sus argumentos para comprobar que recibe `data_dir`.
"""

from __future__ import annotations

import ast
import importlib
import socket
from pathlib import Path
from typing import Any

import pytest

import job_helper.bootstrap as bootstrap_package
from job_helper.application.build_daily_shortlist import BuildDailyShortlistCommand
from job_helper.application.purge_old_offers import PurgeOldOffersCommand
from job_helper.bootstrap import build_daily_shortlist_service
from job_helper.bootstrap import daily_shortlist as bootstrap_module
from job_helper.bootstrap import purge_old_offers as purge_module
from job_helper.domain.fit_score import FitScore
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.modality import Modality
from job_helper.domain.offer_state import OfferState
from job_helper.domain.shortlist import ScoredOffer, Shortlist
from job_helper.infrastructure.ai.offer_state import SqliteOfferStateStore
from job_helper.infrastructure.ai.semantic_memory import (
    MEM0_HISTORY_FILE,
    BestEffortSemanticMemory,
    DisabledSemanticMemory,
    Mem0SemanticMemory,
    MemorySettings,
    SemanticMemoryError,
)
from job_helper.infrastructure.storage.profile import ProfileLoadError
from job_helper.infrastructure.storage.shortlist_snapshot import (
    JsonShortlistSnapshotStore,
)

FAKE_BASE_URL = "http://127.0.0.1:11434"
OTHER_BASE_URL = "http://otro.test:11434"
FAKE_ENV_VALUE = "valor-ficticio-de-entorno-0003"
REPO_ROOT = Path(__file__).resolve().parents[1]


class FakePage:
    """Página doble: cualquier uso (navegar, leer, evaluar) falla la prueba."""

    def __init__(self) -> None:
        self.used: list[str] = []

    def __getattr__(self, name: str) -> Any:
        self.used.append(name)
        raise AssertionError(f"La raíz no debe usar la página: {name}")


class FakeMem0:
    """Doble de `mem0.Memory`. No hace nada; solo existe para no crear el real."""

    def add(self, *_: Any, **__: Any) -> None:
        raise AssertionError("La raíz no debe escribir en la memoria")

    def delete_all(self, **_: Any) -> None:
        raise AssertionError("La raíz no debe escribir en la memoria")


class _NoNetworkSocket:
    def __init__(self, *_: Any, **__: Any) -> None:
        raise AssertionError("La raíz no debe abrir sockets")


@pytest.fixture
def mem0_calls(
    monkeypatch: pytest.MonkeyPatch,
) -> list[tuple[tuple[Any, ...], dict[str, Any]]]:
    """Sustituye `build_mem0_memory` por un doble que registra sus argumentos."""
    calls: list[tuple[tuple[Any, ...], dict[str, Any]]] = []

    def fake_build(*args: Any, **kwargs: Any) -> FakeMem0:
        calls.append((args, kwargs))
        return FakeMem0()

    monkeypatch.setattr(bootstrap_module, "build_mem0_memory", fake_build)
    return calls


@pytest.fixture
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(socket, "socket", _NoNetworkSocket)
    monkeypatch.setattr(socket, "create_connection", _NoNetworkSocket)


def _ai() -> MemorySettings:
    return MemorySettings(base_url=FAKE_BASE_URL)


def _build(tmp_path: Path, page: Any, ai: MemorySettings | None = None) -> Any:
    return build_daily_shortlist_service(
        page=page,
        profile_path=tmp_path / "profile.md",
        criteria_path=tmp_path / "criteria.yaml",
        data_dir=tmp_path / "data",
        memory_settings=ai or _ai(),
    )


def test_builds_use_case_without_network(
    tmp_path: Path,
    mem0_calls: list[tuple[tuple[Any, ...], dict[str, Any]]],
    no_network: None,
) -> None:
    page = FakePage()

    service = _build(tmp_path, page)

    assert callable(service)
    assert page.used == []
    assert len(mem0_calls) == 1


def test_state_file_is_under_data_dir(
    tmp_path: Path,
    mem0_calls: list[tuple[tuple[Any, ...], dict[str, Any]]],
    no_network: None,
) -> None:
    data_dir = tmp_path / "data"

    _build(tmp_path, FakePage())

    assert (data_dir / "offer-state.sqlite").is_file()
    assert not (data_dir / "runs.jsonl").exists()
    assert not (data_dir / "run-block").exists()


def test_does_not_read_env_file_or_environment(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    mem0_calls: list[tuple[tuple[Any, ...], dict[str, Any]]],
    no_network: None,
) -> None:
    """Un `.env` y una variable de entorno con valores ficticios no cambian nada."""
    (tmp_path / ".env").write_text(
        f"OLLAMA_BASE_URL={OTHER_BASE_URL}\nOLLAMA_EMBEDDING_MODEL={FAKE_ENV_VALUE}\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("OLLAMA_BASE_URL", OTHER_BASE_URL)
    monkeypatch.setenv("OLLAMA_EMBEDDING_MODEL", FAKE_ENV_VALUE)

    ai = _ai()
    _build(tmp_path, FakePage(), ai=ai)

    args, _ = mem0_calls[0]
    assert args[0] is ai
    assert args[0].embedding_model == "nomic-embed-text"
    assert args[0].base_url == FAKE_BASE_URL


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
            if isinstance(node, ast.ImportFrom):
                words.append(node.module or "")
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


def test_passes_received_ai_settings_to_mem0(
    tmp_path: Path,
    mem0_calls: list[tuple[tuple[Any, ...], dict[str, Any]]],
    no_network: None,
) -> None:
    ai = _ai()

    _build(tmp_path, FakePage(), ai=ai)

    args, _ = mem0_calls[0]
    assert args[0] is ai
    assert args[0].base_url == FAKE_BASE_URL


def test_service_is_invocable_and_stops_before_the_page(
    tmp_path: Path,
    mem0_calls: list[tuple[tuple[Any, ...], dict[str, Any]]],
    no_network: None,
) -> None:
    """Invocar con un perfil ausente falla antes de tocar la página o el freno."""
    data_dir = tmp_path / "data"
    (tmp_path / "criteria.yaml").write_text(
        (REPO_ROOT / "criteria.example.yaml").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    page = FakePage()
    service = _build(tmp_path, page)

    with pytest.raises(ProfileLoadError) as info:
        service(BuildDailyShortlistCommand())

    assert str(tmp_path / "profile.md") in str(info.value)
    assert page.used == []
    assert not (data_dir / "runs.jsonl").exists()
    assert not (data_dir / "run-block").exists()


def test_passes_absolute_data_dir_to_mem0(
    tmp_path: Path,
    mem0_calls: list[tuple[tuple[Any, ...], dict[str, Any]]],
    no_network: None,
) -> None:
    """El bootstrap pasa `data_dir` absoluto a Mem0; de él salen `mem0/` e historial."""
    _build(tmp_path, FakePage())

    assert len(mem0_calls) == 1
    args, kwargs = mem0_calls[0]
    assert kwargs == {"data_dir": tmp_path / "data"}
    assert kwargs["data_dir"].is_absolute()
    assert len(args) == 1


def test_memory_is_the_mem0_adapter(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    mem0_calls: list[tuple[tuple[Any, ...], dict[str, Any]]],
    no_network: None,
) -> None:
    """El caso de uso recibe la memoria tolerante sobre `Mem0SemanticMemory`."""
    captured: dict[str, Any] = {}
    original = bootstrap_module.build_daily_shortlist

    def spy(**kwargs: Any) -> Any:
        captured.update(kwargs)
        return original(**kwargs)

    monkeypatch.setattr(bootstrap_module, "build_daily_shortlist", spy)

    _build(tmp_path, FakePage())

    assert isinstance(captured["memory"], BestEffortSemanticMemory)
    assert isinstance(captured["memory"]._inner, Mem0SemanticMemory)


def test_sin_ollama_la_ejecucion_diaria_termina_sin_mem0(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    mem0_calls: list[tuple[tuple[Any, ...], dict[str, Any]]],
    no_network: None,
) -> None:
    """Escenario 1, RF-02: lista y marcas `visto`, sin Mem0 ni sus ficheros."""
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

    captured: dict[str, Any] = {}
    original = bootstrap_module.build_daily_shortlist

    def spy(**kwargs: Any) -> Any:
        captured.update(kwargs)
        return original(**kwargs)

    monkeypatch.setattr(bootstrap_module, "build_daily_shortlist", spy)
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
        memory_settings=None,
    )

    result = service(BuildDailyShortlistCommand())

    assert isinstance(result, Shortlist)
    assert [entry.linkedin_id for entry in result.offers] == ["1001"]
    assert isinstance(captured["memory"], DisabledSemanticMemory)
    assert marks == [(offer.linkedin_id, OfferState.VISTO)]
    states = SqliteOfferStateStore(data_dir / "offer-state.sqlite")
    assert states.load_known_ids() == frozenset({offer.linkedin_id})
    states.close()
    assert mem0_calls == []
    for name in ("mem0", MEM0_HISTORY_FILE, "mem0-qdrant"):
        assert not (data_dir / name).exists()


# --- Ronda 2: borrado manual (`build_purge_old_offers_service`, RF-06, RF-03) ---


@pytest.fixture
def purge_mem0_calls(
    monkeypatch: pytest.MonkeyPatch,
) -> list[tuple[tuple[Any, ...], dict[str, Any]]]:
    """Sustituye `build_mem0_memory` del borrado por un doble que registra."""
    calls: list[tuple[tuple[Any, ...], dict[str, Any]]] = []

    def fake_build(*args: Any, **kwargs: Any) -> FakeMem0:
        calls.append((args, kwargs))
        return FakeMem0()

    monkeypatch.setattr(purge_module, "build_mem0_memory", fake_build)
    return calls


def test_bootstrap_exporta_build_purge_old_offers_service() -> None:
    """Escenario 10: la función pública está en la lista de exportaciones."""
    assert "build_purge_old_offers_service" in bootstrap_package.__all__
    assert callable(bootstrap_package.build_purge_old_offers_service)


def test_construir_el_borrado_no_lee_el_entorno(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    purge_mem0_calls: list[tuple[tuple[Any, ...], dict[str, Any]]],
    no_network: None,
) -> None:
    """Escenario 10: construir el borrado no lee `.env` ni variables de entorno."""
    (tmp_path / ".env").write_text(
        f"OLLAMA_BASE_URL={OTHER_BASE_URL}\nOLLAMA_EMBEDDING_MODEL={FAKE_ENV_VALUE}\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("OLLAMA_BASE_URL", OTHER_BASE_URL)
    monkeypatch.setenv("OLLAMA_EMBEDDING_MODEL", FAKE_ENV_VALUE)
    ai = _ai()

    bootstrap_package.build_purge_old_offers_service(
        data_dir=tmp_path / "data", memory_settings=ai
    )

    assert len(purge_mem0_calls) == 1
    args, _ = purge_mem0_calls[0]
    assert args[0] is ai
    assert args[0].embedding_model == "nomic-embed-text"
    assert args[0].base_url == FAKE_BASE_URL


def test_borrado_resuelve_data_dir_a_ruta_absoluta(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    purge_mem0_calls: list[tuple[tuple[Any, ...], dict[str, Any]]],
    no_network: None,
) -> None:
    """RF-03: un `data_dir` relativo llega a Mem0 como ruta absoluta."""
    monkeypatch.chdir(tmp_path)

    bootstrap_package.build_purge_old_offers_service(
        data_dir=Path("data"), memory_settings=_ai()
    )

    _, kwargs = purge_mem0_calls[0]
    assert kwargs == {"data_dir": (tmp_path / "data").resolve()}
    assert kwargs["data_dir"].is_absolute()


def test_borrado_pasa_el_historial_bajo_data_dir(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    purge_mem0_calls: list[tuple[tuple[Any, ...], dict[str, Any]]],
    no_network: None,
) -> None:
    """El historial de Mem0 que purga el adaptador es `data_dir / mem0_history.db`."""
    captured: dict[str, Any] = {}

    class SpyMemory:
        def __init__(self, memory: Any, **kwargs: Any) -> None:
            captured.update(kwargs)
            self.memory = memory

    monkeypatch.setattr(purge_module, "Mem0SemanticMemory", SpyMemory)
    data_dir = tmp_path / "data"

    bootstrap_package.build_purge_old_offers_service(
        data_dir=data_dir, memory_settings=_ai()
    )

    assert captured["history_db_path"] == data_dir / MEM0_HISTORY_FILE


# --- Memoria tolerante (escenarios 6 a 8, RF-07, RF-08, CB-03, CB-04) ---

PROFILE_TEXT = "texto-de-perfil-ficticio-0007"


def _prepare_daily_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[JobOffer, list[tuple[str, OfferState]]]:
    """Prepara una ejecución diaria con una oferta ficticia y registra las marcas."""
    offer = JobOffer(
        linkedin_id="2002",
        title="Oferta ficticia",
        company="Empresa Ficticia S.L.",
        modality=Modality.REMOTE,
        url="https://www.linkedin.com/jobs/view/2002",
        location="Madrid",
        description="Descripción ficticia de la oferta.",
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
        f"## Dominado\nPython\n\n## En aprendizaje\nGo\n\n## Notas\n{PROFILE_TEXT}\n",
        encoding="utf-8",
    )
    return offer, marks


def _run_daily(tmp_path: Path) -> Shortlist:
    service = build_daily_shortlist_service(
        page=FakePage(),
        profile_path=tmp_path / "profile.md",
        criteria_path=tmp_path / "criteria.yaml",
        data_dir=tmp_path / "data",
        memory_settings=_ai(),
    )
    return service(BuildDailyShortlistCommand())


def test_fallo_al_guardar_devuelve_el_shortlist(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    no_network: None,
) -> None:
    """Escenario 6 y CB-04: guardar falla, el shortlist sale, sin reintento ni datos."""
    offer, marks = _prepare_daily_run(tmp_path, monkeypatch)
    add_calls: list[str] = []

    class FailingAddMem0:
        def delete_all(self, **_: Any) -> None:
            return None

        def add(self, *_: Any, **__: Any) -> None:
            add_calls.append("add")
            raise RuntimeError(f"{PROFILE_TEXT} {offer.url}")

    monkeypatch.setattr(
        bootstrap_module, "build_mem0_memory", lambda *_, **__: FailingAddMem0()
    )

    with caplog.at_level("WARNING", logger="job_helper.memory"):
        result = _run_daily(tmp_path)

    assert [entry.linkedin_id for entry in result.offers] == [offer.linkedin_id]
    assert marks == [(offer.linkedin_id, OfferState.VISTO)]
    assert add_calls == ["add"]
    warnings = [r for r in caplog.records if r.name == "job_helper.memory"]
    assert len(warnings) == 1
    text = warnings[0].getMessage()
    assert "no disponible" in text
    assert "RuntimeError" in text
    for private in (PROFILE_TEXT, offer.url, offer.description, str(tmp_path)):
        assert private not in text


def test_fallo_al_construir_mem0_usa_memoria_desactivada(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    no_network: None,
) -> None:
    """Escenario 7 y CB-03: construir Mem0 falla; memoria desactivada y aviso."""
    offer, marks = _prepare_daily_run(tmp_path, monkeypatch)

    def failing_build(*_: Any, **__: Any) -> Any:
        raise SemanticMemoryError("No se pudo construir la memoria (RuntimeError).")

    monkeypatch.setattr(bootstrap_module, "build_mem0_memory", failing_build)
    captured: dict[str, Any] = {}
    original = bootstrap_module.build_daily_shortlist

    def spy(**kwargs: Any) -> Any:
        captured.update(kwargs)
        return original(**kwargs)

    monkeypatch.setattr(bootstrap_module, "build_daily_shortlist", spy)

    with caplog.at_level("WARNING", logger="job_helper.memory"):
        result = _run_daily(tmp_path)

    assert isinstance(captured["memory"], DisabledSemanticMemory)
    assert [entry.linkedin_id for entry in result.offers] == [offer.linkedin_id]
    assert marks == [(offer.linkedin_id, OfferState.VISTO)]
    warnings = [r for r in caplog.records if r.name == "job_helper.memory"]
    assert len(warnings) == 1
    assert "no disponible" in warnings[0].getMessage()
    assert FAKE_BASE_URL not in warnings[0].getMessage()


def test_borrado_no_degrada_si_la_memoria_falla(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    no_network: None,
) -> None:
    """Escenario 8 y RF-08: el borrado propaga el error de la memoria, sin datos."""

    class FailingDeleteMem0:
        def delete_all(self, **_: Any) -> None:
            raise RuntimeError(f"{PROFILE_TEXT} {FAKE_BASE_URL}")

        def get_all(self, **_: Any) -> Any:
            raise RuntimeError(f"{PROFILE_TEXT} {FAKE_BASE_URL}")

        def delete(self, *_: Any, **__: Any) -> None:
            raise RuntimeError(f"{PROFILE_TEXT} {FAKE_BASE_URL}")

    monkeypatch.setattr(
        purge_module, "build_mem0_memory", lambda *_, **__: FailingDeleteMem0()
    )
    service = bootstrap_package.build_purge_old_offers_service(
        data_dir=tmp_path / "data", memory_settings=_ai()
    )

    with pytest.raises(SemanticMemoryError) as caught:
        service(PurgeOldOffersCommand())

    message = str(caught.value)
    assert PROFILE_TEXT not in message
    assert FAKE_BASE_URL not in message
    assert caught.value.__cause__ is None


# --- Ronda 4 (issue #8): instantánea de shortlist sin artefactos de candidatura ---

list_daily_module = importlib.import_module("job_helper.bootstrap.list_daily_shortlist")


def _scored_offer_for_snapshot(linkedin_id: str) -> ScoredOffer:
    total = 90
    fit = FitScore(
        stack_fit=total,
        seniority=total,
        modality_and_location=total,
        salary=total,
        company_trust=total,
        company_size=total,
        total=total,
    )
    return ScoredOffer(
        linkedin_id=linkedin_id,
        title="Oferta ficticia",
        company="Empresa Ficticia S.L.",
        modality=Modality.REMOTE,
        url=f"https://www.linkedin.com/jobs/view/{linkedin_id}",
        location="Madrid",
        company_trust_signals=(),
        company_size=None,
        fit=fit,
    )


def test_list_daily_shortlist_persists_snapshot(tmp_path: Path) -> None:
    """RF-01: la composición de shortlist persiste `data/last-shortlist.json`."""
    data_dir = tmp_path / "data"
    shortlist = Shortlist(offers=(_scored_offer_for_snapshot("9001"),))

    list_daily_module._persist_shortlist_snapshot(
        shortlist=shortlist, data_dir=data_dir
    )

    loaded = JsonShortlistSnapshotStore(data_dir / "last-shortlist.json").load()
    assert loaded.offers[0].linkedin_id == "9001"
    assert loaded.offers[0].fit_total == 90


def test_daily_shortlist_service_no_application_artifacts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    no_network: None,
) -> None:
    """Escenario 5: `build_daily_shortlist_service` no crea Markdown de candidatura."""
    _prepare_daily_run(tmp_path, monkeypatch)
    _run_daily(tmp_path)

    data_dir = tmp_path / "data"
    assert not (data_dir / "applications").exists()
