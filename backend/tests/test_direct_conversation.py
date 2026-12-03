"""Recorrido HTTP con cálculo real y persistencia local controlada."""

import pytest
from fastapi.testclient import TestClient
from test_analysis_api import Identity, ResultsStore, authenticated, create_app
from test_chat_api import ControlledProvider, new, plan, reply, turn
from test_statistics import job_for

from app.core.config import Settings
from app.services.statistics.automatic import assess

REQUEST = "Aún no sé qué análisis debería hacer, recomiéndame algunos"
QUESTION = "Necesito que me expliques los gráficos"


def journey(provider, controlled=True):
    store = ResultsStore()
    app = create_app(Settings(_env_file=None))
    app.dependency_overrides[authenticated] = lambda: Identity(store.user_id, store)
    app.state.provider = provider
    with TestClient(app) as client:
        path = new(client, store)
        assert turn(client, path, action="instrument_no").is_success
        raw = ("nota,grupo,tiempo\n" + "".join(f"{i / 3},{i % 2},{i * 2 + i % 3}\n" for i in range(30))).encode()
        upload = client.post(path + "/files", files={"file": ("sintetico.csv", raw, "text/csv")})
        assert upload.is_success, upload.text
        fid = upload.json()["id"]
        if controlled:
            first = plan(fid)
            second = {
                **first,
                "title": "Describir tiempos",
                "objective": "Describir `tiempo`",
                "variables": [{**first["variables"][0], "column": "tiempo"}],
            }
            provider.replies.append(
                reply(proposals=[first, second], suggested_stage="proposal", confirmation_required=True)
            )
        response = turn(client, path, content=REQUEST)
        assert response.is_success, response.text
        detail = client.get(path).json()
        assert len(detail["proposals"]) >= 2, detail["messages"][-1]["content"]
        assert not detail["messages"][-1]["metadata"].get("planning_validation", {}).get("partial")
        proposal = next(
            (p for p in detail["proposals"] if p["analysis_plan"]["procedure"] == "descriptive"), detail["proposals"][0]
        )
        pid = proposal["id"]
        url = path + "/proposals/" + pid
        accepted = client.patch(url, json={"status": "accepted"})
        assert accepted.is_success, accepted.text
        response = turn(client, path, action="prepare_execution", proposal_id=pid, execute_when_ready=True)
        assert response.is_success, response.text
        state = client.get(path).json()["conversation"]["stage_data"]["execution_preparation"]
        ready = state["result"]
        assert ready["matches_accepted_scope"] and not ready["questions"], ready["blockers"]
        body = dict(
            request_id=ready["request_id"],
            preparation_fingerprint=ready["fingerprint"],
            specification={**ready["specification"], "decisions_confirmed": True},
        )
        run = client.post(url + "/runs", json=body)
        assert run.is_success, run.text
        assert run.json()["status"] == "completed"
        assert client.post(url + "/runs", json=body).json()["id"] == run.json()["id"]
        downloads = store.download_count
        for _ in range(2):
            assert client.get(path).json()["conversation"]["stage_data"]["execution_preparation"] == state
            if controlled:
                provider.replies.append(
                    reply(
                        response="El histograma presenta la frecuencia en el eje vertical. La caja resume la dispersión.",
                        suggested_stage="goal",
                    )
                )
            response = turn(client, path, content=QUESTION)
            assert response.is_success, response.text
            detail = client.get(path).json()
            assert detail["conversation"]["stage_data"]["execution_preparation"] == state
            if controlled:
                context = provider.contexts[-1][0]
                assert context["result_discussion"] and not context["files"]
                charts = context["analysis_results"][0]["components"][0]["charts"]
                assert charts[0]["y"] == "Frecuencia" and sum(charts[0]["counts"]) == 30
                assert charts[1]["groups"][0]["median"] == pytest.approx(14.5 / 3)
            else:
                print(detail["messages"][-1]["content"][:500])
        assert len(store.data["analysis_runs"]) == 1 and store.download_count == downloads


def test_journey():
    journey(ControlledProvider())


@pytest.mark.parametrize("repeated,constant", [(False, False), (True, False), (False, True)])
def test_direct_welch(repeated, constant):
    from app.services.statistics.engine import calculate

    raw = "cantidad,estrato,otra,participant_id\n" + "".join(
        f"{1 if constant else i / 3},{i % 2},0,{i // 2 if repeated else i}\n" for i in range(30)
    )
    job = job_for(raw.encode())
    job["plan"]["method"] = "t de Welch"
    ready = assess({**job, "direct": True})
    assert not ready["questions"]
    if repeated or constant:
        assert ready["status"] == "UNSUPPORTED" and ready["blockers"]
        return
    assert ready["matches_accepted_scope"]
    result, _ = calculate(
        {
            **job,
            "preparation_context": {"direct": True},
            "preparation_fingerprint": ready["fingerprint"],
            "specification": {**ready["specification"], "decisions_confirmed": True},
        }
    )
    component = result["components"][0]
    assert component["statistics"]["t"] == pytest.approx(-0.30618621784789724)
    assert any(a["origin"] == "pending" and "supone independencia" in a["detail"] for a in component["assumptions"])
    assert any(
        e["origin"] == "inferred" and e["subject"] == "Independencia" for e in result["component_states"][0]["evidence"]
    )


def test_open_request_accepts_two_valid_methods_but_explicit_integral_stays_pending():
    from test_heterogeneous_planning import CAPTURE, context, public_files

    from app.models.chat import AssistantReply
    from app.services.planning_validation import assess_reply

    files = public_files()
    response = AssistantReply.model_validate(CAPTURE["attempt_2"])
    response.proposals = [p for p in response.proposals if p.procedure in {"correlation", "group_comparison"}]
    project = {"project_type": "general"}
    ctx = context(files, REQUEST)
    assert {"pearson", "welch_t"} <= ctx["files"][0]["candidates"].keys()
    assert not assess_reply(response, files, project, ctx).issues
    for request in [REQUEST + ", incluida una integral", "Recomiéndame tres alternativas"]:
        issues = assess_reply(response, files, project, context(files, request)).issues
        assert any(i.category == "recommendation_coverage" for i in issues)


def test_single_measure_needs_no_artificial_alternative():
    from test_heterogeneous_planning import FILE_ID, context

    from app.models.chat import AssistantReply
    from app.services.gemini import validate_recommendations
    from app.services.profiling import inspect_file

    raw = ("nota\n" + "".join(f"{i / 3}\n" for i in range(30))).encode()
    files = [
        dict(
            id=FILE_ID,
            file_role="dataset",
            original_name="una.csv",
            metadata=inspect_file("una.csv", raw, "dataset", Settings(_env_file=None)),
        )
    ]
    ctx = context(files, REQUEST)
    assert not ctx["multiple_candidates"]
    validate_recommendations(
        AssistantReply.model_validate(reply(proposals=[plan(FILE_ID)])), {"project_type": "general"}, ctx
    )


def test_chart_number_must_match_its_group():
    from app.services.analysis_context import validate_numeric_claims
    from app.services.planning_errors import PlanningError

    context = {
        "analysis_results": [
            {"components": [{"charts": [{"groups": [{"group": "A", "mean": 3}, {"group": "B", "mean": 7}]}]}]}
        ]
    }
    validate_numeric_claims("La media del grupo A es 3", context)
    with pytest.raises(PlanningError):
        validate_numeric_claims("La media del grupo A es 7", context)


def test_numeric_answer_checks_p_value_written_in_prose():
    from app.services.analysis_context import validate_numeric_claims
    from app.services.planning_errors import PlanningError

    context = {"analysis_results": [{"components": [{"method": "welch_t", "statistics": {"p": 0.03217}}]}]}
    validate_numeric_claims("El valor p fue de 0,032.", context)
    with pytest.raises(PlanningError):
        validate_numeric_claims("El valor p es 0,32.", context)


def test_repeated_units_preserve_compatible_part_of_plan():
    from app.services.independence import related_design
    from app.services.statistics.engine import calculate

    assert related_design("Sin conglomerados pero hay mediciones repetidas.")
    raw = "cantidad,estrato,otra,participant_id\n" + "".join(f"{i / 3},{i % 2},{i * 2},{i // 2}\n" for i in range(30))
    job = job_for(raw.encode())
    quantity, group = job["plan"]["variables"]
    job["plan"].update(
        procedure="integral",
        components=[
            {"procedure": "descriptive", "method": "descriptive", "variables": [quantity]},
            {"procedure": "group_comparison", "method": "welch_t", "variables": [quantity, group]},
        ],
    )
    prepared = assess({**job, "direct": True})
    assert prepared["status"] == "PARTIALLY_READY" and prepared["matches_accepted_scope"]
    assert not prepared["questions"] and prepared["blockers"]
    result, _ = calculate(
        {
            **job,
            "preparation_context": {"direct": True},
            "preparation_fingerprint": prepared["fingerprint"],
            "specification": {**prepared["specification"], "decisions_confirmed": True},
        }
    )
    assert result["status"] == "partial"
    assert [c["method"] for c in result["components"]] == ["descriptive"]
