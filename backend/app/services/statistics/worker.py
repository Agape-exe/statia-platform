"""Entrada privada por stdin/stdout; sin herramientas ni código recibido del modelo."""

import base64
import json
import sys

from fastapi import HTTPException

from app.services.statistics.preparation import AnalysisError


def preload(job):
    """Lee los originales antes de importar el motor (scipy, matplotlib).

    El proceso lector y este proceso suman su memoria mientras el lector vive: leer primero
    evita que coincida con el peso del motor. Si la lectura falla, el flujo normal la repite
    y devuelve su error en el mismo orden que antes.
    """
    from app.core.config import Settings
    from app.services.statistics.preparation import load_originals

    try:
        return load_originals(job, Settings(_env_file=None, **job.get("limits", {})))
    except Exception:
        return None


def review_candidates(job):
    """Reutilizar la lectura privada durante esta revisión, sin ejecutar contrastes."""
    from app.core.config import Settings
    from app.services.statistics.preparation import load_original, referenced_columns
    from app.services.table_views import virtualize_job

    settings = Settings(_env_file=None, **job["limits"])
    job = expand_workbooks(job)
    # Cada candidata puede declarar otras hojas o una vista: tablas virtuales por plan.
    reviews = [virtualize_job({**job, "plan": plan, "direct": True})[0] for plan in job["plans"]]
    needed = {}
    for current in reviews:
        for file in current["files"]:
            referenced_columns(current["plan"], file["id"], needed.setdefault(file["id"], set()))
    # Todas las lecturas preceden a la importación del motor, igual que en preload.
    loaded = {}
    for current in reviews:
        for file in current["files"]:
            if (key := table_key(file)) not in loaded:
                try:
                    loaded[key] = load_original(file, settings, needed[file["id"]])
                except AnalysisError:
                    loaded[key] = None
    from app.services.statistics.automatic import assess

    ready = []
    for index, current in enumerate(reviews):
        originals = {file["id"]: loaded[table_key(file)] for file in current["files"]}
        if any(original is None for original in originals.values()):
            continue
        try:
            review = assess(current, originals=originals)
        except AnalysisError:
            continue
        if review["status"] == "READY" and review["matches_accepted_scope"]:
            ready.append(index)
    return {"ready": ready}


def table_key(file):
    """Una lectura por tabla; una vista depende además de las columnas que usa cada plan."""
    return file["id"], tuple(file["metadata"].get("view_columns") or ())


def expand_workbooks(job):
    """Libros perfilados antes de la lectura tolerante: ampliación efímera, igual que en la API."""
    from app.core.config import Settings
    from app.services.table_views import walk_variables
    from app.services.workbook import WORKBOOK_PROFILE_VERSION

    def outdated(file):
        version = file["metadata"].get("workbook_profile_version") or 0
        return file.get("file_type") == "xlsx" and version < WORKBOOK_PROFILE_VERSION

    if not any(outdated(f) for f in job.get("files", [])):
        return job
    referenced = set()
    walk_variables([job.get("plan") or {}, *job.get("plans", [])], lambda v: referenced.add((v["file_id"], v["sheet"])))
    settings = Settings(_env_file=None, **job["limits"])
    files = []
    for f in job["files"]:
        meta = f["metadata"]
        if outdated(f) and any(fid == f["id"] and s != meta.get("selected_sheet") for fid, s in referenced):
            fresh = inspect_original(f, settings)
            f = {
                **f,
                "metadata": {**meta, **{k: fresh[k] for k in ("sheets", "sheet_profiles", "workbook_profile_version")}},
            }
        files.append(f)
    return {**job, "files": files}


def inspect_original(file, settings):
    """Perfil global de un libro antiguo, en el proceso hijo de ingesta: aquí no se carga DuckDB."""
    from pathlib import Path

    from app.services.profiling import inspect_file
    from app.services.table_views import sheet_source

    source = sheet_source(file)
    if not isinstance(source, bytes):
        original = next((t["original"] for t in source.values() if "original" in t), None)
        if original is None:
            raise AnalysisError("El libro necesita volver a leerse. Adjúntalo de nuevo para analizar otras hojas.")
        source = Path(original).read_bytes()
    overrides = file["metadata"].get("header_overrides")
    return inspect_file(file["original_name"], source, "dataset", settings, None, overrides)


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
            # Este proceso lee el derivado y termina: nunca importa el motor estadístico.
            from app.services.workbook_relations import relations_job

            response = relations_job(job)
        elif job.get("operation") == "prepare":
            from app.services.table_views import virtualize_job

            job, inverse = virtualize_job(expand_workbooks(job))
            originals = preload(job)
            from app.services.statistics.automatic import assess

            response = {"preparation": with_traces(assess(job, originals=originals), inverse)}
        else:
            from app.services.table_views import virtualize_job

            job, inverse = virtualize_job(expand_workbooks(job))
            originals = preload(job)
            from app.services.statistics.engine import calculate

            result, charts = calculate(job, originals=originals)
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
