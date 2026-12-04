"""Cálculo de pausas humanas. No duerme."""

from __future__ import annotations

import random
from typing import Final

_LONG_STEP_PROBABILITY = 0.12
_MAX_MEASURED_CHARS: Final = 6000
_READING_SECONDS_PER_CHAR: Final = 0.004
_MAX_READING_SECONDS: Final = 25.0


def startup_delay() -> float:
    return random.uniform(3.0, 12.0)


def between_steps_delay() -> float:
    if random.random() < _LONG_STEP_PROBABILITY:
        return random.uniform(8.0, 25.0)
    return random.uniform(0.8, 3.0)


def reading_delay(text: str) -> float:
    """Pausa de lectura acotada, incluso con HTML muy largo.

    Mide como mucho `_MAX_MEASURED_CHARS` caracteres: el HTML completo de una
    página de LinkedIn puede tener cientos de miles y una pausa proporcional
    dejaría la ejecución dormida durante horas.
    """
    measured = min(len(text), _MAX_MEASURED_CHARS)
    jitter = random.uniform(-0.3, 0.8)
    delay = 1.0 + _READING_SECONDS_PER_CHAR * measured + jitter
    return max(0.5, min(delay, _MAX_READING_SECONDS))
