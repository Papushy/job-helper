"""Apertura de ficheros locales sin seguir enlaces simbólicos."""

from __future__ import annotations

import errno
import os
from pathlib import Path


def open_no_follow(path: Path, flags: int, mode: int = 0o600) -> int:
    """Abre el fichero y lanza ``OSError`` si la ruta es un enlace simbólico.

    Sin ``O_NOFOLLOW`` (Windows), la comprobación y la apertura no son atómicas.
    """
    no_follow = getattr(os, "O_NOFOLLOW", None)
    if no_follow is not None:
        flags |= no_follow
    elif os.path.islink(path):
        raise OSError(errno.ELOOP, "La ruta es un enlace simbólico", str(path))
    # O_BINARY evita que Windows traduzca los saltos de línea dos veces.
    return os.open(path, flags | getattr(os, "O_BINARY", 0), mode)
