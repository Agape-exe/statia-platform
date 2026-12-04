"""Entrada privada por stdin/stdout; sin herramientas ni código recibido del modelo."""

import base64
import json
import sys

from fastapi import HTTPException

from app.services.statistics.engine import calculate
from app.services.statistics.preparation import AnalysisError


def review_candidates(job):
    """Reutilizar la lectura privada durante esta revisión, sin ejecutar contrastes."""
    from app.core.config import Settings
    from app.services.statistics.automatic import assess
    from app.services.statistics.preparation import original_table

    settings = Settings(_env_file=None, **job["limits"])
    originals = {f["id"]: original_table(f, base64.b64decode(f["data"], validate=True), settings) for f in job["files"]}
    ready = []
    for index, plan in enumerate(job["plans"]):
        try:
            review = assess({**job, "plan": plan, "direct": True}, originals=originals)
        except AnalysisError:
            continue
        if review["status"] == "READY" and review["matches_accepted_scope"]:
            ready.append(index)
    return {"ready": ready}


def main():
    try:
        job = json.loads(sys.stdin.buffer.read(32 * 1024 * 1024 + 1))
        if job.get("operation") == "review_candidates":
            response = review_candidates(job)
        elif job.get("operation") == "prepare":
            from app.services.statistics.automatic import assess

            response = {"preparation": assess(job)}
        else:
            result, charts = calculate(job)
            response = {
                "result": result,
                "charts": {name: base64.b64encode(data).decode("ascii") for name, data in charts.items()},
            }
    except (AnalysisError, HTTPException) as exc:
        response = {"error": str(exc.detail) if isinstance(exc, HTTPException) else str(exc)}
    except Exception:
        # No enviar trazas, valores de celdas ni credenciales a logs o al navegador.
        response = {
            "error": "No se pudo calcular el análisis. Revisa el contrato, el formato y las magnitudes numéricas."
        }
    sys.stdout.buffer.write(json.dumps(response, ensure_ascii=False, allow_nan=False).encode("utf-8"))


if __name__ == "__main__":
    main()
