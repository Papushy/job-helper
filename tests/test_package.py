"""Comprueba que el paquete y sus capas son importables."""

import tomllib
from pathlib import Path

import yaml

_ROOT = Path(__file__).resolve().parents[1]


def test_package_imports() -> None:
    import job_helper
    import job_helper.application
    import job_helper.bootstrap
    import job_helper.domain
    import job_helper.infrastructure
    import job_helper.infrastructure.ai
    import job_helper.infrastructure.browser
    import job_helper.infrastructure.storage
    import job_helper.shared

    assert job_helper.__doc__ is not None


def test_metadatos_del_fork() -> None:
    project = tomllib.loads((_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    apm = yaml.safe_load((_ROOT / "apm.yml").read_text(encoding="utf-8"))

    authors = [author["name"] for author in project["project"]["authors"]]
    assert authors == ["xFNighTMaRe"]
    assert project["project"]["maintainers"] == [{"name": "Papushy"}]
    assert apm["author"] == "Papushy"
