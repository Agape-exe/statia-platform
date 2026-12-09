"""Módulo verificado de «Corregir dataset»: problemas sintéticos conocidos y correcciones exactas."""

import csv
import io
import json
from datetime import datetime

import pytest
from openpyxl import Workbook, load_workbook

from app.services import correction_functions as functions
from app.services.correction_worker import verify

LIMITS = {"rows": 1000, "columns": 100, "cells": 100_000}
# Columna 8 vacía y sin título; «sede» repetido; fila 6 vacía; fila 8 repite la 2.
CSV = (
    "id;edad;peso;sede;sede;fecha; nota ;;codigo\n"
    "1;20;60,5;Lima;A;25/03/2024;NA;;007\n"
    "2;21;70,25; lima;A;2024-03-26;15;;008\n"
    "3;22;80,0;LIMA;B;27/03/2024;-;;009\n"
    "4;23;65,5;Cusco;B;28/03/2024;12;;010\n"
    ";;;;;;;;\n"
    "5;;71,0;Cusco;A;31/02/2024;14;;011\n"
    "1;20;60,5;Lima;A;25/03/2024;NA;;007\n"
    "6;24;72,0;Lima;B;01/04/2024;13;;012\n"
    "7;25;68,0;Lima;B;02/04/2024;13;;013\n"
    "8;26;69,0;Lima;B;03/04/2024;13;;014\n"
    "9;999;69,5;Cusco;B;04/04/2024;13;;015\n"
).encode()


def summary(sheet):
    return {c["kind"]: (c["count"], [x["name"] for x in c["columns"]]) for c in sheet["corrections"]}


def every_id(diagnosis):
    return [c["id"] for s in diagnosis["sheets"] for c in s["corrections"]]


def pending(changes):
    return {(p["kind"], p["column"]): p["count"] for s in changes["sheets"] for p in s["pending"]}


def run(path, selected, adjust=None, **order):
    """Corrige, pasa el verificador del servidor y comprueba que el original no cambió."""
    before, output = path.read_bytes(), path.with_name("corregido" + path.suffix)
    order = {"limits": LIMITS, "selected": selected, **order}
    changes = functions.correct(str(path), str(output), order, adjust and functions.compile_adjust(adjust))
    assert path.read_bytes() == before
    changes = json.loads(json.dumps(changes))
    verify(str(path), str(output), changes, selected, bool(adjust))
    return output, changes


def test_csv_known_problems_and_exact_corrections(tmp_path):
    path = tmp_path / "sucio.csv"
    path.write_bytes(CSV)
    diagnosis = functions.diagnose(str(path), LIMITS)
    sheet = diagnosis["sheets"][0]
    assert summary(sheet) == {
        "marcadores": (3, ["nota"]),
        "coma_decimal": (10, ["peso"]),
        "fechas": (8, ["fecha"]),
        "categorias": (2, ["sede"]),
        "encabezados": (2, ["sede (2)", "nota"]),
        "filas_vacias": (1, []),
        "filas_repetidas": (1, []),
        "columnas_vacias": (1, ["columna_8"]),
    }
    assert next(c for c in sheet["corrections"] if c["kind"] == "filas_repetidas")["recommended"]
    notes = {(n["kind"], n["column"], n["count"], *n["examples"]) for n in sheet["notes"]}
    assert notes == {("fechas_invalidas", "fecha", 1, "31/02/2024"), ("valores_raros", "edad", 1, "999")}
    assert {m["column"]: m["count"] for m in sheet["missing"]} == {"edad": 1, "nota": 3}

    output, changes = run(path, every_id(diagnosis))
    rows = list(csv.reader(io.StringIO(output.read_text(encoding="utf-8")), delimiter=";"))
    assert rows[0] == ["id", "edad", "peso", "sede", "sede (2)", "fecha", "nota", "codigo"]
    assert rows[1:6] == [
        ["1", "20", "60.5", "Lima", "A", "2024-03-25", "", "007"],
        ["2", "21", "70.25", "Lima", "A", "2024-03-26", "15", "008"],
        ["3", "22", "80.0", "Lima", "B", "2024-03-27", "", "009"],
        ["4", "23", "65.5", "Cusco", "B", "2024-03-28", "12", "010"],
        # Ni el vacío de edad ni la fecha imposible se inventan; 999 tampoco se toca.
        ["5", "", "71.0", "Cusco", "A", "31/02/2024", "14", "011"],
    ]
    assert len(rows) == 10 and rows[-1][1] == "999"
    assert changes["sheets"][0]["removed_rows"] == {"filas_vacias": [5], "filas_repetidas": [7]}
    # Con todo aplicado solo quedan los avisos.
    assert pending(changes) == {
        ("fechas_invalidas", "fecha"): 1,
        ("valores_raros", "edad"): 1,
        ("ausentes", "edad"): 1,
        ("ausentes", "nota"): 2,
    }


def test_reads_and_names_columns_like_the_data_view(tmp_path):
    """UTF-16, barras verticales, un título antes del encabezado y columnas sin nombre o repetidas."""
    from app.core.config import Settings
    from app.services.profiling import inspect_file

    data = "Encuesta 2024\n\n|edad|edad|x\n0|20|21|a\n1|22|23|b\n".encode("utf-16")
    path = tmp_path / "datos.csv"
    path.write_bytes(data)
    assert functions.csv_format(str(path))["delimiter"] == "|"
    source = functions.Source(str(path), LIMITS)
    sheet = functions.Sheet(0, "tabla", *source.grid("tabla"), True)
    expected = [c["name"] for c in inspect_file("datos.csv", data, "dataset", Settings())["profile"]["columns"]]
    assert list(sheet.labels.values()) == expected == ["columna_1", "edad", "edad (2)", "x"]


@pytest.mark.parametrize(
    "forms, expected",
    [
        ({"lima": 15, "Lima": 2, "LIMA": 7}, "Lima"),
        ({"LIMA": 9, "lima": 1}, "Lima"),
        ({"Peru": 9, "PERÚ": 1}, "Perú"),
        ({"Sí": 1, "SI": 5, "si": 5}, "Sí"),
        ({"Lima.": 3, "lima": 1}, "Lima"),
        ({"San Juan": 1, "SAN JUAN": 8}, "San Juan"),
        ({"MUY DE ACUERDO": 4, "muy de acuerdo": 5}, "Muy de acuerdo"),
        ({"GRUPO A": 1, "grupo a": 5}, "Grupo A"),
        # Siglas y códigos.
        ({"UNI": 2, "uni": 9}, "UNI"),
        ({"UNI": 9, "Uni": 1}, "UNI"),
        ({"F": 1, "f": 5}, "F"),
        ({"PUCP": 1, "pucp": 5}, "PUCP"),
        ({"UNMSM": 1, "unmsm": 5}, "UNMSM"),
        ({"B12": 1, "b12": 5}, "B12"),
        # Una sola forma o un estilo uniforme no se tocan.
        ({"LIMA": 9}, "LIMA"),
        ({"cafe": 5, "café": 1}, "café"),
    ],
)
def test_best_written_form_wins_over_the_most_repeated(forms, expected):
    assert functions.best_form(forms) == expected


def test_only_selected_corrections_are_applied(tmp_path):
    path = tmp_path / "sucio.csv"
    path.write_bytes(CSV)
    output, changes = run(path, ["h0.categorias"])
    expected = CSV.replace(b"; lima;", b";Lima;").replace(b";LIMA;", b";Lima;")
    assert output.read_bytes() == expected
    assert changes["sheets"][0]["columns"] == [
        {"position": 3, "name": "sede", "total": 2, "actions": {"categorias": 2}}
    ]
    left = pending(changes)
    assert ("categorias", "sede") not in left
    assert left["coma_decimal", "peso"] == 10 and left["fechas", "fecha"] == 8 and left["marcadores", "nota"] == 3
    assert left["filas_vacias", None] == left["filas_repetidas", None] == left["encabezados", "nota"] == 1
    assert left["columnas_vacias", "columna_8"] == 1
    assert run(path, [])[0].read_bytes() == CSV


def test_ambiguous_values_are_reported_and_never_changed(tmp_path):
    path = tmp_path / "dudas.csv"
    # Con pistas opuestas (día 25 y mes 25) tampoco se ofrece leerlas de una sola forma.
    dates = ["25/03/2024", "03/25/2024", "02/03/2024", "03/04/2024", "04/05/2024", "05/06/2024"]
    rows = [f'{dates[i - 1]},"{i},234",{i}%,{"x" if i == 1 else i}' for i in range(1, 7)]
    path.write_text("fecha,miles,tasa,mezcla\n" + "\n".join(rows), encoding="utf-8")
    sheet = functions.diagnose(str(path), LIMITS)["sheets"][0]
    assert sheet["corrections"] == []
    assert {(n["kind"], n["column"], n["count"]) for n in sheet["notes"]} == {
        ("fechas_ambiguas", "fecha", 6),
        ("numeros_ambiguos", "miles", 6),
        ("tipos_mezclados", "mezcla", 1),
    }


def test_unclear_dates_are_an_unmarked_option_read_as_day_month_year(tmp_path):
    data = "id,fecha\n" + "".join(f"{i},0{i}/0{i + 1}/2026\n" for i in range(1, 6))
    path = tmp_path / "fechas.csv"
    path.write_text(data, encoding="utf-8")
    sheet = functions.diagnose(str(path), LIMITS)["sheets"][0]
    (option,) = sheet["corrections"]
    assert (option["id"], option["count"], option["recommended"]) == ("h0.fechas_dia_mes", 5, False)
    assert sheet["notes"] == []
    output, changes = run(path, [])
    assert output.read_text(encoding="utf-8") == data and pending(changes) == {("fechas_dia_mes", "fecha"): 5}
    output, changes = run(path, ["h0.fechas_dia_mes"])
    assert "\n2,2026-03-02\n" in output.read_text(encoding="utf-8") and pending(changes) == {}

    book = Workbook()
    for line in data.splitlines():
        book.active.append(line.split(","))
    book.save(path := tmp_path / "fechas.xlsx")
    output, _ = run(path, ["h0.fechas_dia_mes"])
    assert load_workbook(output).active["B3"].value == datetime(2026, 3, 2)


def workbook(path):
    book = Workbook()
    first = book.active
    first.title = "Encuesta"
    first.append(["Resultados de la encuesta"])  # Título encima de la tabla: se conserva.
    first.append(["edad", "ingreso", "fecha", "sexo", "activo", "dni", "vacia", "formula"])
    for i in range(10):
        first.append(
            [
                str(20 + i) if i < 4 else 20 + i,
                f"{i},5" if i < 3 else i + 0.5,
                f"{13 + i}/02/2024" if i < 2 else datetime(2024, 2, 13 + i),
                ["F", "Femenino", "femenino", "Masculino"][i % 4],
                i % 2 == 0,
                f"0{i}345678",
                None,
                "#N/A" if i == 0 else None,
            ]
        )
    second = book.create_sheet("Notas")
    second.append(["Solo una columna de texto"])
    third = book.create_sheet("Limpia")
    third.sheet_state = "hidden"
    for row in (["a", "b"], [1, "=texto"], [2, "y"]):
        third.append(row)
    third["B2"].data_type = "s"
    book.save(path)


def test_xlsx_multisheet_types_merges_and_untouched_sheets(tmp_path):
    path = tmp_path / "sucio.xlsx"
    workbook(path)
    diagnosis = functions.diagnose(str(path), LIMITS)
    first, notes, clean = diagnosis["sheets"]
    assert summary(first) == {
        "numero_texto": (4, ["edad"]),
        "coma_decimal": (3, ["ingreso"]),
        "fechas": (2, ["fecha"]),
        "categorias": (2, ["sexo"]),
        "columnas_sin_datos": (1, ["vacia"]),
    }
    assert first["header_row"] == 2 and not notes["tabular"] and clean["corrections"] == []
    assert [n["kind"] for n in first["notes"]] == ["errores_excel"]
    merges = [{"sheet": 0, "position": 3, "from": ["F"], "to": "Femenino"}]
    output, changes = run(path, [*every_id(diagnosis), "h0.variantes"], merges=merges)
    book = load_workbook(output)
    rows = list(book["Encuesta"].iter_rows(values_only=True))
    assert rows[0][0] == "Resultados de la encuesta"
    assert rows[1] == ("edad", "ingreso", "fecha", "sexo", "activo", "dni", "formula")
    assert rows[2] == (20, 0.5, datetime(2024, 2, 13), "Femenino", True, "00345678", None)
    assert rows[11] == (29, 9.5, datetime(2024, 2, 22), "Femenino", False, "09345678", None)
    assert {row[3] for row in rows[2:]} == {"Femenino", "Masculino"}
    assert list(book["Limpia"].values) == [("a", "b"), (1, "=texto"), (2, "y")]
    assert book["Limpia"]["B2"].data_type == "s" and book["Limpia"].sheet_state == "hidden"
    sexo = next(c for c in changes["sheets"][0]["columns"] if c["name"] == "sexo")
    assert sexo["total"] == 5 and sum(sexo["actions"].values()) == 5
    assert ("variantes", "sexo") not in pending(changes)
    # Sin unir las abreviaturas, siguen pendientes aunque se igualen las mayúsculas.
    left = pending(run(path, ["h0.categorias"], merges=merges)[1])
    assert left["variantes", "sexo"] == 3 and ("categorias", "sexo") not in left


def test_free_instruction_is_measured_and_cannot_restructure(tmp_path):
    path = tmp_path / "sucio.csv"
    path.write_bytes(CSV)
    adjust = (
        "def ajustar(hoja, tabla):\n"
        "    tabla['edad'] = pd.to_numeric(tabla['edad'])\n"
        "    tabla.loc[tabla['edad'] == 999, 'edad'] = None\n"
        "    return tabla[tabla['id'] != '4'].drop(columns='codigo')\n"
    )
    _, changes = run(path, ["h0.filas_vacias", "h0.marcadores"], adjust, omit=[["h0.marcadores", "nota"]])
    sheet = changes["sheets"][0]
    assert sheet["removed_rows"] == {"filas_vacias": [5], "indicacion": [4]}
    assert sheet["removed_columns"] == [{"position": 8, "name": "codigo", "kind": "indicacion"}]
    assert sheet["columns"] == [{"position": 1, "name": "edad", "total": 1, "actions": {"indicacion": 1}}]
    # La indicación vació el 999: deja de ser un valor extremo y pasa a ser un ausente.
    left = pending(changes)
    assert ("valores_raros", "edad") not in left and left["ausentes", "edad"] == 2 and left["marcadores", "nota"] == 3
    for body in ("return tabla.iloc[::-1]", "return tabla.assign(nueva=1)", "return tabla['no existe']"):
        with pytest.raises(functions.AdjustError):
            run(path, [], f"def ajustar(hoja, tabla):\n    {body}\n")


def test_entry_point_always_leaves_a_json(tmp_path, capsys):
    path, order, result = tmp_path / "d.csv", tmp_path / "orden.json", tmp_path / "r.json"
    path.write_bytes(CSV)
    job = {"action": "diagnosticar", "source": str(path), "result": str(result), "limits": LIMITS}
    order.write_text(json.dumps(job), encoding="utf-8")
    functions.ejecutar(str(order))
    assert json.loads(result.read_text(encoding="utf-8"))["sheets"][0]["rows"] == 10
    assert "h0.categorias" in capsys.readouterr().out
    order.write_text(json.dumps({**job, "limits": {**LIMITS, "columns": 2}}), encoding="utf-8")
    functions.ejecutar(str(order))
    assert json.loads(result.read_text(encoding="utf-8")) == {
        "error": "invalid",
        "message": "El archivo supera el máximo de 2 columnas.",
    }
