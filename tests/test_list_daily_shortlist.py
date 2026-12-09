"""Pruebas de la composición `list_daily_shortlist` .

Todo es doble: `ChromeSession`, `build_daily_shortlist_service` y el caso de uso
no abren navegador ni red. `MemorySettings` es el real, porque valida sin red, y el
entorno se pasa por parámetro. Como `job_helper.bootstrap` exporta la función
`list_daily_shortlist` con el mismo nombre que su módulo, el módulo se obtiene
con `importlib` para poder sustituir sus dependencias.
"""

from __future__ import annotations

import asyncio
import importlib
import threading
from pathlib import Path
from typing import Any
from urllib.error import URLError

import pytest

from job_helper.application.browser_session import BrowserSessionError
from job_helper.application.run_brake import RiskDetectedError, RunBlockedError
from job_helper.domain.fit_score import FitScore
from job_helper.domain.modality import Modality
from job_helper.domain.risk_signal import RiskSignal
from job_helper.domain.shortlist import ScoredOffer, Shortlist
from job_helper.infrastructure.ai.semantic_memory import MemorySettingsError
from job_helper.infrastructure.notifications import (
    telegram_notifier as telegram_notifier_module,
)
from job_helper.infrastructure.storage.shortlist_snapshot import (
    JsonShortlistSnapshotStore,
)
from job_helper.shared.errors import DomainError, Kind

list_module = importlib.import_module("job_helper.bootstrap.list_daily_shortlist")
list_daily_shortlist = list_module.list_daily_shortlist
first_login = list_module.first_login
DailyShortlistError = list_module.DailyShortlistError

FAKE_BASE_URL = "http://127.0.0.1:11434"
FAKE_TELEGRAM_TOKEN = "0123456789:ABCDEF_fake_bot_token_for_tests"
FAKE_TELEGRAM_CHAT_ID = "-1001234567890"
SECRET_IN_ERROR = "secreto-ficticio-28-en-mensaje-tecnico"
PAGE = object()


def _environ() -> dict[str, str]:
    return {"OLLAMA_BASE_URL": FAKE_BASE_URL}


def _paths(tmp_path: Path) -> dict[str, Path]:
    return {
        "profile_path": tmp_path / "profile.md",
        "criteria_path": tmp_path / "criteria.yaml",
        "data_dir": tmp_path / "data",
    }


class FakeChromeSession:
    """Doble de `ChromeSession`: registra las llamadas y puede fallar al conectar."""

    instances: list[FakeChromeSession] = []
    fail_on: str | None = None
    error: BaseException | None = None

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.thread_id: int | None = None
        self.loop_running: bool | None = None
        FakeChromeSession.instances.append(self)

    def connect(self) -> None:
        self.calls.append("connect")
        self.thread_id = threading.get_ident()
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            self.loop_running = False
        else:
            self.loop_running = True
        if FakeChromeSession.fail_on == "connect":
            raise FakeChromeSession.error or RuntimeError("fallo")

    def new_page(self) -> object:
        self.calls.append("new_page")
        if FakeChromeSession.fail_on == "new_page":
            raise FakeChromeSession.error or RuntimeError("fallo")
        return PAGE

    def first_login(self) -> None:
        self.calls.append("first_login")
        if FakeChromeSession.fail_on == "first_login":
            raise FakeChromeSession.error or RuntimeError("fallo")

    def close(self) -> None:
        self.calls.append("close")

    def keep_open(self) -> None:
        self.calls.append("keep_open")


class FakeService:
    """Doble del caso de uso: devuelve una shortlist o lanza un error."""

    def __init__(
        self, result: Shortlist | None = None, error: BaseException | None = None
    ):
        self.result = result if result is not None else Shortlist(offers=())
        self.error = error
        self.commands: list[object] = []

    def __call__(self, command: object) -> Shortlist:
        self.commands.append(command)
        if self.error is not None:
            raise self.error
        return self.result


@pytest.fixture(autouse=True)
def _reset_fake_chrome(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeChromeSession.instances = []
    FakeChromeSession.fail_on = None
    FakeChromeSession.error = None
    monkeypatch.setattr(list_module, "ChromeSession", FakeChromeSession)
    monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)
    monkeypatch.delenv("OLLAMA_EMBEDDING_MODEL", raising=False)
    monkeypatch.delenv("OLLAMA_EMBEDDING_DIMS", raising=False)
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)


@pytest.fixture
def service_calls(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Sustituye la fábrica del caso de uso y registra sus argumentos."""
    recorded: dict[str, Any] = {"kwargs": None, "service": FakeService()}

    def fake_build(**kwargs: Any) -> FakeService:
        recorded["kwargs"] = kwargs
        return recorded["service"]

    monkeypatch.setattr(list_module, "build_daily_shortlist_service", fake_build)
    return recorded


@pytest.mark.parametrize(
    "environ",
    [{}, {"OLLAMA_BASE_URL": "   "}, {"OLLAMA_BASE_URL": ""}],
    ids=["vacio", "en_blanco", "cadena_vacia"],
)
def test_sin_url_de_ollama_ejecuta_sin_memoria(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    service_calls: dict[str, Any],
    environ: dict[str, str],
) -> None:
    """Escenario 1 y CB-01: sin URL en `environ`, no hay ajustes y se ejecuta."""
    # La URL de `os.environ` no cuenta cuando llega un `environ`.
    monkeypatch.setenv("OLLAMA_BASE_URL", FAKE_BASE_URL)

    list_daily_shortlist(environ=environ, **_paths(tmp_path))

    assert service_calls["kwargs"]["memory_settings"] is None
    assert len(service_calls["service"].commands) == 1
    assert FakeChromeSession.instances[0].calls == ["connect", "new_page", "close"]


@pytest.mark.parametrize("dims", ["abc", "0", "-3", "768.5"])
def test_dimensiones_invalidas_paran_antes_de_chrome(
    tmp_path: Path,
    service_calls: dict[str, Any],
    dims: str,
) -> None:
    """Escenario 4: dimensiones inválidas nombran la variable, sin su valor."""
    environ = {"OLLAMA_BASE_URL": FAKE_BASE_URL, "OLLAMA_EMBEDDING_DIMS": dims}

    with pytest.raises(DailyShortlistError) as caught:
        list_daily_shortlist(environ=environ, **_paths(tmp_path))

    assert "OLLAMA_EMBEDDING_DIMS" in caught.value.message
    assert dims not in caught.value.message
    assert FakeChromeSession.instances == []
    assert service_calls["kwargs"] is None


def test_url_de_ollama_invalida_para_antes_de_chrome(
    tmp_path: Path,
    service_calls: dict[str, Any],
) -> None:
    """Escenario 5: una URL que no es http o https se nombra y Chrome no se abre."""
    environ = {"OLLAMA_BASE_URL": "ftp://x.test"}

    with pytest.raises(DailyShortlistError) as caught:
        list_daily_shortlist(environ=environ, **_paths(tmp_path))

    assert "OLLAMA_BASE_URL" in caught.value.message
    assert "ftp://x.test" not in caught.value.message
    assert FakeChromeSession.instances == []
    assert service_calls["kwargs"] is None


def test_cierra_sesion_en_error_y_usa_environ_recibido(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    service_calls: dict[str, Any],
) -> None:
    """Escenario 8: cierra la sesión y usa el `environ` recibido."""
    # `os.environ` no tiene la configuración: si la función la leyera, fallaría antes.
    monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)
    FakeChromeSession.fail_on = "connect"
    FakeChromeSession.error = BrowserSessionError(message="Chrome no respondió.")

    with pytest.raises(DailyShortlistError) as caught:
        list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    session = FakeChromeSession.instances[0]
    assert session.calls == ["connect", "close"]
    assert caught.value.message == "Chrome no respondió."
    assert service_calls["kwargs"] is None
    assert str(caught.value) == "Chrome no respondió."


def test_fallo_de_chrome_cierra_lo_abierto(
    tmp_path: Path,
    service_calls: dict[str, Any],
) -> None:
    """CB-03: si la conexión CDP falla, la sesión se cierra."""
    FakeChromeSession.fail_on = "connect"
    FakeChromeSession.error = BrowserSessionError(
        message="No se pudo conectar con Chrome.",
        hint="Vuelve a intentarlo.",
    )

    with pytest.raises(DailyShortlistError) as caught:
        list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    assert FakeChromeSession.instances[0].calls[-1] == "close"
    assert caught.value.message == str(FakeChromeSession.error)


def test_run_blocked_muestra_su_mensaje(
    tmp_path: Path,
    service_calls: dict[str, Any],
) -> None:
    """CB-04: `RunBlockedError` sale con su mensaje y cierra la sesión."""
    service_calls["service"] = FakeService(
        error=RunBlockedError("La ejecución anterior quedó bloqueada.")
    )

    with pytest.raises(DailyShortlistError) as caught:
        list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    assert caught.value.message == "La ejecución anterior quedó bloqueada."
    assert FakeChromeSession.instances[0].calls[-1] == "close"


def test_risk_detected_muestra_su_mensaje(
    tmp_path: Path,
    service_calls: dict[str, Any],
) -> None:
    """CB-04: un `RiskDetectedError` sale con el texto de su señal, sin traza."""
    signal = next(iter(RiskSignal))
    service_calls["service"] = FakeService(error=RiskDetectedError(signal))

    with pytest.raises(DailyShortlistError) as caught:
        list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    assert caught.value.message.startswith(str(RiskDetectedError(signal)))
    assert "Traceback" not in caught.value.message


@pytest.mark.parametrize("signal", list(RiskSignal))
def test_risk_detected_deja_chrome_abierto(
    tmp_path: Path,
    service_calls: dict[str, Any],
    signal: RiskSignal,
) -> None:
    """Escenario 1 y CB-03: cualquier señal de riesgo deja Chrome abierto."""
    service_calls["service"] = FakeService(error=RiskDetectedError(signal))

    with pytest.raises(DailyShortlistError):
        list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    session = FakeChromeSession.instances[0]
    assert session.calls == ["connect", "new_page", "keep_open"]
    assert "close" not in session.calls


@pytest.mark.parametrize(
    "error",
    [
        RunBlockedError("La ejecución anterior quedó bloqueada."),
        DomainError(
            kind=Kind.CONFLICT,
            code="offer.state",
            message="El estado de la oferta no se pudo guardar.",
            entity="offer",
            field="state",
        ),
        RuntimeError(f"fallo con {SECRET_IN_ERROR}"),
    ],
    ids=["bloqueo_previo", "dominio", "tecnico"],
)
def test_otros_errores_cierran_chrome(
    tmp_path: Path,
    service_calls: dict[str, Any],
    error: BaseException,
) -> None:
    """Escenario 2: cualquier error que no es una señal de riesgo cierra Chrome."""
    service_calls["service"] = FakeService(error=error)

    with pytest.raises(DailyShortlistError):
        list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    session = FakeChromeSession.instances[0]
    assert session.calls == ["connect", "new_page", "close"]
    assert "keep_open" not in session.calls


def test_fallo_de_chrome_al_conectar_cierra_sin_keep_open(
    tmp_path: Path,
    service_calls: dict[str, Any],
) -> None:
    """Escenario 2: un fallo de Chrome al conectar cierra la sesión."""
    FakeChromeSession.fail_on = "connect"
    FakeChromeSession.error = BrowserSessionError(message="Chrome no respondió.")

    with pytest.raises(DailyShortlistError):
        list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    session = FakeChromeSession.instances[0]
    assert session.calls == ["connect", "close"]


def test_aviso_de_riesgo_incluye_instrucciones_de_recuperacion(
    tmp_path: Path,
    service_calls: dict[str, Any],
) -> None:
    """Escenario 3: el aviso dice qué hacer tras una señal de riesgo."""
    signal = RiskSignal.CAPTCHA
    service_calls["service"] = FakeService(error=RiskDetectedError(signal))

    with pytest.raises(DailyShortlistError) as caught:
        list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    message = caught.value.message
    assert message.startswith(str(RiskDetectedError(signal)))
    assert message.count(str(RiskDetectedError(signal))) == 1
    assert "invisible" in message
    assert "iframe" in message
    assert "ventana de Chrome que sigue abierta" in message
    assert "cierra Chrome" in message
    assert "data/run-block" in message
    assert "vuelve a ejecutar la celda" in message


@pytest.mark.parametrize(
    "signal",
    [RiskSignal.UNUSUAL_ACTIVITY, RiskSignal.SESSION_CLOSED],
)
def test_actividad_inusual_y_sesion_cerrada_dejan_chrome_abierto(
    tmp_path: Path,
    service_calls: dict[str, Any],
    signal: RiskSignal,
) -> None:
    """CB-03: las otras dos señales también dejan Chrome abierto y añaden el aviso."""
    service_calls["service"] = FakeService(error=RiskDetectedError(signal))

    with pytest.raises(DailyShortlistError) as caught:
        list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    session = FakeChromeSession.instances[0]
    assert session.calls[-1] == "keep_open"
    assert str(RiskDetectedError(signal)) in caught.value.message
    assert "data/run-block" in caught.value.message
    assert "vuelve a ejecutar la celda" in caught.value.message


def test_error_tecnico_sale_con_texto_generico_sin_causa(
    tmp_path: Path,
    service_calls: dict[str, Any],
) -> None:
    """Escenario 5 y CB-05: un error técnico no copia su mensaje."""
    service_calls["service"] = FakeService(
        error=RuntimeError(f"fallo con {SECRET_IN_ERROR} y {FAKE_BASE_URL}")
    )

    with pytest.raises(DailyShortlistError) as caught:
        list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    message = caught.value.message
    assert message == (
        "No se pudo listar las ofertas por un error técnico. "
        "Revisa la configuración local y vuelve a intentarlo."
    )
    assert SECRET_IN_ERROR not in message
    assert FAKE_BASE_URL not in message
    assert FakeChromeSession.instances[0].calls[-1] == "close"


def test_error_de_dominio_conocido_conserva_su_mensaje(
    tmp_path: Path,
    service_calls: dict[str, Any],
) -> None:
    """Un `DomainError` ya lleva mensaje propio: se muestra tal cual."""
    error = DomainError(
        kind=Kind.CONFLICT,
        code="offer.state",
        message="El estado de la oferta no se pudo guardar.",
        entity="offer",
        field="state",
    )
    service_calls["service"] = FakeService(error=error)

    with pytest.raises(DailyShortlistError) as caught:
        list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    assert caught.value.message == "El estado de la oferta no se pudo guardar."


def test_skips_telegram_without_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    service_calls: dict[str, Any],
) -> None:
    """Escenario 3: sin variables de Telegram no se llama a la API."""
    shortlist = Shortlist(offers=())

    def forbidden_urlopen(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("Telegram no debe llamarse sin credenciales")

    monkeypatch.setattr(telegram_notifier_module, "urlopen", forbidden_urlopen)
    service_calls["service"] = FakeService(result=shortlist)

    result = list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    assert result is shortlist


@pytest.mark.parametrize(
    ("extra", "missing"),
    [
        ({"TELEGRAM_BOT_TOKEN": FAKE_TELEGRAM_TOKEN}, "TELEGRAM_CHAT_ID"),
        ({"TELEGRAM_CHAT_ID": FAKE_TELEGRAM_CHAT_ID}, "TELEGRAM_BOT_TOKEN"),
    ],
)
def test_fails_before_chrome_when_telegram_incomplete(
    tmp_path: Path,
    service_calls: dict[str, Any],
    extra: dict[str, str],
    missing: str,
) -> None:
    """Escenario 4: una sola variable de Telegram para antes de Chrome."""
    environ = {**_environ(), **extra}

    with pytest.raises(DailyShortlistError) as caught:
        list_daily_shortlist(environ=environ, **_paths(tmp_path))

    assert missing in caught.value.message
    assert FAKE_TELEGRAM_TOKEN not in caught.value.message
    assert FAKE_TELEGRAM_CHAT_ID not in caught.value.message
    assert FakeChromeSession.instances == []
    assert service_calls["kwargs"] is None


def test_devuelve_shortlist_si_telegram_falla(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    service_calls: dict[str, Any],
) -> None:
    """Escenario 5: un fallo de red en Telegram no altera la shortlist devuelta."""
    shortlist = Shortlist(offers=())
    service_calls["service"] = FakeService(result=shortlist)
    environ = {
        **_environ(),
        "TELEGRAM_BOT_TOKEN": FAKE_TELEGRAM_TOKEN,
        "TELEGRAM_CHAT_ID": FAKE_TELEGRAM_CHAT_ID,
    }

    def refused(*_args: object, **_kwargs: object) -> object:
        raise URLError("red caída")

    monkeypatch.setattr(telegram_notifier_module, "urlopen", refused)

    result = list_daily_shortlist(environ=environ, **_paths(tmp_path))

    assert result is shortlist
    assert FakeChromeSession.instances[0].calls[-1] == "close"


def _scored_offer(linkedin_id: str) -> ScoredOffer:
    total = 88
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
        title=f"Oferta {linkedin_id}",
        company="Ejemplo Software S.L.",
        modality=Modality.REMOTE,
        url=f"https://www.linkedin.com/jobs/view/{linkedin_id}",
        location="Madrid",
        company_trust_signals=(),
        company_size=None,
        fit=fit,
    )


def test_persiste_instantanea_tras_shortlist_exitosa(
    tmp_path: Path,
    service_calls: dict[str, Any],
) -> None:
    """RF-01: tras una shortlist feliz se guarda `data/last-shortlist.json`."""
    shortlist = Shortlist(offers=(_scored_offer("555"),))
    service_calls["service"] = FakeService(result=shortlist)
    data_dir = _paths(tmp_path)["data_dir"]

    list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    loaded = JsonShortlistSnapshotStore(data_dir / "last-shortlist.json").load()
    assert loaded.offers[0].linkedin_id == "555"
    assert loaded.offers[0].fit_total == 88


def test_devuelve_shortlist_y_cierra_sesion(
    tmp_path: Path,
    service_calls: dict[str, Any],
) -> None:
    """Camino feliz: el caso de uso recibe la página y la sesión se cierra al final."""
    shortlist = Shortlist(offers=())
    service_calls["service"] = FakeService(result=shortlist)

    result = list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    assert result is shortlist
    assert FakeChromeSession.instances[0].calls == [
        "connect",
        "new_page",
        "close",
    ]
    kwargs = service_calls["kwargs"]
    assert kwargs["page"] is PAGE
    assert kwargs["memory_settings"].base_url == FAKE_BASE_URL
    assert kwargs["memory_settings"].embedding_model == "nomic-embed-text"
    assert kwargs["memory_settings"].embedding_dims == 768
    assert kwargs["data_dir"] == _paths(tmp_path)["data_dir"]
    assert kwargs["profile_path"] == _paths(tmp_path)["profile_path"]
    assert kwargs["criteria_path"] == _paths(tmp_path)["criteria_path"]
    assert len(service_calls["service"].commands) == 1


def test_ajustes_con_error_conocido_salen_con_su_mensaje(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Un `MemorySettingsError` es conocido: sale con su mensaje y sin abrir Chrome."""

    def fail_from_env(_environ: Any) -> None:
        raise MemorySettingsError("Falta la variable OLLAMA_BASE_URL.")

    monkeypatch.setattr(
        list_module.MemorySettings, "from_env", staticmethod(fail_from_env)
    )

    with pytest.raises(DailyShortlistError) as caught:
        list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    assert caught.value.message == "Falta la variable OLLAMA_BASE_URL."
    assert FakeChromeSession.instances == []


def test_chrome_no_arranca_dentro_del_loop_de_asyncio(
    tmp_path: Path,
    service_calls: dict[str, Any],
) -> None:
    """En Jupyter hay un loop activo: Chrome debe trabajar en otro hilo sin él."""

    async def from_notebook() -> Shortlist:
        return list_daily_shortlist(environ=_environ(), **_paths(tmp_path))

    asyncio.run(from_notebook())

    session = FakeChromeSession.instances[0]
    assert session.thread_id != threading.get_ident()
    assert session.loop_running is False
    assert session.calls == ["connect", "new_page", "close"]


def test_first_login_abre_chrome_con_el_perfil_dedicado() -> None:
    """El primer login abre Chrome y espera, sin caso de uso ni conexión CDP."""
    first_login()

    assert FakeChromeSession.instances[0].calls == ["first_login"]


def test_first_login_muestra_el_mensaje_conocido() -> None:
    """Un `BrowserSessionError` del primer login sale con su mensaje."""
    message = "No se pudo arrancar el navegador."
    FakeChromeSession.fail_on = "first_login"
    FakeChromeSession.error = BrowserSessionError(message=message)

    with pytest.raises(DailyShortlistError) as caught:
        first_login()

    assert caught.value.message == message


def test_first_login_no_muestra_detalles_tecnicos() -> None:
    """Un error técnico con un secreto sale con el texto genérico fijo."""
    FakeChromeSession.fail_on = "first_login"
    FakeChromeSession.error = RuntimeError(SECRET_IN_ERROR)

    with pytest.raises(DailyShortlistError) as caught:
        first_login()

    assert caught.value.message == list_module._GENERIC_MESSAGE
    assert SECRET_IN_ERROR not in caught.value.message
