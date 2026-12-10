"""Mediciones reproducibles de la capa columnar con datasets sintéticos generados en el momento.

Mide, para cada tamaño, la ingesta (derivar a Parquet + perfil v2) en el proceso hijo real,
«Ver datos» y la exploración sobre el derivado y una ejecución del motor anterior.
Informa tiempo, RSS máximo del hijo y RSS combinado (API + hijo). No usa credenciales,
servicios remotos ni datos de usuarios; los archivos temporales se eliminan al terminar.

Desde backend:
    .venv/Scripts/python scripts/measure_large_datasets.py            # todos los tamaños
    .venv/Scripts/python scripts/measure_large_datasets.py 100k wide  # solo algunos
"""

import asyncio
import json
import os
import random
import sys
import time
from argparse import ArgumentParser
from pathlib import Path
from uuid import uuid4

import psutil

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import Settings  # noqa: E402
from app.services.analysis_worker import kill_process_tree  # noqa: E402
from app.services.columnar import file_sha256, new_workdir, remove_tree  # noqa: E402
from app.services.execution_preparation import LIMIT_NAMES  # noqa: E402
from app.services.ingestion_worker import limits  # noqa: E402

SCENARIOS = {
    "tesis-1700": {"rows": 1_700, "wide": 0},
    "tesis-6300": {"rows": 6_300, "wide": 0},
    "100k": {"rows": 100_000, "wide": 0},
    # 4 columnas usadas: 150 000 filas = 600 000 celdas, el tope de ejecución; 200 000 filas, el
    # máximo por tabla, son 800 000 celdas (por encima del tope; se mide para conocer el margen).
    "150k": {"rows": 150_000, "wide": 0},
    "200k": {"rows": 200_000, "wide": 0},
    "25m": {"rows": 200_000, "wide": 0, "max_size": True},
    "wide": {"rows": 5_000, "wide": 600},
    "300col": {"rows": 5_000, "wide": 298},
    "500col": {"rows": 5_000, "wide": 498},
    "1000col": {"rows": 5_000, "wide": 998},
}
ENV = {"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "MPLBACKEND": "Agg"}


def generate(path, rows, wide, target_bytes=None):
    """CSV sintético determinista; con «wide» genera tantas columnas de medidas enteras."""
    rng = random.Random(20261204)
    with open(path, "w", encoding="utf-8", newline="\n") as output:
        if wide:
            output.write(",".join(["participante", "grupo"] + [f"item_{j:03d}" for j in range(wide)]) + "\n")
            for i in range(rows):
                values = [str(rng.randint(1, 5)) for _ in range(wide)]
                output.write(",".join([f"P{i:07d}", "AB"[i % 2], *values]) + "\n")
            return
        header = "participante,grupo,medida,peso,edad,nota,codigo"
        if target_bytes:
            header += ",detalle"
            width, extra = divmod(target_bytes - len(header) - 1, rows)
        output.write(header + "\n")
        for i in range(rows):
            group = "AB"[i % 2]
            medida = "NA" if i % 1009 == 0 else f"{rng.gauss(50 if group == 'A' else 50.3, 9):.3f}"
            line = (
                f"P{i:07d},{group},{medida},{rng.gauss(70, 12):.2f},{rng.randint(18, 80)},{rng.randint(1, 7)},"
                f"{'007' if i % 5 == 0 else '012'}"
            )
            if target_bytes:
                padding = width + (i < extra) - len(line) - 2
                detail = f"registro sintetico {i:07d} "
                line += "," + (detail * (1 + padding // len(detail)))[:padding]
            output.write(line + "\n")


async def run_child(module, job, timeout):
    """Mismo arranque que run_calculation, con muestreo de RSS cada 20 ms."""
    parent = psutil.Process()
    child = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        module,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        env={**os.environ, **ENV},
    )
    task = asyncio.create_task(child.communicate(json.dumps(job).encode()))
    peak_child, peak_total, start = 0, 0, time.perf_counter()
    try:
        async with asyncio.timeout(timeout):
            while not task.done():
                try:
                    process = psutil.Process(child.pid)
                    rss = process.memory_info().rss + sum(p.memory_info().rss for p in process.children(recursive=True))
                    peak_child = max(peak_child, rss)
                    peak_total = max(peak_total, parent.memory_info().rss + rss)
                except psutil.NoSuchProcess:
                    pass
                await asyncio.wait({task}, timeout=0.02)
            output, _ = await task
    finally:
        if child.returncode is None:
            kill_process_tree(child.pid)
            await child.wait()
    return json.loads(output), time.perf_counter() - start, peak_child, peak_total


def mib(value):
    return round(value / 1048576, 1)


def execution_job(fid, table, rows, columns, wide):
    """Welch (medida por grupo) o descriptivo de 5 ítems en la tabla ancha."""
    measure = "item_000" if wide else "medida"
    used = [measure, "grupo"] if not wide else ["item_000", "item_001", "item_002", "item_003", "item_004"]
    roles = {"grupo": "group"}
    variables = [{"file_id": fid, "sheet": "tabla", "column": c, "role": roles.get(c, "outcome")} for c in used]
    procedure, method = ("descriptive", "descriptive") if wide else ("group_comparison", "welch_t")
    plan = {
        "schema_version": 1,
        "title": "Medición sintética",
        "objective": "Medir la ejecución con columnas usadas",
        "variables": variables,
        "procedure": procedure,
        "method": "Método por confirmar",
        "justification": "Medición de memoria",
        "requirements": ["Datos sintéticos"],
        "limitations": ["Medición local"],
        "expected_outputs": ["Tablas y gráficos"],
    }
    component = {"source_index": 0, "method": method}
    if not wide:
        component["design"] = "independent"
    else:
        component["descriptive_intervals"] = False
    spec = {
        "components": [component],
        "decisions_confirmed": True,
        "decisions": [
            {
                "variable": v,
                "statistical_type": "nominal" if v["role"] == "group" else "continuous",
                "missing_markers": ["NA"],
            }
            for v in variables
        ],
    }
    settings = Settings(_env_file=None, max_execution_cells=50_000_000)
    return {
        "run_id": str(uuid4()),
        "project_id": str(uuid4()),
        "conversation_id": str(uuid4()),
        "proposal_id": str(uuid4()),
        "plan": plan,
        "specification": spec,
        "files": [
            {
                "id": fid,
                "original_name": "sintetico.csv",
                "file_type": "csv",
                "metadata": {"selected_sheet": "tabla"},
                "table": table,
            }
        ],
        "limits": {name: getattr(settings, name) for name in LIMIT_NAMES},
    }


async def measure(name, rows=0, wide=0, max_size=False, csv=None):
    settings = Settings(_env_file=None)
    workdir = new_workdir("statia-medicion-")
    try:
        source = csv or (workdir / "sintetico.csv")
        started = time.perf_counter()
        if csv is None:
            generate(source, rows, wide, settings.max_file_bytes if max_size else None)
        size = source.stat().st_size
        if max_size:
            assert size == settings.max_file_bytes
        if size > settings.max_file_bytes:
            return {"escenario": name, "error": "excede el límite de bytes"}
        generation = time.perf_counter() - started
        source_hash = file_sha256(source)
        try:
            ingestion, seconds, child, combined = await run_child(
                "app.services.ingestion_worker",
                {"name": "sintetico.csv", "path": str(source), "workdir": str(workdir), "limits": limits(settings)},
                min(settings.ingest_timeout_seconds, 180) if wide else settings.ingest_timeout_seconds,
            )
        except TimeoutError:
            return {"escenario": name, "error": "la ingesta superó los 180 s"}
        ingestion_metrics = {
            "escenario": name,
            "plataforma": sys.platform,
            "csv_mib": mib(size),
            "generar_s": round(generation, 1),
            "ingesta_s": round(seconds, 1),
            "ingesta_pico_hijo_mib": mib(child),
            "ingesta_pico_total_mib": mib(combined),
        }
        if "error" in ingestion:
            return {**ingestion_metrics, "error": ingestion["error"] if csv is None else "falló la ingesta"}
        if not ingestion["tables"]:
            original_only = ingestion["metadata"].get("original_only", {})
            if csv is None and original_only.get("code") == "too_wide":
                return {
                    **ingestion_metrics,
                    "filas": rows,
                    "columnas": wide + 2,
                    "aviso": original_only["reason"],
                    "original_intacto": source_hash == file_sha256(source),
                }
            return {
                **ingestion_metrics,
                "error": "no hay tabla para medir",
                **({"fallo_vista_previa": ingestion["preview_failure"]} if "preview_failure" in ingestion else {}),
            }
        table = ingestion["tables"][0]
        profile = ingestion["metadata"]["profile"]
        rows = profile["row_count"]
        sheet = ingestion["metadata"]["selected_sheet"]
        # «Ver datos» corre en un proceso hijo, como en la API: el tiempo incluye su arranque.
        page, preview, preview_peak, _ = await run_child(
            "app.services.table_worker",
            {
                "table": {"path": table["path"]},
                "file_type": "csv",
                "sheet": sheet,
                "offset": max(0, rows - 50),
                "limit": 50,
                "omit": [],
                "limits": limits(settings),
            },
            settings.ingest_timeout_seconds,
        )
        exploration, explore_seconds, explore_child, explore_combined = await run_child(
            "app.services.exploration_worker",
            {
                "table": {"path": table["path"]},
                "file_type": "csv",
                "sheet": sheet,
                "profile": profile,
                "omit": [],
                "limits": limits(settings),
            },
            settings.ingest_timeout_seconds,
        )
        metrics = {
            **ingestion_metrics,
            "filas": rows,
            "columnas": profile["column_count"],
            "parquet_mib": mib(table["bytes"]),
            "perfil_json_kib": round(len(json.dumps(ingestion["metadata"], ensure_ascii=False)) / 1024, 1),
            "ver_datos_ultima_pagina_s": round(preview, 3),
            "ver_datos_filas": len(page["rows"]) if "rows" in page else None,
            "ver_datos_pico_hijo_mib": mib(preview_peak),
            "exploracion_ok": "error" not in exploration,
            "exploracion_s": round(explore_seconds, 3),
            "exploracion_pico_hijo_mib": mib(explore_child),
            "exploracion_pico_total_mib": mib(explore_combined),
        }
        if csv is None:
            job = execution_job(
                str(uuid4()),
                {"path": table["path"], "sha256": file_sha256(source), "bytes": size},
                rows,
                profile["column_count"],
                wide,
            )
            result, run_seconds, run_child_peak, run_combined = await run_child(
                "app.services.statistics.worker", job, 600
            )
            metrics.update(
                ejecucion=result.get("result", {}).get("status", result.get("error")),
                ejecucion_s=round(run_seconds, 1),
                ejecucion_pico_hijo_mib=mib(run_child_peak),
                ejecucion_pico_total_mib=mib(run_combined),
            )
        return metrics
    finally:
        remove_tree(workdir)


async def main(names, files):
    for name in names:
        print(json.dumps(await measure(name, **SCENARIOS[name]), ensure_ascii=False), flush=True)
    for index, path in enumerate(files, 1):
        print(json.dumps(await measure(f"csv-local-{index}", csv=path.resolve()), ensure_ascii=False), flush=True)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("scenarios", nargs="*", metavar="ESCENARIO", help=", ".join(SCENARIOS))
    parser.add_argument(
        "--csv", action="append", type=Path, default=[], help="CSV local para medir sin imprimir registros"
    )
    args = parser.parse_args()
    for name in args.scenarios:
        if name not in SCENARIOS:
            parser.error(f"escenario desconocido: {name}")
    asyncio.run(main(args.scenarios or ([] if args.csv else list(SCENARIOS)), args.csv))
