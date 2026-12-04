"""Pruebas de detect_risk: señal, marcador y origen (RF-07, RF-08; escenarios 3-5)."""

from job_helper.domain.risk_signal import (
    RiskDetection,
    RiskOrigin,
    RiskSignal,
    detect_risk,
    is_telemetry_frame_url,
)

_JOB_URL = "https://www.linkedin.com/jobs/search/"
_TITLE = "Empleos de Python | LinkedIn"

_TELEMETRY_FRAMES = (
    "https://li.protechts.net/index.html?uc=scraping",
    "https://cs.ns1p.net/u.html#check",
    "https://merchantpool1.linkedin.com/?uc=scraping",
    "https://www.google.com/recaptcha/enterprise/anchor?uc=scraping",
)


def test_detect_risk_devuelve_captcha_ante_un_checkpoint_en_la_url() -> None:
    detection = detect_risk(
        url="https://www.linkedin.com/checkpoint/challenge",
        title="LinkedIn",
    )

    assert detection == RiskDetection(
        signal=RiskSignal.CAPTCHA,
        marker="/checkpoint",
        origin=RiskOrigin.URL,
    )


def test_detect_risk_devuelve_captcha_ante_un_titulo_de_desafio() -> None:
    captcha = detect_risk(url=_JOB_URL, title="Verificación CAPTCHA")
    checkpoint = detect_risk(url=_JOB_URL, title="Security CHECKPOINT")

    assert captcha == RiskDetection(RiskSignal.CAPTCHA, "captcha", RiskOrigin.TITLE)
    assert checkpoint == RiskDetection(
        RiskSignal.CAPTCHA, "checkpoint", RiskOrigin.TITLE
    )


def test_uc_scraping_en_la_url_de_la_pagina_frena_con_origen_url() -> None:
    detection = detect_risk(
        url="https://www.linkedin.com/jobs/search/?uc=scraping",
        title=_TITLE,
    )

    assert detection == RiskDetection(RiskSignal.CAPTCHA, "uc=scraping", RiskOrigin.URL)


def test_detect_risk_devuelve_actividad_inusual_ante_el_aviso() -> None:
    titles = (
        "Unusual activity on your account",
        "Account RESTRICTED",
        "Suspicious activity detected",
    )

    for title in titles:
        detection = detect_risk(url=_JOB_URL, title=title)
        assert detection is not None
        assert detection.signal is RiskSignal.UNUSUAL_ACTIVITY
        assert detection.origin is RiskOrigin.TITLE


def test_detect_risk_devuelve_sesion_cerrada_ante_la_redireccion_al_login() -> None:
    pages = (
        ("https://www.linkedin.com/login", "LinkedIn"),
        ("https://www.linkedin.com/authwall", "LinkedIn"),
        (_JOB_URL, "Sign in to LinkedIn"),
        (_JOB_URL, "INICIA SESIÓN en LinkedIn"),
    )

    for url, title in pages:
        detection = detect_risk(url=url, title=title)
        assert detection is not None
        assert detection.signal is RiskSignal.SESSION_CLOSED


def test_telemetria_con_uc_scraping_no_frena_y_no_se_consulta_su_visibilidad() -> None:
    # Escenario 3: los cuatro frames de telemetría llevan uc=scraping y no frenan.
    # El adaptador los descarta antes de mirar su visibilidad; aquí basta con que
    # el dominio no los trate como desafío.
    for frame in _TELEMETRY_FRAMES:
        assert is_telemetry_frame_url(frame)

    assert detect_risk(url=_JOB_URL, title=_TITLE, visible_frame_urls=()) is None


def test_los_cuatro_frames_de_telemetria_no_frenan_aunque_sean_visibles() -> None:
    assert (
        detect_risk(
            url=_JOB_URL,
            title=_TITLE,
            visible_frame_urls=_TELEMETRY_FRAMES,
        )
        is None
    )


def test_iframe_de_desafio_visible_frena_con_origen_iframe_sin_devolver_la_url() -> (
    None
):
    frame = "https://www.linkedin.com/jobs/captcha?session=sesion-ficticia-7"

    detection = detect_risk(url=_JOB_URL, title=_TITLE, visible_frame_urls=(frame,))

    assert detection == RiskDetection(RiskSignal.CAPTCHA, "captcha", RiskOrigin.IFRAME)
    # El resultado solo lleva señal, marcador y origen; la URL del frame no sale.
    assert "sesion-ficticia-7" not in repr(detection)
    assert frame not in repr(detection)


def test_iframe_con_checkpoint_o_uc_scraping_frena_con_su_marcador() -> None:
    checkpoint = detect_risk(
        url=_JOB_URL,
        title=_TITLE,
        visible_frame_urls=("https://www.linkedin.com/checkpoint/frame",),
    )
    scraping = detect_risk(
        url=_JOB_URL,
        title=_TITLE,
        visible_frame_urls=("https://www.linkedin.com/jobs/ads?uc=scraping",),
    )

    assert checkpoint == RiskDetection(
        RiskSignal.CAPTCHA, "/checkpoint", RiskOrigin.IFRAME
    )
    assert scraping == RiskDetection(
        RiskSignal.CAPTCHA, "uc=scraping", RiskOrigin.IFRAME
    )


def test_frame_restante_sin_marcador_no_frena() -> None:
    # Un frame que no es de telemetría ni tiene marcador de desafío no frena,
    # aunque sea visible.
    assert (
        detect_risk(
            url=_JOB_URL,
            title=_TITLE,
            visible_frame_urls=("https://www.linkedin.com/jobs/ads/frame",),
        )
        is None
    )


def test_telemetria_con_marcador_de_desafio_en_la_url_no_frena_como_iframe() -> None:
    # El marcador de desafío dentro de un frame de telemetría no cuenta: el
    # dominio descarta el frame antes de mirar el marcador.
    assert (
        detect_risk(
            url=_JOB_URL,
            title=_TITLE,
            visible_frame_urls=("https://li.protechts.net/checkpoint?uc=scraping",),
        )
        is None
    )


def test_no_devuelve_senal_ante_una_pagina_normal() -> None:
    pages = (
        (_JOB_URL, "Empleos de Python | LinkedIn"),
        ("https://www.linkedin.com/jobs/view/123", "Desarrollador Python | LinkedIn"),
        (_JOB_URL, ""),
    )

    for url, title in pages:
        assert detect_risk(url=url, title=title) is None


def test_captcha_tiene_prioridad_sobre_las_demas_senales() -> None:
    captcha = detect_risk(
        url="https://www.linkedin.com/checkpoint/login",
        title="Unusual activity · Sign in",
    )
    unusual_activity = detect_risk(
        url="https://www.linkedin.com/authwall",
        title="Account restricted",
    )

    assert captcha is not None and captcha.signal is RiskSignal.CAPTCHA
    assert unusual_activity is not None
    assert unusual_activity.signal is RiskSignal.UNUSUAL_ACTIVITY


def test_origenes_son_valores_cerrados() -> None:
    assert {origin.value for origin in RiskOrigin} == {"url", "título", "iframe"}
