"""Libros multihoja: lectura tolerante, roles, evidencia de relaciones y vistas declaradas.

Todos los libros son sintéticos (tests/workbook_fixtures.py) y se generan con openpyxl.
"""

import base64
import copy
import csv
import hashlib
import io
import json
from uuid import uuid4

import pytest
import workbook_fixtures as wf
from openpyxl import load_workbook

from app.core.config import Settings
from app.models.analysis import ExecutionSpec
from app.models.chat import AssistantReply, Plan
from app.services.analysis_context import result_files
from app.services.data_preview import preview_rows
from app.services.gemini import SYSTEM, validate_plan
from app.services.planning_errors import PlanningError
from app.services.profiling import inspect_file
from app.services.result_narration import source_issues
from app.services.statistics.engine import calculate
from app.services.statistics.preparation import load_original
from app.services.statistics.worker import expand_workbooks, with_traces
from app.services.table_views import (
    ViewError,
    materialize,
    trace_text,
    view_profile,
    view_table,
    virtualize_job,
)
from app.services.workbook import select_profile
from app.services.workbook_context import (
    apply_correction,
    bind_data_sources,
    candidate_views,
    check_corrections,
    describe_source,
    provider_structure,
    text_correction,
    validate_data_source,
)
from app.services.workbook_relations import workbook_evidence

SETTINGS = Settings(_env_file=None)
GENERAL = {"project_type": "general"}


def book_file(data, select=None, name="libro.xlsx", header_rows=None):
    metadata = inspect_file(name, data, "dataset", SETTINGS, header_rows=header_rows)
    if select:
        metadata = select_profile(metadata, select)
    metadata["content_sha256"] = hashlib.sha256(data).hexdigest()
    return {
        "id": str(uuid4()),
        "original_name": name,
        "file_type": "xlsx",
        "file_role": "dataset",
        "metadata": metadata,
    }


def structured(file, data, corrections=()):
    evidence = workbook_evidence(file, data, SETTINGS)
    evidence["status"] = "available"
    return {**file, "workbook_structure": evidence, "workbook_corrections": list(corrections)}


def entries(file):
    return {e["sheet"]: e for e in file["metadata"]["sheet_profiles"]}


def raw_rows(data, sheet):
    book = load_workbook(io.BytesIO(data), read_only=True)
    rows = [list(r) for r in book[sheet].iter_rows(values_only=True)]
    book.close()
    return rows[0], rows[1:]


def plan_for(variables, procedure="descriptive", source=None, **extra):
    plan = {
        "schema_version": 1,
        "title": "Análisis sobre la tabla",
        "objective": "Describir " + ", ".join(v["column"] for v in variables),
        "variables": variables,
        "procedure": procedure,
        "method": extra.pop("method", "Estadística descriptiva"),
        "justification": "Objetivo del investigador",
        "requirements": ["Revisar unidades"],
        "limitations": ["Sin inferencia causal"],
        "expected_outputs": ["Tablas y gráficos"],
        "methodology_confirmed": True,
        **extra,
    }
    if source is not None:
        plan["data_source"] = source
    return plan


def job_for(files, plan, components, decisions):
    spec = ExecutionSpec.model_validate(
        {"components": components, "decisions": decisions, "decisions_confirmed": True}
    ).model_dump(mode="json")
    return {
        "run_id": str(uuid4()),
        "project_id": str(uuid4()),
        "conversation_id": str(uuid4()),
        "proposal_id": str(uuid4()),
        "plan": plan,
        "specification": spec,
        "limits": {},
        "files": files,
    }


def xlsx_job_file(file, data):
    return {**file, "data": base64.b64encode(data).decode()}


def csv_job_file(headers, rows):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(headers)
    writer.writerows(rows)
    data = out.getvalue().encode()
    return {
        "id": str(uuid4()),
        "original_name": "unida.csv",
        "file_type": "csv",
        "metadata": {"selected_sheet": "tabla"},
        "data": base64.b64encode(data).decode(),
    }


def run_view(job):
    vjob, inverse = virtualize_job(expand_workbooks(job))
    result, _ = calculate(vjob)
    return with_traces(result, inverse)


def comparable(result):
    """Cifras y tablas sin identificadores de archivo ni hojas, para comparar vista y CSV."""
    return [
        {
            "statistics": c["statistics"],
            "tables": [t["rows"] for t in c["tables"]],
            "sample": {k: v for k, v in c["sample"].items() if k not in ("file_id", "sheet")},
        }
        for c in result["components"]
    ]


# --- Lectura tolerante -------------------------------------------------------------------------


@pytest.mark.parametrize("fixture", [wf.single_sheet, wf.independent, wf.stackable])
def test_valid_first_row_reads_exactly_as_before(fixture):
    data = fixture()
    file = book_file(data)
    for sheet, entry in entries(file).items():
        headers, rows = raw_rows(data, sheet)
        assert entry["layout"]["legacy"] is True and entry["layout"]["header_row"] == 1
        assert [c["name"] for c in entry["profile"]["columns"]] == headers
        assert entry["profile"]["row_count"] == len(rows)
        assert entry["warnings"] == []


def test_messy_sheet_detects_header_names_columns_and_flags_without_removing():
    data = wf.messy()
    file = book_file(data)
    meta = file["metadata"]
    assert meta["selected_sheet"] == "Ventas"  # Única hoja de datos: se selecciona sola, como antes.
    layout = meta["layout"]
    assert layout["header_row"] == 3 and layout["skipped_rows_above"] == 1 and not layout["legacy"]
    names = [c["name"] for c in meta["profile"]["columns"]]
    assert names == ["tienda", "mes", "columna_3", "monto", "monto (2)"]
    assert {r["reason"] for r in layout["renamed_headers"]} == {"empty", "duplicate"}
    # Totales y notas se señalan, no se eliminan: 24 registros + total + nota.
    assert meta["profile"]["row_count"] == 26
    assert layout["total_rows"] and layout["note_rows"]
    assert layout["merged_cells"]["count"] == 1
    text = " ".join(meta["warnings"])
    assert "fila 3" in text and "total" in text.lower() and "columna_3" in text


def test_preview_and_preparation_read_the_same_region_as_the_profile():
    data = wf.messy()
    file = book_file(data)
    names = [c["name"] for c in file["metadata"]["profile"]["columns"]]
    preview = preview_rows(file, data, SETTINGS, 0, 50)
    assert preview["columns"] == names and preview["total_rows"] == 26
    profile, records, _ = load_original(xlsx_job_file(file, data), SETTINGS, set(names))
    assert [c["name"] for c in profile["columns"]] == names
    assert len(records) == 26 and records[0]["tienda"] in {"Lima", "Cusco"}


def test_user_header_row_override_is_respected_and_recorded():
    data = wf.messy()
    file = book_file(data, header_rows={"Ventas": 1})
    entry = entries(file)["Ventas"]
    assert entry["layout"]["header_row"] == 1 and entry["layout"]["override"] is True
    assert file["metadata"]["header_overrides"] == {"Ventas": 1}
    assert "Reporte de ventas 2024" in [c["name"] for c in entry["profile"]["columns"]]


# --- Roles de hoja -------------------------------------------------------------------------------


def test_dictionary_and_instruction_sheets_are_auxiliary_with_reason():
    file = book_file(wf.with_dictionary())
    roles = {sheet: (e["role"], e.get("aux_kind")) for sheet, e in entries(file).items()}
    assert roles["Datos"] == ("datos", None)
    assert roles["Diccionario"] == ("auxiliar", "diccionario")
    assert roles["Instrucciones"][0] == "auxiliar"
    # Las auxiliares no cuentan: la única hoja de datos se elige sola.
    assert file["metadata"]["selected_sheet"] == "Datos" and file["metadata"]["needs_sheet_selection"] is False
    assert all(e["role_reason"] for e in entries(file).values())


def test_auxiliary_sheet_text_never_reaches_provider_context():
    data = wf.with_dictionary()
    file = structured(book_file(data), data)
    shared = json.dumps(provider_structure(file), ensure_ascii=False)
    assert "Diccionario" in shared and "auxiliar" in shared
    assert "Ingreso del hogar" not in shared and "encuesta de hogares" not in shared


# --- Evidencia de relaciones ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "fixture,pattern",
    [
        (wf.independent, "independent"),
        (wf.stackable, "stackable"),
        (wf.relational, "related"),
        (wf.paired, "paired"),
        (wf.low_match, "independent"),
        (wf.single_sheet, "single"),
        (wf.with_dictionary, "single"),
    ],
)
def test_workbook_patterns(fixture, pattern):
    data = fixture()
    assert workbook_evidence(book_file(data), data, SETTINGS)["pattern"] == pattern


def test_relational_evidence_counts_cardinality_and_confidence():
    data = wf.relational()
    evidence = workbook_evidence(book_file(data), data, SETTINGS)
    (relation,) = evidence["relations"]
    assert (relation["left"], relation["right"]) == ("Pacientes", "Mediciones")
    assert relation["keys"] == [{"left": "id_paciente", "right": "id_paciente"}]
    assert relation["cardinality"] == "one_to_many" and relation["confidence"] == "fuerte"
    assert relation["coverage_pct"] == 100 and relation["joined_rows"] == 120
    assert relation["left_rows"] == 40 and relation["right_rows"] == 120


def test_many_to_many_is_weak_and_never_a_candidate_view():
    data = wf.many_to_many()
    file = structured(book_file(data, select="Cursos"), data)
    (relation,) = file["workbook_structure"]["relations"]
    assert relation["cardinality"] == "many_to_many" and relation["confidence"] == "debil"
    assert candidate_views(file) == []


def test_normalized_keys_are_media_and_declared():
    from openpyxl import Workbook

    book = Workbook()
    wf.sheet(book, "Personas", [("codigo", "edad")] + [(f"00{i}", 20 + i) for i in range(1, 31)], first=True)
    wf.sheet(book, "Visitas", [("Codigo", "gasto")] + [(f" {i} ", 5 * i) for i in range(1, 31)])
    data = wf.save(book)
    (relation,) = workbook_evidence(book_file(data), data, SETTINGS)["relations"]
    assert relation["key_match"] == "normalized" and relation["confidence"] == "media"


def test_evidence_contains_only_aggregates():
    data = wf.relational()
    evidence = workbook_evidence(book_file(data), data, SETTINGS)
    text = json.dumps(evidence, ensure_ascii=False)
    assert "PA001" not in text and "PA039" not in text


def test_description_may_cite_structure_figures_but_not_invented_ones():
    # Terra fue rechazado en vivo por citar «100 % de coincidencia», cifra calculada por Python.
    from app.services.analysis_context import validate_overview_claims
    from app.services.dataset_overview import dataset_overview

    data = wf.relational()
    file = structured(book_file(data, select="Mediciones"), data)
    context = {"files": [{"overview": dataset_overview(file), "workbook_structure": provider_structure(file)}]}
    validate_overview_claims("Las hojas coinciden por `id_paciente` con un 100 % de coincidencia.", context)
    with pytest.raises(PlanningError, match="porcentaje"):
        validate_overview_claims("Las hojas coinciden con un 37 % de coincidencia.", context)


def test_relations_beyond_limits_are_declared_as_omitted():
    from openpyxl import Workbook

    from app.services.workbook_relations import MAX_SHEETS

    book = Workbook()
    for i in range(MAX_SHEETS + 2):
        wf.sheet(book, f"H{i}", [(f"v{i}", f"w{i}")] + [(j, j * 2) for j in range(5)], first=i == 0)
    data = wf.save(book)
    evidence = workbook_evidence(book_file(data), data, SETTINGS)
    assert evidence["sheets_omitted"] == [f"H{MAX_SHEETS}", f"H{MAX_SHEETS + 1}"]
    assert "omit" in evidence["summary"].lower() or "no se evalu" in evidence["summary"].lower()


# --- Contexto, correcciones y planes -------------------------------------------------------------


def test_provider_structure_is_shared_by_both_providers():
    from app.services.openai_provider import SYSTEM as TERRA_SYSTEM

    assert SYSTEM in TERRA_SYSTEM and "workbook_structure" in SYSTEM and "candidate_views" in SYSTEM


def test_candidate_view_context_has_columns_and_repeated_measures():
    data = wf.relational()
    file = structured(book_file(data, select="Mediciones"), data)
    context = provider_structure(file)
    assert context["pattern"] == "related"
    (view,) = context["candidate_views"]
    assert view["view"].startswith("[vista] unión:") and view["repeated_measures"] is True
    assert view["default_handling"] == "assume"
    assert {"id_paciente", "sexo", "presion_sistolica"} <= {c["name"] for c in view["columns"]}


def view_plan(file, columns, roles=None):
    (source,) = candidate_views(file)
    variables = [
        {"file_id": file["id"], "sheet": source["view"], "column": c, "role": (roles or {}).get(c, "outcome")}
        for c in columns
    ]
    return source, plan_for(variables)


def test_server_binds_data_source_and_validates_view_plan():
    data = wf.relational()
    file = structured(book_file(data, select="Mediciones"), data)
    source, plan = view_plan(file, ["presion_sistolica"])
    plan.pop("data_source", None)
    # Gemini llegó a proponer joins manuales además de la vista: el servidor los descarta.
    sheet_ref = {"file_id": file["id"], "role": "group"}
    plan["joins"] = [
        {
            "left": {**sheet_ref, "sheet": "Pacientes", "column": "id_paciente"},
            "right": {**sheet_ref, "sheet": "Mediciones", "column": "id_paciente"},
            "justification": "Unión propuesta por el modelo",
            "confirmed_by_user": True,
        }
    ]
    reply = AssistantReply.model_validate({"response": "Propuesta", "suggested_stage": "proposal", "proposals": [plan]})
    bound = bind_data_sources(reply, [file]).proposals[0]
    assert bound.data_source.view == source["view"] and bound.data_source.kind == "joined"
    assert bound.joins == []
    validate_plan(bound, [file], GENERAL)
    assert "Uniré «Pacientes» y «Mediciones» por «id_paciente»" in describe_source(source)
    # Un file_id inventado se señala como tal, no como «dos vistas».
    invented = copy.deepcopy(plan)
    invented["variables"][0]["file_id"] = file["id"][:-4] + "fake"
    reply = AssistantReply.model_validate(
        {"response": "Propuesta", "suggested_stage": "proposal", "proposals": [invented]}
    )
    with pytest.raises(PlanningError, match="no corresponde a ningún archivo"):
        bind_data_sources(reply, [file])


def test_view_and_any_sheet_work_without_internal_sheet():
    data = wf.relational()
    file = structured(book_file(data), data)
    # Libro histórico aún sin hoja interna: cualquier hoja de datos y cualquier vista vigente sirven.
    for key in ("profile", "layout"):
        file["metadata"].pop(key, None)
    file["metadata"].update(selected_sheet=None, needs_sheet_selection=True)
    source, plan = view_plan(file, ["presion_sistolica"])
    plan["data_source"] = source
    validate_plan(Plan.model_validate(plan), [file], GENERAL)
    sheet = plan_for([{"file_id": file["id"], "sheet": "Pacientes", "column": "edad", "role": "outcome"}])
    validate_plan(Plan.model_validate(sheet), [file], GENERAL)


def test_other_data_sheet_is_a_table_once_a_sheet_is_selected():
    data = wf.independent()
    file = book_file(data, select="Inventario")
    plan = Plan.model_validate(
        plan_for([{"file_id": file["id"], "sheet": "Clima", "column": "temperatura", "role": "outcome"}])
    )
    validate_plan(plan, [file], GENERAL)


def test_user_independence_correction_blocks_view_plans():
    data = wf.relational()
    base = book_file(data, select="Mediciones")
    file = structured(base, data)
    source, plan = view_plan(file, ["presion_sistolica"])
    plan["data_source"] = source
    corrected = {**file, "workbook_corrections": [{"sheets": ["Pacientes", "Mediciones"], "decision": "independent"}]}
    assert candidate_views(corrected) == []
    with pytest.raises(PlanningError, match="no se relacionan"):
        validate_data_source(Plan.model_validate(plan), [corrected])
    stage = apply_correction({}, file["id"], corrected["workbook_corrections"][0])
    with pytest.raises(Exception, match="no se relacionan"):
        check_corrections(Plan.model_validate(plan), stage)


def test_source_with_auxiliary_sheet_or_tampered_keys_is_rejected():
    data = wf.relational()
    file = structured(book_file(data, select="Mediciones"), data)
    source, plan = view_plan(file, ["presion_sistolica"])
    tampered = copy.deepcopy(plan)
    tampered["data_source"] = {**source, "keys": [{"left": "sexo", "right": "visita"}]}
    with pytest.raises(PlanningError, match="no coincide"):
        validate_data_source(Plan.model_validate(tampered), [file])
    data = wf.with_dictionary()
    other = structured(book_file(data), data)
    plan["data_source"] = {**source, "file_id": other["id"], "sheets": ["Datos", "Diccionario"]}
    for v in plan["variables"]:
        v["file_id"] = other["id"]
    with pytest.raises(PlanningError, match="no es una hoja de datos"):
        validate_data_source(Plan.model_validate(plan), [other])


def test_historical_plan_dump_has_no_data_source_key():
    plan = Plan.model_validate(
        plan_for([{"file_id": str(uuid4()), "sheet": "tabla", "column": "x", "role": "outcome"}])
    )
    assert "data_source" not in plan.model_dump(mode="json")


def test_chat_corrections_are_recognized_only_when_unambiguous():
    data = wf.relational()
    file = book_file(data, select="Mediciones")
    found, correction = text_correction("Pacientes y Mediciones no se relacionan", [file])
    assert found["id"] == file["id"] and correction["decision"] == "independent"
    _, correction = text_correction("Únelas por id_paciente, por favor.", [file])
    assert correction["decision"] == "join" and correction["keys"] == [{"left": "id_paciente", "right": "id_paciente"}]
    assert text_correction("¿Qué hojas tiene el libro?", [file]) is None
    assert text_correction("Únelas por columna_inexistente.", [file]) is None


# --- Materialización y equivalencia con un CSV ya unido -------------------------------------------


def view_file(file, source):
    return {
        **file,
        "id": str(uuid4()),
        "metadata": {**file["metadata"], "view": source, "table_of": file["id"], "selected_sheet": source["view"]},
    }


def test_joined_view_equals_csv_already_joined():
    data = wf.relational()
    file = structured(book_file(data, select="Mediciones"), data)
    source, plan = view_plan(file, ["presion_sistolica", "sexo"], roles={"sexo": "group"})
    plan["data_source"] = source
    variables = plan["variables"]
    decisions = [
        {"variable": variables[0], "statistical_type": "continuous"},
        {"variable": variables[1], "statistical_type": "nominal"},
    ]
    components = [{"source_index": 0, "method": "descriptive", "descriptive_intervals": False}]
    result = run_view(job_for([xlsx_job_file(file, data)], plan, components, decisions))
    assert result["status"] == "completed" and result["plan_snapshot"] == plan
    (trace,) = [f["view"] for f in result["files"]]
    assert trace["output_rows"] == 120 and trace["unmatched_rows"] == {"Pacientes": 0, "Mediciones": 0}
    assert result["files"][0]["id"] == file["id"]
    # El mismo cálculo sobre un CSV unido a mano con las celdas originales.
    ph, prows = raw_rows(data, "Pacientes")
    mh, mrows = raw_rows(data, "Mediciones")
    sex = {r[0]: r[1] for r in prows}
    rows = [[r[2], sex[r[0]]] for r in mrows]
    other = csv_job_file(["presion_sistolica", "sexo"], rows)
    cvars = [{**v, "file_id": other["id"], "sheet": "tabla"} for v in variables]
    cplan = plan_for(cvars)
    cdecisions = [{**d, "variable": cv} for d, cv in zip(decisions, cvars)]
    expected, _ = calculate(job_for([other], cplan, components, cdecisions))
    assert comparable(result) == comparable(expected)


def test_paired_view_equals_csv_paired_t():
    data = wf.paired()
    file = structured(book_file(data, select="Pre"), data)
    source = next(v for v in candidate_views(file) if v["kind"] == "paired")
    names = {
        "id": "pair_id",
    }
    from app.services.table_views import view_columns

    columns = [name for name, _, _ in view_columns(source, {s: entries(file)[s]["profile"] for s in source["sheets"]})]
    measures = [c for c in columns if c.startswith("puntaje")]
    assert len(measures) == 2
    variables = [
        {"file_id": file["id"], "sheet": source["view"], "column": c, "role": names.get(c, "outcome")}
        for c in [*measures, "id"]
    ]
    plan = plan_for(variables, procedure="paired_comparison", source=source, method="Método por confirmar")
    decisions = [
        {"variable": v, "statistical_type": "identifier" if v["role"] == "pair_id" else "continuous"} for v in variables
    ]
    components = [{"source_index": 0, "method": "paired_t", "design": "paired"}]
    result = run_view(job_for([xlsx_job_file(file, data)], plan, components, decisions))
    assert result["status"] == "completed"
    _, pre = raw_rows(data, "Pre")
    _, post = raw_rows(data, "Post")
    post_by_id = {r[0]: r[1] for r in post}
    other = csv_job_file([*measures, "id"], [[r[1], post_by_id[r[0]], r[0]] for r in pre])
    cvars = [{**v, "file_id": other["id"], "sheet": "tabla"} for v in variables]
    cdecisions = [{**d, "variable": cv} for d, cv in zip(decisions, cvars)]
    expected, _ = calculate(
        job_for(
            [other],
            plan_for(cvars, procedure="paired_comparison", method="Método por confirmar"),
            components,
            cdecisions,
        )
    )
    assert comparable(result) == comparable(expected)


def test_stacked_view_adds_origin_and_keeps_every_row():
    data = wf.stackable()
    file = structured(book_file(data, select="2021"), data)
    (source,) = [v for v in candidate_views(file) if v["kind"] == "stacked"]
    headers, records, trace = materialize(
        view_file(file, source), data, SETTINGS, ["satisfaccion_total", "hoja_origen"]
    )
    assert len(records) == 90 and trace["rows_by_sheet"] == {"2021": 30, "2022": 30, "2023": 30}
    assert {r[1] for r in records} == {"2021", "2022", "2023"}
    assert "apilado" in trace_text(trace) and "90 filas" in trace_text(trace)


def test_origin_column_is_nominal_even_when_sheet_names_look_numeric():
    # Las hojas «2021», «2022», «2023» no deben convertir hoja_origen en una medida cuantitativa.
    data = wf.stackable()
    file = structured(book_file(data, select="2021"), data)
    (source,) = [v for v in candidate_views(file) if v["kind"] == "stacked"]
    profiles = {e["sheet"]: e["profile"] for e in file["metadata"]["sheet_profiles"]}
    approx = view_profile(source, {s: profiles[s] for s in source["sheets"]})
    (origin,) = [c for c in approx["columns"] if c["name"] == "hoja_origen"]
    assert origin["statistical_type"] == "categorical"
    profile, _ = view_table(view_file(file, source), data, SETTINGS, ["satisfaccion_total", "hoja_origen"])
    (origin,) = [c for c in profile["columns"] if c["name"] == "hoja_origen"]
    assert origin["statistical_type"] == "categorical" and origin["physical_type"] == "text"
    assert "mean" not in origin and not origin["possible_identifier"]


def joined_source(file, **changes):
    (source,) = candidate_views(file)
    return {**copy.deepcopy(source), **changes}


def test_prevalidation_blocks_duplicates_many_to_many_and_low_coverage():
    data = wf.relational()
    file = structured(book_file(data, select="Mediciones"), data)
    one_to_one = joined_source(file, cardinality="one_to_one")
    with pytest.raises(ViewError, match="1:1"):
        materialize(view_file(file, one_to_one), data, SETTINGS, ["presion_sistolica"])
    flipped = joined_source(file, cardinality="many_to_one")
    with pytest.raises(ViewError, match="duplicadas"):
        materialize(view_file(file, flipped), data, SETTINGS, ["presion_sistolica"])
    data = wf.many_to_many()
    file = book_file(data, select="Cursos")
    nm = {
        "kind": "joined",
        "file_id": file["id"],
        "view": "[vista] unión: Cursos + Alumnos",
        "sheets": ["Cursos", "Alumnos"],
        "keys": [{"left": "id_grupo", "right": "id_grupo"}],
        "join_type": "inner",
        "cardinality": "one_to_many",
        "key_match": "exact",
        "evidence": {"confidence": "usuario"},
    }
    with pytest.raises(ViewError, match="N:M"):
        materialize(view_file(file, nm), data, SETTINGS, ["nota"])
    data = wf.low_match()
    file = book_file(data, select="Clientes")
    low = {
        **nm,
        "view": "[vista] unión: Clientes + Compras",
        "sheets": ["Clientes", "Compras"],
        "keys": [{"left": "codigo", "right": "codigo"}],
        "cardinality": "one_to_many",
    }
    with pytest.raises(ViewError, match="duplicadas|pareja"):
        materialize(view_file(file, low), data, SETTINGS, ["importe"])


def test_prevalidation_blocks_changed_original_and_missing_column():
    data = wf.relational()
    file = structured(book_file(data, select="Mediciones"), data)
    source = joined_source(file)
    changed = wf.relational(rnd_seed=99)
    with pytest.raises(ViewError, match="cambió"):
        materialize(view_file(file, source), changed, SETTINGS, ["presion_sistolica"])
    with pytest.raises(ViewError, match="ya no existe"):
        materialize(view_file(file, source), data, SETTINGS, ["inexistente"])


def test_cell_limit_blocks_large_views(monkeypatch):
    from app.services import table_views

    data = wf.relational()
    file = structured(book_file(data, select="Mediciones"), data)
    monkeypatch.setattr(table_views, "CELL_LIMIT", 100)
    with pytest.raises(ViewError, match="celdas"):
        materialize(view_file(file, joined_source(file)), data, SETTINGS, ["presion_sistolica", "sexo"])


# --- Trazabilidad y narración -------------------------------------------------------------------


def traced_result():
    data = wf.relational()
    file = structured(book_file(data, select="Mediciones"), data)
    source, plan = view_plan(file, ["presion_sistolica"])
    plan["data_source"] = source
    variables = plan["variables"]
    decisions = [{"variable": variables[0], "statistical_type": "continuous"}]
    components = [{"source_index": 0, "method": "descriptive", "descriptive_intervals": False}]
    return run_view(job_for([xlsx_job_file(file, data)], plan, components, decisions))


def test_result_context_carries_aggregated_view_trace():
    from app.models.analysis import AnalysisResult

    result = AnalysisResult.model_validate(traced_result())
    (entry,) = result_files(result)
    assert entry["view"]["matched_rows"] == {"Pacientes": 40, "Mediciones": 120}
    assert "Pacientes" in entry["view"]["description"] and "id_paciente" in entry["view"]["description"]
    assert "PA001" not in json.dumps(entry, ensure_ascii=False)


def narration_context(result):
    from app.models.analysis import AnalysisResult

    files = result_files(AnalysisResult.model_validate(result))
    return {"analysis_results": [{"files": files, "components": []}], "result_narration": {"first": True}}


def test_narration_must_mention_the_union_and_keep_its_counts():
    context = narration_context(traced_result())
    assert [i.category for i in source_issues("La presión media fue 125 mmHg.", context)] == ["narration_source"]
    good = "Unimos las hojas Pacientes y Mediciones por id_paciente: 120 filas, todas con pareja."
    assert source_issues(good, context) == []
    wrong = "Unimos Pacientes y Mediciones y quedaron 777 filas."
    assert any("777" in i.message for i in source_issues(wrong, context))


def test_narration_counts_never_come_from_identifiers():
    """Un id o un hash con «777» no acredita «777 filas»; los conteos de vista y componentes, sí."""
    context = narration_context(traced_result())
    (result,) = context["analysis_results"]
    uuid = "0a1b2c3d-0777-4abc-8def-0123456789ab"
    result["files"][0].update(id=uuid, sha256="ab" * 29 + "c777de")
    result["date"] = "2026-12-07T03:37:05.777+00:00"
    result["components"] = [{"variables": ["c777d"], "sample": {"n": 118}, "warnings": ["Se excluyeron 2 filas."]}]
    result["component_states"] = [{"completed_run_id": uuid, "blockers": ["Solo hay 5 filas completas."]}]
    text = "Unimos Pacientes y Mediciones y quedaron {} filas."
    assert any("777" in i.message for i in source_issues(text.format(777), context))
    for count in (40, 120, 118, 2, 5):
        assert source_issues(text.format(count), context) == [], count


def test_exports_report_the_data_source():
    from app.services.analysis_exports import report

    result = traced_result()
    result.setdefault("title", "Resultado")
    result.setdefault("created_at", "2026-12-05T00:00:00Z")
    text = report({"summary": "", **result}).decode("utf-8")
    assert "## Fuente de datos" in text and "Pacientes" in text


# --- API: fila de encabezado y correcciones desde el panel ---------------------------------------


@pytest.fixture
def local():
    from fastapi.testclient import TestClient
    from test_analysis_api import ResultsStore
    from test_chat_api import ControlledProvider

    from app.core.auth import Identity, authenticated
    from app.main import create_app

    store, provider = ResultsStore(), ControlledProvider()
    app = create_app(Settings(_env_file=None))
    app.dependency_overrides[authenticated] = lambda: Identity(store.user_id, store)
    app.state.provider = provider
    with TestClient(app) as client:
        yield client, store, provider


def test_header_row_can_be_corrected_until_results_exist(local):
    from test_chat_api import new
    from test_session6 import upload

    client, store, _ = local
    file = upload(client, new(client, store), "ventas.xlsx", wf.messy())
    assert file["metadata"]["layout"]["header_row"] == 3
    url = f"/projects/{store.project_id}/files/{file['id']}/sheets/Ventas/header"
    response = client.put(url, json={"header_row": 1})
    assert response.status_code == 200, response.text
    metadata = response.json()["metadata"]
    assert metadata["header_overrides"] == {"Ventas": 1} and metadata["selected_sheet"] == "Ventas"
    assert metadata["profile"]["columns"][0]["name"] == "Reporte de ventas 2024"
    response = client.put(url, json={"header_row": None})
    assert response.json()["metadata"]["layout"]["header_row"] == 3
    assert client.put(url, json={"header_row": 0}).status_code == 422
    store.data["analysis_runs"].append({"id": str(uuid4()), "project_id": store.project_id})
    assert client.put(url, json={"header_row": 1}).status_code == 409


def test_panel_correction_is_persisted_and_prevails(local):
    from test_chat_api import new, turn
    from test_session6 import upload

    client, store, _ = local
    path = new(client, store)
    file = upload(client, path, "pacientes.xlsx", wf.relational())
    correction = {"file_id": file["id"], "sheets": ["Pacientes", "Mediciones"], "decision": "independent"}
    response = turn(client, path, action="workbook_structure", correction=correction)
    assert response.status_code == 200, response.text
    message = store.data["messages"][-1]
    assert message["role"] == "assistant" and "independientes" in message["content"]
    assert message["metadata"]["workbook_correction"]["decision"] == "independent"
    stage = store.data["conversations"][0]["stage_data"]
    assert stage["workbook_corrections"][file["id"]][0]["decision"] == "independent"
    structure = stage["workbook_structure"][file["id"]]
    assert structure["status"] == "available" and structure["pattern"] == "related"
    bad = {**correction, "sheets": ["Pacientes", "Inexistente"]}
    assert turn(client, path, action="workbook_structure", correction=bad).status_code == 422
