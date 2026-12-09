"""Caso de uso `generate_application_documents` con adaptadores storage reales."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from job_helper.application.generate_application_documents import (
    GenerateApplicationDocumentsCommand,
    build_generate_application_documents,
)
from job_helper.domain.application_artifacts import (
    ADAPTED_CV_EN_NAME,
    ADAPTED_CV_ES_NAME,
    COVER_LETTER_EN_NAME,
    COVER_LETTER_ES_NAME,
    HONESTY_CHECKLIST_NAME,
    CanonicalCv,
    GeneratedApplicationBundle,
    HonestyChecklist,
    HonestyHighlight,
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
from job_helper.infrastructure.storage.application_artifacts import (
    FileApplicationArtifactStore,
)
from job_helper.infrastructure.storage.canonical_cv import FileCanonicalCvSource
from job_helper.infrastructure.storage.shortlist_snapshot import (
    JsonShortlistSnapshotStore,
)


@dataclass
class FakeBlocker:
    def blocked(self) -> bool:
        return False

    def block(self, *, signal: str, when: datetime) -> None:
        return None


@dataclass
class FakeDetailFetcher:
    def fetch_detail(
        self, *, offer: SelectedOffer, brake: object
    ) -> RefetchedOfferDescription:
        return RefetchedOfferDescription(
            linkedin_id=offer.linkedin_id,
            title=offer.title,
            company=offer.company,
            url=offer.url,
            description="Descripción refetch ficticia.",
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
            adapted_cv_es=f"CV es para {offer.linkedin_id}",
            adapted_cv_en=f"CV en for {offer.linkedin_id}",
            cover_letter_es=f"Carta es para {offer.linkedin_id}",
            cover_letter_en=f"Cover for {offer.linkedin_id}",
            honesty_checklist=HonestyChecklist(
                highlights=(
                    HonestyHighlight(
                        job_point="Requisito ficticio",
                        canonical_section_id=cv.section_ids[0],
                    ),
                )
            ),
        )


@dataclass
class FakeBrake:
    finished: bool = False

    def start(self, *, limits: object) -> None:
        return None

    def finish(self, *, result: str) -> None:
        self.finished = True


@dataclass
class FakeCriteria:
    criteria: Criteria

    def load(self) -> Criteria:
        return self.criteria


def _criteria() -> Criteria:
    return Criteria(
        searches=(
            Search(
                roles=("desarrollador",),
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


def test_storage_adapters_write_artifacts_for_selection(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    snapshot_path = data_dir / "last-shortlist.json"
    cv_path = tmp_path / "cv.md"
    cv_path.write_text("# Experiencia\nFicticia\n", encoding="utf-8")

    JsonShortlistSnapshotStore(snapshot_path).save(
        ShortlistSnapshot(
            generated_at=datetime(2026, 3, 2, 9, 0, tzinfo=timezone.utc),
            offers=(
                ShortlistSnapshotEntry(
                    linkedin_id="777",
                    title="Backend",
                    company="Gamma",
                    url="https://www.linkedin.com/jobs/view/777",
                    fit_total=92,
                ),
            ),
        )
    )

    brake = FakeBrake()
    execute = build_generate_application_documents(
        blocker=FakeBlocker(),
        criteria=FakeCriteria(_criteria()),
        snapshots=JsonShortlistSnapshotStore(snapshot_path),
        cv_source=FileCanonicalCvSource(cv_path),
        detail_fetcher=FakeDetailFetcher(),
        generator=FakeGenerator(),
        artifacts=FileApplicationArtifactStore(data_dir),
        new_brake=lambda: brake,
    )

    result = execute(GenerateApplicationDocumentsCommand(selections=("1",)))

    assert not result.has_failures
    assert brake.finished
    offer_dir = data_dir / "applications" / "777"
    for name in (
        ADAPTED_CV_ES_NAME,
        ADAPTED_CV_EN_NAME,
        COVER_LETTER_ES_NAME,
        COVER_LETTER_EN_NAME,
        HONESTY_CHECKLIST_NAME,
    ):
        assert (offer_dir / name).is_file()
    assert "CV es para 777" in (offer_dir / ADAPTED_CV_ES_NAME).read_text(
        encoding="utf-8"
    )
