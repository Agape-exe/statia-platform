"""Descripción inicial natural, sin avisos genéricos, y explicación de varios gráficos.

Proveedor controlado y datos sintéticos: valida contratos, contexto y validadores del
servidor. No equivale a una validación en vivo con Terra o Gemini.
"""

import asyncio
import base64
import copy
import json
from uuid import uuid4

import httpx
import numpy as np
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from test_analysis_api import ResultsStore
from test_chat_api import ControlledProvider, api, attach_dataset, new, reply, turn  # noqa: F401
from test_statistics import job_for

from app.core.auth import Identity, authenticated
from app.core.config import Settings
from app.main import create_app
from app.models.chat import AssistantReply
from app.services.analysis_context import (
    number_candidates,
    saved_results_context,
    validate_numeric_claims,
)
from app.services.dataset_overview import dataset_overview, overview_numbers
from app.services.gemini import GEMINI_PLANNING, SYSTEM, build_context, compact_context
from app.services.gemini_schema import reply_schema
from app.services.interpretation_guards import validate_explanation
from app.services.openai_provider import OpenAIProvider
from app.services.planning_errors import PlanningError
from app.services.profiling import TYPE_DISCLAIMER, inspect_file
from app.services.recommendations import candidates_for
from app.services.reply_contract import parse_assistant_reply, tidy_questions

NUMERIC = ["Age", "Current_semester", "CGPA", "Cost_without_study"]


def student_csv(n=400, seed=11):
    """Estructura análoga al caso reportado, con valores sintéticos."""
    rng = np.random.default_rng(seed)
    rows = ["Age,Current_semester,CGPA,Cost_without_study,Gender,Living_style,Depression"]
    for i in range(n):
        rows.append(
            ",".join(
                [
                    str(int(rng.integers(18, 31))),
                    str(int(rng.integers(1, 13))),
                    f"{min(4.0, max(2.25, rng.normal(3.2, 0.4))):.2f}",
                    str(int(round(rng.lognormal(9, 0.6)))),
                    "Female" if rng.random() < 0.55 else "Male",
                    ["Hostel", "Family", "Mess", "Relative"][int(rng.integers(0, 4))],
                    "Yes" if rng.random() < 0.3 else "No",
                ]
            )
        )
    return ("\n".join(rows) + "\n").encode()


def spanish(value, decimals=1):
    """Formato español con separador de miles: el validador debe aceptarlo."""
    text = f"{value:,.{decimals}f}"
    return text.replace(",", "X").replace(".", ",").replace("X", ".")


# --- Descripción inicial (A + C) -----------------------------------------------------------


def describe(overview):
    variables = {v["name"]: v for v in overview["variables"]}
    age, cgpa, cost, gender = variables["Age"], variables["CGPA"], variables["Cost_without_study"], variables["Gender"]
    top = gender["levels"][0]
    return (
        "Parece un conjunto de datos de estudiantes universitarios con variables académicas, "
        "demográficas y de estilo de vida, y un indicador de depresión.\n\n"
        f"Tiene {spanish(overview['rows'], 0)} registros y {overview['columns']} columnas.\n\n"
        "| Variable | Significado probable | Tipo | Rango o niveles |\n| --- | --- | --- | --- |\n"
        f"| `Age` | Edad en años | Numérica | {age['min']} a {age['max']} |\n"
        f"| `CGPA` | Promedio acumulado | Numérica | {cgpa['min']} a {cgpa['max']} |\n"
        f"| `Gender` | Género | Binaria | {top['value']} ({top['percent']} %) |\n\n"
        f"`Cost_without_study` tiene una mediana de {spanish(cost['median'], 0)} y {cost['distribution']}. "
        f"La media de `CGPA` es {cgpa['mean']:.2f}. No hay valores ausentes ni filas duplicadas.\n\n"
        "Podrías comparar `CGPA` entre categorías de `Depression`, relacionar `CGPA` con "
        "`Cost_without_study` o estudiar la asociación entre `Gender` y `Depression`.\n\n"
        "¿Qué análisis tienes en mente? Si prefieres, te propongo algunos."
    )


def upload_student(client, path):
    response = client.post(
        path + "/files", files={"file": ("students.csv", student_csv(), "text/csv")}, data={"file_role": "dataset"}
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_initial_description_uses_bounded_overview_and_one_final_question(api):  # noqa: F811
    client, store, provider = api
    path = new(client, store)
    assert turn(client, path, action="instrument_no").status_code == 200
    fid = upload_student(client, path)
    overview = dataset_overview(next(f for f in store.data["project_files"] if f["id"] == fid))
    text = describe(overview)
    provider.replies.append(
        reply(
            response=text,
            suggested_stage="goal",
            # El proveedor repite la pregunta de la prosa: no debe aparecer dos veces.
            questions=["¿Qué análisis tienes en mente? Si prefieres, te propongo algunos."],
        )
    )
    response = turn(client, path, action="files_ready")
    assert response.status_code == 200, response.text
    assert len(provider.contexts) == 1  # Cifras verificadas sin corrección.
    context, correction = provider.contexts[0]
    assert correction is None and context["interaction_mode"] == "understanding"
    item = context["files"][0]
    assert item["overview"]["rows"] == 400 and item["overview"]["columns"] == 7
    assert {v["name"] for v in item["overview"]["variables"]} >= set(NUMERIC) | {"Gender", "Depression"}
    assert TYPE_DISCLAIMER not in item["warnings"]
    assert all("numeric_summary" not in column for column in item["columns"])
    assert "samples" not in item  # Sin filas: solo agregados.
    message = client.get(path).json()["messages"][-1]
    assert message["content"].count("?") == 1 and message["content"].rstrip().endswith("te propongo algunos.")
    assert message["metadata"]["questions"] == [] and message["metadata"]["warnings"] == []


def test_overview_is_aggregated_private_and_bounded():
    raw = student_csv().decode().splitlines()
    raw[0] += ",student_id,email"
    for i in range(1, len(raw)):
        raw[i] += f",S{i:04d},persona{i}@correo.test"
    metadata = inspect_file("students.csv", ("\n".join(raw) + "\n").encode(), "dataset", Settings(_env_file=None))
    overview = dataset_overview({"original_name": "students.csv", "metadata": metadata})
    text = json.dumps(overview, ensure_ascii=False)
    assert "@" not in text and "S0001" not in text
    identifier = next(v for v in overview["variables"] if v["name"] == "student_id")
    assert identifier["kind"] == "identificador" and set(identifier) <= {
        "name",
        "kind",
        "distinct",
        "missing",
        "missing_percent",
    }
    assert overview["possible_identifiers"] == ["student_id"]
    cost = next(v for v in overview["variables"] if v["name"] == "Cost_without_study")
    assert {"median", "q1", "q3", "skewness", "possible_outliers_iqr"} <= set(cost)
    assert cost["distribution"].startswith("asimetría") and cost["skewness"] > 0.5
    depression = next(v for v in overview["variables"] if v["name"] == "Depression")
    assert depression["kind"] == "binaria" and sum(level["count"] for level in depression["levels"]) == 400
    assert len(text) <= 14000
    # Los valores de ejemplo no se envían; solo agregados y niveles ya compartidos por el perfil.
    assert not any(isinstance(v, dict) and "samples" in v for v in overview.values())


def test_overview_never_blocks_a_tight_context():
    metadata = inspect_file("students.csv", student_csv(), "dataset", Settings(_env_file=None))
    file = {"id": str(uuid4()), "file_role": "dataset", "original_name": "students.csv", "metadata": metadata}
    context = {"history": [], "files": [{"file_id": file["id"], "columns": [], "overview": dataset_overview(file)}]}
    limit = len(json.dumps({**context, "files": [{"file_id": file["id"], "columns": []}]})) + 40
    compact_context(context, limit)
    # El resumen se retira entero (sin 413) y el proveedor sabe que no cupo.
    assert "overview" not in context["files"][0] and context["files"][0]["overview_omitted"] is True


@pytest.mark.parametrize(
    "sentence, accepted",
    [
        ("Tiene 4.464 registros.", False),  # No coincide con este resumen (400 filas).
        ("Tiene 400 registros y 7 columnas.", True),
        ("La media de `CGPA` es 9,1.", False),
        ("El 12 % son mujeres.", False),
    ],
)
def test_overview_figures_are_validated(sentence, accepted):
    metadata = inspect_file("students.csv", student_csv(), "dataset", Settings(_env_file=None))
    overview = dataset_overview({"original_name": "students.csv", "metadata": metadata})
    context = {"files": [{"overview": overview}]}
    if accepted:
        validate_numeric_claims(sentence, context)
    else:
        with pytest.raises(PlanningError) as error:
            validate_numeric_claims(sentence, context)
        assert error.value.category == "numeric_claim" and "Cifra señalada" in str(error.value)
    assert 400 in overview_numbers(overview)


def test_prompts_and_schema_no_longer_force_disclaimers():
    for removed in [
        "significados semánticos",
        "preguntar si conoce los datos",
        "Los tipos son tentativos",
        "aclara que el diseño de\nmuestreo no se verifica",
    ]:
        assert removed not in SYSTEM
    assert "overview" in SYSTEM and "una única pregunta" in SYSTEM and "supuesto de trabajo" in SYSTEM
    assert "explica solamente la estructura" not in GEMINI_PLANNING
    for mode in (None, "understanding", "methodology"):
        assert "warnings" not in reply_schema(mode)["properties"]
    # Terra recibe las mismas instrucciones comunes y el mismo contrato sin warnings.
    calls = []

    def handle(request):
        calls.append(json.loads(request.content))
        return httpx.Response(503)

    settings = Settings(_env_file=None, openai_terra_enabled=True, openai_api_key="credencial-sintetica")
    provider = OpenAIProvider(settings, transport=httpx.MockTransport(handle))
    with pytest.raises(HTTPException):
        asyncio.run(provider.generate({"interaction_mode": "understanding"}))
    assert calls[0]["instructions"].startswith(SYSTEM)
    assert "warnings" not in calls[0]["text"]["format"]["schema"]["properties"]


def test_provider_warnings_are_dropped_and_questions_are_not_repeated():
    payload = {
        "response": "Describo el archivo. ¿Qué análisis tienes en mente?",
        "suggested_stage": "understanding",
        "questions": ["¿Qué análisis tienes en mente?", "¿Conoces el origen de los datos?"],
        "warnings": ["Las definiciones y unidades de las variables no están confirmadas."],
    }
    parsed = parse_assistant_reply(json.dumps(payload), "understanding")
    assert parsed.warnings == []
    tidy = tidy_questions(parsed, "understanding")
    assert tidy.questions == [] and tidy.response.count("?") == 1
    # En planificación las preguntas imprescindibles se conservan, sin duplicar la prosa.
    planning = tidy_questions(
        AssistantReply(
            response="Falta un dato. ¿Qué grupos comparo?",
            suggested_stage="clarification",
            questions=["¿Qué grupos comparo?", "¿Las mediciones son pareadas?"],
        ),
        "planning",
    )
    assert planning.questions == ["¿Las mediciones son pareadas?"]


def test_recommendations_are_not_reduced_by_missing_definitions():
    metadata = inspect_file("students.csv", student_csv(), "dataset", Settings(_env_file=None))
    candidates = candidates_for(metadata["profile"])
    assert {"descriptive", "pearson", "welch_t", "welch_anova", "chi_square"} <= set(candidates)
    assert set(candidates["pearson"]["measures"]) == set(NUMERIC)
    # El contexto no lleva el descargo genérico ni pistas de «significado por confirmar».
    file = {"id": "f1", "original_name": "students.csv", "file_role": "dataset", "metadata": metadata}
    project = {"project_type": "general"}
    conversation = {"current_stage": "understanding", "stage_data": {}}

    class Turn:
        action, content, share_samples, share_instrument_text = "files_ready", "", False, False

    context = build_context(project, conversation, [], [file], Turn(), Settings(_env_file=None))
    text = json.dumps(context, ensure_ascii=False)
    assert "Significado por confirmar" not in text and TYPE_DISCLAIMER not in text
    assert set(context["available_analyses"]) >= {"descriptive", "correlation", "group_comparison", "integral"}


# --- Explicación de varios gráficos (D) ----------------------------------------------------


@pytest.fixture
def charts_client():
    """Resultado descriptivo real (motor Python vía HTTP) con 8 gráficos y descriptores."""
    store = ResultsStore()
    app = create_app(Settings(_env_file=None))
    app.dependency_overrides[authenticated] = lambda: Identity(store.user_id, store)
    raw = student_csv()
    job = job_for(raw, procedure="descriptive", methods=["descriptive"])
    fid = job["files"][0]["id"]
    variables = [{"file_id": fid, "sheet": "tabla", "column": c, "role": "description"} for c in NUMERIC]
    job["plan"].update(variables=variables, objective="Explorar " + ", ".join(f"`{c}`" for c in NUMERIC))
    job["specification"]["decisions"] = [{"variable": v, "statistical_type": "continuous"} for v in variables]
    cid, pid = str(uuid4()), str(uuid4())
    store.data["conversations"] = [
        {
            "id": cid,
            "project_id": store.project_id,
            "title": "Exploración",
            "current_stage": "ready",
            "stage_data": {},
            "active_request_id": None,
            "primary_goal": "Explorar las variables numéricas",
        }
    ]
    store.data["analysis_proposals"] = [
        {
            "id": pid,
            "conversation_id": cid,
            "status": "accepted",
            "title": "Exploración descriptiva",
            "analysis_plan": job["plan"],
        }
    ]
    store.data["project_files"] = [
        {
            "id": fid,
            "project_id": store.project_id,
            "file_role": "dataset",
            "storage_path": "original",
            **{k: v for k, v in job["files"][0].items() if k != "data"},
            "metadata": inspect_file("students.csv", raw, "dataset", Settings(_env_file=None)),
        }
    ]
    store.data["conversation_files"] = [{"conversation_id": cid, "project_id": store.project_id, "file_id": fid}]
    store.objects["original"] = base64.b64decode(job["files"][0]["data"])
    base = f"/projects/{store.project_id}/conversations/{cid}"
    with TestClient(app) as client:
        response = client.post(
            f"{base}/proposals/{pid}/runs",
            json={"request_id": str(uuid4()), "specification": job["specification"]},
        )
        assert response.status_code == 200, response.text
        assert response.json()["status"] == "completed"
        provider = ControlledProvider()
        client.app.state.provider = provider
        yield client, store, base, provider


def charts_of(store, question):
    conversation = store.data["conversations"][0]
    (summary,) = asyncio.run(saved_results_context(store, conversation, question))
    return summary["components"][0]


def explain_all(component):
    """Respuesta larga y plausible: recorre los 8 gráficos citando sus agregados guardados."""
    rows = {row["Variable"]: row for table in component["tables"] for row in table["rows"]}
    parts = ["Te explico cada gráfico en orden."]
    for chart in component["charts"]:
        title = f"**Gráfico {chart['number']}: {chart['title']}.**"
        if chart["kind"] == "histograma":
            peak = int(np.argmax(chart["counts"]))
            parts.append(
                f"{title} El tramo más alto va de {chart['edges'][peak]:.2f} a {chart['edges'][peak + 1]:.2f}, "
                f"con una frecuencia de {chart['counts'][peak]} estudiantes. " + " ".join(chart["shape"]["notes"])
            )
        else:
            (group,) = chart["groups"]
            variable = chart["y"]
            mean = rows[variable]["Media"] if variable in rows else group["mean"]
            parts.append(
                f"{title} La caja contiene el 50 % central de los valores, de {spanish(group['q1'], 2)} a "
                f"{spanish(group['q3'], 2)}; el 25 % inferior queda por debajo del primer cuartil. "
                f"La mediana es {spanish(group['median'], 2)} y la media es {spanish(mean, 2)}. "
                f"Hay {group['outliers_iqr']['count']} valores fuera de 1,5 veces el RIC."
            )
    parts.append(
        "No hay gráficos de las variables categóricas como `Gender`, porque no formaban parte de esta exploración. "
        "¿Quieres que profundice en alguno?"
    )
    return "\n\n".join(parts)


def test_explaining_each_of_eight_charts_succeeds_without_correction(charts_client):
    client, store, base, provider = charts_client
    question = "Respecto a los gráficos, podrías explicar cada uno de ellos?"
    component = charts_of(store, question)
    assert len(component["charts"]) == 8
    assert {chart["kind"] for chart in component["charts"]} == {"histograma", "caja"}
    text = explain_all(component)
    assert len(text) < 12000
    provider.replies.append({"response": text, "suggested_stage": "goal"})
    response = turn(client, base, content=question)
    assert response.status_code == 200, response.text
    ((context, correction),) = provider.contexts
    assert (
        correction is None
        and context["result_discussion"]
        and len(context["analysis_results"][0]["components"][0]["charts"]) == 8
    )
    message = client.get(base).json()["messages"][-1]
    assert message["content"] == text and message["metadata"]["warnings"] == []


ANALOGOUS = [
    (
        "explica el gráfico 3",
        lambda c: f"El gráfico 3 es {c['charts'][2]['title']}. " + " ".join(c["charts"][2]["shape"]["notes"]),
    ),
    (
        "qué dicen los diagramas de caja",
        lambda c: " ".join(
            f"En {chart['title']} la mediana es {chart['groups'][0]['median']} y la caja recoge el 50 % central."
            for chart in c["charts"]
            if chart["kind"] == "caja"
        ),
    ),
    (
        "hay atípicos en CGPA",
        lambda c: next(
            f"En `CGPA` hay {chart['groups'][0]['outliers_iqr']['count']} valores fuera de 1,5 RIC; el límite "
            f"superior es {chart['groups'][0]['outliers_iqr']['upper_fence']}."
            for chart in c["charts"]
            if chart["kind"] == "caja" and chart["y"] == "CGPA"
        ),
    ),
    (
        "compara los histogramas",
        lambda c: " ".join(
            f"{chart['title']}: {chart['shape']['notes'][0]}" for chart in c["charts"] if chart["kind"] == "histograma"
        ),
    ),
]


@pytest.mark.parametrize("question, build", ANALOGOUS)
def test_analogous_chart_questions(charts_client, question, build):
    client, store, base, provider = charts_client
    provider.replies.append({"response": build(charts_of(store, question)), "suggested_stage": "goal"})
    response = turn(client, base, content=question)
    assert response.status_code == 200, response.text
    ((context, correction),) = provider.contexts
    # Se lee la ejecución guardada: ni planificación nueva ni pregunta de alcance.
    assert correction is None and context["result_discussion"] and context["analysis_results"]


def test_result_answer_flagged_as_proposal_stage_is_not_rejected(charts_client):
    """Gemini marcó en vivo suggested_stage=proposal al responder «hay atípicos en CGPA»: no anuncia nada."""
    client, store, base, provider = charts_client
    question = "hay atípicos en CGPA"
    text = dict(ANALOGOUS)[question](charts_of(store, question))
    provider.replies.append({"response": text, "suggested_stage": "proposal", "confirmation_required": True})
    response = turn(client, base, content=question)
    assert response.status_code == 200, response.text
    ((context, correction),) = provider.contexts
    assert correction is None and context["result_discussion"]
    assert client.get(base).json()["messages"][-1]["content"] == text


def test_chart_questions_in_a_row_keep_reading_saved_results(charts_client):
    """Reproduce la secuencia validada en vivo: tras varias preguntas, «compara» no abre un alcance nuevo."""
    client, store, base, provider = charts_client
    first = "Respecto a los gráficos, podrías explicar cada uno de ellos?"
    sequence = [(first, explain_all), *ANALOGOUS]
    for question, build in sequence:
        provider.replies.append({"response": build(charts_of(store, question)), "suggested_stage": "goal"})
        response = turn(client, base, content=question)
        assert response.status_code == 200, (question, response.text)
        context, correction = provider.contexts[-1]
        assert correction is None and context["result_discussion"], question
    assert len(provider.contexts) == len(sequence)
    assert len(client.get(base).json()["proposals"]) == 1  # Solo la del fixture, ya aceptada.


def test_invented_figure_names_its_category_and_retry_does_not_repeat_failure(charts_client):
    client, store, base, provider = charts_client
    question = "Respecto a los gráficos, podrías explicar cada uno de ellos?"
    wrong = {"response": "El gráfico 2 tiene una mediana de 987654.", "suggested_stage": "goal"}
    provider.replies.extend([wrong, copy.deepcopy(wrong)])
    request_id = str(uuid4())
    response = turn(client, base, content=question, request_id=request_id)
    assert response.status_code == 502
    assert response.headers["x-statia-validation"] == "numeric_claim"
    detail = response.json()["detail"]
    assert "cifra que no coincide" in detail and "987654" not in detail and "puedes reintentar" in detail
    assert "Cifra señalada: «mediana de 987654»" in provider.contexts[1][1]
    # El reintento con el mismo UUID obtiene una explicación válida y no duplica mensajes.
    provider.replies.append({"response": explain_all(charts_of(store, question)), "suggested_stage": "goal"})
    before = len(client.get(base).json()["messages"])
    assert turn(client, base, content=question, request_id=request_id).status_code == 200
    assert len(client.get(base).json()["messages"]) == before + 1


@pytest.mark.parametrize(
    "literal, expected",
    [("4.464", {4.464, 4464.0}), ("9.669,2", {9669.2}), ("1,234.5", {1234.5}), ("2,25", {2.25}), (".05", {0.05})],
)
def test_number_readings(literal, expected):
    assert {value for value, _ in number_candidates(literal)} == expected


def test_chart_denial_scoped_to_other_variables_is_allowed():
    context = {
        "analysis_results": [
            {
                "components": [
                    {
                        "variables": ["Age"],
                        "statistics": {},
                        "tables": [],
                        "charts": [
                            {
                                "number": 1,
                                "kind": "histograma",
                                "title": "Distribución de Age",
                                "x": "Age",
                                "y": "Frecuencia",
                                "shape": {},
                            }
                        ],
                    }
                ]
            }
        ]
    }
    validate_explanation("No hay gráficos de las variables categóricas.", context)
    validate_explanation("No hay un histograma de `Gender`.", context)
    for text in ["No hay gráficos guardados.", "No hay un histograma de `Age`."]:
        with pytest.raises(PlanningError) as error:
            validate_explanation(text, context)
        assert error.value.category == "chart_inventory"


@pytest.mark.parametrize(
    "question, reads",
    [
        ("compara los histogramas", True),
        ("hay atípicos en CGPA", True),
        ("qué dicen los diagramas de caja", True),
        ("cuál es la mediana de CGPA", True),
        ("Prepara un plan para una `t de Welch` que contraste el promedio de `medicion` según `grupo`", False),
        ("quiero un histograma de CGPA", False),
        ("genera otro gráfico de CGPA", False),
        ("compara la media de CGPA entre géneros", False),
        ("analiza la distribución de CGPA por género", False),
    ],
)
def test_saved_result_question_never_hides_a_new_request(question, reads):
    from app.services.analysis_context import saved_result_question

    results = [{"components": [{"charts": [{"x": "CGPA"}, {"y": "CGPA"}, {"x": "medicion"}]}]}]
    assert saved_result_question(question, results) is reads
    assert saved_result_question(question, []) is False  # Sin resultados guardados no hay nada que leer.
