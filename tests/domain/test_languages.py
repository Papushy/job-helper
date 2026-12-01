"""Pruebas de LANGUAGE_NAMES y mentions_unaccepted_language (escenarios 12–14)."""

from job_helper.domain.languages import LANGUAGE_NAMES, mentions_unaccepted_language

_DEFAULT_ACCEPTED: tuple[str, ...] = ("español", "inglés", "alemán")

_EXPECTED_LANGUAGE_NAMES: dict[str, frozenset[str]] = {
    "espanol": frozenset({"español", "castellano", "spanish"}),
    "ingles": frozenset({"inglés", "english"}),
    "aleman": frozenset({"alemán", "german"}),
    "frances": frozenset({"francés", "french"}),
    "italiano": frozenset({"italiano", "italian"}),
    "portugues": frozenset({"portugués", "portuguese"}),
    "catalan": frozenset({"catalán", "catalan"}),
    "euskera": frozenset({"euskera", "vasco", "basque"}),
    "gallego": frozenset({"gallego", "galician"}),
    "chino": frozenset({"chino", "mandarín", "chinese", "mandarin"}),
    "japones": frozenset({"japonés", "japanese"}),
    "neerlandes": frozenset({"neerlandés", "holandés", "dutch"}),
    "arabe": frozenset({"árabe", "arabic"}),
    "ruso": frozenset({"ruso", "russian"}),
    "polaco": frozenset({"polaco", "polish"}),
    "rumano": frozenset({"rumano", "romanian"}),
    "coreano": frozenset({"coreano", "korean"}),
    "turco": frozenset({"turco", "turkish"}),
    "griego": frozenset({"griego", "greek"}),
    "sueco": frozenset({"sueco", "swedish"}),
    "danes": frozenset({"danés", "danish"}),
    "noruego": frozenset({"noruego", "norwegian"}),
    "fines": frozenset({"finés", "finlandés", "finnish"}),
    "checo": frozenset({"checo", "czech"}),
    "hungaro": frozenset({"húngaro", "hungarian"}),
    "hebreo": frozenset({"hebreo", "hebrew"}),
    "hindi": frozenset({"hindi"}),
    "ucraniano": frozenset({"ucraniano", "ukrainian"}),
}


def test_language_dictionary() -> None:
    assert LANGUAGE_NAMES == _EXPECTED_LANGUAGE_NAMES


def test_mentions_unaccepted_language() -> None:
    assert (
        mentions_unaccepted_language(
            "experiencia en el mercado francés", _DEFAULT_ACCEPTED
        )
        is True
    )
    assert mentions_unaccepted_language("italiano nativo", _DEFAULT_ACCEPTED) is True
    assert mentions_unaccepted_language("de Madrid", _DEFAULT_ACCEPTED) is False
    assert mentions_unaccepted_language("empresa francesa", _DEFAULT_ACCEPTED) is False
    assert mentions_unaccepted_language("french market", _DEFAULT_ACCEPTED) is True
    assert mentions_unaccepted_language("español e italiano", _DEFAULT_ACCEPTED) is True
    assert mentions_unaccepted_language("mercado francés", _DEFAULT_ACCEPTED) is True
    assert mentions_unaccepted_language("Desarrollador backend", _DEFAULT_ACCEPTED) is (
        False
    )
    assert (
        mentions_unaccepted_language(
            "German daily",
            ("español", "inglés"),
        )
        is True
    )


def test_mentions_accepted_language_names_are_kept() -> None:
    assert (
        mentions_unaccepted_language("English and Spanish", _DEFAULT_ACCEPTED) is False
    )
    assert (
        mentions_unaccepted_language("se requiere alemán", _DEFAULT_ACCEPTED) is False
    )
    assert mentions_unaccepted_language("se habla castellano", ("castellano",)) is False
    assert (
        mentions_unaccepted_language(
            "mercado francés",
            ("español", "inglés", "alemán", "francés"),
        )
        is False
    )
