"""Análisis sobre todas las hojas de un libro, sin «hoja principal».

Libros sintéticos (tests/workbook_fixtures.py) con nombres ficticios. Cubre la causa del 502 visto
con Terra (un plan integral con seis componentes repartidos en dos vistas pareadas), el reintento
con una corrección concreta, el contexto con todas las hojas y su presupuesto, el catálogo y la
ejecución sobre cualquier hoja o vista.
"""

import json
from uuid import uuid4

import pytest
import workbook_fixtures as wf
from fastapi import HTTPException
from openpyxl import Workbook
from test_chat_api import api as api  # noqa: F401 (fixture)
from test_chat_api import attach_dataset, new, reply, turn
from test_excel_relaciones import (
    book_file,
    job_for,
    plan_for,
    run_view,
    structured,
    xlsx_job_file,
)

from app.core.config import Settings
from app.models.chat import AssistantReply, Plan, Turn
from app.services.alternatives import shortlist, tables
from app.services.analysis_context import validate_overview_claims
from app.services.dataset_overview import sheet_overviews
from app.services.gemini import build_context, validate_plan, validate_reply
from app.services.planning_errors import PlanningError
from app.services.reply_contract import (
    ContractViolation,
    contract_failure_detail,
    parse_assistant_reply,
)
from app.services.workbook_context import (
    FULL_SHEETS,
    bind_data_sources,
    candidate_views,
)

SETTINGS = Settings(_env_file=None)
GENERAL = {"project_type": "general"}


def notas():
    data = wf.sections_pre_post()
    return data, structured(book_file(data), data)


def context_for(file, content="", stage="understanding"):
    return build_context(
        GENERAL, {"current_stage": stage}, [], [file], Turn(request_id=uuid4(), content=content), SETTINGS
    )


def paired_view(file, section):
    return next(v for v in candidate_views(file) if v["kind"] == "paired" and v["sheets"][0] == f"{section} Pretest")


def paired_plan(file, source, column="CUADERNO 1"):
    left, right = source["sheets"]
    variables = [
        {"file_id": file["id"], "sheet": source["view"], "column": f"{column} ({left})", "role": "outcome"},
        {"file_id": file["id"], "sheet": source["view"], "column": f"{column} ({right})", "role": "outcome"},
        {"file_id": file["id"], "sheet": source["view"], "column": "NOMBRES Y APELLIDOS", "role": "pair_id"},
    ]
    return plan_for(variables, procedure="paired_comparison", source=source, method="t pareada")


# --- Causa del rechazo y reintento ----------------------------------------------------------------


def terra_like_reply(file, components):
    """Respuesta como la de Terra: un integral con un componente por cuaderno y sección."""
    a, b = paired_view(file, "2°A"), paired_view(file, "2°B")
    steps = []
    for source in (a, b):
        for column in ("CUADERNO 1", "CUADERNO 2", "CUADERNO 3")[: components // 2]:
            steps.append(
                {
                    "procedure": "paired_comparison",
                    "method": "t pareada",
                    "variables": paired_plan(file, source, column)["variables"],
                }
            )
    plan = plan_for([v for s in steps for v in s["variables"]], procedure="integral", method="integral")
    plan.pop("schema_version")
    plan["components"] = steps
    return {"response": "Comparo antes y después en cada sección.", "suggested_stage": "proposal", "proposals": [plan]}


def test_six_components_mark_only_that_plan_with_an_actionable_rule():
    _, file = notas()
    raw = json.dumps(terra_like_reply(file, 6))
    # Antes del arreglo esto era un ValidationError en el proveedor: 502 sin pasar por la corrección.
    parsed = parse_assistant_reply(raw, "planning", validate_plans_separately=True)
    assert parsed.proposals == [] and parsed._invalid_plan_positions == (0,)
    message, rule = parsed._invalid_plan_reasons[0]
    assert rule == "components: máximo 4 elementos"
    assert "una propuesta por sección o vista" in message


def test_two_views_in_one_plan_ask_for_one_proposal_per_view():
    _, file = notas()
    payload = terra_like_reply(file, 4)
    reply_ = parse_assistant_reply(json.dumps(payload), "planning", validate_plans_separately=True)
    with pytest.raises(PlanningError, match="una propuesta por vista"):
        bind_data_sources(reply_, [file])


def test_envelope_violation_reports_rules_without_values():
    raw = json.dumps({"response": "Hola", "suggested_stage": "proposal", "suggested_title": "", "questions": ["x"] * 9})
    with pytest.raises(ContractViolation) as exc:
        parse_assistant_reply(raw, "planning", validate_plans_separately=True)
    assert set(exc.value.rules) == {"suggested_title: texto vacío o demasiado corto", "questions: máximo 8 elementos"}
    detail = contract_failure_detail(("proposals.components: máximo 4 elementos",), "planning")
    assert "hasta cuatro" in detail and "contrato" not in detail and "OpenAI" not in detail


def contract_error(*rules):
    error = HTTPException(
        502,
        "OpenAI devolvió una respuesta que no cumple el contrato de Statia.",
        {"X-Statia-Error": "openai_invalid_response"},
    )
    error.contract_rules = rules
    return error


def planning_ready(client, store, provider):
    path = new(client, store)
    turn(client, path, action="instrument_no")
    attach_dataset(client, path)
    provider.replies = [reply(response="Tienes grupo y nota.")]
    assert turn(client, path, action="files_ready").status_code == 200
    return path


def test_contract_violation_is_retried_with_a_concrete_correction(api):  # noqa: F811
    client, store, provider = api
    path = planning_ready(client, store, provider)
    provider.replies = [
        contract_error("proposals.components: máximo 4 elementos"),
        reply(response="¿Qué variable quieres comparar entre los grupos?", suggested_stage="clarification"),
    ]
    response = turn(client, path, content="Me gustaría comparar antes y después")
    assert response.status_code == 200, response.text
    correction = provider.contexts[-1][1]
    assert "proposals.components: máximo 4 elementos" in correction and "una propuesta por sección" in correction


def test_second_contract_violation_explains_what_could_not_be_planned(api):  # noqa: F811
    client, store, provider = api
    path = planning_ready(client, store, provider)
    provider.replies = [contract_error("proposals.components: máximo 4 elementos")] * 2
    response = turn(client, path, content="Me gustaría comparar antes y después")
    assert response.status_code == 502
    assert response.headers["X-Statia-Validation"] == "internal_contract"
    detail = response.json()["detail"]
    assert detail.startswith("No pude plantear el análisis que pediste") and "contrato" not in detail
    assert len(provider.contexts) == 3


# --- Contexto con todas las hojas -----------------------------------------------------------------


def test_every_data_sheet_is_sent_with_the_same_detail_and_groups():
    _, file = notas()
    item = context_for(file)["files"][0]
    assert "selected_sheet" not in item and "columns" not in item
    assert item["data_sheets"] == ["2°A Pretest", "2°A Postest", "2°B Pretest", "2°B Postest"]
    assert item["same_structure_groups"] == [["2°A Pretest", "2°B Pretest"], ["2°A Postest", "2°B Postest"]]
    sheets = {s["sheet"]: s for s in item["workbook_sheets"]}
    for name in item["data_sheets"]:
        numeric = [c for c in sheets[name]["columns"] if c["name"] == "CUADERNO 1"]
        assert numeric and "min" in numeric[0] and "mean" in numeric[0]
    assert sheets["2°B Pretest"]["same_structure_as"] == "2°A Pretest"
    # El identificador (nombres) nunca viaja con valores.
    encoded = json.dumps(item, ensure_ascii=False)
    assert "Estudiante" not in encoded


def test_budget_keeps_every_sheet_and_compacts_after_the_first_ones():
    book = Workbook()
    for i in range(12):
        wf.sheet(
            book,
            f"Hoja {i}",
            [(f"id_{i}", f"medida_{i}", f"grupo_{i}")] + [(r, r * (i + 1) % 17, "AB"[r % 2]) for r in range(12)],
            first=i == 0,
        )
    data = wf.save(book)
    item = context_for(book_file(data))["files"][0]
    assert len(item["data_sheets"]) == 12 and len(item["workbook_sheets"]) == 12
    compact = [s for s in item["workbook_sheets"] if s.get("detail") == "compact"]
    assert len(compact) == 12 - FULL_SHEETS
    assert all("min" not in c for s in compact for c in s["columns"])


def test_understanding_describes_each_sheet_and_accepts_its_figures():
    _, file = notas()
    overviews = sheet_overviews(file)
    assert [o["sheet"] for o in overviews] == ["2°A Pretest", "2°A Postest", "2°B Pretest", "2°B Postest"]
    context = {"files": [{"sheet_overviews": overviews}]}
    validate_overview_claims("La hoja «2°B Postest» tiene 23 registros y 6 columnas.", context)
    with pytest.raises(ValueError):
        validate_overview_claims("La hoja «2°B Postest» tiene 31 registros.", context)


# --- Validación y ejecución sobre cualquier hoja o vista --------------------------------------------


def test_one_paired_proposal_per_section_validates_and_runs():
    data, file = notas()
    for section in ("2°A", "2°B"):
        source = paired_view(file, section)
        plan = paired_plan(file, source)
        validate_plan(Plan.model_validate(plan), [file], GENERAL)
        decisions = [
            {"variable": v, "statistical_type": "identifier" if v["role"] == "pair_id" else "continuous"}
            for v in plan["variables"]
        ]
        components = [{"source_index": 0, "method": "paired_t", "design": "paired"}]
        result = run_view(job_for([xlsx_job_file(file, data)], plan, components, decisions))
        assert result["status"] == "completed" and result["plan_snapshot"] == plan
        assert result["files"][0]["id"] == file["id"] and result["files"][0]["view"]["kind"] == "paired"


def test_selected_variables_may_cite_one_view_per_section():
    # En vivo: una propuesta por sección cita dos vistas pareadas en selected_variables y se
    # rechazaba como column_reference porque solo se admitía una vista por respuesta.
    _, file = notas()
    plans = [paired_plan(file, paired_view(file, section)) for section in ("2°A", "2°B")]
    reply_ = AssistantReply(
        response="Comparo antes y después en cada sección.",
        suggested_stage="proposal",
        proposals=plans,
        selected_variables=[v for plan in plans for v in plan["variables"]],
    )
    bound = bind_data_sources(reply_, [file])
    validate_reply(bound, [file], GENERAL, check_recommendations=False)


def test_any_sheet_runs_without_being_the_internal_sheet():
    data, file = notas()
    assert file["metadata"]["selected_sheet"] == "2°A Pretest"
    variables = [{"file_id": file["id"], "sheet": "2°B Postest", "column": "Promedio", "role": "outcome"}]
    plan = plan_for(variables)
    validate_plan(Plan.model_validate(plan), [file], GENERAL)
    decisions = [{"variable": variables[0], "statistical_type": "continuous"}]
    components = [{"source_index": 0, "method": "descriptive", "descriptive_intervals": False}]
    result = run_view(job_for([xlsx_job_file(file, data)], plan, components, decisions))
    assert result["status"] == "completed" and result["files"][0]["id"] == file["id"]
    assert result["files"][0]["sheet"] == "2°B Postest"


def test_variables_from_two_sheets_without_view_are_rejected_clearly():
    _, file = notas()
    variables = [
        {"file_id": file["id"], "sheet": "2°A Pretest", "column": "Promedio Pretest", "role": "outcome"},
        {"file_id": file["id"], "sheet": "2°A Postest", "column": "Promedio", "role": "outcome"},
    ]
    plan = Plan.model_validate(plan_for(variables, procedure="paired_comparison", method="t pareada"))
    with pytest.raises(PlanningError, match="«2°A Postest», «2°A Pretest»"):
        validate_plan(plan, [file], GENERAL)


# --- Catálogo de recomendaciones -----------------------------------------------------------------


def test_catalog_offers_descriptives_pairs_and_gain_between_sections():
    _, file = notas()
    context = {"project_mode": "general", "confirmed_variable_types": [], "goal_evidence": []}
    picked = shortlist(file, context, set(), [], False)
    titles = [p.title for p in picked]
    assert "Descripción de la hoja «2°B Postest»" in titles
    paired = [p for p in picked if p.procedure == "paired_comparison"]
    assert {p.data_source.sheets[0] for p in paired[:2]} == {"2°A Pretest", "2°B Pretest"}
    gain = next(p for p in picked if p.procedure == "group_comparison")
    assert gain.title == "Comparar Ganancia entre «2°A Pretest» y «2°B Pretest»"
    assert gain.data_source.kind == "stacked"
    # Enfocar una hoja la pone primero y deja solo las vistas que la contienen.
    focused = {**context, "focus_sheets": [{"file_id": file["id"], "sheet": "2°B Postest"}]}
    ordered = [plan for _, plan in sorted(tables(file, focused), key=lambda item: item[0])]
    assert ordered[0].title == "Descripción de la hoja «2°B Postest»"
    assert all("2°B Postest" in p.data_source.sheets for p in ordered if p.data_source)


# --- Robustez con libros distintos ----------------------------------------------------------------


@pytest.mark.parametrize(
    "builder,data_sheets,view_kinds",
    [
        (wf.sections_pre_post, 4, {"paired", "stacked"}),
        (wf.paired, 2, {"paired", "stacked"}),
        (wf.relational, 2, {"joined"}),
        (wf.independent, 2, set()),
        (wf.with_dictionary, 1, set()),
    ],
)
def test_patterns_get_enough_context_and_a_valid_runnable_plan(builder, data_sheets, view_kinds):
    data = builder()
    file = structured(book_file(data), data)
    item = context_for(file)["files"][0]
    if data_sheets > 1:
        assert len(item["data_sheets"]) == data_sheets
        assert all(s.get("columns") for s in item["workbook_sheets"] if s["sheet"] in item["data_sheets"])
    else:
        # Una hoja de datos y hojas auxiliares: la tabla de siempre; las auxiliares solo como contexto.
        assert item["selected_sheet"] == "Datos" and item["columns"]
        roles = {s["sheet"]: s["role"] for s in item["workbook_structure"]["sheets"]}
        assert roles["Diccionario"] == "auxiliar" and roles["Instrucciones"] == "auxiliar"
    assert {v["kind"] for v in item["workbook_structure"].get("candidate_views", [])} == view_kinds
    context = {"project_mode": "general", "confirmed_variable_types": [], "goal_evidence": []}
    picked = shortlist(file, context, set(), [], False)
    assert picked
    plan = picked[0]
    validate_plan(plan, [file], GENERAL)
    measures = [v for v in plan.variables][:3]
    run_plan = plan.model_copy(update={"variables": measures}).model_dump(mode="json")
    profiles = {e["sheet"]: e.get("profile") for e in file["metadata"]["sheet_profiles"]}
    columns = {c["name"]: c for c in profiles[measures[0].sheet]["columns"]}
    decisions = [
        {
            "variable": v.model_dump(mode="json"),
            "statistical_type": "continuous" if columns[v.column]["statistical_type"] == "quantitative" else "nominal",
        }
        for v in measures
    ]
    components = [{"source_index": 0, "method": "descriptive", "descriptive_intervals": False}]
    result = run_view(job_for([xlsx_job_file(file, data)], run_plan, components, decisions))
    assert result["status"] == "completed"


def test_reply_with_plan_on_any_sheet_is_bound_without_source():
    _, file = notas()
    variables = [{"file_id": file["id"], "sheet": "2°B Pretest", "column": "Ganancia", "role": "outcome"}]
    reply_ = AssistantReply(response="Plan", suggested_stage="proposal", proposals=[plan_for(variables)])
    bound = bind_data_sources(reply_, [file])
    assert bound.proposals[0].data_source is None
    validate_plan(bound.proposals[0], [file], GENERAL)
