"""Pruebas del caso de uso generate_application_documents con dobles (CB-01–CB-03)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import pytest

from job_helper.application.generate_application_documents import (
    GenerateApplicationDocumentsCommand,
    build_generate_application_documents,
)
from job_helper.application.run_brake import (
    RiskDetectedError,
    RiskSignal,
    RunBlockedError,
)
from job_helper.domain.application_artifacts import (
    CanonicalCv,
    GeneratedApplicationBundle,
    HonestyChecklist,
    HonestyHighlight,
    artifact_relative_paths,
)
from job_helper.domain.criteria import (
    CompanySize,
    Criteria,
    Exclusions,
    Limits,
    Preferences,
    Rubric,
    Rules,
    SalaryPreference,
    Search,
)
from job_helper.domain.generate_application import (
    RefetchedOfferDescription,
    SelectedOffer,
    ShortlistSnapshot,
    ShortlistSnapshotEntry,
)
from job_helper.domain.modality import Modality
from job_helper.domain.seniority import Seniority
from job_helper.shared.errors import DomainError, domain_error


def _criteria() -> Criteria:
    return Criteria(
        searches=(
            Search(
                roles=("desarrollador backend",),
                locations=("Madrid",),
                modalities=(Modality.REMOTE,),
                posted_within="f_TPR=r86400",
            ),
        ),
        limits=Limits(
            max_searches=3,
            max_offers_opened=30,
            max_profiles_visited=3,
            fit_threshold=70,
        ),
        preferences=Preferences(
            locations=("Madrid",),
            salary=SalaryPreference(minimum=36000, desired=50000),
            modality=Modality.REMOTE,
            desired_seniority=Seniority.MID,
            company_size=(CompanySize(minimum=11, maximum=50),),
            company_trust_signals=("verified_page",),
        ),
        exclusions=Exclusions(
            title_words=(),
            description_words=(),
            technologies=(),
            required_languages=(),
            seniority=(),
            companies=(),
            sectors=(),
            contract_types=(),
        ),
        rubric=Rubric(
            stack_fit=30,
            seniority=15,
            modality_and_location=15,
            salary=15,
            company_trust=15,
            company_size=10,
        ),
        rules=Rules(
            missing_salary_does_not_penalize=True,
            company_trust_signals=("verified_page",),
        ),
        accepted_languages=("español",),
    )


@dataclass
class FakeBlocker:
    blocked_flag: bool = False

    def blocked(self) -> bool:
        return self.blocked_flag

    def block(self, *, signal: str, when: datetime) -> None:
        self.blocked_flag = True


@dataclass
class FakeSnapshotStore:
    snapshot: ShortlistSnapshot | None

    def load(self) -> ShortlistSnapshot:
        if self.snapshot is None:
            raise domain_error("shortlist_snapshot", "shortlist_missing")
        return self.snapshot

    def save(self, snapshot: ShortlistSnapshot) -> None:
        self.snapshot = snapshot


@dataclass
class FakeCvSource:
    cv: CanonicalCv | None = None
    error: DomainError | None = None

    def load(self) -> CanonicalCv:
        if self.error is not None:
            raise self.error
        assert self.cv is not None
        return self.cv


@dataclass
class FakeDetailFetcher:
    details: dict[str, str] = field(default_factory=dict)
    risk_for: set[str] = field(default_factory=set)

    def fetch_detail(
        self, *, offer: SelectedOffer, brake: Any
    ) -> RefetchedOfferDescription:
        if offer.linkedin_id in self.risk_for:
            raise RiskDetectedError(RiskSignal.CAPTCHA)
        description = self.details.get(offer.linkedin_id, "Descripción ficticia.")
        return RefetchedOfferDescription(
            linkedin_id=offer.linkedin_id,
            title=offer.title,
            company=offer.company,
            url=offer.url,
            description=description,
        )


@dataclass
class FakeGenerator:
    def generate(
        self,
        *,
        cv: CanonicalCv,
        detail: RefetchedOfferDescription,
        offer: SelectedOffer,
    ) -> GeneratedApplicationBundle:
        return GeneratedApplicationBundle(
            linkedin_id=offer.linkedin_id,
            adapted_cv_es=f"CV es {offer.linkedin_id}",
            adapted_cv_en=f"CV en {offer.linkedin_id}",
            cover_letter_es=f"Carta es {offer.linkedin_id}",
            cover_letter_en=f"Carta en {offer.linkedin_id}",
            honesty_checklist=HonestyChecklist(
                highlights=(
                    HonestyHighlight(
                        job_point="Requisito",
                        canonical_section_id=cv.section_ids[0],
                    ),
                )
            ),
        )


@dataclass
class FakeArtifactStore:
    written: list[str] = field(default_factory=list)

    def write(self, bundle: GeneratedApplicationBundle) -> tuple[str, ...]:
        paths = artifact_relative_paths(bundle.linkedin_id)
        self.written.append(bundle.linkedin_id)
        return paths


@dataclass
class FakeCriteria:
    criteria: Criteria

    def load(self) -> Criteria:
        return self.criteria


class FakeBrake:
    def __init__(self) -> None:
        self.started = False
        self.finished = False

    def start(self, *, limits: Any) -> None:
        self.started = True

    def finish(self, *, result: str) -> None:
        self.finished = True


def _snapshot_two() -> ShortlistSnapshot:
    return ShortlistSnapshot(
        generated_at=datetime(2026, 3, 1, 10, 0, tzinfo=timezone.utc),
        offers=(
            ShortlistSnapshotEntry(
                linkedin_id="111",
                title="Oferta uno",
                company="Alpha",
                url="https://www.linkedin.com/jobs/view/111",
                fit_total=91,
            ),
            ShortlistSnapshotEntry(
                linkedin_id="222",
                title="Oferta dos",
                company="Beta",
                url="https://www.linkedin.com/jobs/view/222",
                fit_total=88,
            ),
        ),
    )


def _cv() -> CanonicalCv:
    return CanonicalCv(body="# Experiencia\nFicticia\n", section_ids=("experiencia",))


def _build(
    *,
    snapshot: ShortlistSnapshot | None = None,
    cv: CanonicalCv | None = None,
    cv_error: DomainError | None = None,
    blocked: bool = False,
    criteria: Criteria,
) -> Any:
    brake = FakeBrake()

    return build_generate_application_documents(
        blocker=FakeBlocker(blocked_flag=blocked),
        criteria=FakeCriteria(criteria),
        snapshots=FakeSnapshotStore(snapshot),
        cv_source=FakeCvSource(cv=cv, error=cv_error),
        detail_fetcher=FakeDetailFetcher(),
        generator=FakeGenerator(),
        artifacts=FakeArtifactStore(),
        new_brake=lambda: brake,
    ), brake


def test_generates_four_markdown_and_checklist() -> None:
    """Escenario 1: una oferta produce cinco rutas (cuatro Markdown y checklist)."""
    artifacts = FakeArtifactStore()
    execute = build_generate_application_documents(
        blocker=FakeBlocker(),
        criteria=FakeCriteria(_criteria()),
        snapshots=FakeSnapshotStore(_snapshot_two()),
        cv_source=FakeCvSource(cv=_cv()),
        detail_fetcher=FakeDetailFetcher(),
        generator=FakeGenerator(),
        artifacts=artifacts,
        new_brake=lambda: FakeBrake(),
    )
    result = execute(GenerateApplicationDocumentsCommand(selections=("1",)))

    assert not result.has_failures
    assert artifacts.written == ["111"]
    assert result.successes[0].artifact_paths == artifact_relative_paths("111")


def test_rejects_invented_checklist_section() -> None:
    """Escenario 4: un checklist con sección ajena al CV no escribe artefactos."""
    cv = CanonicalCv(body="# Experiencia\nFicticia\n", section_ids=("experiencia",))

    @dataclass
    class InventingGenerator:
        def generate(
            self,
            *,
            cv: CanonicalCv,
            detail: RefetchedOfferDescription,
            offer: SelectedOffer,
        ) -> GeneratedApplicationBundle:
            return GeneratedApplicationBundle(
                linkedin_id=offer.linkedin_id,
                adapted_cv_es="CV es",
                adapted_cv_en="CV en",
                cover_letter_es="Carta es",
                cover_letter_en="Cover",
                honesty_checklist=HonestyChecklist(
                    highlights=(
                        HonestyHighlight(
                            job_point="Kubernetes",
                            canonical_section_id="habilidad-no-en-cv",
                        ),
                    )
                ),
            )

    artifacts = FakeArtifactStore()
    execute = build_generate_application_documents(
        blocker=FakeBlocker(),
        criteria=FakeCriteria(_criteria()),
        snapshots=FakeSnapshotStore(_snapshot_two()),
        cv_source=FakeCvSource(cv=cv),
        detail_fetcher=FakeDetailFetcher(),
        generator=InventingGenerator(),
        artifacts=artifacts,
        new_brake=lambda: FakeBrake(),
    )
    result = execute(GenerateApplicationDocumentsCommand(selections=("1",)))

    assert result.has_failures
    assert artifacts.written == []
    error = result.failures[0].error
    assert isinstance(error, DomainError)
    assert error.code == "honesty_checklist.checklist_unknown_section"


def test_missing_snapshot_raises_not_found() -> None:
    execute, _ = _build(snapshot=None, cv=_cv(), criteria=_criteria())
    with pytest.raises(DomainError) as exc_info:
        execute(GenerateApplicationDocumentsCommand(selections=("1",)))
    assert exc_info.value.code == "shortlist_snapshot.shortlist_missing"


def test_missing_canonical_cv_raises_before_refetch() -> None:
    execute, brake = _build(
        snapshot=_snapshot_two(),
        cv_error=domain_error("canonical_cv", "canonical_cv_missing"),
        criteria=_criteria(),
    )
    with pytest.raises(DomainError) as exc_info:
        execute(GenerateApplicationDocumentsCommand(selections=("1",)))
    assert exc_info.value.code == "canonical_cv.canonical_cv_missing"
    assert not brake.started


def test_generate_two_offers_independently() -> None:
    artifacts = FakeArtifactStore()
    execute = build_generate_application_documents(
        blocker=FakeBlocker(),
        criteria=FakeCriteria(_criteria()),
        snapshots=FakeSnapshotStore(_snapshot_two()),
        cv_source=FakeCvSource(cv=_cv()),
        detail_fetcher=FakeDetailFetcher(
            details={"111": "Desc 111", "222": "Desc 222"}
        ),
        generator=FakeGenerator(),
        artifacts=artifacts,
        new_brake=lambda: FakeBrake(),
    )
    result = execute(GenerateApplicationDocumentsCommand(selections=("1", "222")))
    assert [item.linkedin_id for item in result.successes] == ["111", "222"]
    assert not result.has_failures
    assert artifacts.written == ["111", "222"]


def test_ensure_generation_ready_runs_before_brake() -> None:
    calls: list[str] = []

    class OrderingBrake(FakeBrake):
        def start(self, *, limits: Any) -> None:
            calls.append("start")
            super().start(limits=limits)

    def ensure_ready() -> None:
        calls.append("ready")

    execute = build_generate_application_documents(
        blocker=FakeBlocker(),
        criteria=FakeCriteria(_criteria()),
        snapshots=FakeSnapshotStore(_snapshot_two()),
        cv_source=FakeCvSource(cv=_cv()),
        detail_fetcher=FakeDetailFetcher(),
        generator=FakeGenerator(),
        artifacts=FakeArtifactStore(),
        new_brake=lambda: OrderingBrake(),
        ensure_generation_ready=ensure_ready,
    )
    execute(GenerateApplicationDocumentsCommand(selections=("1",)))
    assert calls == ["ready", "start"]


def test_run_blocked_before_snapshot() -> None:
    execute, _ = _build(
        snapshot=_snapshot_two(), cv=_cv(), blocked=True, criteria=_criteria()
    )
    with pytest.raises(RunBlockedError):
        execute(GenerateApplicationDocumentsCommand(selections=("1",)))


def test_uses_refetched_description() -> None:
    seen_descriptions: list[str] = []

    @dataclass
    class RecordingGenerator:
        def generate(
            self,
            *,
            cv: CanonicalCv,
            detail: RefetchedOfferDescription,
            offer: SelectedOffer,
        ) -> GeneratedApplicationBundle:
            seen_descriptions.append(detail.description)
            return FakeGenerator().generate(cv=cv, detail=detail, offer=offer)

    execute = build_generate_application_documents(
        blocker=FakeBlocker(),
        criteria=FakeCriteria(_criteria()),
        snapshots=FakeSnapshotStore(_snapshot_two()),
        cv_source=FakeCvSource(cv=_cv()),
        detail_fetcher=FakeDetailFetcher(
            details={"111": "Descripción obtenida en refetch de esta ejecución."}
        ),
        generator=RecordingGenerator(),
        artifacts=FakeArtifactStore(),
        new_brake=lambda: FakeBrake(),
    )
    execute(GenerateApplicationDocumentsCommand(selections=("1",)))
    assert seen_descriptions == ["Descripción obtenida en refetch de esta ejecución."]


def test_risk_during_refetch_skips_artifacts() -> None:
    artifacts = FakeArtifactStore()
    execute = build_generate_application_documents(
        blocker=FakeBlocker(),
        criteria=FakeCriteria(_criteria()),
        snapshots=FakeSnapshotStore(_snapshot_two()),
        cv_source=FakeCvSource(cv=_cv()),
        detail_fetcher=FakeDetailFetcher(risk_for={"111"}),
        generator=FakeGenerator(),
        artifacts=artifacts,
        new_brake=lambda: FakeBrake(),
    )
    result = execute(GenerateApplicationDocumentsCommand(selections=("1",)))

    assert result.has_failures
    assert artifacts.written == []
    assert isinstance(result.failures[0].error, RiskDetectedError)


@dataclass
class _BrokenGenerator:
    def generate(
        self,
        *,
        cv: CanonicalCv,
        detail: RefetchedOfferDescription,
        offer: SelectedOffer,
    ) -> GeneratedApplicationBundle:
        raise RuntimeError("Ollama no disponible")


def test_generator_failure_after_refetch_does_not_write() -> None:
    artifacts = FakeArtifactStore()
    execute = build_generate_application_documents(
        blocker=FakeBlocker(),
        criteria=FakeCriteria(_criteria()),
        snapshots=FakeSnapshotStore(_snapshot_two()),
        cv_source=FakeCvSource(cv=_cv()),
        detail_fetcher=FakeDetailFetcher(),
        generator=_BrokenGenerator(),
        artifacts=artifacts,
        new_brake=lambda: FakeBrake(),
    )
    result = execute(GenerateApplicationDocumentsCommand(selections=("1",)))

    assert result.has_failures
    assert artifacts.written == []
