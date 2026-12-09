"""Caso de uso: redacción de CV adaptado y cartas para ofertas de la instantánea."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from job_helper.application.application_artifact_store import ApplicationArtifactStore
from job_helper.application.application_document_generator import (
    ApplicationDocumentGenerator,
)
from job_helper.application.canonical_cv_source import CanonicalCvSource
from job_helper.application.criteria_source import CriteriaSource
from job_helper.application.offer_detail_fetcher import OfferDetailFetcher
from job_helper.application.run_blocker import RunBlocker
from job_helper.application.run_brake import (
    RiskDetectedError,
    RunBlockedError,
    RunBrake,
)
from job_helper.application.shortlist_snapshot_store import ShortlistSnapshotStore
from job_helper.domain.application_artifacts import validate_honesty_checklist
from job_helper.domain.generate_application import resolve_offer_selections
from job_helper.shared.errors import DomainError


@dataclass(frozen=True, slots=True)
class GenerateApplicationDocumentsCommand:
    """Posiciones `1`–`5` y/o IDs de LinkedIn de la instantánea."""

    selections: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class OfferGenerationSuccess:
    linkedin_id: str
    artifact_paths: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class OfferGenerationFailure:
    linkedin_id: str | None
    selection: str
    error: Exception


@dataclass(frozen=True, slots=True)
class GenerateApplicationDocumentsResult:
    successes: tuple[OfferGenerationSuccess, ...]
    failures: tuple[OfferGenerationFailure, ...]

    @property
    def has_failures(self) -> bool:
        return bool(self.failures)


def build_generate_application_documents(
    *,
    blocker: RunBlocker,
    criteria: CriteriaSource,
    snapshots: ShortlistSnapshotStore,
    cv_source: CanonicalCvSource,
    detail_fetcher: OfferDetailFetcher,
    generator: ApplicationDocumentGenerator,
    artifacts: ApplicationArtifactStore,
    new_brake: Callable[[], RunBrake],
    ensure_generation_ready: Callable[[], None] = lambda: None,
) -> Callable[
    [GenerateApplicationDocumentsCommand], GenerateApplicationDocumentsResult
]:
    def execute(
        command: GenerateApplicationDocumentsCommand,
    ) -> GenerateApplicationDocumentsResult:
        if blocker.blocked():
            raise RunBlockedError(
                "La ejecución está bloqueada; borra manualmente el bloqueo para "
                "poder reanudarla."
            )
        ensure_generation_ready()
        snapshot = snapshots.load()
        selected = resolve_offer_selections(command.selections, snapshot)
        cv = cv_source.load()

        limits = criteria.load().limits
        brake = new_brake()
        brake.start(limits=limits)
        successes: list[OfferGenerationSuccess] = []
        failures: list[OfferGenerationFailure] = []
        brake_closed_by_risk = False

        for offer in selected:
            try:
                detail = detail_fetcher.fetch_detail(offer=offer, brake=brake)
                bundle = generator.generate(cv=cv, detail=detail, offer=offer)
                validate_honesty_checklist(bundle.honesty_checklist, cv)
                paths = artifacts.write(bundle)
                successes.append(
                    OfferGenerationSuccess(
                        linkedin_id=offer.linkedin_id,
                        artifact_paths=paths,
                    )
                )
            except RiskDetectedError as error:
                failures.append(
                    OfferGenerationFailure(
                        linkedin_id=offer.linkedin_id,
                        selection=offer.linkedin_id,
                        error=error,
                    )
                )
                brake_closed_by_risk = True
                break
            except DomainError as error:
                failures.append(
                    OfferGenerationFailure(
                        linkedin_id=offer.linkedin_id,
                        selection=offer.linkedin_id,
                        error=error,
                    )
                )
            except Exception as error:
                failures.append(
                    OfferGenerationFailure(
                        linkedin_id=offer.linkedin_id,
                        selection=offer.linkedin_id,
                        error=error,
                    )
                )

        if not brake_closed_by_risk:
            brake.finish(result="completed")

        return GenerateApplicationDocumentsResult(
            successes=tuple(successes),
            failures=tuple(failures),
        )

    return execute
