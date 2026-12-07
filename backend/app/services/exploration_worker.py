"""Proceso hijo de la exploración de Datos: entrada y salida JSON, sin contactar servicios."""

import json
import sys

from fastapi import HTTPException

FAILED = "No se pudo calcular la exploración de esta tabla."
MESSAGES = {
    "memory": "La exploración supera la memoria disponible en este servidor. Reduce filas o columnas.",
    "timeout": "La exploración superó el tiempo disponible. Reintenta cuando el servidor esté libre.",
    "failed": FAILED,
}


def main():
    from app.core.config import Settings
    from app.services.derived import local_table
    from app.services.exploration import explore_table

    try:
        job = json.loads(sys.stdin.buffer.read())
        settings = Settings(_env_file=None, **job["limits"])
        with local_table(job["table"], job["file_type"], job["sheet"], settings) as path:
            omit = job["table"].get("empty_unnamed_columns", job["omit"])
            response = explore_table(path, job["profile"], settings, omit)
        output = json.dumps(response, ensure_ascii=False, allow_nan=False)
    except HTTPException as exc:
        output = json.dumps({"error": str(exc.detail), "status": exc.status_code})
    except Exception:
        output = json.dumps({"error": FAILED, "status": 422})
    sys.stdout.buffer.write(output.encode("utf-8"))


if __name__ == "__main__":
    main()
