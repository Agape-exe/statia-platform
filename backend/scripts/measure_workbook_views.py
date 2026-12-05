"""Medición local reproducible de libros multihoja: evidencia de relaciones y vistas derivadas.

Libros sintéticos en el límite vigente (20 000 filas por tabla), sin credenciales ni datos de
usuarios. Mide tiempo y RSS del subproceso de cálculo (con sus hijos) y del conjunto API + hijo,
frente a las barreras de 320 MiB (hijo) y 450 MiB (combinado). No es una medición del hosting.

Desde backend: .venv/Scripts/python scripts/measure_workbook_views.py
"""

import asyncio
import base64
import hashlib
import json
import os
import sys
from pathlib import Path
from uuid import uuid4

import psutil

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

import workbook_fixtures as wf  # noqa: E402

from app.core.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.services.execution_preparation import LIMIT_NAMES  # noqa: E402
from app.services.profiling import inspect_file  # noqa: E402
from app.services.workbook import select_profile  # noqa: E402
from app.services.workbook_context import candidate_views  # noqa: E402

CHILD_BARRIER_MIB = 320
COMBINED_BARRIER_MIB = 450
MIB = 1048576


async def run_child(job, parent, baseline):
    child = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "app.services.statistics.worker",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        cwd=ROOT,
        env={
            **os.environ,
            "OPENBLAS_NUM_THREADS": "1",
            "OMP_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "MPLBACKEND": "Agg",
        },
    )
    task = asyncio.create_task(child.communicate(json.dumps(job).encode()))
    peak_child, peak_total = 0, baseline
    start = asyncio.get_running_loop().time()
    try:
        async with asyncio.timeout(120):
            while not task.done():
                try:
                    current = psutil.Process(child.pid)
                    rss = current.memory_info().rss + sum(p.memory_info().rss for p in current.children(recursive=True))
                    peak_child = max(peak_child, rss)
                    peak_total = max(peak_total, parent.memory_info().rss + rss)
                except psutil.NoSuchProcess:
                    pass
                await asyncio.wait({task}, timeout=0.02)
            output, _ = await task
    finally:
        if child.returncode is None:
            from app.services.analysis_worker import kill_process_tree

            kill_process_tree(child.pid)
            await child.wait()
    seconds = round(asyncio.get_running_loop().time() - start, 2)
    return json.loads(output), peak_child, peak_total, seconds, child.returncode


def book(name, data, settings, select):
    metadata = select_profile(inspect_file(name, data, "dataset", settings), select)
    metadata["content_sha256"] = hashlib.sha256(data).hexdigest()
    return {
        "id": str(uuid4()),
        "original_name": name,
        "file_type": "xlsx",
        "file_role": "dataset",
        "metadata": metadata,
    }


def payload(file, data):
    return {
        **{k: file[k] for k in ("id", "original_name", "file_type", "metadata")},
        "data": base64.b64encode(data).decode(),
    }


def view_job(file, data, source, columns, limits):
    variables = [{"file_id": file["id"], "sheet": source["view"], "column": c, "role": "outcome"} for c in columns]
    plan = {
        "schema_version": 1,
        "title": "Medición sintética de vista",
        "objective": "Describir medidas de la vista",
        "variables": variables,
        "procedure": "descriptive",
        "method": "Descriptivos",
        "justification": "Verificar límites",
        "requirements": ["Datos sintéticos"],
        "limitations": ["Medición local, no del hosting"],
        "expected_outputs": ["Tablas y PNG"],
        "data_source": source,
    }
    spec = {
        "components": [{"source_index": 0, "method": "descriptive", "descriptive_intervals": False}],
        "decisions_confirmed": True,
        "decisions": [{"variable": v, "statistical_type": "continuous"} for v in variables],
    }
    return {
        "run_id": str(uuid4()),
        "project_id": str(uuid4()),
        "conversation_id": str(uuid4()),
        "proposal_id": str(uuid4()),
        "plan": plan,
        "specification": spec,
        "limits": limits,
        "files": [payload(file, data)],
    }


def report(name, data, result, peak_child, peak_total, seconds, baseline, extra):
    row = {
        "scenario": name,
        "platform": sys.platform,
        "original_bytes": len(data),
        "baseline_api_mib": round(baseline / MIB, 1),
        "peak_child_mib": round(peak_child / MIB, 1),
        "peak_combined_mib": round(peak_total / MIB, 1),
        "seconds": seconds,
        "within_barriers": peak_child <= CHILD_BARRIER_MIB * MIB and peak_total <= COMBINED_BARRIER_MIB * MIB,
        **extra,
    }
    print(json.dumps(row, ensure_ascii=False))
    return row


async def main():
    settings = Settings(_env_file=None)
    limits = {name: getattr(settings, name) for name in LIMIT_NAMES}
    books = {
        "relacional": (wf.relational_large(20000), "Mediciones"),
        "apilable": (wf.stackable_large(20000, 2), "Anio2020"),
    }
    files = {name: book(f"{name}.xlsx", data, settings, select) for name, (data, select) in books.items()}
    app = create_app(settings)
    parent = psutil.Process()
    baseline = parent.memory_info().rss
    rows, failures = [], []
    for name, (data, _) in books.items():
        file = files[name]
        job = {"operation": "relations", "files": [payload(file, data)], "limits": limits}
        result, child, total, seconds, code = await run_child(job, parent, baseline)
        evidence = (result.get("relations") or {}).get(file["id"])
        if code or not evidence:
            failures.append(f"relaciones {name}: {result.get('error') or code}")
            continue
        evidence["status"] = "available"
        file["workbook_structure"], file["workbook_corrections"] = evidence, []
        rows.append(
            report(
                f"relaciones_{name}",
                data,
                result,
                child,
                total,
                seconds,
                baseline,
                {"pattern": evidence["pattern"], "pairs_evaluated": evidence["pairs_evaluated"]},
            )
        )
    scenarios = {
        "relacional": ["presion_sistolica", "glucosa", "colesterol", "edad", "peso_kg"],
        "apilable": ["puntaje_total", "ingreso_mensual", "edad"],
    }
    for name, columns in scenarios.items():
        data = books[name][0]
        file = files[name]
        views = candidate_views(file)
        if not views:
            failures.append(f"vista {name}: sin vista candidata")
            continue
        job = view_job(file, data, views[0], columns, limits)
        result, child, total, seconds, code = await run_child(job, parent, baseline)
        status = result.get("result", {}).get("status", result.get("error"))
        trace = next((f.get("view") for f in result.get("result", {}).get("files", []) if f.get("view")), {})
        if code or status not in ("completed", "partial"):
            failures.append(f"vista {name}: {status}")
        rows.append(
            report(
                f"vista_{views[0]['kind']}_{name}",
                data,
                result,
                child,
                total,
                seconds,
                baseline,
                {
                    "status": status,
                    "view_rows": trace.get("output_rows"),
                    "view_cells": (trace.get("output_rows") or 0) * (len(columns) + 1),
                    "app_version": app.version,
                },
            )
        )
    if failures or not all(r["within_barriers"] for r in rows):
        raise SystemExit("La medición falló o superó las barreras: " + "; ".join(failures))


if __name__ == "__main__":
    asyncio.run(main())
