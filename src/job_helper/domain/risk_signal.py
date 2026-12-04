"""Detección de señales de riesgo en páginas de LinkedIn."""

from __future__ import annotations

from collections.abc import Iterable
from enum import StrEnum

CAPTCHA_URL_MARKERS = ("/checkpoint",)
CAPTCHA_TITLE_MARKERS = ("captcha", "checkpoint")
CAPTCHA_CONTENT_MARKERS = (
    "li.protechts.net",
    "cs.ns1p.net",
    "merchantpool1.linkedin.com",
    "recaptcha/enterprise",
    "uc=scraping",
)
UNUSUAL_ACTIVITY_TITLE_MARKERS = (
    "unusual activity",
    "restricted",
    "suspicious activity",
)
SESSION_CLOSED_URL_MARKERS = ("/login", "/authwall")
SESSION_CLOSED_TITLE_MARKERS = ("sign in", "inicia sesión")


class RiskSignal(StrEnum):
    CAPTCHA = "captcha"
    UNUSUAL_ACTIVITY = "unusual_activity"
    SESSION_CLOSED = "session_closed"


def _contains_any(markers: tuple[str, ...], text: str) -> bool:
    return any(marker in text for marker in markers)


def detect_risk(
    *,
    url: str,
    title: str,
    content: str = "",
    frame_urls: Iterable[str] = (),
) -> RiskSignal | None:
    """Clasifica la página por la primera señal de riesgo que coincida.

    El contenido y las URLs de los frames también se inspeccionan: LinkedIn
    sirve la verificación en iframes (`li.protechts.net`, `cs.ns1p.net`,
    `merchantpool1.linkedin.com`, `recaptcha/enterprise`, `uc=scraping`)
    mientras la URL y el título siguen siendo los de la oferta. Sin mirar el
    HTML ni las URLs de los frames esa señal pasa desapercibida.
    """
    normalized_url = url.casefold()
    normalized_title = title.casefold()
    normalized_content = content.casefold()
    normalized_frame_urls = tuple(frame_url.casefold() for frame_url in frame_urls)

    if (
        _contains_any(CAPTCHA_URL_MARKERS, normalized_url)
        or _contains_any(CAPTCHA_TITLE_MARKERS, normalized_title)
        or _contains_any(CAPTCHA_CONTENT_MARKERS, normalized_content)
        or any(
            _contains_any(CAPTCHA_CONTENT_MARKERS, frame_url)
            for frame_url in normalized_frame_urls
        )
    ):
        return RiskSignal.CAPTCHA

    if _contains_any(UNUSUAL_ACTIVITY_TITLE_MARKERS, normalized_title):
        return RiskSignal.UNUSUAL_ACTIVITY

    if _contains_any(SESSION_CLOSED_URL_MARKERS, normalized_url) or _contains_any(
        SESSION_CLOSED_TITLE_MARKERS, normalized_title
    ):
        return RiskSignal.SESSION_CLOSED

    return None
