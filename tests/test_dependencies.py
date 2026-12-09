"""Pines de dependencias de ejecución (escenario 1)."""

import tomllib
from importlib.metadata import version
from pathlib import Path


def test_runtime_pins() -> None:
    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    deps = dict(
        line.split("==", 1) for line in data["project"]["dependencies"] if "==" in line
    )
    assert deps == {
        "jupyter": "1.1.1",
        "langgraph-checkpoint-sqlite": "3.1.3",
        "mem0ai": "2.2.1",
        "ollama": "0.6.5",
        "playwright": "1.65.2",
        "pydantic": "2.14.4",
        "pyyaml": "6.0.4",
    }
    assert version("jupyter") == "1.1.1"
    assert version("langgraph-checkpoint-sqlite") == "3.1.3"
    assert version("mem0ai") == "2.2.1"
    assert version("ollama") == "0.6.5"
    assert version("playwright") == "1.65.2"
    assert version("pydantic") == "2.14.4"
    assert version("PyYAML") == "6.0.4"

    dev = data["dependency-groups"]["dev"]
    assert "pyyaml" not in " ".join(dev).lower()


def test_ollama_fijado() -> None:
    """Escenario 10: `ollama` y `mem0ai` figuran con versión fija (`==`)."""
    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    dependencies = data["project"]["dependencies"]
    for name in ("ollama", "mem0ai"):
        pinned = [line for line in dependencies if line.startswith(f"{name}==")]
        assert len(pinned) == 1
        assert pinned[0].split("==", 1)[1][0].isdigit()


def test_sin_referencias_a_opencode() -> None:
    """Escenario 9: no queda `OPENCODE_` ni `AiSettings` en el repositorio."""
    root = Path(__file__).resolve().parents[1]
    skipped = {"apm_modules", ".claude", ".agents", ".git", ".venv", "__pycache__"}
    skipped |= {".vscode", ".ruff_cache", ".pytest_cache", "data", "node_modules"}
    needles = ("OPENCODE" + "_", "Ai" + "Settings")
    own = Path(__file__).resolve()
    found: list[str] = []
    for path in root.rglob("*"):
        relative = path.relative_to(root)
        if skipped & set(relative.parts) or not path.is_file() or path == own:
            continue
        if path.name == ".env" or path.suffix in {".lock", ".pyc", ".sqlite"}:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        found += [f"{relative}: {needle}" for needle in needles if needle in text]
    assert found == []
