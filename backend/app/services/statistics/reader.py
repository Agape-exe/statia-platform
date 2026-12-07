"""Proceso lector breve: lee del derivado (o deriva antes) solo las columnas del cálculo.

En Linux DuckDB retiene ~50-70 MiB por proceso que lo usa. El proceso de cálculo nunca lo
carga: este lector lee las columnas, entrega (perfil, filas, huella) y termina antes de que
empiece el cálculo, así que esa memoria no coincide con el pico del motor. Su RSS cuenta en la
barrera del hijo mientras vive. Entrada JSON por stdin; salida pickle por lotes a un temporal sin
nombre, solo entre procesos propios y con los mismos tipos Python que la lectura en proceso: las
filas se montan cuando el lector ya terminó, así que nunca están a la vez en ambos procesos.
"""

import json
import pickle
import subprocess
import sys
import tempfile
from pathlib import Path

from fastapi import HTTPException

ROOT = Path(__file__).resolve().parents[3]
# Textos repetidos que se comparten por columna (grupos, códigos); el resto conserva su propio objeto.
SHARED_TEXTS = 1000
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
    with tempfile.TemporaryFile() as stream:
        subprocess.run(
            [sys.executable, "-m", "app.services.statistics.reader"],
            input=json.dumps(job, ensure_ascii=False).encode("utf-8"),
            stdout=stream,
            stderr=subprocess.DEVNULL,
            cwd=ROOT,
            check=False,
        )
        stream.seek(0)
        try:
            records, output = read_batches(stream)
        except Exception:
            raise AnalysisError(FAILED) from None
    if "value" in output:
        profile, source = output["value"]
        return profile, records, source
    if "analysis" in output:
        raise AnalysisError(output["analysis"])
    if "http" in output:
        raise HTTPException(*output["http"])
    raise AnalysisError(FAILED)


def read_batches(stream):
    """Filas como diccionarios y mensaje final del lector."""
    records, shared = [], {}
    while True:
        message = pickle.load(stream)
        if isinstance(message, dict):
            return records, message
        names, rows = message
        if names is None:
            records.extend(rows)
            continue
        texts = [shared.setdefault(name, {}) for name in names]
        for row in rows:
            for i, known in enumerate(texts):
                value = row[i]
                if type(value) is str:
                    if value in known:
                        row[i] = known[value]
                    elif len(known) < SHARED_TEXTS:
                        known[value] = value
            records.append(dict(zip(names, row)))


def main():
    from app.core.config import Settings
    from app.services.statistics.preparation import AnalysisError, read_original

    def emit(names, rows):
        pickle.dump((names, rows), sys.stdout.buffer, protocol=pickle.HIGHEST_PROTOCOL)

    try:
        job = json.loads(sys.stdin.buffer.read())
        settings = Settings(_env_file=None, **job["limits"])
        output = {"value": read_original(job["file"], settings, set(job["needed"]), emit)}
    except AnalysisError as exc:
        output = {"analysis": str(exc)}
    except HTTPException as exc:
        output = {"http": (exc.status_code, exc.detail)}
    except Exception:
        output = {"failed": True}
    sys.stdout.buffer.write(pickle.dumps(output, protocol=pickle.HIGHEST_PROTOCOL))


if __name__ == "__main__":
    main()
