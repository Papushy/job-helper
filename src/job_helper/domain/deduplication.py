"""Deduplicación de ofertas por ID de LinkedIn."""

from __future__ import annotations

from collections.abc import Iterable

from job_helper.domain.job_offer import JobOffer


def deduplicate_offers(
    offers: Iterable[JobOffer],
    seen_ids: set[str],
) -> tuple[JobOffer, ...]:
    kept: list[JobOffer] = []
    emitted: set[str] = set()
    for offer in offers:
        linkedin_id = offer.linkedin_id
        if linkedin_id in seen_ids or linkedin_id in emitted:
            continue
        emitted.add(linkedin_id)
        kept.append(offer)
    return tuple(kept)
