"""Pruebas de `Mem0SemanticMemory` con un doble de Mem0, sin red (issue #20, TASK-19).

Todos los valores son ficticios. No se construye Mem0 real ni se abre Qdrant.
"""

from __future__ import annotations

import dataclasses
import os
import subprocess
import sys
import traceback
from pathlib import Path
from typing import Any

import pytest

import job_helper
from job_helper.application.semantic_memory import OfferMemory, SemanticMemory
from job_helper.infrastructure.ai import semantic_memory as module
from job_helper.infrastructure.ai.semantic_memory import (
    EMBEDDING_MODEL,
    OFFERS_USER_ID,
    PROFILE_USER_ID,
    AiSettings,
    AiSettingsError,
    Mem0SemanticMemory,
    SemanticMemoryError,
    build_mem0_memory,
)

FAKE_KEY = "clave-ficticia-no-real-0001"
FAKE_BASE_URL = "https://api.opencode.test/v1"
FAKE_PROFILE = "PERFIL-FICTICIO: Python y SQL. Contacto interno: no aplica."
FAKE_CONTACT = "Contacto Ficticio Dominguez"


FAKE_ADD_RESULT: dict[str, Any] = {
    "results": [{"id": "mem-ficticio-1", "event": "ADD"}]
}


class FakeMem0:
    """Doble de `mem0.Memory`: registra las llamadas en orden.

    `add_result` es lo que devuelve `add`; por defecto, un resultado con ID.
    """

    def __init__(self, add_result: Any = FAKE_ADD_RESULT) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self._add_result = add_result

    def add(
        self,
        messages: list[dict[str, str]],
        *,
        user_id: str,
        metadata: dict[str, Any] | None = None,
        infer: bool = True,
    ) -> Any:
        self.calls.append(
            (
                "add",
                {
                    "messages": messages,
                    "user_id": user_id,
                    "metadata": metadata,
                    "infer": infer,
                },
            )
        )
        return self._add_result

    def delete_all(self, *, user_id: str) -> None:
        self.calls.append(("delete_all", {"user_id": user_id}))


class FailingMem0:
    """Doble que falla con un texto que contiene la clave y el perfil."""

    def add(self, messages: list[dict[str, str]], **_: Any) -> None:
        raise RuntimeError(f"fallo con {FAKE_KEY} y {messages[0]['content']}")

    def delete_all(self, **_: Any) -> None:
        raise RuntimeError(f"fallo con {FAKE_KEY} y {FAKE_PROFILE}")


def _settings(**overrides: str) -> AiSettings:
    values: dict[str, str] = {"base_url": FAKE_BASE_URL, "api_key": FAKE_KEY}
    values.update(overrides)
    return AiSettings(**values)


def _offer(**overrides: Any) -> OfferMemory:
    values: dict[str, Any] = {
        "linkedin_id": "3001",
        "title": "Analista de datos",
        "company": "Empresa Ficticia",
        "url": "https://www.linkedin.com/jobs/view/3001",
        "description": "Descripción ficticia del puesto.",
        "total": 82,
    }
    values.update(overrides)
    return OfferMemory(**values)


def test_adapter_satisfies_semantic_memory_port() -> None:
    assert isinstance(Mem0SemanticMemory(FakeMem0()), SemanticMemory)


def test_profile_is_replaced_with_delete_before_add() -> None:
    fake = FakeMem0()
    memory = Mem0SemanticMemory(fake)

    memory.remember_profile(FAKE_PROFILE)
    memory.remember_profile("PERFIL-FICTICIO v2")

    assert [name for name, _ in fake.calls] == [
        "delete_all",
        "add",
        "delete_all",
        "add",
    ]
    assert fake.calls[0] == ("delete_all", {"user_id": PROFILE_USER_ID})
    add_kwargs = fake.calls[1][1]
    assert add_kwargs["user_id"] == PROFILE_USER_ID
    assert add_kwargs["messages"] == [{"role": "user", "content": FAKE_PROFILE}]


def test_offer_record_has_no_hiring_contact_field() -> None:
    names = {field.name for field in dataclasses.fields(OfferMemory)}
    assert "hiring_contact" not in names


def test_offer_record_never_carries_hiring_contact() -> None:
    fake = FakeMem0()
    Mem0SemanticMemory(fake).remember_offer(_offer())

    assert len(fake.calls) == 1
    name, kwargs = fake.calls[0]
    assert name == "add"
    assert kwargs["user_id"] == OFFERS_USER_ID
    assert kwargs["metadata"] == {
        "linkedin_id": "3001",
        "company": "Empresa Ficticia",
        "url": "https://www.linkedin.com/jobs/view/3001",
        "total": 82,
    }
    text = kwargs["messages"][0]["content"]
    assert FAKE_CONTACT not in text
    assert "Título: Analista de datos" in text
    assert "Descripción: Descripción ficticia del puesto." in text


def test_offer_text_sent_to_model_has_only_title_and_description() -> None:
    """RF-16: el contenido enviado a la API es solo título y descripción."""
    fake = FakeMem0()
    Mem0SemanticMemory(fake).remember_offer(_offer())

    text = fake.calls[0][1]["messages"][0]["content"]
    assert text == (
        "Título: Analista de datos\nDescripción: Descripción ficticia del puesto."
    )
    for forbidden in (
        "3001",
        "Empresa Ficticia",
        "https://www.linkedin.com/jobs/view/3001",
        "82",
        FAKE_CONTACT,
    ):
        assert forbidden not in text


def test_offer_without_description_gets_placeholder() -> None:
    fake = FakeMem0()
    Mem0SemanticMemory(fake).remember_offer(_offer(description=None))

    text = fake.calls[0][1]["messages"][0]["content"]
    assert "Sin descripción." in text


def test_profile_and_offer_are_added_with_infer_false() -> None:
    """R1: perfil y oferta se guardan sin inferencia, con el texto original."""
    fake = FakeMem0()
    memory = Mem0SemanticMemory(fake)

    memory.remember_profile(FAKE_PROFILE)
    memory.remember_offer(_offer())

    adds = [kwargs for name, kwargs in fake.calls if name == "add"]
    assert len(adds) == 2
    assert all(kwargs["infer"] is False for kwargs in adds)

    profile_add, offer_add = adds
    assert profile_add["user_id"] == PROFILE_USER_ID
    assert profile_add["messages"] == [{"role": "user", "content": FAKE_PROFILE}]
    assert offer_add["user_id"] == OFFERS_USER_ID
    assert offer_add["messages"] == [
        {
            "role": "user",
            "content": (
                "Título: Analista de datos\n"
                "Descripción: Descripción ficticia del puesto."
            ),
        }
    ]


@pytest.mark.parametrize(
    "add_result",
    [
        {"results": []},
        {},
        None,
        {"results": [{"event": "NONE"}]},
    ],
)
@pytest.mark.parametrize(
    ("save", "subject"),
    [
        (lambda memory: memory.remember_profile(FAKE_PROFILE), "el perfil"),
        (lambda memory: memory.remember_offer(_offer()), "la oferta"),
    ],
    ids=["profile", "offer"],
)
def test_empty_add_result_raises_naming_the_datum(
    add_result: Any, save: Any, subject: str
) -> None:
    """R2: sin resultado con ID, el error nombra el dato y no trae texto ni clave."""
    memory = Mem0SemanticMemory(FakeMem0(add_result=add_result))

    with pytest.raises(SemanticMemoryError) as excinfo:
        save(memory)

    message = str(excinfo.value)
    assert subject in message
    assert FAKE_KEY not in message
    assert FAKE_PROFILE not in message
    assert "Descripción ficticia" not in message
    assert "Título" not in message


class _CapturingMemoryClass:
    """Doble de `mem0.Memory` que guarda la config y el valor de telemetría."""

    captured: dict[str, Any] = {}

    @staticmethod
    def from_config(config: dict[str, Any]) -> str:
        _CapturingMemoryClass.captured["config"] = config
        _CapturingMemoryClass.captured["telemetry"] = os.environ.get("MEM0_TELEMETRY")
        return "memoria-doble"


@pytest.fixture
def capturing_mem0(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Sustituye `Memory` por el doble y limpia la variable de telemetría."""
    _CapturingMemoryClass.captured = {}
    monkeypatch.delenv("MEM0_TELEMETRY", raising=False)
    monkeypatch.setattr(module, "Memory", _CapturingMemoryClass)
    return _CapturingMemoryClass.captured


def test_models_and_qdrant_url_are_passed_to_mem0(
    tmp_path: Path, capturing_mem0: dict[str, Any]
) -> None:
    settings = _settings(
        chat_model="opencode-go/modelo-ficticio",
        qdrant_url="http://127.0.0.1:6399",
    )

    built = build_mem0_memory(settings, history_db_path=tmp_path / "mem0_history.db")

    assert built == "memoria-doble"
    config = capturing_mem0["config"]
    assert config["llm"]["provider"] == "openai"
    assert config["llm"]["config"]["model"] == "opencode-go/modelo-ficticio"
    assert config["llm"]["config"]["openai_base_url"] == FAKE_BASE_URL
    assert config["embedder"]["provider"] == "openai"
    assert config["embedder"]["config"]["model"] == EMBEDDING_MODEL
    assert config["embedder"]["config"]["openai_base_url"] == FAKE_BASE_URL
    assert config["vector_store"]["provider"] == "qdrant"
    assert config["vector_store"]["config"]["url"] == "http://127.0.0.1:6399"


def test_history_db_stays_in_data_dir(
    tmp_path: Path,
    capturing_mem0: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """El historial va a `data_dir`, no a `~/.mem0/` ni a `$MEM0_DIR` (RF-24)."""
    mem0_home = tmp_path / "mem0-home"
    monkeypatch.setenv("MEM0_DIR", str(mem0_home))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    data_dir = tmp_path / "data"
    expected = data_dir / "mem0_history.db"

    build_mem0_memory(_settings(), history_db_path=expected)

    history = Path(capturing_mem0["config"]["history_db_path"])
    assert history == expected
    assert history.relative_to(data_dir) == Path("mem0_history.db")
    assert not history.is_relative_to(mem0_home)
    assert not history.is_relative_to(tmp_path / "home" / ".mem0")


def test_telemetry_is_disabled_when_client_is_built(
    tmp_path: Path, capturing_mem0: dict[str, Any]
) -> None:
    """`MEM0_TELEMETRY` vale `False` en el momento de crear el cliente (RF-25)."""
    build_mem0_memory(_settings(), history_db_path=tmp_path / "h.db")

    assert capturing_mem0["telemetry"] == "False"


def test_telemetry_is_set_before_mem0_is_imported(tmp_path: Path) -> None:
    """La asignación precede al `import` de Mem0, medido con un Mem0 de prueba.

    Un paquete `mem0` ficticio registra `MEM0_TELEMETRY` al importarse. Se ejecuta
    en un intérprete nuevo, sin red ni Mem0 real.
    """
    stub_dir = tmp_path / "stub"
    (stub_dir / "mem0").mkdir(parents=True)
    (stub_dir / "mem0" / "__init__.py").write_text(
        "import os\n"
        "IMPORTED_WITH = os.environ.get('MEM0_TELEMETRY')\n"
        "class Memory:\n"
        "    pass\n",
        encoding="utf-8",
    )
    env = {key: value for key, value in os.environ.items() if key != "MEM0_TELEMETRY"}
    env["PYTHONPATH"] = os.pathsep.join([str(stub_dir), *sys.path])

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import job_helper.infrastructure.ai.semantic_memory as m  # noqa\n"
            "import mem0\n"
            "print(mem0.IMPORTED_WITH)",
        ],
        env=env,
        capture_output=True,
        text=True,
        check=True,
        timeout=120,
    )

    assert result.stdout.strip().splitlines()[-1] == "False"


_SRC_DIR = Path(job_helper.__file__).resolve().parents[1]
_REPORT_MEM0_DIR = (
    "import os\n"
    "import job_helper.infrastructure.ai.semantic_memory\n"
    "import mem0.memory.setup as setup\n"
    "print(os.environ['MEM0_DIR'])\n"
    "print(setup.mem0_dir)\n"
)


def _run_in_new_process(
    cwd: Path, home: Path, code: str, *, mem0_dir: str | None = None
) -> list[str]:
    """Ejecuta `code` en un intérprete nuevo, con `cwd` y `HOME` temporales.

    Quita `MEM0_DIR` del entorno heredado; `mem0_dir` la fija solo si se pasa.
    Devuelve las dos últimas líneas de la salida.
    """
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in {"MEM0_DIR", "MEM0_TELEMETRY"}
    }
    env["HOME"] = str(home)
    env["PYTHONPATH"] = str(_SRC_DIR)
    if mem0_dir is not None:
        env["MEM0_DIR"] = mem0_dir
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        check=True,
        timeout=120,
    )
    return result.stdout.strip().splitlines()[-2:]


def test_mem0_dir_is_set_before_mem0_is_imported(tmp_path: Path) -> None:
    """R3 y CB-11: en un proceso nuevo, Mem0 deja su configuración en data/mem0.

    Usa el Mem0 real instalado, sin red: al importarse crea su carpeta de
    configuración en el directorio de trabajo, no en `~/.mem0`.
    """
    cwd = tmp_path / "trabajo"
    home = tmp_path / "home"
    cwd.mkdir()
    home.mkdir()

    output = _run_in_new_process(cwd, home, _REPORT_MEM0_DIR)

    assert output == ["data/mem0", "data/mem0"]
    assert (cwd / "data" / "mem0").is_dir()
    assert not (home / ".mem0").exists()


def test_mem0_dir_overrides_the_environment(tmp_path: Path) -> None:
    """CB-10: un `MEM0_DIR` previo en el entorno no cambia la ruta de Mem0."""
    cwd = tmp_path / "trabajo"
    home = tmp_path / "home"
    cwd.mkdir()
    home.mkdir()
    ajena = tmp_path / "ajena"

    output = _run_in_new_process(cwd, home, _REPORT_MEM0_DIR, mem0_dir=str(ajena))

    assert output == ["data/mem0", "data/mem0"]
    assert (cwd / "data" / "mem0").is_dir()
    assert not ajena.exists()


def test_embedding_model_is_fixed_and_qdrant_default_is_localhost() -> None:
    settings = _settings()

    assert settings.embedding_model == "text-embedding-3-small"
    assert settings.qdrant_url == "http://127.0.0.1:6334"


def test_chat_model_defaults_to_opencode_hy4_flash() -> None:
    assert _settings().chat_model == "opencode-go/hy4-flash"


def test_from_env_uses_default_chat_model_when_unset() -> None:
    settings = AiSettings.from_env(
        {"OPENCODE_BASE_URL": FAKE_BASE_URL, "OPENCODE_API_KEY": FAKE_KEY}
    )

    assert settings.chat_model == "opencode-go/hy4-flash"
    assert settings.base_url == FAKE_BASE_URL


def test_from_env_uses_default_chat_model_when_blank() -> None:
    settings = AiSettings.from_env(
        {
            "OPENCODE_BASE_URL": FAKE_BASE_URL,
            "OPENCODE_API_KEY": FAKE_KEY,
            "OPENCODE_CHAT_MODEL": "   ",
        }
    )

    assert settings.chat_model == "opencode-go/hy4-flash"


def test_from_env_reads_chat_model_when_set() -> None:
    settings = AiSettings.from_env(
        {
            "OPENCODE_BASE_URL": FAKE_BASE_URL,
            "OPENCODE_API_KEY": FAKE_KEY,
            "OPENCODE_CHAT_MODEL": "opencode-go/otro-ficticio",
        }
    )

    assert settings.chat_model == "opencode-go/otro-ficticio"


@pytest.mark.parametrize("missing", ["OPENCODE_BASE_URL", "OPENCODE_API_KEY"])
def test_missing_setting_names_the_variable_not_a_value(missing: str) -> None:
    env = {"OPENCODE_BASE_URL": FAKE_BASE_URL, "OPENCODE_API_KEY": FAKE_KEY}
    del env[missing]

    with pytest.raises(AiSettingsError) as excinfo:
        AiSettings.from_env(env)

    assert missing in str(excinfo.value)
    assert FAKE_KEY not in str(excinfo.value)


def test_api_key_is_not_in_repr() -> None:
    settings = _settings()

    assert FAKE_KEY not in repr(settings)
    assert FAKE_KEY not in str(settings)


def test_errors_do_not_expose_api_key_or_profile() -> None:
    memory = Mem0SemanticMemory(FailingMem0())

    with pytest.raises(SemanticMemoryError) as excinfo:
        memory.remember_profile(FAKE_PROFILE)

    rendered = "".join(traceback.format_exception(excinfo.value))
    for text in (str(excinfo.value), repr(excinfo.value), rendered):
        assert FAKE_KEY not in text
        assert FAKE_PROFILE not in text


def test_offer_error_does_not_expose_description_or_key() -> None:
    memory = Mem0SemanticMemory(FailingMem0())
    record = _offer(description="DESCRIPCION-FICTICIA-SECRETA")

    with pytest.raises(SemanticMemoryError) as excinfo:
        memory.remember_offer(record)

    rendered = "".join(traceback.format_exception(excinfo.value))
    for text in (str(excinfo.value), repr(excinfo.value), rendered):
        assert FAKE_KEY not in text
        assert "DESCRIPCION-FICTICIA-SECRETA" not in text
