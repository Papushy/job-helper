"""Adaptador LinkedInOfferDetailFetcher."""

from __future__ import annotations

from dataclasses import dataclass

from job_helper.domain.generate_application import SelectedOffer
from job_helper.infrastructure.browser.offer_detail_fetcher import (
    LinkedInOfferDetailFetcher,
)


@dataclass
class _FakeSearch:
    description: str
    calls: list[tuple[str, object]]

    def refetch_description(self, *, url: str, brake: object) -> str:
        self.calls.append((url, brake))
        return self.description


def test_fetch_detail_returns_refetched_description_only() -> None:
    search = _FakeSearch(description="Texto de oferta refetch.", calls=[])
    fetcher = LinkedInOfferDetailFetcher(search)
    offer = SelectedOffer(
        linkedin_id="42",
        title="T",
        company="C",
        url="https://www.linkedin.com/jobs/view/42",
        fit_total=70,
        position=1,
    )
    brake = object()

    detail = fetcher.fetch_detail(offer=offer, brake=brake)

    assert detail.description == "Texto de oferta refetch."
    assert detail.linkedin_id == "42"
    assert search.calls == [(offer.url, brake)]
