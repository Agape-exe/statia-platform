"""Perfil, preparación y cálculo con un backend dado (actual o archivado), para regresión.

Uso: python run_archived_backend.py <raíz_backend> < peticiones.json
Cada petición es {"op": "profile" | "assess" | "calculate" | "workbook", ...}; la salida es JSON en ASCII.
"""

import base64
import hashlib
import json
import platform
import subprocess
import sys

if sys.platform == "win32":

    def unavailable_wmi(*_):
        raise OSError("WMI no disponible en el host de pruebas")

    platform._wmi_query = unavailable_wmi
sys.path.insert(0, sys.argv[1])

from app.core.config import Settings  # noqa: E402
from app.services.profiling import inspect_file  # noqa: E402
from app.services.statistics.automatic import assess  # noqa: E402
from app.services.statistics.engine import calculate  # noqa: E402

FILE_ID = "11111111-1111-4111-8111-111111111111"


def worker(job):
    done = subprocess.run(
        [sys.executable, "-m", "app.services.statistics.worker"],
        input=json.dumps({"limits": {}, **job}).encode(),
        capture_output=True,
        cwd=sys.argv[1],
        check=True,
    )
    return json.loads(done.stdout)


def workbook_runs(item):
    """Relaciones del libro y un descriptivo, en el proceso de cálculo real, por hoja y por vista."""
    from app.services.table_views import table_profile_for
    from app.services.workbook_context import candidate_views

    data = base64.b64decode(item["data"])
    metadata = inspect_file(item["name"], data, "dataset", Settings(_env_file=None))
    metadata["content_sha256"] = hashlib.sha256(data).hexdigest()
    file = {"id": FILE_ID, "original_name": item["name"], "file_type": "xlsx", "metadata": metadata}
    inline = {**file, "data": item["data"]}
    evidence = worker({"operation": "relations", "files": [inline]})["relations"][FILE_ID]
    if not item["calculate"]:
        return {"evidence": evidence, "runs": []}
    book = {**file, "file_role": "dataset", "workbook_structure": {**evidence, "status": "available"}}
    tables = [("sheet", e["sheet"], e["profile"], None) for e in metadata["sheet_profiles"] if e["role"] == "datos"][
        -1:
    ]
    for source in candidate_views(book):
        tables.append((source["kind"], source["view"], table_profile_for(book, source["view"], source), source))
    runs = []
    for kind, sheet, profile, source in tables:
        usable = [c for c in profile["columns"] if not c["possible_identifier"] and c["unique"]]
        usable = [c for c in usable if c["physical_type"] in ("numeric", "text", "boolean")][:6]
        variables = [{"file_id": FILE_ID, "sheet": sheet, "column": c["name"], "role": "description"} for c in usable]
        types = ["continuous" if c["physical_type"] == "numeric" else "nominal" for c in usable]
        plan = {
            "schema_version": 1,
            "title": "Regresión de hojas",
            "objective": "Comparar lecturas",
            "variables": variables,
            "procedure": "descriptive",
            "method": "Estadística descriptiva",
            "justification": "Regresión",
            "requirements": ["Datos sintéticos"],
            "limitations": ["Sin inferencia"],
            "expected_outputs": ["Tablas y gráficos"],
            "methodology_confirmed": True,
        }
        if source:
            plan["data_source"] = source
        specification = {
            "components": [{"source_index": 0, "method": "descriptive", "descriptive_intervals": False}],
            "decisions": [{"variable": v, "statistical_type": t} for v, t in zip(variables, types)],
            "decisions_confirmed": True,
        }
        ids = {"run_id": FILE_ID, "project_id": FILE_ID, "conversation_id": FILE_ID, "proposal_id": FILE_ID}
        job = {**ids, "plan": plan, "specification": specification, "files": [inline]}
        result = worker(job)
        result.get("result", {}).pop("created_at", None)
        result.pop("charts", None)
        runs.append({"kind": kind, "sheet": sheet, "output": result})
    return {"evidence": evidence, "runs": runs}


output = []
for item in json.loads(sys.stdin.buffer.read()):
    try:
        if item["op"] == "profile":
            value = inspect_file(
                item["name"],
                base64.b64decode(item["data"]),
                "dataset",
                Settings(_env_file=None, **item.get("limits", {})),
                item.get("sheet"),
                item.get("header_rows"),
            )
        elif item["op"] == "workbook":
            value = workbook_runs(item)
        elif item["op"] == "assess":
            value = assess(item["job"])
        else:
            value = calculate(item["job"])[0]
        output.append({"value": value})
    except Exception as exc:  # El mensaje forma parte del contrato comparado.
        output.append({"error": [getattr(exc, "status_code", None), str(getattr(exc, "detail", exc))]})
sys.stdout.buffer.write(json.dumps(output, ensure_ascii=True, sort_keys=True, default=str).encode("ascii"))
