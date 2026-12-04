"""Pruebas de detect_risk (escenarios 1–5)."""

from job_helper.domain.risk_signal import RiskSignal, detect_risk


def test_detect_risk_devuelve_captcha_ante_un_checkpoint() -> None:
    pages = (
        ("https://www.linkedin.com/checkpoint/challenge", "LinkedIn"),
        ("https://www.linkedin.com/jobs/search/", "Verificación CAPTCHA"),
        ("https://www.linkedin.com/jobs/search/", "Security CHECKPOINT"),
    )

    for url, title in pages:
        assert detect_risk(url=url, title=title) == RiskSignal.CAPTCHA


def test_detect_risk_devuelve_actividad_inusual_ante_el_aviso() -> None:
    titles = (
        "Unusual activity on your account",
        "Account RESTRICTED",
        "Suspicious activity detected",
    )

    for title in titles:
        assert (
            detect_risk(url="https://www.linkedin.com/jobs/search/", title=title)
            == RiskSignal.UNUSUAL_ACTIVITY
        )


def test_detect_risk_devuelve_sesion_cerrada_ante_la_redireccion_al_login() -> None:
    pages = (
        ("https://www.linkedin.com/login", "LinkedIn"),
        ("https://www.linkedin.com/authwall", "LinkedIn"),
        ("https://www.linkedin.com/jobs/search/", "Sign in to LinkedIn"),
        ("https://www.linkedin.com/jobs/search/", "INICIA SESIÓN en LinkedIn"),
    )

    for url, title in pages:
        assert detect_risk(url=url, title=title) == RiskSignal.SESSION_CLOSED


def test_detect_risk_detecta_captcha_en_iframes_del_html() -> None:
    url = "https://www.linkedin.com/jobs/search-results/?currentJobId=4495780546"
    title = "Appian Lead Developer (m/f/d) | HYPO OOE | LinkedIn"
    markers = (
        "https://li.protechts.net/challenge?uc=scraping",
        "https://cs.ns1p.net/u.html#check",
        "https://merchantpool1.linkedin.com/?session_id=abc",
        "https://www.google.com/recaptcha/enterprise/anchor",
    )

    assert detect_risk(url=url, title=title) is None
    for marker in markers:
        content = f'<iframe src="{marker}" title="Verificación"></iframe>'
        assert detect_risk(url=url, title=title, content=content) == RiskSignal.CAPTCHA


def test_detect_risk_devuelve_captcha_ante_un_marcador_en_la_url_de_un_frame() -> None:
    url = "https://www.linkedin.com/jobs/view/4495780546"
    title = "Appian Lead Developer | LinkedIn"
    frame_urls = (
        "https://li.protechts.net/challenge?uc=scraping",
        "https://www.linkedin.com/jobs/view/4495780546",
    )

    assert detect_risk(url=url, title=title, frame_urls=frame_urls) == (
        RiskSignal.CAPTCHA
    )
    assert detect_risk(
        url=url,
        title=title,
        frame_urls=("https://cs.ns1p.net/u.html#check",),
    ) == (RiskSignal.CAPTCHA)


def test_detect_risk_ignora_frames_sin_marcador_y_sin_url() -> None:
    url = "https://www.linkedin.com/jobs/view/4495780546"
    title = "Appian Lead Developer | LinkedIn"

    assert detect_risk(url=url, title=title, frame_urls=()) is None
    assert (
        detect_risk(
            url=url,
            title=title,
            frame_urls=("https://www.linkedin.com/jobs/view/4495780546", ""),
        )
        is None
    )


def test_detect_risk_no_devuelve_senal_ante_una_pagina_normal() -> None:
    pages = (
        ("https://www.linkedin.com/jobs/search/", "Empleos de Python | LinkedIn"),
        ("https://www.linkedin.com/jobs/view/123", "Desarrollador Python | LinkedIn"),
        ("https://www.linkedin.com/jobs/search/", ""),
    )

    for url, title in pages:
        assert detect_risk(url=url, title=title) is None


def test_detect_risk_prioriza_captcha_sobre_las_demas_senales() -> None:
    captcha = detect_risk(
        url="https://www.linkedin.com/checkpoint/login",
        title="Unusual activity · Sign in",
    )
    unusual_activity = detect_risk(
        url="https://www.linkedin.com/authwall",
        title="Account restricted",
    )

    assert captcha == RiskSignal.CAPTCHA
    assert unusual_activity == RiskSignal.UNUSUAL_ACTIVITY
