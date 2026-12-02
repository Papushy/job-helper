"""Pruebas de build_search_url / build_search_urls (escenarios 1-6, TASK-02)."""

from __future__ import annotations

from collections.abc import Callable
from urllib.parse import parse_qs, urlsplit

import pytest

from job_helper.domain.criteria import Criteria, Search
from job_helper.domain.modality import Modality
from job_helper.domain.search_url import (
    F_TPR_PREFIX,
    F_WT_CODES,
    LINKEDIN_JOBS_SEARCH_URL,
    build_search_url,
    build_search_urls,
)

_ALLOWED_QUERY_KEYS = {"keywords", "location", "f_TPR", "f_WT"}
_FORBIDDEN_QUERY_KEYS = {
    "geoId",
    "f_JT",
    "f_E",
    "sortBy",
    "f_AL",
    "start",
    "lang",
    "language",
    "accepted_languages",
}


def _query(url: str) -> dict[str, list[str]]:
    """Parámetros de query de la URL, decodificados."""
    return parse_qs(urlsplit(url).query, keep_blank_values=True)


def _search(**kwargs: object) -> Search:
    """`Search` de partida; admite sustituir campos por palabra clave."""
    defaults: dict[str, object] = {
        "roles": ("desarrollador backend",),
        "locations": ("Madrid",),
        "modalities": (Modality.REMOTE,),
        "posted_within": "",
    }
    defaults.update(kwargs)
    return Search(**defaults)  # type: ignore[arg-type]


def _f_wt(modalities: tuple[Modality, ...]) -> list[str] | None:
    return _query(build_search_url(_search(modalities=modalities))).get("f_WT")


# Constantes del contrato


def test_constants() -> None:
    assert LINKEDIN_JOBS_SEARCH_URL == "https://www.linkedin.com/jobs/search/"
    assert F_TPR_PREFIX == "f_TPR="
    assert F_WT_CODES == {
        Modality.ONSITE: "1",
        Modality.REMOTE: "2",
        Modality.HYBRID: "3",
    }
    assert Modality.UNKNOWN not in F_WT_CODES


# Escenario 1: URL builder básica


def test_build_search_url_basic_params() -> None:
    search = _search(
        roles=("desarrollador backend", "ingeniero"),
        locations=("Madrid", "Barcelona"),
        modalities=(Modality.REMOTE, Modality.HYBRID),
        posted_within="f_TPR=r86400",
    )

    url = build_search_url(search)

    parts = urlsplit(url)
    assert parts.scheme == "https"
    assert parts.netloc == "www.linkedin.com"
    assert parts.path == "/jobs/search/"
    assert url.startswith(f"{LINKEDIN_JOBS_SEARCH_URL}?")
    assert not parts.fragment

    query = _query(url)
    assert query["keywords"] == ["desarrollador backend OR ingeniero"]
    assert query["location"] == ["Madrid OR Barcelona"]
    assert query["f_TPR"] == ["r86400"]
    assert query["f_WT"] == ["2,3"]

    order = [pair.split("=", 1)[0] for pair in parts.query.split("&")]
    assert order == ["keywords", "location", "f_TPR", "f_WT"]

    assert set(query) <= _ALLOWED_QUERY_KEYS
    assert set(query).isdisjoint(_FORBIDDEN_QUERY_KEYS)


def test_build_search_url_is_encoded_and_round_trips() -> None:
    search = _search(
        roles=("R&D", "a=b", "dato & prueba"),
        locations=("Ciudad Real", "Córdoba"),
        posted_within="",
        modalities=(),
    )

    url = build_search_url(search)
    query_string = urlsplit(url).query

    assert " " not in query_string
    assert "&" not in query_string.split("&", 1)[0].split("=", 1)[1]
    query = _query(url)
    assert query["keywords"] == ["R&D OR a=b OR dato & prueba"]
    assert query["location"] == ["Ciudad Real OR Córdoba"]


def test_build_search_url_omits_empty_query_entirely() -> None:
    search = _search(roles=(), locations=(), modalities=(), posted_within="")

    url = build_search_url(search)

    assert url == LINKEDIN_JOBS_SEARCH_URL
    assert "?" not in url


def test_build_search_url_custom_base_without_own_query_or_fragment() -> None:
    search = _search(roles=("backend",), locations=(), modalities=(), posted_within="")

    url = build_search_url(
        search,
        base_url="https://www.linkedin.com/jobs/search/?foo=bar&baz=qux#seccion",
    )

    parts = urlsplit(url)
    assert parts.path == "/jobs/search/"
    assert parts.fragment == ""
    assert _query(url) == {"keywords": ["backend"]}
    assert set(_query(url)).isdisjoint({"foo", "baz"})


# Escenario 2: modalidades


def test_build_search_url_f_wt_modalities() -> None:
    # Mapeo individual: remote→2, hybrid→3, onsite→1; unknown no aporta.
    assert _f_wt((Modality.REMOTE,)) == ["2"]
    assert _f_wt((Modality.HYBRID,)) == ["3"]
    assert _f_wt((Modality.ONSITE,)) == ["1"]
    assert _f_wt((Modality.UNKNOWN,)) is None

    # Varias: comma-joined, sin repetidos, orden por F_WT_CODES; unknown descartado.
    assert _f_wt(
        (Modality.REMOTE, Modality.HYBRID, Modality.ONSITE, Modality.UNKNOWN)
    ) == ["1,2,3"]
    assert _f_wt((Modality.REMOTE, Modality.REMOTE, Modality.HYBRID)) == ["2,3"]
    assert _f_wt((Modality.HYBRID, Modality.REMOTE)) == ["2,3"]
    assert _f_wt((Modality.ONSITE, Modality.ONSITE)) == ["1"]

    # Sin código → sin f_WT.
    assert _f_wt(()) is None
    assert _f_wt((Modality.UNKNOWN, Modality.UNKNOWN)) is None


# Escenario 3: idiomas


def test_build_search_url_ignores_accepted_languages(
    criteria: Callable[..., Criteria],
) -> None:
    base = criteria()
    with_languages = criteria(accepted_languages=("español", "inglés", "alemán"))
    without_languages = criteria(accepted_languages=())

    urls_base = build_search_urls(base)
    assert build_search_urls(with_languages) == urls_base
    assert build_search_urls(without_languages) == urls_base

    for url in urls_base:
        assert set(_query(url)).isdisjoint(_FORBIDDEN_QUERY_KEYS)
        assert set(_query(url)).isdisjoint({"lang", "language", "accepted_languages"})


def test_build_search_urls_ignores_preferences_exclusions_rubric_rules_limits(
    criteria: Callable[..., Criteria],
) -> None:
    base = criteria()
    noisy = criteria(accepted_languages=("español",))

    assert build_search_urls(noisy) == build_search_urls(base)
    for url in build_search_urls(base):
        assert set(_query(url)) <= _ALLOWED_QUERY_KEYS


def test_preferences_modality_does_not_add_f_wt(
    criteria: Callable[..., Criteria],
) -> None:
    # `preferences.modality` no añade `f_WT`; solo `Search.modalities` lo fija.
    search = _search(modalities=(), posted_within="", roles=(), locations=())
    no_f_wt = build_search_url(search)
    assert "f_WT" not in _query(no_f_wt)

    configured = criteria(searches=(search,))
    for url in build_search_urls(configured):
        assert "f_WT" not in _query(url)


# Escenario 4: f_TPR


@pytest.mark.parametrize(
    ("posted_within", "expected"),
    [
        ("f_TPR=r86400", "r86400"),
        ("r86400", "r86400"),
        ("f_TPR=r604800", "r604800"),
        ("r2592000", "r2592000"),
        ("f_TPR=r2592000", "r2592000"),
    ],
)
def test_build_search_url_f_tpr(posted_within: str, expected: str) -> None:
    url = build_search_url(_search(posted_within=posted_within))
    assert _query(url)["f_TPR"] == [expected]
    # No se duplica el prefijo ni se inventa `f_TPR=f_TPR=...`.
    assert _query(url)["f_TPR"][0].startswith("f_TPR=") is False


@pytest.mark.parametrize(
    "posted_within",
    ["", "   ", "f_TPR=", "f_TPR=   ", F_TPR_PREFIX],
)
def test_build_search_url_f_tpr_omitted_when_empty(posted_within: str) -> None:
    url = build_search_url(_search(posted_within=posted_within))
    assert "f_TPR" not in _query(url)


def test_build_search_url_f_tpr_prefix_removed_not_duplicated() -> None:
    url = build_search_url(_search(posted_within="f_TPR=r86400"))
    assert _query(url)["f_TPR"] == ["r86400"]
    assert "f_TPR=f_TPR=" not in url


# Escenario 5: varias búsquedas


def test_build_search_urls_one_per_search_ordered(
    criteria: Callable[..., Criteria],
) -> None:
    first = _search(roles=("backend",), locations=("Madrid",))
    second = _search(
        roles=("frontend", "mobile"),
        locations=("Barcelona",),
        modalities=(Modality.HYBRID,),
        posted_within="r604800",
    )
    third = _search(roles=("datos",), locations=("Remoto",))

    configured = criteria(searches=(first, second, third))
    urls = build_search_urls(configured)

    assert urls == (
        build_search_url(first),
        build_search_url(second),
        build_search_url(third),
    )
    assert len(urls) == 3
    # Una `keywords` por búsqueda; roles unidos con ` OR `; orden preservado.
    assert _query(urls[0])["keywords"] == ["backend"]
    assert _query(urls[1])["keywords"] == ["frontend OR mobile"]
    assert _query(urls[2])["keywords"] == ["datos"]
    assert _query(urls[1])["f_TPR"] == ["r604800"]


def test_build_search_urls_deduplicates_exact_duplicates(
    criteria: Callable[..., Criteria],
) -> None:
    search = _search(roles=("backend",), locations=("Madrid",))
    same = _search(roles=("backend",), locations=("Madrid",))
    different = _search(roles=("frontend",), locations=("Madrid",))

    configured = criteria(searches=(search, same, different, search))
    urls = build_search_urls(configured)

    assert urls == (build_search_url(search), build_search_url(different))


def test_build_search_urls_does_not_use_limits_max_searches(
    criteria: Callable[..., Criteria],
) -> None:
    searches = tuple(
        _search(roles=(f"rol {i}",), locations=("Madrid",)) for i in range(5)
    )
    limits = criteria().limits.model_copy(update={"max_searches": 1})
    configured = criteria(searches=searches, limits=limits)

    assert len(build_search_urls(configured)) == 5


def test_build_search_urls_empty_searches(criteria: Callable[..., Criteria]) -> None:
    assert build_search_urls(criteria(searches=())) == ()


def test_build_search_urls_custom_base(criteria: Callable[..., Criteria]) -> None:
    base_url = "https://www.linkedin.com/jobs/search/"
    configured = criteria()
    assert build_search_urls(configured, base_url=base_url) == build_search_urls(
        configured
    )


# Escenario 6: roles/ubicaciones vacíos (CB-04)


def test_build_search_url_omits_empty_keywords_and_location() -> None:
    # Sin roles → sin `keywords`.
    no_roles = build_search_url(_search(roles=(), posted_within="", modalities=()))
    assert "keywords" not in _query(no_roles)
    assert _query(no_roles) == {"location": ["Madrid"]}

    # Sin ubicaciones → sin `location`.
    no_locations = build_search_url(
        _search(locations=(), posted_within="", modalities=())
    )
    assert "location" not in _query(no_locations)
    assert _query(no_locations) == {"keywords": ["desarrollador backend"]}

    # Roles/ubicaciones vacías dentro de la tupla se ignoran; nunca cadena vacía.
    with_blanks = build_search_url(
        _search(
            roles=("", "   ", "backend", ""),
            locations=("", "   ", "Madrid", ""),
            posted_within="",
            modalities=(),
        )
    )
    query = _query(with_blanks)
    assert query["keywords"] == ["backend"]
    assert query["location"] == ["Madrid"]
    assert "" not in query.values()

    # Nada en absoluto → sin query.
    assert (
        build_search_url(
            _search(roles=(), locations=(), modalities=(), posted_within="")
        )
        == LINKEDIN_JOBS_SEARCH_URL
    )


# CB-05: `posted_within` vacío / `f_TPR=` solo → sin f_TPR; prefijo eliminado.


def test_f_tpr_prefix_stripping() -> None:
    assert _query(build_search_url(_search(posted_within="f_TPR=r86400")))["f_TPR"] == [
        "r86400"
    ]
    assert _query(build_search_url(_search(posted_within="r86400")))["f_TPR"] == [
        "r86400"
    ]
    assert "f_TPR" not in _query(build_search_url(_search(posted_within="")))
    assert "f_TPR" not in _query(build_search_url(_search(posted_within="f_TPR=")))


# CB-06: `modalities` vacío → sin f_WT; unknown descartado; varias comma-joined.


def test_f_wt_empty_unknown_and_duplicates() -> None:
    assert "f_WT" not in _query(build_search_url(_search(modalities=())))
    assert "f_WT" not in _query(
        build_search_url(_search(modalities=(Modality.UNKNOWN,)))
    )
    url = build_search_url(
        _search(modalities=(Modality.REMOTE, Modality.UNKNOWN, Modality.REMOTE))
    )
    assert _query(url)["f_WT"] == ["2"]


# RNF-01 / RF-22: dominio puro, sin E/S, sin parámetros añadidos; `Modality` intacto.


def test_no_io_and_no_extra_params(criteria: Callable[..., Criteria]) -> None:
    for url in build_search_urls(criteria()):
        assert set(_query(url)) <= _ALLOWED_QUERY_KEYS
        assert set(_query(url)).isdisjoint(_FORBIDDEN_QUERY_KEYS)
    # `Modality` sigue siendo remote|hybrid|onsite|unknown.
    assert {m.value for m in Modality} == {"remote", "hybrid", "onsite", "unknown"}
