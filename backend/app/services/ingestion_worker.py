"""Proceso hijo de ingesta: deriva y perfila un original en disco; nunca contacta servicios.

Entrada por stdin (JSON pequeño con rutas y límites) y salida por stdout. El progreso se
escribe en un archivo del directorio de trabajo que el proceso de la API lee al latir.
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

from fastapi import HTTPException

ROOT = Path(__file__).resolve().parents[2]
FAILED = "No se pudo procesar el archivo dentro de los límites permitidos."
ORIGINAL_ONLY = "No hay vista previa; Statia lo analiza desde el original."
SETTING_NAMES = [
    "max_file_bytes",
    "max_rows",
    "max_columns",
    "max_table_cells",
    "max_workbook_cells",
    "max_json_bytes",
    "max_xlsx_expanded_bytes",
    "missing_value_markers",
    "missing_value_overrides",
    "duckdb_memory_mb",
    "duckdb_temp_mb",
]


def limits(settings):
    return {name: getattr(settings, name) for name in SETTING_NAMES}


def inspect_in_child(name, path, settings, workdir, sheet=None, header_rows=None):
    """Metadatos de un dataset en disco, inspeccionado en este proceso hijo (llamada síncrona)."""
    job = {
        "name": name,
        "path": str(path),
        "workdir": str(workdir),
        "sheet": sheet,
        "header_rows": header_rows,
        "limits": limits(settings),
    }
    done = subprocess.run(
        [sys.executable, "-m", "app.services.ingestion_worker"],
        input=json.dumps(job, ensure_ascii=False).encode("utf-8"),
        capture_output=True,
        cwd=ROOT,
        check=False,
    )
    try:
        output = json.loads(done.stdout)
    except ValueError:
        raise HTTPException(422, FAILED) from None
    if "error" in output:
        raise HTTPException(output["status"], output["error"])
    return output["metadata"]


class Progress:
    def __init__(self, path):
        self.path, self.last = Path(path), 0.0

    def __call__(self, fraction):
        now = time.monotonic()
        if now - self.last < 1 and fraction < 1:
            return
        self.last = now
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps({"progress": round(min(1.0, max(0.0, fraction)), 3)}), encoding="utf-8")
        os.replace(temporary, self.path)


def read_progress(workdir):
    try:
        return json.loads((Path(workdir) / "progress.json").read_text(encoding="utf-8"))["progress"]
    except (OSError, ValueError, KeyError):
        return None


def original_only(name, reason):
    """Metadatos de un dataset sin vista previa, que el chat analiza directamente desde el original."""
    from app.services.derivation import file_extension

    return {
        "file_type": file_extension(name),
        "sheets": [],
        "selected_sheet": None,
        "needs_sheet_selection": False,
        "original_only": {"reason": reason[:300]},
        "warnings": [f"{ORIGINAL_ONLY} Motivo: {reason[:300]}"],
    }


def main():
    from app.core.config import Settings
    from app.services.profiling import inspect_path
    from app.services.text_tables import Unreadable

    try:
        job = json.loads(sys.stdin.buffer.read(1024 * 1024))
        settings = Settings(_env_file=None, **job["limits"])
        workdir = Path(job["workdir"])
        metadata, tables = inspect_path(
            job["name"],
            Path(job["path"]),
            "dataset",
            settings,
            job.get("sheet"),
            workdir=workdir,
            progress=Progress(workdir / "progress.json"),
            header_rows=job.get("header_rows"),
        )
        response = {"metadata": metadata, "tables": tables}
    except Unreadable as exc:
        # Se guarda igual: el chat analiza el original. Los límites y riesgos nunca llegan aquí como Unreadable.
        response = {"metadata": original_only(job["name"], str(exc.detail)), "tables": []}
    except HTTPException as exc:
        response = {"error": str(exc.detail), "status": exc.status_code}
    except Exception:
        response = {"error": FAILED, "status": 422}
    try:
        output = json.dumps(response, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError):
        output = json.dumps({"error": FAILED, "status": 422})
    sys.stdout.buffer.write(output.encode("utf-8"))


if __name__ == "__main__":
    main()
