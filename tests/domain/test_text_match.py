"""Pruebas de normalize y contains_term (escenarios 7, 9 y 10)."""

from job_helper.domain.text_match import contains_term, normalize


def test_normalize_casefold_and_strip_marks() -> None:
    assert normalize("PRACTICAS") == normalize("prácticas")
    assert normalize("Ejemplo Selección S.A.") == normalize("ejemplo seleccion s.a.")


def test_contains_term_title_words_whole_word() -> None:
    assert contains_term("Internal tools", "intern") is False
    assert contains_term("Intern", "intern") is True
    assert contains_term("Prácticas de verano", "prácticas") is True
    assert contains_term("PRACTICAS", "prácticas") is True
    assert contains_term("Desarrollador backend", "") is False


def test_contains_term_technologies() -> None:
    assert contains_term("experiencia con PHPUnit", "PHP") is False
    assert contains_term("experiencia con PHP", "PHP") is True
    assert contains_term("experiencia en .NET", ".NET") is True
    assert contains_term("ASP.NET", ".NET") is False
    assert contains_term("Desarrollador COBOL", "cobol") is True
    assert contains_term("Se usa COBOL a diario.", "cobol") is True


def test_contains_term_seniority_company_sector_and_contract() -> None:
    assert contains_term("Director", "director") is True
    assert contains_term("Subdirector", "director") is False
    assert contains_term("", "director") is False
    assert contains_term("ejemplo seleccion s.a.", "Ejemplo Selección S.A.") is True
    assert contains_term("Juego de azar", "juego de azar") is True
    assert contains_term("", "juego de azar") is False
    assert contains_term("Autónomo", "autónomo") is True
    assert contains_term("", "autónomo") is False
