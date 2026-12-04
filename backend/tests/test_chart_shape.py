"""Descriptor determinista de gráficos e inventario en consultas generales sobre resultados."""

import asyncio
import copy
import json

import numpy as np
import pytest
from test_result_conversation import result_client  # noqa: F401  (fixture HTTP real)
from test_statistics import job_for

from app.models.chat import AssistantReply
from app.services.analysis_context import (
    HISTORICAL_SHAPE,
    saved_results_context,
    validate_numeric_claims,
)
from app.services.interpretation_guards import validate_explanation
from app.services.planning_errors import PlanningError
from app.services.statistics.chart_shape import distribution_shape, scatter_shape
from app.services.statistics.engine import calculate


def test_scatter_shape_detects_linear_trend_without_nonlinearity():
    rng = np.random.default_rng(7)
    x = np.linspace(0, 10, 200)
    y = 2 * x + rng.normal(0, 1, 200)
    shape = scatter_shape(x, y)
    assert shape["trend"] == "creciente" and shape["slope"] == pytest.approx(2, abs=0.2)
    assert shape["nonlinearity_signals"] == {"pearson_spearman_gap": False, "curvature": False}
    assert shape["residual_outliers"] == 0
    assert sum(map(sum, shape["density_grid"]["counts"])) == 200
    assert [b["n"] for b in shape["y_by_x_bins"]] == [40] * 5


def test_scatter_shape_detects_curvature_monotone_gap_and_outliers():
    x = np.linspace(-3, 3, 61)
    curved = scatter_shape(x, x**2)
    assert curved["trend"] == "sin tendencia lineal clara"
    assert curved["nonlinearity_signals"]["curvature"] and curved["quadratic_r2"] > 0.99

    x = np.linspace(0, 10, 50)
    monotone = scatter_shape(x, np.exp(x))
    assert monotone["spearman_rho"] == pytest.approx(1)
    assert monotone["nonlinearity_signals"]["pearson_spearman_gap"]

    rng = np.random.default_rng(3)
    x = np.linspace(0, 10, 100)
    y = x + rng.normal(0, 0.3, 100)
    y[50] = 40
    shape = scatter_shape(x, y)
    assert shape["residual_outliers"] >= 1 and shape["y_outliers_iqr"]["count"] >= 1
    assert any("atípicos" in note for note in shape["notes"])


def test_scatter_shape_reports_discretization_and_only_aggregates():
    x = [1, 2, 3, 4, 5] * 20
    y = [value * 2 + (i % 2) for i, value in enumerate(x)]
    shape = scatter_shape(x, y)
    assert shape["x_discretization"] == {"distinct_values": 5, "integer_values": True, "repeated": True}
    assert shape["overlapping_points"] == 90 and shape["max_points_same_position"] == 10
    assert any("superponen" in note for note in shape["notes"])
    marker = 4.123456789
    values = list(np.linspace(0, 10, 101))
    values[37] = marker
    text = json.dumps(scatter_shape(values, values[::-1]))
    assert "4.123456789" not in text and len(text) < 3000


def test_distribution_shape_reports_skewness_peaks_and_outliers():
    values = np.concatenate([np.full(40, 1.0), np.linspace(1, 3, 40), [30.0]])
    counts, edges = np.histogram(values, bins=9)
    shape = distribution_shape(values, counts.tolist(), edges)
    assert shape["skewness"] > 1 and shape["outliers_iqr"]["count"] == 1
    assert any("marcada positiva" in note for note in shape["notes"])


def test_engine_stores_scatter_descriptor_and_evaluates_association_shape():
    # Medida no consecutiva: un entero 0..N-1 en orden de archivo es un índice de filas.
    rows = "".join(f"{i * 1.5},A,{i * 0.5 + (i % 3) * 0.1}\n" for i in range(40))
    job = job_for(("cantidad,estrato,otra\n" + rows).encode(), procedure="correlation", methods=["pearson"])
    result, charts = calculate(job)
    component = result["components"][0]
    (name,) = component["charts"]
    shape = component["chart_details"][name]["shape"]
    assert shape["n"] == 40 and shape["trend"] == "creciente"
    assert shape["pearson_r"] == pytest.approx(component["statistics"]["pairs"][0]["coefficient"], abs=1e-3)
    form = next(a for a in component["assumptions"] if a["name"] == "Forma de asociación")
    assert form["status"] == "evaluated" and form["origin"] == "verified"
    assert "Tendencia lineal creciente" in form["detail"]
    json.dumps(result, allow_nan=False)


def test_general_question_includes_inventory_shape_and_corrects_denial(result_client):  # noqa: F811
    client, store, path, turn, run, provider = result_client
    provider.replies = [
        AssistantReply(response="No hay un gráfico guardado en el resultado disponible.", suggested_stage="goal"),
        AssistantReply(
            response="El histograma de cantidad está guardado y su descriptor resume la forma de la distribución.",
            suggested_stage="goal",
        ),
    ]
    response = turn(content="Puedes explicarme los resultados")
    assert response.status_code == 200, response.text
    (first, _), (_, correction) = provider.contexts
    charts = first["analysis_results"][0]["components"][0]["charts"]
    assert charts and all("shape" in chart for chart in charts)
    assert {chart["kind"] for chart in charts} >= {"histograma", "caja"}
    assert "gráficos guardados" in correction
    assert "descriptor" in client.get(path).json()["messages"][-1]["content"]


def test_historical_and_private_charts_are_listed_without_inventing_shape(result_client):  # noqa: F811
    client, store, path, turn, run, provider = result_client
    conversation = store.data["conversations"][0]
    stored = store.data["analysis_runs"][0]
    historic = copy.deepcopy(stored)
    for detail in historic["result"]["components"][0]["chart_details"].values():
        detail.pop("shape")
    store.data["analysis_runs"][0] = historic
    charts = asyncio.run(saved_results_context(store, conversation, "Explícame los resultados"))[0]["components"][0][
        "charts"
    ]
    assert charts and all(chart["shape_missing"] == HISTORICAL_SHAPE for chart in charts)
    private = copy.deepcopy(stored)
    private["result"]["components"][0]["variables"][0]["column"] = "correo"
    store.data["analysis_runs"][0] = private
    charts = asyncio.run(saved_results_context(store, conversation, "Explícame los resultados"))[0]["components"][0][
        "charts"
    ]
    assert charts and all(set(chart) == {"number", "omitted"} for chart in charts)


def test_descriptor_values_can_be_cited_and_denials_are_rejected():
    shape = scatter_shape(np.arange(10.0), np.arange(10.0) ** 2)
    context = {
        "analysis_results": [
            {
                "components": [
                    {
                        "method": "pearson",
                        "statistics": {"pairs": [{"coefficient": shape["pearson_r"]}]},
                        "tables": [],
                        "charts": [{"number": 1, "kind": "dispersión", "shape": shape}],
                    }
                ]
            }
        ]
    }
    validate_numeric_claims(f"rho = {shape['spearman_rho']} y r = {shape['pearson_r']}", context)
    for text in ["No hay un gráfico de dispersión guardado.", "No dispongo de ningún gráfico para este resultado."]:
        with pytest.raises(PlanningError):
            validate_explanation(text, context)
    validate_explanation("No hay un histograma en este resultado; sí hay una dispersión.", context)
    validate_explanation("Ningún gráfico demuestra causalidad.", context)


@pytest.mark.parametrize(
    "skewness, text, accepted",
    [
        (1.4, "El histograma evidencia una asimetría positiva.", True),
        (-0.02, "La media es superior a la mediana, lo que evidencia una leve asimetría positiva.", False),
        (-0.9, "El histograma confirma una asimetría positiva.", False),
        (None, "La media supera a la mediana, lo que evidencia asimetría.", False),
    ],
)
def test_skewness_claims_must_match_the_histogram_descriptor(skewness, text, accepted):
    shape = {} if skewness is None else {"skewness": skewness}
    chart = {"number": 1, "kind": "histograma", "shape": shape}
    context = {"analysis_results": [{"components": [{"statistics": {}, "tables": [], "charts": [chart]}]}]}
    if accepted:
        validate_explanation(text, context)
    else:
        with pytest.raises(PlanningError):
            validate_explanation(text, context)
