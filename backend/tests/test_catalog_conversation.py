"""Recorrido HTTP con almacenamiento en memoria y ejecución Python real."""

from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from test_analysis_api import Identity, ResultsStore, authenticated, create_app
from test_chat_api import ControlledProvider, new, reply, turn

from app.core.config import Settings
from app.models.chat import Plan
from app.services.alternatives import signature
from app.services.gemini import validate_plan
from app.services.planning_errors import PlanningError

OPEN = "Aún no sé qué análisis debería realizar, recomiéndame algunos"
MORE = "¿Puedes darme más opciones?"
GLOBAL = "Hagamos un análisis descriptivo global"
SYNTHETIC = (
    "nivel,grupo,zona,nota,coste\n"
    + "".join(f"{i % 3},{i % 2},{(i // 3) % 2},{i / 7},{i * 2 + i % 5}\n" for i in range(90))
).encode()


def reused(client, store, raw):
    old = new(client, store)
    assert turn(client, old, action="instrument_no").is_success
    upload = client.post(old + "/files", files={"file": ("datos.csv", raw, "text/csv")})
    assert upload.is_success, upload.text
    path = new(client, store)
    assert turn(client, path, action="reuse").is_success
    assert client.get(path).json()["files"][0]["id"] == upload.json()["id"]
    return path


def execute(client, path, proposal):
    url = path + "/proposals/" + proposal["id"]
    accepted = client.patch(url, json={"status": "accepted"})
    assert accepted.is_success, accepted.text
    response = turn(client, path, action="prepare_execution", proposal_id=proposal["id"], execute_when_ready=True)
    assert response.is_success, response.text
    ready = client.get(path).json()["conversation"]["stage_data"]["execution_preparation"]["result"]
    assert ready["matches_accepted_scope"] and not ready["questions"], ready["blockers"]
    run = client.post(
        url + "/runs",
        json={
            "request_id": ready["request_id"],
            "preparation_fingerprint": ready["fingerprint"],
            "specification": {**ready["specification"], "decisions_confirmed": True},
        },
    )
    assert run.is_success, run.text
    assert run.json()["status"] == "completed"
    return ready


@pytest.fixture
def local():
    store, provider = ResultsStore(), ControlledProvider()
    store.data["projects"][0]["project_type"] = "thesis"
    app = create_app(Settings(_env_file=None))
    app.dependency_overrides[authenticated] = lambda: Identity(store.user_id, store)
    app.state.provider = provider
    with TestClient(app) as client:
        yield client, store, provider


def test_reuse_retry_more_review_and_execute(local):
    client, store, provider = local
    path = reused(client, store, SYNTHETIC)
    provider.replies.extend([HTTPException(503, "Temporal"), reply(suggested_stage="goal")])
    rid = str(uuid4())
    assert turn(client, path, action="files_ready", request_id=rid).status_code == 503
    detail = client.get(path).json()
    assert detail["retry_turn"]["request_id"] == rid and detail["conversation"]["stage_data"]["awaiting_reuse_update"]
    assert turn(client, path, action="files_ready", request_id=rid).is_success
    assert turn(client, path, action="files_ready", request_id=rid).json()["replayed"]
    assert provider.contexts[-1][0]["interaction_mode"] == "understanding"
    assert len(store.originals) == 1 and len(client.get(path).json()["files"]) == 1
    assert sum(m["metadata"].get("request_id") == rid for m in client.get(path).json()["messages"]) == 1
    provider.replies.extend([reply(questions=["¿Qué prefieres?"])] * 3)
    assert turn(client, path, content=OPEN).is_success
    first = client.get(path).json()["proposals"]
    assert len({p["analysis_plan"]["procedure"] for p in first}) >= 2
    assert turn(client, path, content="Hagámoslo").is_success
    assert set(client.get(path).json()["messages"][-1]["metadata"]["review_proposal_ids"]) == {p["id"] for p in first}
    assert turn(client, path, content=MORE).is_success
    assert provider.contexts[-1][0]["previous_options"]
    all_options = client.get(path).json()["proposals"]
    assert len(all_options) > len(first)
    assert len({signature(Plan.model_validate(p["analysis_plan"])) for p in all_options}) == len(all_options)
    assert turn(client, path, content=GLOBAL).is_success
    detail = client.get(path).json()
    last = detail["proposals"][-1]
    assert last["analysis_plan"]["procedure"] == "descriptive"
    assert turn(client, path, content="Hagámoslo").is_success
    assert client.get(path).json()["messages"][-1]["metadata"]["review_proposal_ids"] == [last["id"]]
    assert not store.data["analysis_runs"] and last["status"] == "proposed"
    ready = execute(client, path, last)
    rows = [
        row
        for component in store.data["analysis_runs"][-1]["result"]["components"]
        for table in component["tables"]
        for row in table["rows"]
    ]
    assert (
        sum(
            row["Frecuencia"]
            for row in rows
            if row.get("Variable / grupo") == "nivel" and row.get("N válido") == 90 and row.get("Ausentes") == 0
        )
        == 90
    )
    decisions = {d["variable"]["column"]: d["statistical_type"] for d in ready["specification"]["decisions"]}
    assert decisions["nivel"] == "nominal" and decisions["nota"] == "continuous"
    for proposal in all_options:
        execute(client, path, proposal)


def test_count_and_scale(local):
    client, store, provider = local
    path = reused(client, store, SYNTHETIC)
    provider.replies.append(reply())
    assert turn(client, path, content="Recomiéndame dos opciones de análisis").is_success
    detail = client.get(path).json()
    assert len(detail["proposals"]) == 2
    plan = Plan.model_validate(detail["proposals"][0]["analysis_plan"])
    plan.variables = [v for v in plan.variables if v.column == "nivel"]
    plan.expected_outputs = [
        "Componente 1: N válido",
        "Conteos de valores faltantes por columna",
        "Frecuencias categóricas",
    ]
    validate_plan(plan, detail["files"], store.data["projects"][0])
    for product in ["Media", "DE muestral"]:
        plan.expected_outputs = [product]
        with pytest.raises(PlanningError, match="escala"):
            validate_plan(plan, detail["files"], store.data["projects"][0])


def test_limited_profile_exhausts_without_duplicates(local):
    client, store, provider = local
    path = reused(client, store, b"grupo\nA\nB\nA\n")
    provider.replies.extend([reply(), reply()])
    assert turn(client, path, content=OPEN).is_success
    assert turn(client, path, content=MORE).is_success
    detail = client.get(path).json()
    assert len(detail["proposals"]) == 1
    assert "agotaron" in detail["messages"][-1]["content"]


def test_study_scale_requires_current_revision(local):
    client, store, provider = local
    path = reused(client, store, SYNTHETIC)
    document = {"variables": ["nivel: cuantitativa discreta"], "general_objective": "Describir el nivel observado"}
    store.data["research_contexts"].append({"project_id": store.project_id, "document": document, "revision": 3})
    provider.replies.append(reply())
    assert turn(client, path, content=GLOBAL).is_success
    proposal = client.get(path).json()["proposals"][0]
    assert proposal["analysis_plan"]["type_confirmations"][0]["research_revision"] == 3
    assert not proposal["analysis_plan"]["methodology_confirmed"]
    store.data["research_contexts"][0]["revision"] = 4
    assert client.patch(path + "/proposals/" + proposal["id"], json={"status": "accepted"}).status_code == 409


def test_constrained_options_and_unusable_pairs(local):
    client, store, provider = local
    raw = ("grupo,medida,otra\n" + "".join(f"A,{i},\nB,,{i}\n" for i in range(30))).encode()
    path = reused(client, store, raw)
    provider.replies.append(reply())
    assert turn(client, path, content="Dame dos opciones sin agrupaciones").is_success
    detail = client.get(path).json()
    assert [p["analysis_plan"]["procedure"] for p in detail["proposals"]] == ["descriptive"]
    # Por qué hay menos opciones se explica en la respuesta, no como aviso.
    assert "Hay menos opciones de las pedidas" in detail["messages"][-1]["content"]
    assert not detail["messages"][-1]["metadata"]["warnings"]
