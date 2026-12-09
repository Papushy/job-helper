"""Pruebas de la memoria semántica: ajustes, Mem0 con Ollama y memoria tolerante.

Todos los valores son ficticios. No se construye Mem0 real ni se abre Qdrant.
"""

from __future__ import annotations

import dataclasses
import logging
import os
import sqlite3
import subprocess
import sys
import traceback
import types
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

import job_helper
from job_helper.application.semantic_memory import OfferMemory, SemanticMemory
from job_helper.infrastructure.ai.semantic_memory import (
    CHAT_MODEL,
    OFFERS_USER_ID,
    PLACEHOLDER_KEY,
    PROFILE_USER_ID,
    BestEffortSemanticMemory,
    DisabledSemanticMemory,
    Mem0SemanticMemory,
    MemorySettings,
    MemorySettingsError,
    SemanticMemoryError,
    build_mem0_memory,
    collection_name,
)

FAKE_KEY = "valor-ficticio-no-real-0001"
FAKE_BASE_URL = "http://ollama.test:11434"
FAKE_PROFILE = "PERFIL-FICTICIO: Python y SQL. Contacto interno: no aplica."
FAKE_CONTACT = "Contacto Ficticio Dominguez"
FAKE_BAD_URL = "valor-no-url-ficticio"
_SRC_DIR = Path(job_helper.__file__).resolve().parents[1]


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


def _settings(**overrides: Any) -> MemorySettings:
    values: dict[str, Any] = {"base_url": FAKE_BASE_URL}
    values.update(overrides)
    return MemorySettings(**values)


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


def _run_python(
    cwd: Path,
    home: Path,
    code: str,
    *args: str,
    extra_env: dict[str, str] | None = None,
) -> list[str]:
    """Ejecuta `code` en un intérprete nuevo, con `cwd` y `HOME` temporales.

    Quita `MEM0_DIR` y `MEM0_TELEMETRY` del entorno heredado. Devuelve las líneas
    de la salida, sin espacios al final.
    """
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in {"MEM0_DIR", "MEM0_TELEMETRY"}
    }
    env["HOME"] = str(home)
    env["PYTHONPATH"] = str(_SRC_DIR)
    env.update(extra_env or {})
    result = subprocess.run(
        [sys.executable, "-c", code, *args],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        check=True,
        timeout=120,
    )
    return result.stdout.strip().splitlines()


# Carga la clase real de Mem0 con la carpeta fijada, sin construir la memoria.
_LOAD_REAL_MEM0 = (
    "import os, sys\n"
    "from pathlib import Path\n"
    "from job_helper.infrastructure.ai import semantic_memory as module\n"
    "module._load_mem0_class(Path(sys.argv[1]))\n"
    "import mem0.memory.setup as setup\n"
    "print(os.environ['MEM0_DIR'])\n"
    "print(setup.mem0_dir)\n"
)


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
    metadata = kwargs["metadata"]
    assert "hiring_contact" not in metadata
    assert FAKE_CONTACT not in str(metadata)
    assert set(metadata) == {"linkedin_id", "company", "url", "total", "saved_at"}
    assert {key: metadata[key] for key in metadata if key != "saved_at"} == {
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
    """Doble de `mem0.Memory` que guarda la config y el entorno al crear el cliente."""

    captured: dict[str, Any] = {}

    @staticmethod
    def from_config(config: dict[str, Any]) -> str:
        _CapturingMemoryClass.captured["config"] = config
        _CapturingMemoryClass.captured["telemetry"] = os.environ.get("MEM0_TELEMETRY")
        _CapturingMemoryClass.captured["mem0_dir"] = os.environ.get("MEM0_DIR")
        return "memoria-doble"


@pytest.fixture
def capturing_mem0(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Pone un módulo `mem0` doble en `sys.modules` y restaura el entorno de Mem0.

    `build_mem0_memory` fija `MEM0_DIR` y `MEM0_TELEMETRY` en `os.environ`. Se
    fijan y se borran aquí antes para que pytest deshaga el cambio al terminar.
    """
    _CapturingMemoryClass.captured = {}
    stub = types.ModuleType("mem0")
    stub.Memory = _CapturingMemoryClass  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "mem0", stub)
    for key in ("MEM0_TELEMETRY", "MEM0_DIR"):
        monkeypatch.setenv(key, "previo")
        monkeypatch.delenv(key)
    return _CapturingMemoryClass.captured


def test_build_mem0_memory_configura_ollama_y_qdrant(
    tmp_path: Path, capturing_mem0: dict[str, Any]
) -> None:
    """Escenario 3: embedder `ollama`, Qdrant con las mismas dimensiones, chat."""
    settings = _settings(
        base_url="http://ollama.test:11434/",
        embedding_model="Modelo-Ficticio:v2",
        embedding_dims=384,
        qdrant_url="http://127.0.0.1:6399",
    )

    built = build_mem0_memory(settings, data_dir=tmp_path)

    assert built == "memoria-doble"
    config = capturing_mem0["config"]
    assert config["embedder"] == {
        "provider": "ollama",
        "config": {
            "model": "Modelo-Ficticio:v2",
            "ollama_base_url": "http://ollama.test:11434/",
            "embedding_dims": 384,
        },
    }
    assert config["vector_store"] == {
        "provider": "qdrant",
        "config": {
            "collection_name": "job_helper_memory_modelo-ficticio_v2_384",
            "embedding_model_dims": 384,
            "url": "http://127.0.0.1:6399",
        },
    }
    assert config["llm"] == {
        "provider": "openai",
        "config": {
            "model": CHAT_MODEL,
            "api_key": PLACEHOLDER_KEY,
            "openai_base_url": "http://ollama.test:11434/v1",
        },
    }


def test_fallo_de_from_config_es_error_de_memoria_sin_causa_ni_valores(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Escenario 7 / CB-03: Ollama o Qdrant caídos salen como `SemanticMemoryError`."""

    class _FailingMemoryClass:
        @staticmethod
        def from_config(config: dict[str, Any]) -> None:
            raise ConnectionError(f"sin conexión a {FAKE_BASE_URL} {FAKE_KEY}")

    stub = types.ModuleType("mem0")
    stub.Memory = _FailingMemoryClass  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "mem0", stub)
    for key in ("MEM0_TELEMETRY", "MEM0_DIR"):
        monkeypatch.setenv(key, "previo")
        monkeypatch.delenv(key)

    with pytest.raises(SemanticMemoryError) as excinfo:
        build_mem0_memory(_settings(), data_dir=tmp_path)

    rendered = "".join(traceback.format_exception(excinfo.value))
    assert "ConnectionError" in str(excinfo.value)
    assert excinfo.value.__cause__ is None
    for text in (str(excinfo.value), repr(excinfo.value), rendered):
        assert FAKE_KEY not in text
        assert FAKE_BASE_URL not in text


def test_config_de_mem0_queda_bajo_data_dir(
    tmp_path: Path,
    capturing_mem0: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Escenario 5: la carpeta de Mem0 es `data_dir/mem0`, no `~/.mem0` (RF-03).

    `build_mem0_memory` crea la carpeta y fija `MEM0_DIR` a esa ruta antes de
    cargar Mem0. El historial va a `data_dir`, no a `$MEM0_DIR` (RF-24).
    """
    mem0_home = tmp_path / "mem0-home"
    monkeypatch.setenv("MEM0_DIR", str(mem0_home))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    data_dir = tmp_path / "data"

    build_mem0_memory(_settings(), data_dir=data_dir)

    assert (data_dir / "mem0").is_dir()
    assert capturing_mem0["mem0_dir"] == str(data_dir / "mem0")
    history = Path(capturing_mem0["config"]["history_db_path"])
    assert history == data_dir / "mem0_history.db"
    assert not history.is_relative_to(mem0_home)
    assert not history.is_relative_to(tmp_path / "home" / ".mem0")


def test_telemetry_is_disabled_when_client_is_built(
    tmp_path: Path, capturing_mem0: dict[str, Any]
) -> None:
    """`MEM0_TELEMETRY` vale `False` en el momento de crear el cliente (RF-25)."""
    build_mem0_memory(_settings(), data_dir=tmp_path)

    assert capturing_mem0["telemetry"] == "False"


def test_data_dir_relative_raises_without_the_path(
    capturing_mem0: dict[str, Any],
) -> None:
    """Una carpeta de datos relativa se rechaza sin nombrar la ruta."""
    with pytest.raises(SemanticMemoryError) as excinfo:
        build_mem0_memory(_settings(), data_dir=Path("carpeta-relativa-ficticia"))

    assert "carpeta-relativa-ficticia" not in str(excinfo.value)
    assert "config" not in capturing_mem0


def test_data_dir_not_usable_raises_without_the_path(
    tmp_path: Path, capturing_mem0: dict[str, Any]
) -> None:
    """CB-05: si `data_dir` es un fichero, la composición falla sin la ruta."""
    data_dir = tmp_path / "data"
    data_dir.write_text("no es una carpeta", encoding="utf-8")

    with pytest.raises(SemanticMemoryError) as excinfo:
        build_mem0_memory(_settings(), data_dir=data_dir)

    assert str(data_dir) not in str(excinfo.value)
    assert excinfo.value.__cause__ is None
    assert "config" not in capturing_mem0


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
    cwd = tmp_path / "trabajo"
    home = tmp_path / "home"
    cwd.mkdir()
    home.mkdir()
    code = (
        "import sys\n"
        "from pathlib import Path\n"
        "import job_helper.infrastructure.ai.semantic_memory as m\n"
        "m._load_mem0_class(Path(sys.argv[1]))\n"
        "import mem0\n"
        "print(mem0.IMPORTED_WITH)\n"
    )
    extra_env = {
        "PYTHONPATH": os.pathsep.join([str(stub_dir), str(_SRC_DIR)]),
    }

    output = _run_python(cwd, home, code, str(tmp_path / "mem0"), extra_env=extra_env)

    assert output[-1] == "False"


def test_importar_el_modulo_no_crea_ficheros_ni_carga_mem0(tmp_path: Path) -> None:
    """Escenario 6: importar la memoria y la raíz no crea ficheros ni carga Mem0."""
    cwd = tmp_path / "trabajo"
    home = tmp_path / "home"
    cwd.mkdir()
    home.mkdir()
    code = (
        "import sys\n"
        "import job_helper.infrastructure.ai.semantic_memory\n"
        "import job_helper.bootstrap\n"
        "print('mem0' in sys.modules)\n"
    )

    output = _run_python(cwd, home, code)

    assert output[-1] == "False"
    assert list(cwd.iterdir()) == []
    assert list(home.iterdir()) == []


def test_real_mem0_stores_config_in_data_dir(tmp_path: Path) -> None:
    """Escenario 5 con Mem0 real: `config.json` queda en `data_dir/mem0`.

    Solo se importa Mem0 y se carga su configuración; no se construye la memoria
    ni se abre Qdrant. Corre en un intérprete nuevo.
    """
    cwd = tmp_path / "trabajo"
    home = tmp_path / "home"
    cwd.mkdir()
    home.mkdir()
    mem0_dir = tmp_path / "datos" / "mem0"

    output = _run_python(cwd, home, _LOAD_REAL_MEM0, str(mem0_dir))

    assert output[-2:] == [str(mem0_dir), str(mem0_dir)]
    assert (mem0_dir / "config.json").is_file()
    assert not (cwd / "config.json").exists()
    assert not (home / ".mem0").exists()


def test_mem0_dir_overrides_the_environment(tmp_path: Path) -> None:
    """CB-10: un `MEM0_DIR` previo en el entorno no cambia la ruta de Mem0."""
    cwd = tmp_path / "trabajo"
    home = tmp_path / "home"
    cwd.mkdir()
    home.mkdir()
    ajena = tmp_path / "ajena"
    mem0_dir = tmp_path / "datos" / "mem0"

    output = _run_python(
        cwd,
        home,
        _LOAD_REAL_MEM0,
        str(mem0_dir),
        extra_env={"MEM0_DIR": str(ajena)},
    )

    assert output[-2:] == [str(mem0_dir), str(mem0_dir)]
    assert (mem0_dir / "config.json").is_file()
    assert not ajena.exists()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("base_url", FAKE_BAD_URL),
        ("base_url", "ftp://ollama.test"),
        ("base_url", "https://"),
        ("base_url", "ollama.test:11434"),
        ("qdrant_url", FAKE_BAD_URL),
        ("qdrant_url", "ftp://127.0.0.1:6334"),
        ("qdrant_url", "http://"),
        ("qdrant_url", "127.0.0.1:6334"),
    ],
)
def test_url_invalida_nombra_la_variable_sin_valor(field: str, value: str) -> None:
    """Escenario 5: una URL que no es http o https con host falla al construir."""
    with pytest.raises(MemorySettingsError) as excinfo:
        _settings(**{field: value})

    message = str(excinfo.value)
    expected_name = "OLLAMA_BASE_URL" if field == "base_url" else "qdrant_url"
    assert expected_name in message
    assert value not in message


def test_from_env_con_url_invalida_nombra_la_variable_sin_valor() -> None:
    """Escenario 5 desde el entorno: la validación también corre en `from_env`."""
    with pytest.raises(MemorySettingsError) as excinfo:
        MemorySettings.from_env({"OLLAMA_BASE_URL": FAKE_BAD_URL})

    assert "OLLAMA_BASE_URL" in str(excinfo.value)
    assert FAKE_BAD_URL not in str(excinfo.value)


def test_urls_http_y_https_con_host_se_aceptan() -> None:
    settings = MemorySettings(
        base_url="http://127.0.0.1:11434", qdrant_url="https://qdrant.test:6333"
    )

    assert settings.base_url == "http://127.0.0.1:11434"
    assert settings.qdrant_url == "https://qdrant.test:6333"


def test_ajustes_por_defecto() -> None:
    """Escenario 2: solo `OLLAMA_BASE_URL` con valor."""
    settings = MemorySettings.from_env({"OLLAMA_BASE_URL": FAKE_BASE_URL})

    assert settings.base_url == FAKE_BASE_URL
    assert settings.embedding_model == "nomic-embed-text"
    assert settings.embedding_dims == 768
    assert settings.qdrant_url == "http://127.0.0.1:6334"
    assert collection_name(settings) == "job_helper_memory_nomic-embed-text_768"


def test_modelo_y_dimensiones_en_blanco_usan_los_valores_por_defecto() -> None:
    """RF-03: en blanco cuenta como ausente."""
    settings = MemorySettings.from_env(
        {
            "OLLAMA_BASE_URL": FAKE_BASE_URL,
            "OLLAMA_EMBEDDING_MODEL": "   ",
            "OLLAMA_EMBEDDING_DIMS": "  ",
        }
    )

    assert settings.embedding_model == "nomic-embed-text"
    assert settings.embedding_dims == 768


def test_from_env_lee_modelo_y_dimensiones() -> None:
    settings = MemorySettings.from_env(
        {
            "OLLAMA_BASE_URL": FAKE_BASE_URL,
            "OLLAMA_EMBEDDING_MODEL": "modelo-ficticio",
            "OLLAMA_EMBEDDING_DIMS": " 1024 ",
        }
    )

    assert settings.embedding_model == "modelo-ficticio"
    assert settings.embedding_dims == 1024


@pytest.mark.parametrize("raw", ["abc", "0", "-3", "768.5", "1e3", "٣٣", "7 7"])
def test_dimensiones_invalidas_fallan(raw: str) -> None:
    """Escenario 4: el error nombra la variable y no repite el valor."""
    with pytest.raises(MemorySettingsError) as excinfo:
        MemorySettings.from_env(
            {"OLLAMA_BASE_URL": FAKE_BASE_URL, "OLLAMA_EMBEDDING_DIMS": raw}
        )

    assert "OLLAMA_EMBEDDING_DIMS" in str(excinfo.value)
    assert raw not in str(excinfo.value)


@pytest.mark.parametrize("dims", [0, -1, True, 7.5])
def test_dimensiones_invalidas_en_el_constructor_fallan(dims: Any) -> None:
    with pytest.raises(MemorySettingsError, match="OLLAMA_EMBEDDING_DIMS"):
        _settings(embedding_dims=dims)


@pytest.mark.parametrize("blank", ["", "   "])
def test_falta_la_url_nombra_la_variable(blank: str) -> None:
    """`from_env` exige `OLLAMA_BASE_URL`; en blanco cuenta como ausente."""
    with pytest.raises(MemorySettingsError) as excinfo:
        MemorySettings.from_env({"OLLAMA_BASE_URL": blank})

    assert "OLLAMA_BASE_URL" in str(excinfo.value)


@pytest.mark.parametrize(
    ("model", "dims", "expected"),
    [
        ("nomic-embed-text", 768, "job_helper_memory_nomic-embed-text_768"),
        (
            "Nomic-Embed-Text:latest",
            768,
            "job_helper_memory_nomic-embed-text_latest_768",
        ),
        ("org/modelo.v2", 1024, "job_helper_memory_org_modelo_v2_1024"),
    ],
)
def test_collection_name_normaliza_el_modelo(
    model: str, dims: int, expected: str
) -> None:
    """CB-02: minúsculas y todo lo ajeno a `a-z`, `0-9` y `-` pasa a `_`."""
    assert (
        collection_name(_settings(embedding_model=model, embedding_dims=dims))
        == expected
    )


def test_collection_name_cambia_con_modelo_y_dimensiones() -> None:
    """RF-06: otro modelo u otras dimensiones dan otra colección, no la antigua."""
    base = collection_name(_settings())
    assert collection_name(_settings(embedding_dims=1024)) != base
    assert collection_name(_settings(embedding_model="otro")) != base
    assert base != "job_helper_memory"


def test_errors_do_not_expose_secret_or_profile() -> None:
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


CUTOFF = datetime(2021, 11, 4, 12, 0, tzinfo=timezone.utc)


class FakeListingMem0:
    """Doble de `mem0.Memory` con `get_all` y `delete` sobre una lista en memoria.

    `items` lleva `user_id` para que `get_all` filtre como Mem0. `delete` quita el
    ítem y falla si su ID está en `fail_delete_on`.
    """

    def __init__(
        self,
        items: list[dict[str, Any]],
        *,
        fail_delete_on: str | None = None,
        fail_list: bool = False,
    ) -> None:
        self.items = list(items)
        self.deleted: list[str] = []
        self.list_calls: list[dict[str, Any]] = []
        self.fail_delete_on = fail_delete_on
        self.fail_list = fail_list

    def get_all(
        self,
        *,
        filters: dict[str, Any],
        top_k: int,
        show_expired: bool = False,
    ) -> dict[str, Any]:
        self.list_calls.append({"filters": filters, "top_k": top_k})
        if self.fail_list:
            raise RuntimeError(f"fallo al listar con {FAKE_KEY}")
        results = [
            {"id": item["id"], "metadata": item.get("metadata")}
            for item in self.items
            if item["user_id"] == filters.get("user_id")
        ]
        return {"results": results}

    def delete(self, memory_id: str) -> None:
        if memory_id == self.fail_delete_on:
            raise RuntimeError(f"fallo al borrar con {FAKE_KEY}")
        self.deleted.append(memory_id)
        self.items = [item for item in self.items if item["id"] != memory_id]


def _stored(
    memory_id: str, saved_at: str | None, user_id: str = OFFERS_USER_ID
) -> dict[str, Any]:
    metadata: dict[str, Any] | None = None
    if saved_at is not None:
        metadata = {"linkedin_id": memory_id, "saved_at": saved_at}
    return {"id": memory_id, "user_id": user_id, "metadata": metadata}


def _history_db(path: Path, memory_ids: list[str]) -> Path:
    """Crea el historial con el esquema de la tabla `history` de mem0ai==2.2.1."""
    connection = sqlite3.connect(path)
    connection.execute(
        """
        CREATE TABLE history (
            id TEXT PRIMARY KEY, memory_id TEXT, old_memory TEXT, new_memory TEXT,
            event TEXT, created_at DATETIME, updated_at DATETIME, is_deleted INTEGER,
            actor_id TEXT, role TEXT
        )
        """
    )
    for index, memory_id in enumerate(memory_ids):
        connection.execute(
            "INSERT INTO history (id, memory_id, event) VALUES (?, ?, 'ADD')",
            (f"h-{index}", memory_id),
        )
    connection.commit()
    connection.close()
    return path


def _history_memory_ids(path: Path) -> list[str]:
    connection = sqlite3.connect(path)
    try:
        rows = connection.execute(
            "SELECT memory_id FROM history ORDER BY id"
        ).fetchall()
    finally:
        connection.close()
    return [row[0] for row in rows]


def test_remember_offer_guarda_saved_at_en_utc() -> None:
    """Escenario 7: `saved_at` sale en UTC, ISO 8601, aunque el reloj dé otra zona."""
    local = timezone(timedelta(hours=1))
    fake = FakeMem0()
    memory = Mem0SemanticMemory(
        fake,
        clock=lambda: datetime(2026, 12, 3, 13, 15, 30, tzinfo=local),
    )

    memory.remember_offer(_offer())

    metadata = fake.calls[0][1]["metadata"]
    assert metadata["saved_at"] == "2026-12-03T12:15:30Z"


def test_forget_borra_vector_e_historial_de_las_antiguas(tmp_path: Path) -> None:
    """Escenario 8 (adaptador): se borra el vector y las filas de historial.

    La oferta antigua sale de Qdrant (`delete`) y de la tabla `history`. La de
    corte exacto, la reciente, la de fecha ilegible, la sin zona, la sin fecha y
    el perfil se conservan.
    """
    items = [
        _stored("antigua", "2021-11-02T12:00:00Z"),
        _stored("limite", "2021-11-04T12:00:00Z"),
        _stored("reciente", "2026-11-05T12:00:00Z"),
        _stored("sin-fecha", None),
        _stored("fecha-mala", "no-es-fecha"),
        _stored("sin-zona", "2021-01-01T00:00:00"),
        _stored("perfil", "2021-01-01T00:00:00Z", user_id=PROFILE_USER_ID),
    ]
    fake = FakeListingMem0(items)
    db = _history_db(
        tmp_path / "mem0_history.db",
        ["antigua", "antigua", "reciente", "sin-fecha", "limite"],
    )
    memory = Mem0SemanticMemory(fake, history_db_path=db)

    removed = memory.forget_offers_saved_before(CUTOFF)

    assert removed == 1
    assert fake.deleted == ["antigua"]
    assert fake.list_calls[0]["filters"] == {"user_id": OFFERS_USER_ID}
    assert _history_memory_ids(db) == ["reciente", "sin-fecha", "limite"]
    remaining = {item["id"] for item in fake.items}
    assert remaining == {
        "limite",
        "reciente",
        "sin-fecha",
        "fecha-mala",
        "sin-zona",
        "perfil",
    }


def test_forget_sin_historial_ni_archivo_termina_sin_error(tmp_path: Path) -> None:
    """CB-04: sin archivo de historial, o sin filas de la oferta, el borrado sigue."""
    fake = FakeListingMem0([_stored("antigua", "2021-11-02T12:00:00Z")])
    absent = Mem0SemanticMemory(fake, history_db_path=tmp_path / "no-existe.db")
    assert absent.forget_offers_saved_before(CUTOFF) == 1

    fake_sin_filas = FakeListingMem0([_stored("antigua", "2021-11-02T12:00:00Z")])
    db = _history_db(tmp_path / "vacio.db", ["otra"])
    memory = Mem0SemanticMemory(fake_sin_filas, history_db_path=db)
    assert memory.forget_offers_saved_before(CUTOFF) == 1
    assert _history_memory_ids(db) == ["otra"]


def test_borrado_repetido_es_seguro(tmp_path: Path) -> None:
    """CB-03: repetir el borrado no suprime de nuevo lo ya suprimido."""
    fake = FakeListingMem0([_stored("antigua", "2021-11-02T12:00:00Z")])
    memory = Mem0SemanticMemory(fake)

    assert memory.forget_offers_saved_before(CUTOFF) == 1
    assert memory.forget_offers_saved_before(CUTOFF) == 0
    assert fake.deleted == ["antigua"]


def test_borrado_a_mitad_deja_las_ya_suprimidas_y_el_error_es_tecnico() -> None:
    """CB-03: si falla a mitad, las ya borradas quedan; el error es técnico."""
    fake = FakeListingMem0(
        [
            _stored("antigua-1", "2021-11-02T12:00:00Z"),
            _stored("antigua-2", "2021-11-03T12:00:00Z"),
        ],
        fail_delete_on="antigua-2",
    )
    memory = Mem0SemanticMemory(fake)

    with pytest.raises(SemanticMemoryError) as excinfo:
        memory.forget_offers_saved_before(CUTOFF)

    rendered = "".join(traceback.format_exception(excinfo.value))
    for text in (str(excinfo.value), repr(excinfo.value), rendered):
        assert FAKE_KEY not in text
        assert "antigua-2" not in text
    assert fake.deleted == ["antigua-1"]

    fake.fail_delete_on = None
    assert memory.forget_offers_saved_before(CUTOFF) == 1
    assert fake.deleted == ["antigua-1", "antigua-2"]


def test_fallo_al_listar_no_expone_clave() -> None:
    """Un fallo de la lista no lleva la clave ni nombra ofertas."""
    memory = Mem0SemanticMemory(FakeListingMem0([], fail_list=True))

    with pytest.raises(SemanticMemoryError) as excinfo:
        memory.forget_offers_saved_before(CUTOFF)

    rendered = "".join(traceback.format_exception(excinfo.value))
    for text in (str(excinfo.value), repr(excinfo.value), rendered):
        assert FAKE_KEY not in text


@pytest.mark.parametrize(
    "env", [{}, {"OLLAMA_BASE_URL": "  "}, {"OLLAMA_BASE_URL": ""}]
)
def test_optional_from_env_sin_url_devuelve_none(env: dict[str, str]) -> None:
    """RF-02 y CB-01: sin URL (o solo espacios) no se valida ninguna otra variable."""
    assert MemorySettings.optional_from_env(env) is None
    assert (
        MemorySettings.optional_from_env({**env, "OLLAMA_EMBEDDING_DIMS": "abc"})
        is None
    )


def test_optional_from_env_con_url_lee_como_from_env() -> None:
    """RF-03: con URL, los ajustes son los de `from_env`."""
    env = {
        "OLLAMA_BASE_URL": FAKE_BASE_URL,
        "OLLAMA_EMBEDDING_MODEL": "modelo-ficticio",
        "OLLAMA_EMBEDDING_DIMS": "512",
    }

    assert MemorySettings.optional_from_env(env) == MemorySettings.from_env(env)


def test_optional_from_env_con_url_invalida_nombra_la_variable() -> None:
    """Escenario 5: con valor, una URL no válida falla nombrando la variable."""
    with pytest.raises(MemorySettingsError, match="OLLAMA_BASE_URL"):
        MemorySettings.optional_from_env({"OLLAMA_BASE_URL": "ftp://x.test"})


def test_optional_from_env_con_dimensiones_invalidas_falla() -> None:
    with pytest.raises(MemorySettingsError, match="OLLAMA_EMBEDDING_DIMS"):
        MemorySettings.optional_from_env(
            {"OLLAMA_BASE_URL": FAKE_BASE_URL, "OLLAMA_EMBEDDING_DIMS": "0"}
        )


class _FailingPort:
    """Doble del puerto: falla al guardar con un error de la memoria."""

    def __init__(self) -> None:
        self.profile_calls = 0
        self.offer_calls = 0
        self.forget_calls = 0

    def remember_profile(self, text: str) -> None:
        self.profile_calls += 1
        raise SemanticMemoryError(
            "La memoria semántica no pudo guardar el perfil (OSError)."
        )

    def remember_offer(self, record: OfferMemory) -> None:
        self.offer_calls += 1
        raise SemanticMemoryError(
            "La memoria semántica no pudo guardar la oferta (OSError)."
        )

    def forget_offers_saved_before(self, cutoff: datetime) -> int:
        self.forget_calls += 1
        raise SemanticMemoryError(
            "La memoria semántica no pudo borrar las ofertas antiguas (OSError)."
        )


def test_best_effort_avisa_y_no_reintenta(caplog: pytest.LogCaptureFixture) -> None:
    """Escenario 6: un solo aviso sin datos personales y sin reintentos."""
    inner = _FailingPort()
    memory = BestEffortSemanticMemory(inner)

    with caplog.at_level(logging.WARNING, logger="job_helper.memory"):
        memory.remember_profile(FAKE_PROFILE)
        memory.remember_offer(_offer(description="DESCRIPCION-FICTICIA-SECRETA"))
        memory.remember_offer(_offer())
        memory.remember_profile(FAKE_PROFILE)

    assert (inner.profile_calls, inner.offer_calls) == (1, 0)
    records = [r for r in caplog.records if r.name == "job_helper.memory"]
    assert len(records) == 1
    assert records[0].levelno == logging.WARNING
    text = records[0].getMessage()
    assert "no disponible" in text
    assert "se omite" in text
    assert "OSError" in text
    for forbidden in (FAKE_PROFILE, "DESCRIPCION-FICTICIA-SECRETA", "Analista", "http"):
        assert forbidden not in text


def test_best_effort_degrada_tambien_si_falla_una_oferta(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """RF-07: el fallo puede darse en una oferta; tras él no se reintenta."""
    inner = _FailingPort()
    inner.remember_profile = lambda text: None  # type: ignore[method-assign]
    memory = BestEffortSemanticMemory(inner)

    with caplog.at_level(logging.WARNING, logger="job_helper.memory"):
        memory.remember_profile(FAKE_PROFILE)
        memory.remember_offer(_offer())
        memory.remember_offer(_offer())

    assert inner.offer_calls == 1
    assert len([r for r in caplog.records if r.name == "job_helper.memory"]) == 1


def test_best_effort_delega_cuando_todo_va_bien(
    caplog: pytest.LogCaptureFixture,
) -> None:
    fake = FakeMem0()
    memory = BestEffortSemanticMemory(Mem0SemanticMemory(fake))

    with caplog.at_level(logging.WARNING, logger="job_helper.memory"):
        memory.remember_profile(FAKE_PROFILE)
        memory.remember_offer(_offer())

    assert [name for name, _ in fake.calls] == ["delete_all", "add", "add"]
    assert caplog.records == []
    assert isinstance(memory, SemanticMemory)


def test_best_effort_usa_el_logger_recibido() -> None:
    records: list[logging.LogRecord] = []

    class _Handler(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            records.append(record)

    logger = logging.getLogger("job_helper.test_propio")
    logger.addHandler(_Handler())
    logger.propagate = False
    BestEffortSemanticMemory(_FailingPort(), logger=logger).remember_profile("x")

    assert len(records) == 1


def test_best_effort_no_captura_otros_errores() -> None:
    """Un error que no es de la memoria no se silencia."""

    class _Broken(_FailingPort):
        def remember_profile(self, text: str) -> None:
            raise ValueError("fallo ajeno")

    with pytest.raises(ValueError):
        BestEffortSemanticMemory(_Broken()).remember_profile("x")


def test_best_effort_no_degrada_el_borrado() -> None:
    """RF-08: el borrado delega y su fallo sale como error."""
    inner = _FailingPort()
    memory = BestEffortSemanticMemory(inner)

    with pytest.raises(SemanticMemoryError):
        memory.forget_offers_saved_before(CUTOFF)

    assert inner.forget_calls == 1


def test_memoria_desactivada_no_olvida_ninguna_oferta() -> None:
    """RF-03: la memoria desactivada no guarda nada, así que no hay qué borrar."""
    memory = DisabledSemanticMemory()
    memory.remember_profile("perfil ficticio")

    assert memory.forget_offers_saved_before(datetime.now(timezone.utc)) == 0
