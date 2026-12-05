"""Proceso lector breve: lee del derivado (o deriva antes) solo las columnas del cálculo.

En Linux DuckDB retiene ~50-70 MiB por proceso que lo usa. El proceso de cálculo nunca lo
carga: este lector lee las columnas, entrega (perfil, filas, huella) y termina antes de que
empiece el cálculo, así que esa memoria no coincide con el pico del motor. Su RSS cuenta en la
barrera del hijo mientras vive. Entrada JSON por stdin; salida pickle por stdout, solo entre
procesos propios y con los mismos tipos Python que la lectura en proceso.
"""

import json
import pickle
import subprocess
import sys
from pathlib import Path

from fastapi import HTTPException

ROOT = Path(__file__).resolve().parents[3]
FAILED = "No se pudo leer el original dentro de los límites de la ejecución."


def read_in_child(file, settings, needed):
    """Ejecuta preparation.read_original en un proceso lector y propaga sus errores tal cual."""
    from app.services.ingestion_worker import limits
    from app.services.statistics.preparation import AnalysisError

    job = {
        "file": file,
        "needed": sorted(needed),
        "limits": {**limits(settings), "max_execution_cells": settings.max_execution_cells},
    }
    done = subprocess.run(
        [sys.executable, "-m", "app.services.statistics.reader"],
        input=json.dumps(job, ensure_ascii=False).encode("utf-8"),
        capture_output=True,
        cwd=ROOT,
        check=False,
    )
    try:
        output = pickle.loads(done.stdout)
    except Exception:
        raise AnalysisError(FAILED) from None
    if "value" in output:
        return output["value"]
    if "analysis" in output:
        raise AnalysisError(output["analysis"])
    if "http" in output:
        raise HTTPException(*output["http"])
    raise AnalysisError(FAILED)


def main():
    from app.core.config import Settings
    from app.services.statistics.preparation import AnalysisError, read_original

    try:
        job = json.loads(sys.stdin.buffer.read())
        settings = Settings(_env_file=None, **job["limits"])
        output = {"value": read_original(job["file"], settings, set(job["needed"]))}
    except AnalysisError as exc:
        output = {"analysis": str(exc)}
    except HTTPException as exc:
        output = {"http": (exc.status_code, exc.detail)}
    except Exception:
        output = {"failed": True}
    sys.stdout.buffer.write(pickle.dumps(output, protocol=pickle.HIGHEST_PROTOCOL))


if __name__ == "__main__":
    main()
