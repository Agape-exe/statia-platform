"""Resultados narrados: marcadores, validación, persistencia, partes, degradación e histórico.

Resultados reales del motor Python vía HTTP; Auth/REST/Storage y proveedor son dobles controlados.
No equivale a una validación en vivo con Terra o Gemini.
"""

import base64
import copy
import json
import re
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from test_analysis_api import ResultsStore
from test_assistant_natural import NUMERIC, student_csv
from test_chat_api import ControlledProvider, api, attach_dataset, new, reply, turn  # noqa: F401
from test_statistics import job_for

from app.core.auth import Identity, authenticated
from app.core.config import Settings
from app.main import create_app
from app.models.analysis import AnalysisResult
from app.services.gemini import SYSTEM
from app.services.profiling import inspect_file
from app.services.result_narration import (
    CLOSING,
    MARKER,
    marker_catalog,
    normalize_markers,
    plan_parts,
    tidy_number,
)


class NarrationStore(ResultsStore):
    """Admite los filtros JSON de PostgREST que usa la narración (->>, is.null y eq)."""

    @staticmethod
    def _value(row, key):
        if "->" not in key:
            return row.get(key)
        column, *path = key.replace("->>", "->").split("->")
        value = row.get(column)
        for step in path:
            value = value.get(step) if isinstance(value, dict) else None
        return None if value is None else str(value) if "->>" in key else value

    def _matches(self, row, filters):
        for key, expected in filters.items():
            value = self._value(row, key)
            if isinstance(expected, tuple):
                operator, operand = expected
                if operator == "is" and operand == "null":
                    if value is not None:
                        return False
                elif operator == "eq":
                    if str(value) != str(operand):
                        return False
                elif operator == "lt":
                    if not value < operand:
                        return False
            elif isinstance(expected, list):
                if value not in expected:
                    return False
            elif value != expected:
                return False
        return True

    async def rows(self, table, filters=None, order=None, limit=None, select="*", offset=None):
        rows = [copy.deepcopy(r) for r in self.data[table] if self._matches(r, filters or {})]
        if order:
            key = order.split(".")[0]
            rows.sort(key=lambda r: r.get(key, 0), reverse=".desc" in order)
        rows = rows[offset or 0 :]
        return rows[:limit] if limit else rows

    async def update(self, table, filters, data):
        self.updates = getattr(self, "updates", 0) + 1
        result = []
        for row in self.data[table]:
            if self._matches(row, filters):
                row.update(copy.deepcopy(data))
                result.append(copy.deepcopy(row))
        return result


def build(job, store=None, provider_id="gemini", settings=None):
    store = store or NarrationStore()
    app = create_app(settings or Settings(_env_file=None))
    app.dependency_overrides[authenticated] = lambda: Identity(store.user_id, store)
    fid = job["files"][0]["id"]
    cid, pid = str(uuid4()), str(uuid4())
    store.data["conversations"] = [
        {
            "id": cid,
            "project_id": store.project_id,
            "title": "Exploración",
            "current_stage": "ready",
            "stage_data": {},
            "active_request_id": None,
            "primary_goal": "Explorar las variables",
            "assistant_provider": provider_id,
        }
    ]
    store.data["analysis_proposals"] = [
        {"id": pid, "conversation_id": cid, "status": "accepted", "title": "Plan", "analysis_plan": job["plan"]}
    ]
    store.data["project_files"] = [
        {
            "id": fid,
            "project_id": store.project_id,
            "file_role": "dataset",
            "storage_path": "original",
            **{k: v for k, v in job["files"][0].items() if k != "data"},
            "metadata": inspect_file(
                "datos.csv", base64.b64decode(job["files"][0]["data"]), "dataset", Settings(_env_file=None)
            ),
        }
    ]
    store.data["conversation_files"] = [{"conversation_id": cid, "project_id": store.project_id, "file_id": fid}]
    store.objects["original"] = base64.b64decode(job["files"][0]["data"])
    return app, store, cid, pid


def descriptive_job():
    job = job_for(student_csv(), procedure="descriptive", methods=["descriptive"])
    fid = job["files"][0]["id"]
    variables = [{"file_id": fid, "sheet": "tabla", "column": c, "role": "description"} for c in NUMERIC]
    job["plan"].update(variables=variables, objective="Explorar " + ", ".join(f"`{c}`" for c in NUMERIC))
    job["specification"]["decisions"] = [{"variable": v, "statistical_type": "continuous"} for v in variables]
    return job


@pytest.fixture
def described():
    """Ejecución descriptiva real con 8 gráficos (4 histogramas y 4 cajas)."""
    job = descriptive_job()
    app, store, cid, pid = build(job)
    with TestClient(app) as client:
        response = client.post(
            f"/projects/{store.project_id}/conversations/{cid}/proposals/{pid}/runs",
            json={"request_id": str(uuid4()), "specification": job["specification"]},
        )
        assert response.status_code == 200, response.text
        provider = ControlledProvider()
        client.app.state.provider = provider
        yield client, store, cid, response.json()["id"], provider


def narration_url(store, run_id):
    return f"/projects/{store.project_id}/analysis-runs/{run_id}/narration"


def narrated(context, *, closing=True, extra=""):
    """Explicación plausible: recorre cada componente, cita cifras guardadas e inserta sus marcadores."""
    summary = context["analysis_results"][0]
    parts = [
        "Ejecuté el análisis que acordamos y te explico lo que encontré, paso a paso."
        if context["result_narration"]["first"]
        else ""
    ]
    for component in summary["components"]:
        parts.append(f"### {component['title']}")
        parts.append(
            "En este apartado revisamos qué se calculó, con qué observaciones y qué significa cada resultado "
            "en la práctica. Primero miramos el resumen numérico principal y después las figuras, que ayudan "
            "a ver la forma de los datos, su centro, su dispersión y si aparecen valores alejados del resto "
            "que convenga revisar con calma."
        )
        tables = [t for t in component["tables"] if t.get("marker")]
        if tables:
            row = next((r for t in tables for r in t["rows"] if isinstance(r.get("Media"), (int, float))), None)
            if row:
                parts.append(
                    f"La media es el promedio de los valores. La media de `{row['Variable']}` es {row['Media']:.2f}."
                )
            parts.append("{{" + tables[0]["marker"] + "}}")
        for chart in component["charts"]:
            parts.append(
                f"El siguiente gráfico muestra {chart.get('title', 'la distribución')}; fíjate en dónde se "
                "concentran los valores y en cómo se reparten a ambos lados del centro."
            )
            parts.append("{{" + chart["marker"] + "}}")
        if component["status"] == "failed":
            parts.append(f"Este componente no se pudo calcular: {component.get('error')}.")
    for pending in summary.get("pending_components", []):
        parts.append(f"El componente {pending['source_index'] + 1} quedó pendiente y no se calculó.")
    if extra:
        parts.append(extra)
    if closing and context["result_narration"]["last"]:
        parts.append("¿Quieres que profundicemos en alguna variable o en algún gráfico?")
    return reply(response="\n\n".join(p for p in parts if p), suggested_stage="goal")


class Narrator:
    """Proveedor controlado que responde con el contexto recibido, como haría el modelo."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.contexts = []

    async def generate(self, context, correction=None):
        from app.models.chat import AssistantReply

        self.contexts.append((copy.deepcopy(context), correction))
        build_reply = self.responses.pop(0)
        result = build_reply(context) if callable(build_reply) else build_reply
        if isinstance(result, Exception):
            raise result
        return AssistantReply.model_validate(result)


def event_message(store, run_id):
    return next(m for m in store.data["messages"] if m.get("metadata", {}).get("analysis_run_id") == run_id)


# --- Contrato de marcadores y partes --------------------------------------------------------


def test_marker_catalog_is_global_deterministic_and_descriptive(described):
    _, store, _, run_id, _ = described
    result = AnalysisResult.model_validate(store.data["analysis_runs"][0]["result"])
    markers = marker_catalog(result)
    charts = [k for k, m in markers.items() if m["kind"] == "chart"]
    tables = [k for k, m in markers.items() if m["kind"] == "table"]
    assert charts == [f"grafico:{i}" for i in range(1, 9)]
    assert tables == [f"tabla:{i}" for i in range(1, len(result.components[0].tables) + 1)]
    assert marker_catalog(result) == markers
    first = markers["grafico:1"]
    assert first["name"] == result.components[0].charts[0]
    assert first["alt"].startswith(("Histograma", "Diagrama de caja"))
    assert "eje" in first["alt"].lower() and first["caption"]


def test_large_results_are_split_into_bounded_parts(described):
    _, store, _, _, _ = described
    raw = store.data["analysis_runs"][0]["result"]
    doubled = copy.deepcopy(raw)
    second = copy.deepcopy(raw["components"][0])
    second["source_index"] = 1
    doubled["components"].append(second)
    result = AnalysisResult.model_validate(doubled)
    assert plan_parts(result, [1000, 1000]) == [[0], [1]]  # 16 gráficos: dos partes de 8
    single = AnalysisResult.model_validate(raw)
    assert plan_parts(single, [1000]) == [[0]]
    assert plan_parts(result.model_copy(update={"components": []}), []) == [[]]


def test_both_providers_share_the_narration_instructions():
    from app.services import openai_provider

    assert "result_narration" in SYSTEM and "{{tabla:N}}" in SYSTEM and "{{grafico:N}}" in SYSTEM
    assert openai_provider.SYSTEM is SYSTEM  # Terra recibe exactamente las mismas instrucciones.


# --- Generación, persistencia y recarga -----------------------------------------------------


def test_eight_chart_narration_is_persisted_and_reload_does_not_call_again(described):
    client, store, cid, run_id, _ = described
    provider = Narrator(narrated)
    client.app.state.provider = provider
    response = client.post(narration_url(store, run_id))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "complete" and body["parts_done"] == body["parts_total"] == 1
    text = body["narration"]["parts"][0]["text"]
    shown = [f"{kind.lower().replace('á', 'a')}:{n}" for kind, n in MARKER.findall(text)]
    assert {f"grafico:{i}" for i in range(1, 9)} <= set(shown) and len(shown) == len(set(shown))
    assert body["narration"]["parts"][0]["provider"] == "gemini"
    # Persistida en el mensaje de evento: el contenido del motor no cambia.
    message = event_message(store, run_id)
    assert message["metadata"]["narration"]["status"] == "complete"
    assert message["content"] == store.data["analysis_runs"][0]["result"]["summary"]
    # El contexto es agregado y acotado: sin filas, archivos, historial ni muestras.
    context, correction = provider.contexts[0]
    assert correction is None and context["files"] == [] and context["history"] == []
    assert context["result_narration"]["first"] and context["result_narration"]["last"]
    assert len(json.dumps(context["analysis_results"], ensure_ascii=False)) <= 16000
    assert "samples" not in json.dumps(context) and "run_id" not in context["analysis_results"][0]
    # Recarga: la conversación devuelve la narración y una segunda petición no llama al proveedor.
    detail = client.get(f"/projects/{store.project_id}/conversations/{cid}").json()
    event = next(m for m in detail["messages"] if m["metadata"].get("analysis_run_id") == run_id)
    assert event["metadata"]["narration"]["parts"][0]["text"] == text
    again = client.post(narration_url(store, run_id))
    assert again.status_code == 200 and again.json() == body
    assert len(provider.contexts) == 1


def test_figures_that_do_not_match_get_one_specific_correction(described):
    client, store, _, run_id, _ = described

    def wrong(context):
        return narrated(context, extra="La media de `CGPA` es 9.87.")

    provider = Narrator(wrong, narrated)
    client.app.state.provider = provider
    response = client.post(narration_url(store, run_id))
    assert response.status_code == 200, response.text
    correction = provider.contexts[1][1]
    assert "[numeric_claim]" in correction and "9.87" in correction
    assert response.json()["narration"]["parts"][0]["validation"] == [["numeric_claim"], []]


@pytest.mark.parametrize(
    ("extra", "category"),
    [
        ("{{grafico:99}}", "narration_marker"),
        ("| Variable | Media |\n| --- | --- |\n| CGPA | 3 |", "narration_content"),
        ("![gráfico](https://example.com/x.png)", "narration_content"),
        ("No hay gráficos guardados de `CGPA` en este resultado.", "chart_inventory"),
    ],
)
def test_invalid_narration_is_corrected_then_degrades_without_persisting(described, extra, category):
    client, store, _, run_id, _ = described
    provider = Narrator(lambda c: narrated(c, extra=extra), lambda c: narrated(c, extra=extra))
    client.app.state.provider = provider
    response = client.post(narration_url(store, run_id))
    assert response.status_code == 502
    assert response.headers["X-Statia-Error"] == "narration_validation"
    assert category in response.headers["X-Statia-Validation"]
    assert "resultados calculados se conservan" in response.json()["detail"]
    assert "narration" not in event_message(store, run_id)["metadata"]
    assert f"[{category}]" in provider.contexts[1][1]
    # El resultado nunca depende de la narración.
    assert client.get(f"/projects/{store.project_id}/analysis-runs/{run_id}").status_code == 200


def test_duplicate_markers_are_rejected(described):
    client, store, _, run_id, _ = described
    provider = Narrator(lambda c: narrated(c, extra="{{grafico:1}}"), narrated)
    client.app.state.provider = provider
    assert client.post(narration_url(store, run_id)).status_code == 200
    assert "aparece más de una vez" in provider.contexts[1][1]


def test_repeated_markers_after_correction_keep_only_the_first(described):
    """Observado en vivo con Gemini: repetía {{tabla:N}} al hablar de cada variable."""
    client, store, _, run_id, _ = described
    repeated = lambda c: narrated(c, extra="Volvamos a la tabla resumen.\n\n{{tabla:1}}")  # noqa: E731
    client.app.state.provider = Narrator(repeated, repeated)
    response = client.post(narration_url(store, run_id))
    assert response.status_code == 200, response.text
    part = response.json()["narration"]["parts"][0]
    assert part["repaired"] == ["markers"] and part["attempts"] == 2
    assert part["text"].count("{{tabla:1}}") == 1
    assert "Volvamos a la tabla resumen." in part["text"]


def test_inline_markers_get_a_correction_before_being_moved(described):
    """Observado en vivo con Gemini: «representado en {{grafico:11}} y {{grafico:12}}» dejaba «en y»."""
    client, store, _, run_id, _ = described

    def inline(context):
        result = narrated(context)
        result["response"] = result["response"].replace(".\n\n{{grafico:1}}", " {{grafico:1}}.")
        return result

    provider = Narrator(inline, narrated)
    client.app.state.provider = provider
    response = client.post(narration_url(store, run_id))
    assert response.status_code == 200, response.text
    assert "[narration_inline]" in provider.contexts[1][1] and "{{grafico:1}}" in provider.contexts[1][1]
    assert response.json()["narration"]["parts"][0]["repaired"] == []

    # Si persiste tras la corrección, el último recurso coloca el recurso tras su párrafo.
    persistent = Narrator(inline, inline)
    client.app.state.provider = persistent
    message = event_message(store, run_id)
    message["metadata"].pop("narration")
    response = client.post(narration_url(store, run_id))
    assert response.status_code == 200, response.text
    part = response.json()["narration"]["parts"][0]
    assert part["repaired"] == ["markers"]
    assert all(line.strip() == "{{grafico:1}}" for line in part["text"].splitlines() if "{{grafico:1}}" in line)


def test_inline_markers_move_after_their_paragraph_without_cutting_sentences():
    text = (
        "La edad media fue 24,04 años {{tabla:2}}. Es simétrica {{grafico:9}} y {{grafico:10}}.\n"
        "{{grafico:11}}\nEl semestre medio fue 6,65."
    )
    assert normalize_markers(text) == (
        "La edad media fue 24,04 años. Es simétrica y.\n\n{{tabla:2}}\n\n{{grafico:9}}\n\n{{grafico:10}}"
        "\n\n{{grafico:11}}\n\nEl semestre medio fue 6,65."
    )


def test_missing_charts_after_correction_are_inserted_deterministically(described):
    client, store, _, run_id, _ = described

    def without_charts(context):
        result = narrated(context)
        result["response"] = MARKER.sub(lambda m: m[0] if m[1].lower() == "tabla" else "", result["response"])
        return result

    client.app.state.provider = Narrator(without_charts, without_charts)
    response = client.post(narration_url(store, run_id))
    assert response.status_code == 200, response.text
    part = response.json()["narration"]["parts"][0]
    assert part["repaired"] == ["markers"] and part["attempts"] == 2
    assert all("{{grafico:%d}}" % i in part["text"] for i in range(1, 9))
    assert part["text"].rstrip().endswith("?")  # La invitación final sigue siendo lo último.


def test_unconfigured_provider_reports_the_problem_without_simulating(described):
    client, store, _, run_id, _ = described
    from app.services.gemini import GeminiProvider

    client.app.state.provider = GeminiProvider(Settings(_env_file=None))
    response = client.post(narration_url(store, run_id))
    assert response.status_code == 503
    assert "GEMINI_API_KEY" in response.json()["detail"]
    assert "narration" not in event_message(store, run_id)["metadata"]


def test_provider_failure_keeps_results_and_allows_retry(described):
    client, store, _, run_id, _ = described
    client.app.state.provider = Narrator(HTTPException(503, "Gemini no está disponible."), narrated)
    assert client.post(narration_url(store, run_id)).status_code == 503
    assert "narration" not in event_message(store, run_id)["metadata"]
    retry = client.post(narration_url(store, run_id))
    assert retry.status_code == 200 and retry.json()["status"] == "complete"


def test_historical_results_are_not_narrated_until_requested(described):
    client, store, cid, run_id, _ = described
    provider = Narrator(narrated)
    client.app.state.provider = provider
    for _ in range(2):
        detail = client.get(f"/projects/{store.project_id}/conversations/{cid}").json()
        event = next(m for m in detail["messages"] if m["metadata"].get("analysis_run_id") == run_id)
        assert "narration" not in event["metadata"]
    assert provider.contexts == [] and not getattr(store, "updates", 0) - 1 > 0
    assert client.post(narration_url(store, run_id)).json()["status"] == "complete"


def test_concurrent_save_returns_the_persisted_narration(described):
    client, store, _, run_id, _ = described
    first = Narrator(narrated)
    client.app.state.provider = first
    saved = client.post(narration_url(store, run_id)).json()
    # Otra solicitud empezó antes de que existiera la narración: su guardado condicional no aplica.
    message = event_message(store, run_id)
    narration = message["metadata"].pop("narration")
    from app.services import result_narration

    original = result_narration.save_part

    async def racing(store_, message_, updated, previous):
        event_message(store_, run_id)["metadata"]["narration"] = narration
        return await original(store_, message_, updated, previous)

    result_narration.save_part = racing
    try:
        client.app.state.provider = Narrator(narrated)
        again = client.post(narration_url(store, run_id))
    finally:
        result_narration.save_part = original
    assert again.status_code == 200 and again.json()["narration"] == saved["narration"]


def test_concurrent_requests_for_the_same_run_are_refused(described):
    client, store, _, run_id, _ = described
    client.app.state.narrating.add(run_id)
    response = client.post(narration_url(store, run_id))
    assert response.status_code == 409 and "Ya se está redactando" in response.json()["detail"]


# --- Varias partes, parciales e inferenciales -----------------------------------------------


def two_components(store):
    run = store.data["analysis_runs"][0]
    result = run["result"]
    second = copy.deepcopy(result["components"][0])
    second["source_index"] = 1
    second["title"] = second["title"] + " (repetición)"
    result["components"].append(second)
    names = {a["name"] for a in store.data["analysis_artifacts"]}
    assert set(second["charts"]) <= names


def test_large_result_is_narrated_in_sequential_parts_forming_one_narration(described):
    client, store, _, run_id, _ = described
    two_components(store)
    provider = Narrator(narrated, narrated)
    client.app.state.provider = provider
    first = client.post(narration_url(store, run_id)).json()
    assert first["status"] == "in_progress" and (first["parts_done"], first["parts_total"]) == (1, 2)
    assert event_message(store, run_id)["metadata"]["narration"]["parts_done"] == 1
    second = client.post(narration_url(store, run_id)).json()
    assert second["status"] == "complete" and len(second["narration"]["parts"]) == 2
    one, two = (context for context, _ in provider.contexts)
    assert one["result_narration"]["markers"][-1] == "grafico:8" and not one["result_narration"]["last"]
    assert two["result_narration"]["markers"][-1] == "grafico:16" and not two["result_narration"]["first"]
    assert "media" in two["result_narration"]["defined_terms"]
    assert "?" not in second["narration"]["parts"][0]["text"]


def test_partial_run_must_say_honestly_what_was_not_calculated(described):
    client, store, _, run_id, _ = described
    run = store.data["analysis_runs"][0]
    failed = copy.deepcopy(run["result"]["components"][0])
    failed.update(
        source_index=1,
        status="failed",
        error="No hay observaciones válidas suficientes.",
        tables=[],
        charts=[],
        chart_details={},
        title="Comparación por grupos",
    )
    run["result"]["components"].append(failed)
    run["result"]["status"] = run["status"] = "partial"

    def silent(context):
        result = narrated(context)
        result["response"] = result["response"].replace("no se pudo calcular", "se revisó")
        return result

    client.app.state.provider = Narrator(silent, silent)
    response = client.post(narration_url(store, run_id))
    assert response.status_code == 200, response.text
    part = response.json()["narration"]["parts"][0]
    assert part["repaired"] == ["failure_note"]
    assert "No se pudo calcular «Comparación por grupos»: No hay observaciones válidas suficientes." in part["text"]


@pytest.fixture
def inferential():
    job = job_for()
    app, store, cid, pid = build(job)
    with TestClient(app) as client:
        response = client.post(
            f"/projects/{store.project_id}/conversations/{cid}/proposals/{pid}/runs",
            json={"request_id": str(uuid4()), "specification": job["specification"]},
        )
        assert response.status_code == 200, response.text
        yield client, store, response.json()["id"]


def test_markers_without_explanation_are_rejected(inferential):
    """Observado en vivo con Gemini: solo marcadores, sin explicar las cifras ni cerrar."""
    client, store, run_id = inferential

    def bare(context):
        keys = context["result_narration"]["markers"]
        text = "Se ejecutó una prueba t de Welch.\n\n" + "\n\n".join("{{" + k + "}}" for k in keys)
        return reply(response=text, suggested_stage="goal")

    provider = Narrator(bare, bare)
    client.app.state.provider = provider
    response = client.post(narration_url(store, run_id))
    assert response.status_code == 502
    assert "narration_content" in response.headers["X-Statia-Validation"]
    assert "demasiado breve" in provider.contexts[1][1]
    assert "[narration_closing]" in provider.contexts[1][1]
    assert "narration" not in event_message(store, run_id)["metadata"]


def test_missing_closing_is_completed_with_a_fixed_question(described):
    client, store, _, run_id, _ = described
    provider = Narrator(lambda c: narrated(c, closing=False), lambda c: narrated(c, closing=False))
    client.app.state.provider = provider
    response = client.post(narration_url(store, run_id))
    assert response.status_code == 200, response.text
    part = response.json()["narration"]["parts"][0]
    assert part["repaired"] == ["closing"] and part["attempts"] == 2
    assert part["text"].endswith(CLOSING)
    assert "[narration_closing]" in provider.contexts[1][1]


def test_narration_context_rounds_binary_artifacts(inferential):
    """Observado en vivo: el modelo copiaba t = −1.5491933384829668; el resultado guardado no cambia."""
    client, store, run_id = inferential
    raw = copy.deepcopy(store.data["analysis_runs"][0]["result"])
    provider = Narrator(narrated)
    client.app.state.provider = provider
    assert client.post(narration_url(store, run_id)).status_code == 200
    sent = json.dumps(provider.contexts[0][0]["analysis_results"])
    assert not re.search(r"\d\.\d{7,}", sent)
    assert store.data["analysis_runs"][0]["result"] == raw
    assert tidy_number(2.9475000000000002) == 2.948
    assert tidy_number(-1.5491933384829668) == -1.549
    assert tidy_number(0.22088084049409593) == 0.2209
    assert tidy_number(9419.7925) == 9419.79
    assert tidy_number(1.234567e-7) == 1.235e-07
    assert tidy_number(True) is True and tidy_number(3) == 3


def test_inferential_figures_are_checked_against_the_engine(inferential):
    client, store, run_id = inferential
    statistics = store.data["analysis_runs"][0]["result"]["components"][0]["statistics"]

    def right(context):
        return narrated(
            context, extra=f"La prueba t de Welch dio t = {statistics['t']:.3f} y un valor p = {statistics['p']:.3f}."
        )

    def wrong(context):
        return narrated(context, extra="La prueba t de Welch dio t = 12.345.")

    provider = Narrator(wrong, right)
    client.app.state.provider = provider
    response = client.post(narration_url(store, run_id))
    assert response.status_code == 200, response.text
    assert "[numeric_claim]" in provider.contexts[1][1]
    assert f"{statistics['t']:.3f}" in response.json()["narration"]["parts"][0]["text"]


def test_run_without_result_cannot_be_narrated(described):
    client, store, _, run_id, _ = described
    store.data["analysis_runs"][0].update(result=None, status="failed")
    response = client.post(narration_url(store, run_id))
    assert response.status_code == 409


# --- Comprensión de archivos ----------------------------------------------------------------


def test_understanding_records_the_understood_files(api):  # noqa: F811
    client, store, provider = api
    path = new(client, store)
    turn(client, path, action="instrument_no")
    fid = attach_dataset(client, path)
    provider.replies.append(
        reply(
            response="Tu archivo parece una encuesta de estudiantes. ¿Qué te interesa analizar?",
            suggested_stage="understanding",
        )
    )
    assert turn(client, path, action="files_ready").status_code == 200
    conversation = store.data["conversations"][0]
    assert conversation["stage_data"]["understood_files"] == [f"{fid}:tabla"]


def test_interval_bounds_of_the_mean_are_not_read_as_the_mean():
    """Falso positivo observado en vivo con Gemini: «intervalo de confianza para la media de 6.32 a 6.98»."""
    from app.services.analysis_context import validate_descriptive_claims
    from app.services.planning_errors import PlanningError

    row = {"Variable": "Current_semester", "Media": 6.6525, "IC inferior": 6.322, "IC superior": 6.983}
    result = {"confidence_level": 0.95, "components": [{"tables": [{"rows": [row]}], "charts": []}]}
    context = {"analysis_results": [result]}
    validate_descriptive_claims("El intervalo de confianza para la media de 6.32 a 6.98 semestres.", context)
    validate_descriptive_claims("El intervalo de confianza del 95 % para la media de 6,32 a 6,98.", context)
    validate_descriptive_claims("La media es 6.65.", context)
    for invented in ("La media de 6.32 semestres.", "El intervalo de confianza para la media de 7.5 a 8."):
        with pytest.raises(PlanningError):
            validate_descriptive_claims(invented, context)


def test_long_frequency_table_is_summarized_and_its_figures_can_be_cited():
    """Una frecuencia de 61 categorías: resumen acotado en vez de «no tengo esas filas»."""
    from types import SimpleNamespace

    from app.models.analysis import ResultTable
    from app.services.analysis_context import (
        TOP_CATEGORIES,
        result_tables,
        validate_descriptive_claims,
    )
    from app.services.planning_errors import PlanningError
    from app.services.result_narration import NO_ACCESS

    counts = {"Lima": 30, "Cusco": 20, "Arequipa": 15, "Piura": 15}
    counts |= {f"Ciudad {i}": 10 for i in range(7)} | {f"Única {i}": 1 for i in range(50)}
    total = sum(counts.values())
    rows = [
        {"Variable / grupo": "ciudad", "Categoría": name, "Frecuencia": n, "Porcentaje válido": n / total * 100}
        for name, n in counts.items()
    ]
    table = ResultTable(title="Frecuencias", columns=list(rows[0]), rows=rows)
    [shared] = result_tables(SimpleNamespace(tables=[table]), "")
    [summary] = shared["category_summary"]
    assert shared["rows"] == [] and shared["rows_omitted"] == 61
    assert summary["categories_total"] == 61 and len(summary["top_categories"]) == TOP_CATEGORIES
    assert [c["category"] for c in summary["top_categories"][:2]] == ["Lima", "Cusco"]
    # Solo categorías que se repiten: los valores únicos no se envían.
    assert not any(c["category"].startswith("Única") for c in summary["top_categories"])
    assert summary["other_categories"] == 51 and round(summary["other_percent"], 6) == 30
    context = {"analysis_results": [{"components": [{"tables": [shared], "charts": []}]}]}
    validate_descriptive_claims(
        "La ciudad más frecuente es Lima, con una frecuencia de 30 (15 %); las demás categorías suman el 30 %.",
        context,
    )
    with pytest.raises(PlanningError):
        validate_descriptive_claims("Lima tiene una frecuencia de 31.", context)
    assert NO_ACCESS.search("Las filas de esa tabla no están incluidas en el contexto que puedo consultar.")
    assert not NO_ACCESS.search("Lima concentra el 15 % de los registros válidos.")
    assert "category_summary" in SYSTEM and "other_percent" in SYSTEM
