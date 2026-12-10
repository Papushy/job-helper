"""Composición y CLI para generar CV adaptado y cartas desde la instantánea.

Valida Ollama chat antes de Chrome, muestra la instantánea guardada, pide
confirmación si ya hay artefactos bajo `data/applications/` y ejecuta el caso
de uso con la misma sesión CDP que la shortlist.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any

from job_helper.application.browser_session import BrowserSessionError
from job_helper.application.generate_application_documents import (
    GenerateApplicationDocumentsCommand,
    GenerateApplicationDocumentsResult,
    OfferGenerationFailure,
    build_generate_application_documents,
)
from job_helper.application.run_brake import (
    RiskDetectedError,
    RunBlockedError,
    build_run_brake,
)
from job_helper.domain.application_artifacts import (
    ADAPTED_CV_ES_NAME,
    HONESTY_CHECKLIST_NAME,
)
from job_helper.domain.generate_application import (
    resolve_offer_selections,
)
from job_helper.infrastructure.ai.chat_settings import ChatSettings, ChatSettingsError
from job_helper.infrastructure.ai.ollama_chat_generator import (
    OllamaChatGenerator,
    OllamaChatGeneratorError,
)
from job_helper.infrastructure.browser.chrome_session import ChromeSession
from job_helper.infrastructure.browser.linkedin_jobs import LinkedInJobSearch
from job_helper.infrastructure.browser.offer_detail_fetcher import (
    LinkedInOfferDetailFetcher,
)
from job_helper.infrastructure.storage.application_artifacts import (
    FileApplicationArtifactStore,
)
from job_helper.infrastructure.storage.canonical_cv import FileCanonicalCvSource
from job_helper.infrastructure.storage.criteria import (
    CriteriaLoadError,
    FileCriteriaSource,
)
from job_helper.infrastructure.storage.profile import ProfileLoadError
from job_helper.infrastructure.storage.run_block import FileRunBlocker
from job_helper.infrastructure.storage.run_log import JsonRunLog
from job_helper.infrastructure.storage.shortlist_snapshot import (
    JsonShortlistSnapshotStore,
)
from job_helper.shared.errors import DomainError
from job_helper.shared.project_paths import PROJECT_ROOT

_GENERIC_MESSAGE = (
    "No se pudieron generar los documentos por un error técnico. "
    "Revisa la configuración local y vuelve a intentarlo."
)


def _risk_recovery_text(data_dir: Path) -> str:
    block = data_dir.expanduser().resolve() / "run-block"
    return (
        " Resuélvelo en la ventana de Chrome que sigue abierta, cierra Chrome, "
        f"borra {block} y vuelve a ejecutar el comando."
    )


_KNOWN_ERRORS: tuple[type[Exception], ...] = (
    DomainError,
    RunBlockedError,
    ChatSettingsError,
    ProfileLoadError,
    CriteriaLoadError,
    BrowserSessionError,
    OllamaChatGeneratorError,
)


class GenerateApplicationDocumentsError(Exception):
    """Error con mensaje seguro para mostrar en consola."""

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


def build_generate_application_documents_service(
    *,
    page: Any,
    profile_path: Path,
    criteria_path: Path,
    data_dir: Path,
    cv_path: Path,
    chat_settings: ChatSettings,
) -> Callable[
    [GenerateApplicationDocumentsCommand], GenerateApplicationDocumentsResult
]:
    """Devuelve el caso de uso listo con Chrome, Ollama chat y almacenamiento local."""
    root = data_dir.expanduser().resolve()

    def new_brake() -> Any:
        return build_run_brake(
            FileRunBlocker(root / "run-block"),
            JsonRunLog(root / "runs.jsonl"),
        )

    search = LinkedInJobSearch(page)
    return build_generate_application_documents(
        blocker=FileRunBlocker(root / "run-block"),
        criteria=FileCriteriaSource(criteria_path),
        snapshots=JsonShortlistSnapshotStore(root / "last-shortlist.json"),
        cv_source=FileCanonicalCvSource(cv_path),
        detail_fetcher=LinkedInOfferDetailFetcher(search),
        generator=OllamaChatGenerator(chat_settings),
        artifacts=FileApplicationArtifactStore(root),
        new_brake=new_brake,
    )


def run_generate_application_documents(
    *,
    environ: Mapping[str, str],
    selections: tuple[str, ...],
    profile_path: Path,
    criteria_path: Path,
    data_dir: Path,
    cv_path: Path,
    skip_overwrite_prompt: bool = False,
    input_func: Callable[[str], str] = input,
) -> GenerateApplicationDocumentsResult:
    """Valida entorno, confirma sobrescritura si aplica y ejecuta con Chrome."""
    chat_settings = ChatSettings.from_env(environ)
    root = data_dir.expanduser().resolve()
    bundles_root = root / "applications"
    snapshot_store = JsonShortlistSnapshotStore(root / "last-shortlist.json")
    snapshot = snapshot_store.load()
    _print_snapshot_summary(snapshot)
    selected = resolve_offer_selections(selections, snapshot)
    existing_ids = _existing_application_ids(bundles_root, selected)
    if existing_ids and not skip_overwrite_prompt:
        if not _confirm_overwrite(existing_ids, input_func=input_func):
            raise GenerateApplicationDocumentsError(
                "Generación cancelada: no se sobrescribieron los artefactos."
            )
    _validate_profile_and_criteria(
        profile_path=profile_path, criteria_path=criteria_path
    )
    FileCanonicalCvSource(cv_path).load()
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(
            _run_with_chrome,
            chat_settings=chat_settings,
            profile_path=profile_path,
            criteria_path=criteria_path,
            data_dir=root,
            cv_path=cv_path,
            selections=selections,
        )
        return future.result()


def main(argv: Sequence[str] | None = None) -> int:
    """Punto de entrada del CLI."""
    args = _parse_args(argv)
    selections = _normalize_selections(args.offer)
    if not selections:
        print("Indica al menos una oferta con --offer.", file=sys.stderr)
        return 2
    try:
        result = run_generate_application_documents(
            environ=os.environ,
            selections=selections,
            profile_path=args.profile,
            criteria_path=args.criteria,
            data_dir=args.data_dir,
            cv_path=args.cv,
            skip_overwrite_prompt=args.yes,
        )
    except RiskDetectedError as error:
        print(str(error) + _risk_recovery_text(args.data_dir), file=sys.stderr)
        return 1
    except GenerateApplicationDocumentsError as error:
        print(error.message, file=sys.stderr)
        return 1
    except _KNOWN_ERRORS as error:
        print(str(error), file=sys.stderr)
        return 1
    except Exception:
        print(_GENERIC_MESSAGE, file=sys.stderr)
        return 1

    _print_result_summary(result)
    return 1 if result.has_failures else 0


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Genera CV adaptado y cartas para ofertas de la última instantánea "
            "de shortlist."
        )
    )
    parser.add_argument(
        "--offer",
        action="append",
        default=[],
        metavar="SEL",
        help=(
            "Posición 1-5 o linkedin_id; usa id:<linkedin_id> si el ID es un solo "
            "dígito; repite o separa por comas"
        ),
    )
    parser.add_argument(
        "--cv",
        type=Path,
        default=PROJECT_ROOT / "cv.md",
        help="Ruta al CV canónico (por defecto cv.md en la raíz del proyecto)",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=PROJECT_ROOT / "data",
        help="Directorio de datos (por defecto data/ en la raíz del proyecto)",
    )
    parser.add_argument(
        "--profile",
        type=Path,
        default=PROJECT_ROOT / "profile.md",
        help="Perfil para validar criterios (por defecto profile.md)",
    )
    parser.add_argument(
        "--criteria",
        type=Path,
        default=PROJECT_ROOT / "criteria.yaml",
        help="Criterios de búsqueda (por defecto criteria.yaml)",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Sobrescribir artefactos existentes sin pedir confirmación",
    )
    return parser.parse_args(list(argv) if argv is not None else None)


def _normalize_selections(raw_offers: Sequence[str]) -> tuple[str, ...]:
    tokens: list[str] = []
    for chunk in raw_offers:
        for part in chunk.split(","):
            token = part.strip()
            if token:
                tokens.append(token)
    return tuple(tokens)


def _validate_profile_and_criteria(*, profile_path: Path, criteria_path: Path) -> None:
    from job_helper.infrastructure.storage.profile import FileProfileSource

    FileProfileSource(profile_path).load()
    FileCriteriaSource(criteria_path).load()


def _existing_application_ids(
    applications_dir: Path,
    selected: tuple[Any, ...],
) -> tuple[str, ...]:
    existing: list[str] = []
    for offer in selected:
        offer_dir = applications_dir / offer.linkedin_id
        if _offer_dir_has_artifacts(offer_dir):
            existing.append(offer.linkedin_id)
    return tuple(existing)


def _offer_dir_has_artifacts(offer_dir: Path) -> bool:
    if not offer_dir.is_dir():
        return False
    markers = (
        ADAPTED_CV_ES_NAME,
        HONESTY_CHECKLIST_NAME,
    )
    return any((offer_dir / name).is_file() for name in markers)


def _confirm_overwrite(
    linkedin_ids: tuple[str, ...],
    *,
    input_func: Callable[[str], str],
) -> bool:
    ids = ", ".join(linkedin_ids)
    prompt = f"Ya existen artefactos para: {ids}. ¿Sobrescribir? [s/N]: "
    answer = input_func(prompt).strip().lower()
    return answer in {"s", "si", "sí", "y", "yes"}


def _print_snapshot_summary(snapshot: Any) -> None:
    generated = snapshot.generated_at
    if isinstance(generated, datetime):
        when = generated.astimezone().isoformat(timespec="seconds")
    else:
        when = str(generated)
    print(f"Instantánea de shortlist ({when}):")
    for index, entry in enumerate(snapshot.offers, start=1):
        print(f"  {index}. {entry.title} — {entry.company} ({entry.linkedin_id})")


def _print_result_summary(result: GenerateApplicationDocumentsResult) -> None:
    for success in result.successes:
        print(f"Oferta {success.linkedin_id}:")
        for path in success.artifact_paths:
            print(f"  {path}")
    for failure in result.failures:
        label = failure.linkedin_id or failure.selection
        message = _safe_failure_message(failure)
        print(f"Error en {label}: {message}", file=sys.stderr)


def _safe_failure_message(failure: OfferGenerationFailure) -> str:
    error = failure.error
    if isinstance(error, DomainError):
        return str(error)
    if isinstance(error, (RunBlockedError, RiskDetectedError, ChatSettingsError)):
        return str(error)
    if isinstance(error, OllamaChatGeneratorError):
        return str(error)
    return _GENERIC_MESSAGE


def _run_with_chrome(
    *,
    chat_settings: ChatSettings,
    profile_path: Path,
    criteria_path: Path,
    data_dir: Path,
    cv_path: Path,
    selections: tuple[str, ...],
) -> GenerateApplicationDocumentsResult:
    session = ChromeSession()
    keep_open = False
    try:
        session.connect()
        page = session.new_page()
        execute = build_generate_application_documents_service(
            page=page,
            profile_path=profile_path,
            criteria_path=criteria_path,
            data_dir=data_dir,
            cv_path=cv_path,
            chat_settings=chat_settings,
        )
        return execute(GenerateApplicationDocumentsCommand(selections=selections))
    except RiskDetectedError:
        keep_open = True
        raise
    finally:
        if keep_open:
            session.keep_open()
        else:
            session.close()


if __name__ == "__main__":
    raise SystemExit(main())
