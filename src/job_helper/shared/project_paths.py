"""Raíz del proyecto: el único punto que resuelve las rutas por defecto del repo.

Se calcula desde la ubicación de este fichero, `src/job_helper/shared/`, y no
desde el directorio de trabajo: así el perfil y el puerto de Chrome son los
mismos aunque el proceso corra desde `notebooks/` o desde otra carpeta.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

PROJECT_ROOT: Final[Path] = Path(__file__).resolve().parents[3]
