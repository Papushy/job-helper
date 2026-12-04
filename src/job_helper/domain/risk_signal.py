"""Detección de señales de riesgo en páginas de LinkedIn."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum

CAPTCHA_URL_MARKERS = ("/checkpoint", "uc=scraping")
CAPTCHA_TITLE_MARKERS = ("captcha", "checkpoint")
CHALLENGE_FRAME_MARKERS = ("/checkpoint", "captcha", "uc=scraping")
TELEMETRY_FRAME_MARKERS = (
    "li.protechts.net",
    "cs.ns1p.net",
    "merchantpool1.linkedin.com",
    "www.google.com/recaptcha/enterprise/anchor",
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


class RiskOrigin(StrEnum):
    URL = "url"
    TITLE = "título"
    IFRAME = "iframe"


@dataclass(frozen=True, slots=True)
class RiskDetection:
    """Señal detectada, el marcador que coincidió y el origen donde estaba."""

    signal: RiskSignal
    marker: str
    origin: RiskOrigin


def is_telemetry_frame_url(frame_url: str) -> bool:
    """Indica si un frame es de telemetría conocida, que nunca frena."""
    normalized = frame_url.casefold()
    return any(marker in normalized for marker in TELEMETRY_FRAME_MARKERS)


def _first_marker(markers: tuple[str, ...], text: str) -> str | None:
    return next((marker for marker in markers if marker in text), None)


def detect_risk(
    *,
    url: str,
    title: str,
    visible_frame_urls: Iterable[str] = (),
) -> RiskDetection | None:
    """Clasifica la página por la primera señal de riesgo que coincida.

    Los frames de telemetría conocida se descartan antes de cualquier otra
    regla. Los frames restantes que llegan visibles frenan si su URL tiene un
    marcador de desafío. Las URLs de los frames no se devuelven ni se guardan.
    """
    normalized_url = url.casefold()
    normalized_title = title.casefold()

    url_marker = _first_marker(CAPTCHA_URL_MARKERS, normalized_url)
    if url_marker is not None:
        return RiskDetection(RiskSignal.CAPTCHA, url_marker, RiskOrigin.URL)

    title_marker = _first_marker(CAPTCHA_TITLE_MARKERS, normalized_title)
    if title_marker is not None:
        return RiskDetection(RiskSignal.CAPTCHA, title_marker, RiskOrigin.TITLE)

    for frame_url in visible_frame_urls:
        if is_telemetry_frame_url(frame_url):
            continue
        frame_marker = _first_marker(CHALLENGE_FRAME_MARKERS, frame_url.casefold())
        if frame_marker is not None:
            return RiskDetection(RiskSignal.CAPTCHA, frame_marker, RiskOrigin.IFRAME)

    unusual_marker = _first_marker(UNUSUAL_ACTIVITY_TITLE_MARKERS, normalized_title)
    if unusual_marker is not None:
        return RiskDetection(
            RiskSignal.UNUSUAL_ACTIVITY, unusual_marker, RiskOrigin.TITLE
        )

    closed_url_marker = _first_marker(SESSION_CLOSED_URL_MARKERS, normalized_url)
    if closed_url_marker is not None:
        return RiskDetection(
            RiskSignal.SESSION_CLOSED, closed_url_marker, RiskOrigin.URL
        )

    closed_title_marker = _first_marker(SESSION_CLOSED_TITLE_MARKERS, normalized_title)
    if closed_title_marker is not None:
        return RiskDetection(
            RiskSignal.SESSION_CLOSED, closed_title_marker, RiskOrigin.TITLE
        )

    return None
