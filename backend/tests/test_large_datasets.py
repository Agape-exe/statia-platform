"""Capa columnar: equivalencia con el backend anterior y datasets mayores que los topes previos.

La referencia es el backend archivado con el análisis de Excel sobre todas las hojas y sin capa
columnar (5be71fe): mismo perfil v2, mismos roles, lectura de hojas y relaciones, mismos mensajes
de error, misma preparación (huellas incluidas) y mismos resultados numéricos.
Los datasets grandes se generan en el momento; nunca se versionan.
"""

import asyncio
import base64
import copy
import csv
import io
import json
import random
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import pytest
import workbook_fixtures as wf
from fastapi import HTTPException
from fastapi.testclient import TestClient
from openpyxl import Workbook
from scipy import stats
from test_chat_api import (
    ControlledProvider,
    MemoryStore,
    attach_dataset,
    new,
    reply,
    turn,
)
from test_provider_rollback import archived_backend, backend_reference_env
from test_statistics import fixture_job, job_for

from app.core.auth import Identity, authenticated
from app.core.config import Settings
from app.main import create_app
from app.services.columnar import new_workdir, remove_tree
from app.services.derivation import size_error
from app.services.derived import derive_original, opened_tables
from app.services.profiling import inspect_file
from app.services.statistics.engine import calculate
from app.services.statistics.preparation import AnalysisError, load_original

BASE = "5be71fe"
HELPER = Path(__file__).parent / "helpers" / "run_archived_backend.py"
FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def previous_backend(tmp_path_factory):
    return archived_backend(tmp_path_factory, BASE)


def run_backend(root, requests):
    process = subprocess.run(
        [sys.executable, str(HELPER), str(root)],
        input=json.dumps(requests, ensure_ascii=True).encode("ascii"),
        env=backend_reference_env(),
        capture_output=True,
        timeout=1200,  # Un proceso de ingesta por perfil y uno lector por tabla.
        check=False,
    )
    assert process.returncode == 0, process.stderr.decode("utf-8", "replace")[-3000:]
    return json.loads(process.stdout)


def edge_csv():
    random.seed(7)
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["id", "codigo", "grupo", "medida", "fecha", " texto ", "constante"])
    rows = []
    for i in range(150):
        rows.append(
            [
                f"{i:03d}",
                "007" if i % 7 == 0 else f"{i % 13:02d}",
                ["A", "B", " C ", "NA", ""][i % 5],
                ["1.5", "2", "NA", "-3.25", " 4 ", "N/A", "1e3", " 5 ", str(random.random())][i % 9],
                f"2024-01-{i % 28 + 1:02d}",
                ["sí", "no", "None", "<NA>", "  ", "x,y", "línea\nnueva"][i % 7],
                "1",
            ]
        )
    rows += rows[:2]
    writer.writerows(rows)
    return output.getvalue().encode("utf-8")


def semicolon_csv():
    lines = ["nombre;nota;grupo"] + [f"{'Ana' if i % 2 else ' Luis'};{i % 11},{i % 3};G{i % 4}" for i in range(60)]
    return ("﻿" + "\r\n".join(lines) + "\r\n").encode("utf-8")


def edge_workbook():
    book = Workbook()
    data = book.active
    data.title = "Datos"
    data.append(["id", "valor", "flag", "fecha", "texto", "formula"])
    for i in range(1, 81):
        data.append(
            [
                i,
                i * 1.5 if i % 9 else None,
                bool(i % 2),
                datetime(2024, 1, 1) + timedelta(days=i),
                [" a ", "b", "NA", "007"][i % 4],
                f"=B{i + 1}*2",
            ]
        )
    wide = book.create_sheet("Ancha")
    wide.append([f"v{j}" for j in range(60)])
    for i in range(10):
        wide.append([i * j for j in range(60)])
    book.create_sheet("Vacía")
    repeated = book.create_sheet("Repetidos")
    repeated.append(["a", "a"])
    repeated.append([1, 2])
    output = io.BytesIO()
    book.save(output)
    return output.getvalue()


def literal_json():
    patterns = [
        '{"id":%d,"big":9007199254740993,"dec":1.00,"ok":true,"t":" x ","n":null}',
        '{"id":%d,"big":1,"dec":2.5e0,"ok":false,"t":"NA"}',
        '{"id":%d,"big":-5,"dec":3,"ok":true,"t":"","extra":"solo"}',
    ]
    return ("[" + ",".join(patterns[i % 3] % i for i in range(45)) + "]").encode("utf-8")


def unusual_workbook():
    """Título, notas, totales, fórmulas, márgenes vacíos y hojas sin tabla, sin valores reales."""
    book = Workbook()
    report = book.active
    report.title = "Informe"
    report.append([None, "Reporte trimestral"])
    report.append([])
    report.append([None, "tienda", "monto", None, "monto", "doble"])
    for i in range(12):
        report.append([None, f"T{i % 3}", 10.5 + i, "x" if i % 2 else None, i, f"=C{i + 4}*2"])
    report.append([None, "Total", 192.0])
    report.append([None, "Fuente: registro interno"])
    report.append([])
    report["J30"] = "  "
    long_cell = book.create_sheet("Celda larga")
    long_cell.append(["Encuesta 2024"])
    for row in (["a", "b"], ["x" * 2001, 1], ["y", 2], ["Total", 3]):
        long_cell.append(row)
    quote = book.create_sheet("Cita")
    quote.append(["Texto suelto de una cita sin tabla de datos asociada"])
    late = book.create_sheet("Fechas")
    late.append(["Periodo", None, None])
    late.append(["fecha", "activo", "valor"])
    for i in range(8):
        late.append([datetime(2024, 3, 1) + timedelta(days=i), bool(i % 2), None if i == 3 else i / 4])
    late.append([None, None, None])
    return wf.save(book)


WORKBOOKS = {
    name: getattr(wf, name)()
    for name in (
        "independent",
        "stackable",
        "relational",
        "paired",
        "sections_pre_post",
        "with_dictionary",
        "messy",
        "low_match",
        "many_to_many",
        "single_sheet",
    )
}
PROFILE_CASES = [
    ("titanic.csv", (FIXTURES / "titanic.csv").read_bytes(), None),
    ("penguins.csv", (FIXTURES / "penguins.csv").read_bytes(), None),
    ("regresion_sesion6.csv", (FIXTURES / "regresion_sesion6.csv").read_bytes(), None),
    ("bordes.csv", edge_csv(), None),
    ("libro.xlsx", edge_workbook(), None),
    ("libro.xlsx", edge_workbook(), "Datos"),
    ("libro.xlsx", edge_workbook(), "Ancha"),
    ("libro.xlsx", edge_workbook(), "Repetidos"),
    ("literales.json", literal_json(), None),
    ("vacio.csv", b"", None),
    ("solo_encabezado.csv", b"a,b\n", None),
    ("no_finito.json", b'[{"a":NaN}]', None),
    ("raro.xlsx", unusual_workbook(), None),
    ("raro.xlsx", unusual_workbook(), "Informe"),
    *((f"{name}.xlsx", data, None) for name, data in WORKBOOKS.items()),
]
# La lectura tolerante cambia a propósito estos casos: antes se rechazaban o la coma decimal quedaba como texto.
TOLERANT_CASES = {
    "punto_y_coma.csv": (semicolon_csv(), None),
    "irregular.csv": (b"a,b\n1,2\n3\n", "Hay filas con un número de celdas diferente al encabezado."),
    "repetidos.csv": (b"a,a\n1,2\n", "Las columnas deben tener nombres únicos, no vacíos y de hasta 240 caracteres."),
    "latin1.csv": (
        "nota,ciudad\n1,Bogot\xe1\n".encode("latin-1"),
        "No se pudo leer la codificación. Guarda el archivo como UTF-8 o UTF-8 con BOM.",
    ),
    "anidado.json": (b'[{"a":{"b":1}}]', "El JSON debe contener valores escalares, sin objetos ni arrays anidados."),
    "objeto.json": (b'{"a":1}', "El JSON debe ser un array no vacío de objetos tabulares."),
}
HEADER_CASES = [
    ("messy.xlsx", WORKBOOKS["messy"], {"Ventas": 1}),
    ("messy.xlsx", WORKBOOKS["messy"], {"Ventas": 2}),
    ("messy.xlsx", WORKBOOKS["messy"], {"Ventas": 60}),
    ("raro.xlsx", unusual_workbook(), {"Informe": 3, "Fechas": 1}),
]


def test_profiles_and_errors_match_previous_backend(previous_backend):
    # Mismos límites en ambos lados: los mensajes citan el valor configurado (antes 120 columnas).
    limits = {"max_columns": 120, "max_rows": 20000}
    requests = [
        {
            "op": "profile",
            "name": name,
            "data": base64.b64encode(data).decode("ascii"),
            "sheet": sheet,
            "limits": limits,
        }
        for name, data, sheet in PROFILE_CASES
    ]
    requests += [
        {"op": "profile", "name": name, "data": base64.b64encode(data).decode("ascii"), "header_rows": rows}
        | {"limits": limits}
        for name, data, rows in HEADER_CASES
    ]
    before = run_backend(previous_backend, requests)
    after = run_backend(Path(__file__).resolve().parents[1], requests)
    for (name, _, variant), old, current in zip(PROFILE_CASES + HEADER_CASES, before, after):
        assert current == old, f"{name} / {variant}"
    assert sum("value" in item for item in after) >= 9


def test_tolerant_reading_changes_only_what_was_rejected(previous_backend):
    """Lo que antes se rechazaba ahora se lee y se declara; lo demás del perfil no cambia."""
    requests = [
        {
            "op": "profile",
            "name": name,
            "data": base64.b64encode(data).decode("ascii"),
            "sheet": None,
            "limits": {"max_columns": 120, "max_rows": 20000},
        }
        for name, (data, _) in TOLERANT_CASES.items()
    ]
    before = run_backend(previous_backend, requests)
    after = run_backend(Path(__file__).resolve().parents[1], requests)
    for (name, (_, error)), old, current in zip(TOLERANT_CASES.items(), before, after):
        value = current["value"]
        assert value["layout"] and len(value["warnings"]) > len((old.get("value") or {}).get("warnings", [1])), name
        if error:
            assert old["error"][1] == error, name
            continue
        # Coma decimal: «nota» pasa a ser numérica; las demás columnas quedan exactamente igual.
        columns = {c["name"]: c for c in value["profile"]["columns"]}
        previous = {c["name"]: c for c in old["value"]["profile"]["columns"]}
        assert columns["nota"]["physical_type"] == "numeric" and previous["nota"]["physical_type"] == "text"
        assert {k: v for k, v in columns.items() if k != "nota"} == {k: v for k, v in previous.items() if k != "nota"}
        assert value["layout"]["decimal_comma"] == ["nota"] and value["layout"]["delimiter"] == ";"


def native_job(extension):
    records = [
        {"cantidad": n, "estrato": group} for n, group in [(1, "A"), (2, "A"), (3, "A"), (2, "B"), (4, "B"), (6, "B")]
    ]
    job = job_for()
    if extension == "json":
        records.append({"cantidad": -999.0, "estrato": "A"})
        job["specification"]["decisions"][0]["missing_markers"] = ["-999"]
        data = json.dumps(records).encode()
    else:
        book = Workbook()
        book.active.title = "No usar"
        sheet = book.create_sheet("Mediciones")
        sheet.append(["cantidad", "estrato"])
        for row in records:
            sheet.append([row["cantidad"], row["estrato"]])
        output = io.BytesIO()
        book.save(output)
        data = output.getvalue()
        job["files"][0]["metadata"]["selected_sheet"] = "Mediciones"
        for variable in job["plan"]["variables"]:
            variable["sheet"] = "Mediciones"
        for decision in job["specification"]["decisions"]:
            decision["variable"]["sheet"] = "Mediciones"
    job["files"][0].update(
        file_type=extension, original_name=f"mediciones.{extension}", data=base64.b64encode(data).decode()
    )
    return job


def filtered_job():
    job = fixture_job(
        "penguins.csv",
        [("body_mass_g", "outcome", "continuous"), ("sex", "group", "nominal"), ("species", "description", "nominal")],
        "group_comparison",
        "welch_t",
    )
    selection = {"variable": job["plan"]["variables"][2], "values": ["Adelie"]}
    job["plan"]["comparison"] = {
        "design": "independent",
        "groups": ["female", "male"],
        "filters": [selection],
        "strata": None,
        "independence": "Pendiente de verificar con el diseño",
        "valid_observations": "Casos completos por contraste",
        "missing_data": "Ausencias confirmadas en variables utilizadas",
        "outliers": "Conservar atípicos",
        "normality": "Revisar distribución y tamaño muestral",
        "variance_assumption": "unequal_allowed",
        "effect_size": {
            "name": "hedges_g",
            "standardizer": "pooled_sd",
            "definition": "g=J(n1+n2−2)*(media1−media2)/SD combinada",
            "correction": "J gamma exacto con n1+n2−2",
            "confidence_interval": "IC t de diferencia; IC g no implementado",
        },
        "purpose": "exploratory",
        "multiplicity": "none",
        "multiplicity_reason": "Un contraste preespecificado",
    }
    job["specification"]["filters"] = [selection]
    job["specification"]["components"][0]["group_values"] = ["female", "male"]
    return job


def statistical_jobs():
    return [
        job_for(),
        job_for(procedure="descriptive", methods=["descriptive"]),
        job_for(procedure="correlation", methods=["pearson"]),
        fixture_job(
            "penguins.csv",
            [("bill_length_mm", "outcome", "continuous"), ("flipper_length_mm", "predictor", "continuous")],
            "correlation",
            "pearson",
        ),
        filtered_job(),
        fixture_job(
            "titanic.csv",
            [("fare", "outcome", "continuous"), ("pclass", "group", "nominal")],
            "group_comparison",
            "welch_anova",
        ),
        fixture_job(
            "titanic.csv",
            [("age", "description", "continuous"), ("sex", "description", "nominal")],
            "descriptive",
            "descriptive",
        ),
        native_job("json"),
        native_job("xlsx"),
    ]


def test_preparation_and_results_match_previous_backend(previous_backend):
    jobs = statistical_jobs()
    requests = [{"op": "calculate", "job": job} for job in jobs]
    requests += [{"op": "assess", "job": {**job, "direct": True}} for job in jobs]
    before = run_backend(previous_backend, requests)
    after = run_backend(Path(__file__).resolve().parents[1], requests)
    assert all("value" in item for item in after), [item.get("error") for item in after]
    for index, (old, current) in enumerate(zip(before, after)):
        # Solo la marca de creación del resultado puede diferir; huellas y números, nunca.
        old["value"].pop("created_at", None)
        current["value"].pop("created_at", None)
        assert current == old, requests[index]["op"] + f" #{index % len(jobs)}"


def test_sheets_relations_and_views_match_previous_backend(previous_backend):
    """Evidencia entre hojas y cálculo sobre cada hoja y vista: idénticos a la lectura sin derivado."""
    requests = [
        {"op": "workbook", "name": f"{name}.xlsx", "data": base64.b64encode(data).decode("ascii")}
        # Evidencia de todos los libros; cálculo en la última hoja de datos y las vistas de cinco.
        | {"calculate": name in ("stackable", "relational", "paired", "messy", "raro")}
        for name, data in [*WORKBOOKS.items(), ("raro", unusual_workbook())]
    ]
    before = run_backend(previous_backend, requests)
    after = run_backend(Path(__file__).resolve().parents[1], requests)
    kinds = set()
    for request, old, current in zip(requests, before, after):
        assert "value" in current, (request["name"], current)
        assert current == old, request["name"]
        kinds |= {run["kind"] for run in current["value"]["runs"] if run["output"].get("result")}
    assert kinds == {"sheet", "stacked", "joined", "paired"}


def large_csv(rows):
    random.seed(11)
    lines = ["participante,grupo,medida,codigo,nota"]
    for i in range(rows):
        group = "A" if i % 2 else "B"
        value = "NA" if i % 997 == 0 else f"{random.gauss(10 if group == 'A' else 10.4, 2):.6f}"
        lines.append(f"P{i:06d},{group},{value},{'007' if i % 5 == 0 else '12'},{i % 7}")
    return ("\n".join(lines) + "\n").encode("utf-8")


@pytest.fixture
def large_api():
    settings = Settings(_env_file=None)
    app = create_app(settings)
    store, provider = MemoryStore(), ControlledProvider()
    app.dependency_overrides[authenticated] = lambda: Identity(store.user_id, store)
    app.state.provider = provider
    with TestClient(app) as client:
        yield client, store, provider, app


def upload(client, path, name, data):
    return client.post(path + "/files", files={"file": (name, data, "text/csv")}, data={"file_role": "dataset"})


def test_large_csv_beyond_previous_caps_profiles_pages_and_executes(large_api):
    client, store, _, app = large_api
    data = large_csv(60_000)  # 3 veces el tope anterior de 20 000 filas.
    path = new(client, store)
    assert turn(client, path, action="instrument_no").status_code == 200
    response = upload(client, path, "grande.csv", data)
    assert response.status_code == 201, response.text
    file = response.json()
    assert file["metadata"]["ingestion"]["status"] == "listo"
    assert file["metadata"]["profile"]["row_count"] == 60_000
    derived = file["metadata"]["derived"]["tables"][0]
    assert derived["rows"] == 60_000 and derived["columns"] == 5
    assert derived["path"] in store.objects and store.originals[file["storage_path"]] == data
    base = f"/projects/{store.project_id}/files/{file['id']}"
    page = client.get(base + "/rows", params={"offset": 59_990, "limit": 20}).json()
    assert page["total_rows"] == 60_000 and len(page["rows"]) == 10 and not page["has_more"]
    first = client.get(base + "/rows", params={"offset": 0, "limit": 1}).json()["rows"][0]
    assert first == ["P000000", "B", "NA", "007", "0"]  # NA y ceros iniciales intactos.

    stored = store.data["project_files"][0]
    job = job_for(data, "group_comparison", ["welch_t"])
    fid = job["files"][0]["id"]
    for item in job["plan"]["variables"] + [d["variable"] for d in job["specification"]["decisions"]]:
        item["file_id"] = fid
    job["plan"]["variables"][0]["column"] = "medida"
    job["plan"]["variables"][1]["column"] = "grupo"
    job["specification"]["decisions"][0]["missing_markers"] = ["NA"]
    for decision, variable in zip(job["specification"]["decisions"], job["plan"]["variables"]):
        decision["variable"] = variable

    async def through_derived():
        async with opened_tables(store, app.state.settings) as open_table:
            table = await open_table(stored, "tabla")
            current = copy.deepcopy(job)
            current["files"][0] = {
                **{k: stored[k] for k in ("original_name", "file_type", "metadata")},
                "id": fid,
                "table": table,
            }
            return calculate(current)[0]

    result = asyncio.run(through_derived())
    legacy = calculate(job)[0]  # Mismo original en línea, derivado efímero.
    assert result["components"] == legacy["components"]
    assert result["files"][0]["sha256"] == legacy["files"][0]["sha256"] == stored["metadata"]["content_sha256"]
    rows = list(csv.DictReader(io.StringIO(data.decode())))
    groups = [[float(r["medida"]) for r in rows if r["grupo"] == g and r["medida"] != "NA"] for g in ("A", "B")]
    reference = stats.ttest_ind(*groups, equal_var=False)
    statistics = result["components"][0]["statistics"]
    assert statistics["t"] == pytest.approx(reference.statistic, rel=1e-10)
    assert statistics["df"] == pytest.approx(reference.df, rel=1e-10)


def test_used_cells_cap_replaces_whole_file_cap():
    job = job_for(large_csv(3000), "group_comparison", ["welch_t"])
    job["plan"]["variables"][0]["column"] = "medida"
    job["plan"]["variables"][1]["column"] = "grupo"
    for decision, variable in zip(job["specification"]["decisions"], job["plan"]["variables"]):
        decision["variable"] = variable
        decision["missing_markers"] = ["NA"]
    job["limits"] = {"max_execution_cells": 5000}
    with pytest.raises(AnalysisError, match="carga como máximo"):
        calculate(job)
    # Columnas usadas más participante y codigo (identificadores para la evidencia de unidades).
    job["limits"] = {"max_execution_cells": 12_000}
    assert calculate(job)[0]["status"] == "completed"


def test_wide_table_keeps_full_profile_and_trims_provider_context(large_api):
    client, store, provider, app = large_api
    width = 600
    lines = [",".join(f"variable_{j:03d}" for j in range(width))]
    lines += [",".join(str((i * j) % 17) for j in range(width)) for i in range(40)]
    data = ("\n".join(lines) + "\n").encode()
    path = new(client, store)
    assert turn(client, path, action="instrument_no").status_code == 200
    response = upload(client, path, "ancha.csv", data)
    assert response.status_code == 201, response.text
    profile = client.get(f"/projects/{store.project_id}/files/{response.json()['id']}/profile").json()["profile"]
    assert profile["column_count"] == width and len(profile["columns"]) == width
    provider.replies.append(reply(questions=["¿Qué variables te interesan?"]))
    assert turn(client, path, action="files_ready").status_code == 200
    context = provider.contexts[-1][0]
    item = next(f for f in context["files"] if f["role"] == "dataset")
    assert item["columns_reduced"] is True
    assert len(item["columns"]) + item.get("columns_omitted", 0) == width
    limit = app.state.settings.gemini_context_chars - min(4000, app.state.settings.gemini_context_chars // 5)
    assert len(json.dumps(context, ensure_ascii=False)) <= limit
    # La columna citada por el usuario se prioriza al recortar.
    provider.replies.append(reply())
    assert turn(client, path, content="Me interesa variable_599").status_code == 200
    names = [c["name"] for f in provider.contexts[-1][0]["files"] for c in f.get("columns", [])]
    assert "variable_599" in names


def wait_ingestion(client, base, timeout=90):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        state = client.get(base + "/ingestion").json()
        if state["status"] in ("listo", "fallido"):
            return state
        time.sleep(0.2)
    raise AssertionError("La ingesta no terminó a tiempo.")


def test_background_ingestion_gates_comprehension_and_reports_progress():
    settings = Settings(_env_file=None, ingest_wait_seconds=0)
    app = create_app(settings)
    store, provider = MemoryStore(), ControlledProvider()
    app.dependency_overrides[authenticated] = lambda: Identity(store.user_id, store)
    app.state.provider = provider
    with TestClient(app) as client:
        path = new(client, store)
        assert turn(client, path, action="instrument_no").status_code == 200
        response = upload(client, path, "fondo.csv", large_csv(20_000))
        assert response.status_code == 201
        file = response.json()
        assert file["metadata"]["ingestion"]["status"] in ("pendiente", "procesando")
        assert "profile" not in file["metadata"]
        base = f"/projects/{store.project_id}/files/{file['id']}"
        blocked = turn(client, path, action="files_ready")
        if blocked.status_code == 409:
            assert "Todavía se está procesando «fondo.csv»" in blocked.json()["detail"]
        assert client.get(base + "/rows").status_code in (200, 409)
        state = wait_ingestion(client, base)
        assert state["status"] == "listo" and state["progress"] == 1 and state["error"] is None
        listed = client.get(f"/projects/{store.project_id}/files").json()
        assert listed[0]["metadata"]["ingestion"]["status"] == "listo"
        provider.replies.append(reply(questions=["¿Continuamos?"]))
        assert turn(client, path, action="files_ready").status_code == 200


def test_interrupted_ingestion_is_shown_as_failed_and_retried(large_api, monkeypatch):
    client, store, _, _ = large_api
    path = new(client, store)
    assert turn(client, path, action="instrument_no").status_code == 200
    file = upload(client, path, "interrumpido.csv", large_csv(500)).json()
    base = f"/projects/{store.project_id}/files/{file['id']}"
    record = store.data["project_files"][0]
    for table in record["metadata"]["derived"]["tables"]:
        store.objects[table["path"]] = b"derivado de un intento interrumpido"
    original = store.objects[record["storage_path"]]
    record["metadata"] = {
        "file_type": "csv",
        "content_sha256": record["metadata"]["content_sha256"],
        "ingestion": {
            **record["metadata"]["ingestion"],
            "status": "procesando",
            "updated_at": "2026-01-01T00:00:00+00:00",
        },
    }
    state = client.get(base + "/ingestion").json()
    assert state["status"] == "fallido" and state["retryable"] and "Reintentar" in state["error"]
    assert turn(client, path, action="files_ready").status_code != 409  # Interrumpido no bloquea para siempre.
    upload_file = store.upload_file

    async def reject_duplicate(path, source, mime, **kwargs):
        if path in store.objects:
            raise HTTPException(409, "Ya existe este objeto en Storage.")
        await upload_file(path, source, mime, **kwargs)

    monkeypatch.setattr(store, "upload_file", reject_duplicate)
    retried = client.post(base + "/ingestion")
    assert retried.status_code == 200, retried.text
    assert retried.json()["metadata"]["ingestion"]["status"] == "listo"
    assert retried.json()["metadata"]["ingestion"]["attempts"] == 2
    derived = retried.json()["metadata"]["derived"]["tables"][0]["path"]
    assert store.objects[derived].startswith(b"PAR1")
    assert store.objects[record["storage_path"]] == original
    assert client.post(base + "/ingestion").status_code == 409


def test_api_process_never_loads_duckdb_nor_the_statistical_engine():
    # En Linux DuckDB retiene ~40-60 MiB por proceso y SciPy ~70: la API no debe cargarlos nunca.
    code = "import sys, app.main; print({'duckdb', 'numpy', 'scipy', 'matplotlib'} & set(sys.modules))"
    output = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert output.stdout.strip() == "set()"


def test_historical_file_without_derived_pages_and_loads_columns(large_api, monkeypatch):
    client, store, _, app = large_api
    data = (FIXTURES / "penguins.csv").read_bytes()
    metadata = inspect_file("penguins.csv", data, "dataset", Settings(_env_file=None))
    storage = f"{store.user_id}/{store.project_id}/historico/penguins.csv"
    store.objects[storage] = data
    record = (
        asyncio.run(
            store.insert(
                "project_files",
                {
                    "project_id": store.project_id,
                    "original_name": "penguins.csv",
                    "file_type": "csv",
                    "file_role": "dataset",
                    "file_size": len(data),
                    "storage_path": storage,
                    "metadata": metadata,
                },
            )
        )
    )[0]
    base = f"/projects/{store.project_id}/files/{record['id']}"
    import duckdb

    def forbidden(*args, **kwargs):
        raise AssertionError("El proceso de la API no debe abrir DuckDB.")

    with monkeypatch.context() as patch:
        patch.setattr(duckdb, "connect", forbidden)  # «Ver datos» deriva y pagina en un hijo.
        page = client.get(base + "/rows", params={"offset": 340, "limit": 10}).json()
    assert page["total_rows"] == 344 and len(page["rows"]) == 4
    assert client.get(base + "/ingestion").json()["status"] == "listo"

    async def load():
        async with opened_tables(store, app.state.settings) as open_table:
            table = await open_table(record, "tabla")
            # Histórico: la API solo descarga el original; el hijo deriva en su propio directorio.
            assert "path" not in table and Path(table["original"]).exists()
            loaded = load_original({**record, "table": table}, app.state.settings, {"body_mass_g"})
        assert not Path(table["original"]).exists()  # Temporales eliminados al salir.
        return loaded

    profile, records, source = asyncio.run(load())
    assert source["bytes"] == len(data) and profile["row_count"] == 344
    assert {"body_mass_g"} <= set(records[0]) and "island" not in records[0]


def test_header_correction_replaces_the_stored_parquet_outside_the_api_process(large_api, monkeypatch):
    """Otra fila de encabezado es otra tabla: «Ver datos» y el cálculo nunca leen el Parquet anterior."""
    import duckdb

    client, store, _, app = large_api
    path = new(client, store)
    assert turn(client, path, action="instrument_no").status_code == 200

    def forbidden(*args, **kwargs):
        raise AssertionError("El proceso de la API no debe abrir DuckDB.")

    def entries(metadata):
        return {t["sheet"]: t for t in metadata["derived"]["tables"]}

    with monkeypatch.context() as patch:
        patch.setattr(duckdb, "connect", forbidden)
        response = upload(client, path, "raro.xlsx", unusual_workbook())
        assert response.status_code == 201, response.text
        file = response.json()
        base = f"/projects/{store.project_id}/files/{file['id']}"
        before = entries(file["metadata"])
        rows = client.get(base + "/rows", params={"sheet": "Fechas"}).json()
        assert rows["columns"] == ["fecha", "activo", "valor"] and rows["total_rows"] == 8
        corrected = client.put(base + "/sheets/Fechas/header", json={"header_row": 1})
        assert corrected.status_code == 200, corrected.text
        after = entries(corrected.json()["metadata"])
        rows = client.get(base + "/rows", params={"sheet": "Fechas"}).json()
    assert rows["columns"][0] == "Periodo" and rows["total_rows"] == 9
    assert before["Fechas"]["path"] not in store.objects and after["Fechas"]["path"] in store.objects
    assert after["Fechas"]["header_row"] == 1 and before["Informe"] == after["Informe"]
    assert store.originals[file["storage_path"]] == store.objects[file["storage_path"]]

    # Un derivado de otra lectura (por ejemplo, si no se pudo sustituir) se ignora: manda el original.
    stale = copy.deepcopy(store.data["project_files"][0])
    stale["metadata"]["header_overrides"] = {}

    async def opened():
        async with opened_tables(store, app.state.settings) as open_table:
            return await open_table(stale, "Fechas"), await open_table(stale, "Informe")

    ignored, valid = asyncio.run(opened())
    assert "original" in ignored and "path" not in ignored and "path" in valid


def test_upload_above_limit_is_rejected_before_reading_with_plain_message():
    settings = Settings(_env_file=None, max_file_bytes=4096)
    app = create_app(settings)
    store = MemoryStore()
    app.dependency_overrides[authenticated] = lambda: Identity(store.user_id, store)
    app.state.provider = ControlledProvider()
    with TestClient(app) as client:
        path = new(client, store)
        assert turn(client, path, action="instrument_no").status_code == 200
        response = upload(client, path, "pesado.csv", b"a,b\n" + b"1,2\n" * 2000)
        assert response.status_code == 413
        assert "el máximo es de 0.00390625 MB por archivo" in response.json()["detail"]
        assert not store.objects and not store.data["project_files"]
        assert attach_dataset(client, path)


def test_default_limits_are_prudent_and_explained_in_plain_language():
    settings = Settings(_env_file=None)
    assert (settings.max_file_bytes, settings.max_rows) == (25 * 1024 * 1024, 200_000)
    assert settings.max_execution_cells == 600_000 and settings.max_json_bytes == 10 * 1024 * 1024
    assert "el máximo es de 25 MB por archivo" in size_error(settings).detail
    table = b"a\n" + b"1\n" * 200_000
    assert inspect_file("justo.csv", table, "dataset", settings)["profile"]["row_count"] == 200_000
    with pytest.raises(HTTPException, match="el máximo es de 200 000 filas por tabla"):
        inspect_file("excede.csv", table + b"1\n", "dataset", settings)


def test_ephemeral_derivation_never_modifies_the_original(tmp_path):
    data = edge_workbook()
    original = tmp_path / "libro.xlsx"
    original.write_bytes(data)
    workdir = new_workdir()
    try:
        table = derive_original("xlsx", original, Settings(_env_file=None), workdir, "Datos")
        assert table["rows"] == 80 and Path(table["path"]).is_relative_to(workdir)
    finally:
        remove_tree(workdir)
    assert original.read_bytes() == data


def test_bucket_without_parquet_keeps_the_file_usable_through_its_original(large_api):
    client, store, _, _ = large_api
    original_upload = store.upload_file

    async def reject_parquet(path, source, mime, **kwargs):
        if mime == "application/vnd.apache.parquet":
            raise HTTPException(502, "Supabase Storage no admite el tipo.", headers={"X-Statia-Error": "storage_mime"})
        await original_upload(path, source, mime, **kwargs)

    store.upload_file = reject_parquet
    path = new(client, store)
    assert turn(client, path, action="instrument_no").status_code == 200
    response = upload(client, path, "sin_migracion.csv", large_csv(300))
    assert response.status_code == 201, response.text
    metadata = response.json()["metadata"]
    assert metadata["ingestion"]["status"] == "listo" and "202612040011" in metadata["ingestion"]["warning"]
    assert "derived" not in metadata and metadata["profile"]["row_count"] == 300
    assert list(store.objects) == [response.json()["storage_path"]]
    base = f"/projects/{store.project_id}/files/{response.json()['id']}"
    assert client.get(base + "/rows", params={"offset": 290}).json()["total_rows"] == 300
    assert "202612040011" in client.get(base + "/ingestion").json()["warning"]
