"""Proceso hijo de «Ver datos»: pagina un derivado (o deriva antes un original en disco).

El proceso de la API nunca carga DuckDB: en Linux su biblioteca y su asignador retienen
memoria por proceso y restarían margen a la barrera conjunta del cálculo. Entrada por stdin
(JSON pequeño con rutas y límites) y salida por stdout; nunca contacta servicios.
"""

import json
import sys

from fastapi import HTTPException

FAILED = "No se pudo leer el original. Comprueba su formato y hoja seleccionada."
MESSAGES = {
    "memory": "La consulta de registros supera la memoria disponible en este servidor. Reduce filas o columnas.",
    "timeout": "La consulta de registros superó el tiempo disponible. Reintenta cuando el servidor esté libre.",
    "failed": FAILED,
}


def main():
    from app.core.config import Settings
    from app.services.data_preview import preview_table
    from app.services.derived import local_table

    try:
        job = json.loads(sys.stdin.buffer.read(1024 * 1024))
        settings = Settings(_env_file=None, **job["limits"])
        with local_table(job["table"], job["file_type"], job["sheet"], settings, preview=True) as path:
            response = preview_table(
                path,
                settings,
                job["offset"],
                job["limit"],
                job["sheet"],
                omit=job["table"].get("empty_unnamed_columns", job["omit"]),
            )
    except HTTPException as exc:
        response = {"error": str(exc.detail), "status": exc.status_code}
    except Exception:
        response = {"error": FAILED, "status": 422}
    sys.stdout.buffer.write(json.dumps(response, ensure_ascii=False, allow_nan=False).encode("utf-8"))


if __name__ == "__main__":
    main()
