"""Contrato de capas e imports prohibidos (escenario 8)."""

import tomllib
from pathlib import Path


def test_shared_layer_and_forbidden() -> None:
    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    contracts = data["tool"]["importlinter"]["contracts"]

    layers = next(c for c in contracts if c["name"] == "Capas de job_helper")
    assert layers["layers"][-1] == "job_helper.shared"

    forbidden_names = (
        "Sin LangChain ni LangGraph fuera de ai",
        "Sin Playwright fuera de browser",
        "Sin PyYAML fuera de storage",
    )
    for name in forbidden_names:
        contract = next(c for c in contracts if c["name"] == name)
        assert contract["type"] == "forbidden"
        assert "job_helper.shared" in contract["source_modules"]

    yaml_contract = next(
        c for c in contracts if c["name"] == "Sin PyYAML fuera de storage"
    )
    assert yaml_contract["forbidden_modules"] == ["yaml"]
    for module in (
        "job_helper.domain",
        "job_helper.application",
        "job_helper.infrastructure.browser",
        "job_helper.infrastructure.ai",
        "job_helper.shared",
    ):
        assert module in yaml_contract["source_modules"]
    for contract in contracts:
        assert "job_helper.bootstrap" not in contract.get("source_modules", [])
        assert "job_helper.composition" not in contract.get("source_modules", [])
    assert "job_helper.infrastructure.storage" not in yaml_contract["source_modules"]

    independence_name = "Independencia de adaptadores de infraestructura"
    independence = next(c for c in contracts if c["name"] == independence_name)
    assert independence["type"] == "independence"
