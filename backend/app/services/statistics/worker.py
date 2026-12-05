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
    from app.services.table_views import virtualize_job

    settings = Settings(_env_file=None, **job["limits"])
    originals = {}
    ready = []
    for index, plan in enumerate(job["plans"]):
        try:
            # Cada candidata puede declarar otras hojas o una vista: tablas virtuales por plan.
            current, _ = virtualize_job(expand_workbooks({**job, "plan": plan, "direct": True}))
            for f in current["files"]:
                if f["id"] not in originals:
                    originals[f["id"]] = original_table(f, base64.b64decode(f["data"], validate=True), settings)
            review = assess(current, originals=originals)
        except AnalysisError:
            continue
        if review["status"] == "READY" and review["matches_accepted_scope"]:
            ready.append(index)
    return {"ready": ready}


def expand_workbooks(job):
    """Libros perfilados antes de la lectura tolerante: ampliación efímera, igual que en la API."""
    from app.core.config import Settings
    from app.services.profiling import inspect_file
    from app.services.workbook import WORKBOOK_PROFILE_VERSION

    if not any(
        f.get("file_type") == "xlsx" and (f["metadata"].get("workbook_profile_version") or 0) < WORKBOOK_PROFILE_VERSION
        for f in job.get("files", [])
    ):
        return job
    referenced = set()
    from app.services.table_views import walk_variables

    walk_variables(job.get("plan") or {}, lambda v: referenced.add((v["file_id"], v["sheet"])))
    settings = Settings(_env_file=None, **job["limits"])
    files = []
    for f in job["files"]:
        meta = f["metadata"]
        others = {s for fid, s in referenced if fid == f["id"] and s != meta.get("selected_sheet")}
        if (
            f.get("file_type") == "xlsx"
            and others
            and (meta.get("workbook_profile_version") or 0) < WORKBOOK_PROFILE_VERSION
        ):
            fresh = inspect_file(
                f["original_name"],
                base64.b64decode(f["data"], validate=True),
                "dataset",
                settings,
                None,
                meta.get("header_overrides"),
            )
            f = {
                **f,
                "metadata": {**meta, **{k: fresh[k] for k in ("sheets", "sheet_profiles", "workbook_profile_version")}},
            }
        files.append(f)
    return {**job, "files": files}


def with_traces(value, inverse):
    """Identificadores reales y trazabilidad de cada vista en la procedencia de archivos."""
    from app.services.table_views import TRACES, devirtualize

    value = devirtualize(value, inverse)
    for entry in value.get("files", []) if isinstance(value, dict) else []:
        trace = TRACES.get((entry.get("id"), entry.get("sheet")))
        if trace:
            entry["view"] = trace
    return value


def main():
    try:
        job = json.loads(sys.stdin.buffer.read(32 * 1024 * 1024 + 1))
        if job.get("operation") == "review_candidates":
            response = review_candidates(job)
        elif job.get("operation") == "relations":
            from app.services.workbook_relations import relations_job

            response = relations_job(job)
        elif job.get("operation") == "prepare":
            from app.services.statistics.automatic import assess
            from app.services.table_views import virtualize_job

            job, inverse = virtualize_job(expand_workbooks(job))
            response = {"preparation": with_traces(assess(job), inverse)}
        else:
            from app.services.table_views import virtualize_job

            job, inverse = virtualize_job(expand_workbooks(job))
            result, charts = calculate(job)
            response = {
                "result": with_traces(result, inverse),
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
