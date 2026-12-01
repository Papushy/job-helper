"""Sesión de Chrome con perfil dedicado, por CDP."""

from __future__ import annotations

import errno
import shutil
import socket
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

from job_helper.infrastructure.browser.sleep import sleep

_LINKEDIN_SESSION_COOKIE = "li_at"

_MAX_LAUNCH_ATTEMPTS = 5
_STARTUP_CHECK_ATTEMPTS = 3
_STARTUP_CHECK_INTERVAL_SECONDS = 0.2

_CHROME_CANDIDATES: dict[str, tuple[str, ...]] = {
    "darwin": ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",),
    "linux": ("google-chrome", "google-chrome-stable", "chromium-browser", "chromium"),
    "win32": (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ),
}


class ChromeSessionError(Exception):
    """Error técnico de la sesión de Chrome.

    Conserva la causa cuando la recibe y su mensaje no incluye la
    cookie, el perfil ni detalles internos.
    """

    def __init__(
        self,
        *,
        message: str,
        hint: str = "",
        cause: BaseException | None = None,
    ) -> None:
        self.message = message
        self.hint = hint
        parts = [message]
        if hint:
            parts.append(hint)
        super().__init__(" ".join(parts))
        if cause is not None:
            self.__cause__ = cause


def _chrome_executable() -> str:
    """Devuelve el ejecutable de Chrome de la plataforma actual."""
    candidates = _CHROME_CANDIDATES.get(sys.platform, ())
    for candidate in candidates:
        if Path(candidate).is_absolute():
            if Path(candidate).is_file():
                return candidate
        elif shutil.which(candidate) is not None:
            return candidate
    return candidates[0] if candidates else "google-chrome"


def _pick_free_port() -> int:
    """Elige un puerto libre que escucha solo en 127.0.0.1."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.bind(("127.0.0.1", 0))
        return int(server.getsockname()[1])


def _is_address_in_use(error: OSError) -> bool:
    """Dice si el error del lanzamiento es que el puerto ya está en uso."""
    return error.errno == errno.EADDRINUSE


def _start_playwright() -> Any:
    """Crea el Playwright síncrono, sin gestor de contexto."""
    return sync_playwright().start()


class ChromeSession:
    """Chrome con perfil dedicado, controlado por CDP.

    Arranca Chrome como proceso normal con un perfil propio, conecta
    por CDP con un puerto libre local y comprueba la sesión de
    LinkedIn. Ofrece además un modo «primer login» que abre Chrome a
    mano, sin automatización. No automatiza ninguna acción en LinkedIn.
    """

    def __init__(
        self,
        *,
        profile_dir: str | Path = ".job-helper/chrome-profile",
        port_file: str | Path = "data/chrome-port",
        launcher: Callable[[list[str]], Any] | None = None,
        port_picker: Callable[[], int] | None = None,
        playwright_factory: Callable[[], Any] | None = None,
        sleeper: Callable[[float], None] = sleep,
    ) -> None:
        self._profile_dir = Path(profile_dir)
        self._port_file = Path(port_file)
        self._launcher = launcher if launcher is not None else subprocess.Popen
        self._port_picker = port_picker if port_picker is not None else _pick_free_port
        self._playwright_factory = (
            playwright_factory if playwright_factory is not None else _start_playwright
        )
        self._sleeper = sleeper
        self._port: int | None = None
        self._process: Any = None
        self._playwright: Any = None
        self._browser: Any = None
        self._context: Any = None

    def start(self) -> None:
        """Arranca Chrome con el perfil dedicado y un puerto libre.

        Por intento elige un puerto libre en 127.0.0.1 y lanza Chrome
        como proceso normal: sin headless y sin banderas de
        automatización. Si el puerto elegido se ocupa, reintenta con
        otro; si el navegador no está o muere al arrancar, lanza un
        error técnico sin dejar fichero de puerto. El fichero solo se
        escribe con el intento que arrancó, y sobrescribe uno obsoleto.
        """
        for attempt in range(_MAX_LAUNCH_ATTEMPTS):
            port = self._port_picker()
            arguments = [
                f"--remote-debugging-port={port}",
                f"--user-data-dir={self._profile_dir}",
            ]
            try:
                process = self._launcher([_chrome_executable(), *arguments])
            except OSError as cause:
                if _is_address_in_use(cause) and attempt + 1 < _MAX_LAUNCH_ATTEMPTS:
                    continue
                self._discard_port_file()
                raise ChromeSessionError(
                    message="No se pudo arrancar el navegador.",
                ) from cause
            self._process = process
            self._port = port
            if not self._startup_process_alive():
                self._discard_port_file()
                raise ChromeSessionError(
                    message="El navegador terminó nada más arrancar.",
                )
            self._write_port_file()
            return

    def connect(self) -> None:
        """Conecta por CDP y comprueba la sesión de LinkedIn.

        Comprueba que el navegador no está en modo automatización y que
        existe la cookie de sesión de LinkedIn. Si falta la cookie, el
        error indica usar el modo «primer login». Cualquier fallo de la
        conexión se convierte en un error técnico con la causa
        conservada y un mensaje sin detalles internos.
        """
        if self._port is None:
            raise ChromeSessionError(message="No hay sesión de Chrome arrancada.")
        try:
            self._playwright = self._playwright_factory()
            self._browser = self._playwright.chromium.connect_over_cdp(
                f"http://127.0.0.1:{self._port}",
            )
            self._context = self._browser.contexts[0]
            webdriver = self._context.pages[0].evaluate("navigator.webdriver")
            if webdriver is True:
                raise ChromeSessionError(
                    message="El navegador está en modo automatización.",
                )
            cookies = self._context.cookies()
            has_session = any(
                cookie["name"] == _LINKEDIN_SESSION_COOKIE for cookie in cookies
            )
            if not has_session:
                raise ChromeSessionError(
                    message="No hay sesión de LinkedIn guardada.",
                    hint="Inicia sesión a mano con el modo «primer login».",
                )
        except ChromeSessionError:
            raise
        except Exception as cause:
            raise ChromeSessionError(
                message="No se pudo conectar con el navegador.",
            ) from cause

    def first_login(self) -> None:
        """Abre Chrome visible con el perfil para iniciar sesión a mano.

        No usa Playwright, no abre el puerto de depuración ni escribe
        su fichero. Termina cuando la persona cierra Chrome: el código
        no termina el proceso ni automatiza ningún paso del login.
        """
        arguments = [f"--user-data-dir={self._profile_dir}"]
        process = self._launcher([_chrome_executable(), *arguments])
        process.wait()

    def close(self) -> None:
        """Cierra la conexión CDP, Chrome y el fichero del puerto."""
        if self._browser is not None:
            self._browser.close()
            self._browser = None
        if self._context is not None:
            self._context = None
        if self._playwright is not None:
            self._playwright.stop()
            self._playwright = None
        if self._process is not None:
            self._process.terminate()
            self._process.wait()
            self._process = None
        self._port = None
        self._discard_port_file()

    def _startup_process_alive(self) -> bool:
        """Comprueba, en un margen breve, que el proceso sigue vivo."""
        for check in range(_STARTUP_CHECK_ATTEMPTS):
            if self._process.poll() is not None:
                return False
            if check + 1 < _STARTUP_CHECK_ATTEMPTS:
                self._sleeper(_STARTUP_CHECK_INTERVAL_SECONDS)
        return True

    def _write_port_file(self) -> None:
        """Guarda el número del puerto del intento que arrancó."""
        self._port_file.parent.mkdir(parents=True, exist_ok=True)
        self._port_file.write_text(f"{self._port}\n", encoding="utf-8")

    def _discard_port_file(self) -> None:
        """Borra el fichero del puerto, si existe."""
        self._port_file.unlink(missing_ok=True)
