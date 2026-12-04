"""Tipificación determinista: deducir lo deducible y preguntar solo lo ambiguo, con evidencia."""

import pytest
from test_statistics import job_for

from app.core.config import Settings
from app.models.chat import Plan
from app.services.methodology import validate_methodology
from app.services.planning_errors import PlanningError
from app.services.profiling import table_profile
from app.services.statistics.automatic import assess, independence_note, unit_evidence

SETTINGS = Settings(_env_file=None)


def profile(headers, rows):
    result = table_profile(headers, rows, SETTINGS, "csv")
    return result, {c["name"]: c for c in result["columns"]}


def test_ages_and_decimal_measures_are_quantitative_codes_stay_ambiguous():
    rows = [[18 + (i * 5) % 63, 1 + i % 2, 1 + i % 3, 1 + i % 5, 1.5 + (i % 4)] for i in range(120)]
    result, columns = profile(["age", "sexo", "grupo", "score", "dosis"], rows)
    assert columns["age"]["statistical_type"] == "quantitative"
    assert columns["age"]["type_evidence"].startswith("63 valores enteros entre 18 y 80")
    assert columns["dosis"]["statistical_type"] == "quantitative" and "decimales" in columns["dosis"]["type_evidence"]
    for name, evidence in [("sexo", "2 valores enteros entre 1 y 2"), ("score", "5 valores enteros entre 1 y 5")]:
        assert columns[name]["statistical_type"] == "categorical_or_ordinal"
        assert columns[name]["type_evidence"].startswith(evidence)
    assert "age" in result["numeric_variables"] and "age" not in result["categorical_variables"]


def test_narrow_integer_range_outside_code_values_is_a_discrete_measure():
    # Muestra pequeña de edades 18-25: menos de 12 valores distintos, pero no son códigos.
    _, columns = profile(["edad", "curso"], [[18 + i % 8, 1 + i % 4] for i in range(15)])
    assert columns["edad"]["statistical_type"] == "quantitative"
    assert "medida discreta" in columns["edad"]["type_evidence"]
    assert columns["curso"]["statistical_type"] == "categorical_or_ordinal"
    # Códigos dispersos (por ejemplo 100/200/300) no se convierten en medidas.
    _, columns = profile(["region"], [[100 * (1 + i % 3)] for i in range(30)])
    assert columns["region"]["statistical_type"] == "categorical_or_ordinal"
    # Un puntaje de instrumento con pocos valores sigue siendo una decisión del investigador.
    _, columns = profile(["puntaje_total"], [[40 + i] for i in range(12)])
    assert columns["puntaje_total"]["statistical_type"] == "categorical_or_ordinal"
    assert "puntaje de un instrumento" in columns["puntaje_total"]["type_evidence"]


def test_identifiers_and_measurement_structure_are_deduced():
    rows = [[i + 1, 1000 + i, 20 + i % 30] for i in range(40)]
    result, columns = profile(["Person ID", "registro", "age"], rows)
    assert columns["Person ID"]["possible_identifier"] and columns["Person ID"]["statistical_type"] == "identifier"
    assert columns["registro"]["possible_identifier"], "índice consecutivo por fila"
    assert not columns["age"]["possible_identifier"]
    (unique,) = [u for u in result["unit_structure"] if u["identifier"] == "Person ID"]
    assert unique["repeated"] is False and "no se detectan repeticiones" in unique["evidence"]

    _, columns = profile(["participant_id", "valor"], [[i // 2, i * 1.5] for i in range(40)])
    records = [{"participant_id": i // 2, "valor": i * 1.5} for i in range(40)]
    (repeated,) = unit_evidence(columns, records)
    assert repeated["repeated"] and repeated["distinct_identifiers"] == 20
    assert "No está confirmada" in independence_note([repeated])
    note = independence_note(unit_evidence(columns, [{"participant_id": i} for i in range(40)]))
    assert "no se detectan repeticiones" in note and "No está confirmada" not in note


def plan_with_group(file_id):
    return Plan.model_validate(
        {
            "schema_version": 1,
            "title": "Comparar por edad",
            "objective": "Comparar `peso` por `age`",
            "procedure": "group_comparison",
            "method": "ANOVA de Welch",
            "justification": "Comparar medias",
            "requirements": ["Revisar diseño"],
            "limitations": ["Sin causalidad"],
            "expected_outputs": ["Estadístico de prueba global"],
            "variables": [
                {"file_id": file_id, "sheet": "tabla", "column": "peso", "role": "outcome"},
                {"file_id": file_id, "sheet": "tabla", "column": "age", "role": "group"},
            ],
        }
    )


def test_proposal_cannot_use_a_quantitative_measure_as_grouping():
    _, columns = profile(["peso", "age"], [[50 + i * 0.7, 18 + i % 40] for i in range(80)])
    plan = plan_with_group("00000000-0000-4000-8000-000000000001")
    with pytest.raises(PlanningError, match="«age» es una medida cuantitativa"):
        validate_methodology(plan, lambda v: columns[v.column])


def test_execution_asks_before_grouping_by_a_measure():
    raw = "cantidad,estrato\n" + "".join(f"{i * 1.3},{18 + i % 25}\n" for i in range(60))
    job = job_for(raw.encode())
    job["plan"]["method"] = "ANOVA de Welch"
    prepared = assess(job)
    (question,) = [q for q in prepared["questions"] if q["subject"].endswith(":group_measure")]
    assert "«estrato» parece una medida cuantitativa" in question["prompt"]
    assert "25 valores enteros entre 18 y 42" in question["explanation"]
    assert prepared["status"] != "READY"
