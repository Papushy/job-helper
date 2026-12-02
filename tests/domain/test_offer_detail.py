"""Pruebas de `offer_detail`: extracción pura del detalle (RF-04, RF-09).

Escenarios 3 y 4 y casos CB-01 y CB-06 sobre cadenas HTML: dominio sin dobles,
sin red y sin Playwright. Los criterios de visibilidad son los de la tarjeta:
se ignoran `script`, `style`, `noscript`, `aria-hidden`, `hidden`,
`display:none` y `type=hidden`; espacios colapsados, en orden del DOM. Las
secciones se reconocen por el texto visible de los encabezados, no por clases
CSS de LinkedIn.
"""

from __future__ import annotations

import pytest

from job_helper.domain.offer_detail import OfferDetail, extract_offer_detail

# Escenario 3: detalle completo → descripción y contacto rellenos


DETAIL_FULL = """<main>
  <div class="ticket">
    <h1>Ingeniero backend</h1>
    <p>Ejemplo Software S.L. · Madrid, España</p>
  </div>
  <h2>Descripción</h2>
  <div class="description">
    <p>Diseñar   y mantener
    APIs HTTP en Python.</p>
    <ul><li>Python</li><li>FastAPI</li></ul>
  </div>
  <h2>Beneficios</h2>
  <p>Teletrabajo total.</p>
  <h2>Conoce al equipo de contratación</h2>
  <div class="team">
    <p>Lucía Fernández · Responsable de selección</p>
    <p>Marco Díaz · Talento técnico</p>
  </div>
  <h2>Acerca de la empresa</h2>
  <p>Ejemplo Software S.L. hace productos.</p>
</main>"""


def test_detail_with_team_block_fills_description_and_hiring_contact() -> None:
    detail = extract_offer_detail(DETAIL_FULL)

    assert isinstance(detail, OfferDetail)
    assert detail.description == (
        "Diseñar y mantener APIs HTTP en Python. Python FastAPI"
    )
    assert detail.hiring_contact == (
        "Lucía Fernández · Responsable de selección Marco Díaz · Talento técnico"
    )
    # El texto de las secciones vecinas no entra en ningún campo.
    assert "Teletrabajo total." not in detail.description
    assert "Teletrabajo total." not in detail.hiring_contact
    assert "Acerca de la empresa" not in detail.description
    assert "Ejemplo Software S.L. hace productos." not in detail.hiring_contact
    # El encabezado no forma parte del cuerpo de su sección.
    assert "Conoce al equipo" not in detail.description


# Escenario 4: sin bloque de equipo → contacto None


DETAIL_NO_TEAM = """<main>
  <h2>Descripción</h2>
  <div class="description">
    <p>Desarrollar servicios en Python.</p>
  </div>
  <h2>Requisitos</h2>
  <p>3 años de experiencia.</p>
</main>"""


def test_detail_without_team_block_leaves_hiring_contact_none() -> None:
    detail = extract_offer_detail(DETAIL_NO_TEAM)

    assert detail.description == "Desarrollar servicios en Python."
    assert detail.hiring_contact is None


# CB-01: sin encabezado «Descripción», o sin texto visible bajo él → None


def test_detail_without_description_heading_leaves_none() -> None:
    html = """<main>
      <h2>Funciones</h2>
      <p>Diseñar APIs.</p>
      <h2>Conoce al equipo de contratación</h2>
      <p>Lucía Fernández · Responsable de selección</p>
    </main>"""
    detail = extract_offer_detail(html)

    assert detail.description is None
    # El contacto no depende de la descripción: sigue extraíble.
    assert detail.hiring_contact == "Lucía Fernández · Responsable de selección"


@pytest.mark.parametrize(
    "html",
    [
        # documento vacío o sin secciones
        "",
        "   ",
        "<html><body><p>Sin encabezados de sección.</p></body></html>",
        # el texto entre «Descripción» y el siguiente encabezado es solo oculto
        (
            "<h2>Descripción</h2>"
            '<p style="display:none">plantilla invisible</p>'
            "<script>var x = 'codigo';</script>"
            "<style>p{color:red}</style>"
            "<noscript>texto noscript</noscript>"
            "<h2>Beneficios</h2><p>Teletrabajo.</p>"
        ),
        # «Descripción» seguido enseguida de otro encabezado
        "<h2>Descripción</h2><h2>Beneficios</h2><p>Teletrabajo.</p>",
    ],
)
def test_description_none_without_heading_or_visible_text(html: str) -> None:
    assert extract_offer_detail(html).description is None


# CB-01 (corte de sección): la descripción termina en el siguiente encabezado


def test_description_ends_at_next_section_heading() -> None:
    html = """<main>
      <h2>Descripción</h2>
      <p>Primer párrafo.</p>
      <p>Segundo párrafo.</p>
      <h2>Beneficios</h2>
      <p>Teletrabajo total.</p>
    </main>"""
    detail = extract_offer_detail(html)

    assert detail.description == "Primer párrafo. Segundo párrafo."
    assert "Teletrabajo total." not in detail.description


# CB-06: bloque de equipo presente pero sin texto visible → contacto None


@pytest.mark.parametrize(
    "block",
    [
        # encabezado sin nada después
        "<h2>Conoce al equipo de contratación</h2>",
        # encabezado seguido enseguida de otro encabezado
        (
            "<h2>Conoce al equipo de contratación</h2>"
            "<h2>Acerca de la empresa</h2><p>Ejemplo Software S.L.</p>"
        ),
        # solo texto oculto bajo el encabezado
        (
            "<h2>Conoce al equipo de contratación</h2>"
            "<div hidden><p>Oculto del equipo</p></div>"
            '<p aria-hidden="true">aria oculto</p>'
        ),
    ],
)
def test_empty_team_block_leaves_hiring_contact_none(block: str) -> None:
    html = f"<h2>Descripción</h2><p>Desarrollar servicios.</p>{block}"
    detail = extract_offer_detail(html)

    assert detail.description == "Desarrollar servicios."
    assert detail.hiring_contact is None


# RF-04: criterios de visibilidad de la tarjeta aplicados al detalle


def test_hidden_elements_ignored_in_detail() -> None:
    html = """<main>
      <h2>Descripción</h2>
      <div class="description">
        <p>Python avanzado.</p>
        <span style="display: none !important">plantilla comercial</span>
        <span type="hidden">campo oculto</span>
        <input type="hidden" value="token">
        <p hidden>fila hidden</p>
        <p aria-hidden="true">fila aria-hidden</p>
        <script>ignorado script</script>
        <style>.x{color:red}</style>
        <noscript>ignorado noscript</noscript>
      </div>
      <h2>Conoce al equipo de contratación</h2>
      <div class="team">
        <p>Ana López · Talento</p>
        <p hidden>Oculto</p>
        <span style="display:none">Oculto también</span>
      </div>
    </main>"""
    detail = extract_offer_detail(html)

    assert detail.description == "Python avanzado."
    assert detail.hiring_contact == "Ana López · Talento"


def test_ignored_headings_do_not_cut_the_section() -> None:
    # Un encabezado oculto no corta la descripción: no existe como encabezado
    # visible y su texto se ignora igual que el resto del contenido oculto.
    html = """<main>
      <h2>Descripción</h2>
      <p>Primer párrafo.</p>
      <h2 hidden>Beneficios</h2>
      <p>Segundo párrafo.</p>
    </main>"""
    detail = extract_offer_detail(html)

    assert detail.description == "Primer párrafo. Segundo párrafo."


# RF-04: identificación por texto visible de los encabezados, no por CSS


def test_sections_recognized_by_visible_heading_text_not_css() -> None:
    plain = """
      <h2>Descripción</h2>
      <p>Desarrollar APIs.</p>
      <h2>Conoce al equipo de contratación</h2>
      <p>Lucía Fernández · Responsable de selección</p>
    """
    classed = """
      <div class="show-more-less-html__markup">
        <h2 class="sr-only-only-heading" data-control-name="description">
          Descripción</h2>
        <p class="description__text">Desarrollar APIs.</p>
      </div>
      <section class="hiring-team-module">
        <h3 class="hiring-team-module__title"
            data-control-name="hiring_team">Conoce al equipo de contratación</h3>
        <div class="hiring-team-card">
          <span class="hiring-team-card__name">Lucía Fernández</span>
          <span>· Responsable de selección</span>
        </div>
      </section>
    """
    assert extract_offer_detail(classed) == extract_offer_detail(plain)


def test_heading_role_attribute_counts_as_section_heading() -> None:
    html = """
      <div role="heading" aria-level="2">Descripción</div>
      <p>Desarrollar APIs.</p>
      <div role="heading" aria-level="2">Beneficios</div>
      <p>Teletrabajo total.</p>
    """
    assert extract_offer_detail(html).description == "Desarrollar APIs."


def test_heading_text_matched_normalized_case_and_accents() -> None:
    html = """<main>
      <h2>DESCRIPCION</h2>
      <p>Desarrollar APIs.</p>
      <h2>CONOCE AL EQUIPO DE CONTRATACION</h2>
      <p>Lucía Fernández · Responsable de selección</p>
    </main>"""
    detail = extract_offer_detail(html)

    assert detail.description == "Desarrollar APIs."
    assert detail.hiring_contact == "Lucía Fernández · Responsable de selección"


# RNF-01: regla pura — sin entrada ni salida, misma salida con misma cadena


def test_extract_is_pure_and_returns_optional_texts() -> None:
    detail = extract_offer_detail(DETAIL_FULL)

    assert extract_offer_detail(DETAIL_FULL) == detail
    assert detail.model_config["frozen"] is True
    assert detail.model_config["extra"] == "forbid"
    assert set(detail.model_dump()) == {"description", "hiring_contact"}
    assert isinstance(detail.description, str)
    assert isinstance(detail.hiring_contact, str)


def test_empty_document_yields_empty_detail() -> None:
    assert extract_offer_detail("") == OfferDetail()
