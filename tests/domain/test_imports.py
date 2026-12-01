"""Pruebas de importaciones del dominio (escenario 20)."""

import ast
import sys
from pathlib import Path

DOMAIN_DIR = Path(__file__).resolve().parents[2] / "src" / "job_helper" / "domain"
STDLIB = sys.stdlib_module_names
ALLOWED_THIRD_PARTY = frozenset({"pydantic"})


def _check_absolute_module(module: str) -> None:
    root = module.split(".", 1)[0]
    if root == "job_helper":
        allowed = (
            module == "job_helper"
            or module.startswith("job_helper.domain.")
            or module.startswith("job_helper.shared.")
        )
        assert allowed, module
        return
    if root in ALLOWED_THIRD_PARTY:
        return
    assert root in STDLIB, f"{module!r} no es biblioteca estándar ni job_helper.domain"


def _check_imports(tree: ast.AST) -> None:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                _check_absolute_module(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level and node.level > 0:
                continue
            if node.module is not None:
                _check_absolute_module(node.module)


def test_domain_imports() -> None:
    files = sorted(DOMAIN_DIR.glob("*.py"))
    assert len(files) >= 1
    for path in files:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        _check_imports(tree)
