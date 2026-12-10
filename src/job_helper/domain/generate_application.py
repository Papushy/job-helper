"""Instantánea de la shortlist y resolución de selecciones para generar candidaturas."""

from __future__ import annotations

from datetime import datetime

from job_helper.domain.model import DomainModel
from job_helper.domain.shortlist import ScoredOffer, Shortlist
from job_helper.shared.errors import fail


class ShortlistSnapshotEntry(DomainModel):
    linkedin_id: str
    title: str
    company: str
    url: str
    fit_total: int


class ShortlistSnapshot(DomainModel):
    generated_at: datetime
    offers: tuple[ShortlistSnapshotEntry, ...]


class SelectedOffer(DomainModel):
    linkedin_id: str
    title: str
    company: str
    url: str
    fit_total: int
    position: int


class RefetchedOfferDescription(DomainModel):
    """Descripción obtenida en el refetch; sin contacto de contratación."""

    linkedin_id: str
    title: str
    company: str
    url: str
    description: str


def snapshot_entry_from_scored(offer: ScoredOffer) -> ShortlistSnapshotEntry:
    return ShortlistSnapshotEntry(
        linkedin_id=offer.linkedin_id,
        title=offer.title,
        company=offer.company,
        url=offer.url,
        fit_total=offer.fit.total,
    )


def shortlist_snapshot_from_shortlist(
    shortlist: Shortlist,
    *,
    generated_at: datetime,
) -> ShortlistSnapshot:
    return ShortlistSnapshot(
        generated_at=generated_at,
        offers=tuple(snapshot_entry_from_scored(offer) for offer in shortlist.offers),
    )


def ensure_snapshot_usable(snapshot: ShortlistSnapshot) -> None:
    if not snapshot.offers:
        fail("shortlist_snapshot", "shortlist_empty")


def resolve_offer_selections(
    selections: tuple[str, ...],
    snapshot: ShortlistSnapshot,
) -> tuple[SelectedOffer, ...]:
    """Resuelve posiciones `1`–`5` e IDs de LinkedIn presentes en la instantánea."""
    ensure_snapshot_usable(snapshot)
    if not selections:
        fail("offer_selection", "selection_invalid")

    by_position = {index: entry for index, entry in enumerate(snapshot.offers, start=1)}
    by_id = {entry.linkedin_id: entry for entry in snapshot.offers}
    resolved: list[SelectedOffer] = []
    seen_ids: set[str] = set()

    for raw in selections:
        token = raw.strip()
        if not token:
            fail("offer_selection", "selection_invalid")

        force_id = False
        if token.lower().startswith("id:"):
            force_id = True
            token = token[3:].strip()
            if not token:
                fail("offer_selection", "selection_invalid")

        if not force_id and len(token) == 1 and token in "12345":
            position = int(token)
            if position not in by_position:
                fail("offer_selection", "selection_invalid")
            entry = by_position[position]
        elif token in by_id:
            entry = by_id[token]
            position = next(
                index
                for index, candidate in enumerate(snapshot.offers, start=1)
                if candidate.linkedin_id == token
            )
        else:
            fail("offer_selection", "selection_invalid")

        if entry.linkedin_id in seen_ids:
            continue
        seen_ids.add(entry.linkedin_id)
        resolved.append(
            SelectedOffer(
                linkedin_id=entry.linkedin_id,
                title=entry.title,
                company=entry.company,
                url=entry.url,
                fit_total=entry.fit_total,
                position=position,
            )
        )

    if not resolved:
        fail("offer_selection", "selection_invalid")
    return tuple(resolved)
