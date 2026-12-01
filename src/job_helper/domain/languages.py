"""Detección de menciones de idiomas en texto de ofertas."""

from __future__ import annotations

from job_helper.domain.text_match import contains_term, normalize

LANGUAGE_NAMES: dict[str, frozenset[str]] = {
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


def mentions_unaccepted_language(
    text: str, accepted_languages: tuple[str, ...]
) -> bool:
    marked: set[str] = set()
    for accepted in accepted_languages:
        normalized_accepted = normalize(accepted)
        for language_id, names in LANGUAGE_NAMES.items():
            for name in names:
                if normalize(name) == normalized_accepted:
                    marked.add(language_id)
                    break

    for language_id, names in LANGUAGE_NAMES.items():
        if language_id in marked:
            continue
        for name in names:
            if contains_term(text, name):
                return True
    return False
