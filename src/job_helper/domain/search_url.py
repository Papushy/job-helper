"""Construcción pura de URLs de búsqueda de ofertas de LinkedIn."""

from __future__ import annotations

from typing import Final
from urllib.parse import urlencode, urlsplit, urlunsplit

from job_helper.domain.criteria import Criteria, Search
from job_helper.domain.modality import Modality

LINKEDIN_JOBS_SEARCH_URL: Final = "https://www.linkedin.com/jobs/search/"

F_TPR_PREFIX: Final = "f_TPR="

F_WT_CODES: Final[dict[Modality, str]] = {
    Modality.ONSITE: "1",
    Modality.REMOTE: "2",
    Modality.HYBRID: "3",
}

_ROLES_JOINER: Final = " OR "

_KEYWORDS_PARAM: Final = "keywords"
_LOCATION_PARAM: Final = "location"
_F_TPR_PARAM: Final = "f_TPR"
_F_WT_PARAM: Final = "f_WT"


def build_search_url(
    search: Search,
    *,
    base_url: str = LINKEDIN_JOBS_SEARCH_URL,
) -> str:
    """Construye la URL de búsqueda de una `Search`, sin entrada ni salida.

    Parámetros en orden fijo `keywords`, `location`, `f_TPR`, `f_WT`, codificados;
    los vacíos se omiten. `roles`→`keywords` y `locations`→`location` unidos con
    ` OR `; `posted_within`→`f_TPR` sin prefijo `f_TPR=`; `modalities`→`f_WT`
    con códigos `1/2/3` sin repetidos, `unknown` fuera; el resto no entra.
    """
    params: list[tuple[str, str]] = []

    keywords = _join_or(search.roles)
    if keywords:
        params.append((_KEYWORDS_PARAM, keywords))

    location = _join_or(search.locations)
    if location:
        params.append((_LOCATION_PARAM, location))

    f_tpr = _posted_within_value(search.posted_within)
    if f_tpr:
        params.append((_F_TPR_PARAM, f_tpr))

    f_wt = _modalities_value(search.modalities)
    if f_wt:
        params.append((_F_WT_PARAM, f_wt))

    base = _base_without_query_or_fragment(base_url)
    query = urlencode(params)
    return f"{base}?{query}" if query else base


def build_search_urls(
    criteria: Criteria,
    *,
    base_url: str = LINKEDIN_JOBS_SEARCH_URL,
) -> tuple[str, ...]:
    """Una URL por `Search`, en orden, sin duplicados exactos. No usa `limits`."""
    urls: list[str] = []
    seen: set[str] = set()
    for search in criteria.searches:
        url = build_search_url(search, base_url=base_url)
        if url in seen:
            continue
        seen.add(url)
        urls.append(url)
    return tuple(urls)


def _join_or(parts: tuple[str, ...]) -> str:
    return _ROLES_JOINER.join(part for part in parts if part.strip())


def _posted_within_value(posted_within: str) -> str:
    raw = posted_within.strip()
    while raw.startswith(F_TPR_PREFIX):
        raw = raw[len(F_TPR_PREFIX) :].strip()
    return raw


def _modalities_value(modalities: tuple[Modality, ...]) -> str:
    present = set(modalities)
    return ",".join(
        code for modality, code in F_WT_CODES.items() if modality in present
    )


def _base_without_query_or_fragment(base_url: str) -> str:
    parts = urlsplit(base_url)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))
