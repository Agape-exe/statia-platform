"""TSV, XLS, SAV y DTA en todo el recorrido, y Excel como instrumento. Todos los archivos son sintéticos."""

import io
import json
from datetime import datetime
from types import SimpleNamespace

import pandas as pd
import pyreadstat
import pytest
import test_chat_terra
import test_correction_api
import xlwt
from fastapi import HTTPException
from openpyxl import Workbook, load_workbook
from test_chat_terra import attach, last, send

from app.core.config import Settings
from app.services.chat_context import (
    INSTRUMENT_CHARS,
    files_context,
    incomplete,
    notices,
    shared_instruments,
)
from app.services.formats import ACCEPTED, CONVERT
from app.services.instruments import TRUNCATED, extract_instrument

chat, corrections = test_chat_terra.api, test_correction_api.api
LABELS = {
    "column_labels": {"sexo": "Sexo del encuestado", "edad": "Edad en años", "id": "Código"},
    "variable_value_labels": {"sexo": {1: "Hombre", 2: "Mujer", 9: "No responde"}, "edad": {-1: "No sabe"}},
}
SEX = [1, 2, 1, 2, 9, 1, 2, 2]
AGES = [20, 31, 42, -1, 25, 36, 47, 58]


def frame():
    return pd.DataFrame({"id": [f"E{i}" for i in range(8)], "sexo": SEX, "edad": AGES})


def sav(tmp_path):
    path = tmp_path / "encuesta.sav"
    pyreadstat.write_sav(frame(), path, **LABELS, missing_ranges={"sexo": [9], "edad": [{"lo": -9, "hi": -1}]})
    return path.read_bytes()


def dta(tmp_path):
    """Los mismos datos con los perdidos propios de Stata: .a y .b."""
    path, data = tmp_path / "encuesta.dta", frame().astype({"sexo": object, "edad": object})
    data.loc[4, "sexo"], data.loc[3, "edad"] = "a", "b"
    labels = {"sexo": {1: "Hombre", 2: "Mujer", "a": "No responde"}, "edad": {"b": "No sabe"}}
    pyreadstat.write_dta(
        data,
        path,
        column_labels=LABELS["column_labels"],
        variable_value_labels=labels,
        missing_user_values={"sexo": ["a"], "edad": ["b"]},
    )
    return path.read_bytes()


def xls(sheets):
    book, style = xlwt.Workbook(), xlwt.easyxf(num_format_str="YYYY-MM-DD")
    for name, rows in sheets.items():
        tab = book.add_sheet(name)
        for i, row in enumerate(rows):
            for j, value in enumerate(row):
                if value is not None:
                    tab.write(i, j, value, *([style] if isinstance(value, datetime) else []))
    output = io.BytesIO()
    book.save(output)
    return output.getvalue()


def xlsx(sheets):
    book, output = Workbook(), io.BytesIO()
    book.remove(book.active)
    for name, rows in sheets.items():
        tab = book.create_sheet(name)
        for row in rows:
            tab.append(row)
    book.save(output)
    return output.getvalue()


BOOK = {
    "Personas": [
        ["id", "ingreso", "peso", "total"],
        *[[f"P{i}", datetime(2024, 3, i + 1), 60.5 + i, xlwt.Formula(f"C{i + 2}*2")] for i in range(9)],
    ],
    "Visitas": [["persona", "puntaje"], *[[f"P{i}", i % 4] for i in range(9)]],
}
SURVEY = [
    ["type", "name", "label::English (en)", "label::Español (es)", "hint", "constraint_message"],
    ["start", "inicio"],
    ["note", "nota", "Read this aloud", "Lee esto en voz alta"],
    ["select_one si_no", "consentimiento", "Do you agree to participate?", "¿Acepta participar?"],
    ["begin group", "g1", "Household", "Hogar"],
    ["select_one si_no", "tiene__agua", "Do you **have** water?", "¿Tiene agua?", "AYUDA", "VALIDACION"],
    ["select_multiple fuentes", "fuente", "Which sources?", "¿Qué fuentes?"],
    ["select_one afirmacion", "tiene_luz", "Do you have power?", "¿Tiene luz?"],
    ["integer", "miembros", "How many members?", "¿Cuántos miembros?"],
    ["end group"],
    ["calculate", "calc", "CALCULADO"],
]
CHOICES = [
    ["list_name", "name", "label::English (en)", "label::Español (es)"],
    *[
        [name, code, *text]
        for name in ("si_no", "afirmacion")
        for code, text in ((1, ("Yes", "Sí")), (0, ("No", "No")))
    ],
    ["fuentes", "rio", "River", "Río"],
    ["fuentes", "pozo", "Well", "Pozo"],
]
FORM = {"survey": SURVEY, "choices": CHOICES, "settings": [["form_title"], ["Encuesta de agua"]]}


def extract(kind, data):
    return extract_instrument(kind, data, Settings(_env_file=None))


def dataset(client, path, name, data):
    """Adjunta un dataset y devuelve su perfil."""
    remote = client.remote
    file = attach(client, path, name, data)
    remote.script = [{"respuesta": "Listo. ¿Qué análisis quieres hacer?"}]
    status, state = send(client, path, action="files_ready")
    assert status == "completed", state
    return file["id"], json.dumps(remote.bodies[-1]["input"], ensure_ascii=False)


@pytest.fixture
def ready(chat):
    client, store, remote, path = chat
    client.remote = remote
    return client, store, remote, path, f"/projects/{store.project_id}/files"


@pytest.mark.parametrize("kind", ["sav", "dta"])
def test_statistical_files_use_labels_and_declared_missing(ready, tmp_path, kind):
    client, store, remote, path, files = ready
    data = {"sav": sav, "dta": dta}[kind](tmp_path)
    no_answer, unknown = {"sav": ("9", "-1"), "dta": (".a", ".b")}[kind]
    file, context = dataset(client, path, f"encuesta.{kind}", data)
    assert "sexo «Sexo del encuestado»" in context and "valores: 1=Hombre | 2=Mujer" in context
    assert f"perdidos declarados: {no_answer}=No responde (1)" in context

    columns = {c["name"]: c for c in client.get(f"{files}/{file}/profile").json()["profile"]["columns"]}
    assert columns["sexo"]["statistical_type"] == "categorical_or_ordinal"
    assert (columns["sexo"]["missing"], columns["sexo"]["declared_missing"]) == (1, {no_answer: 1})
    assert (columns["edad"]["min"], columns["edad"]["max"], columns["edad"]["missing"]) == (20, 58, 1)

    explored = client.get(f"{files}/{file}/exploration").json()
    sex = next(c for c in explored["table"]["variables"] if c["name"] == "sexo")
    assert sex["label"] == "Sexo del encuestado"
    assert {"value": "Mujer (2)", "count": 4} in sex["categories"]
    assert sex["declared_missing"] == [{"value": f"No responde ({no_answer})", "count": 1}]
    # Ver datos enseña los códigos del original, también los perdidos.
    rows = json.dumps(client.get(f"{files}/{file}/rows").json())
    assert no_answer in rows and unknown in rows
    assert client.get(f"{files}/{file}/download").content == data

    code = 'statia.comparar_grupos("T1", respuesta="edad", grupo="sexo")\n'
    code += 'statia.descriptivos("T1", ["sexo"], filtros=[("sexo", "==", 2)])\nprint(statia.etiquetas("T1", "sexo"))'
    remote.script = ["python", (code, {"respuesta": "Listo."})]
    assert send(client, path, "Compara la edad por sexo")[0] == "completed"
    compared, described = [a["manifest"] for a in last(client, path)["analyses"]]
    assert [row[0] for row in compared["tablas"][0]["filas"]] == ["Hombre", "Mujer"]
    assert (compared["n_usado"], compared["n_excluido"]) == (6, 2)  # Sin «No responde» ni «No sabe».
    assert described["filtros"] == ["sexo = Mujer"] and described["n_usado"] == 4


def test_tsv_keeps_commas_and_reused_file_works_in_another_conversation(ready):
    client, store, remote, path, files = ready
    data = "id\tlugar\tpeso\n".encode() + b"".join(f"{i}\tLima, centro; sur\t{60 + i}\n".encode() for i in range(6))
    file, context = dataset(client, path, "datos.tsv", data)
    assert "lugar" in context and "Lima, centro; sur" in context
    other = client.post(f"/projects/{store.project_id}/conversations", json={}).json()["id"]
    other = f"/projects/{store.project_id}/conversations/{other}"
    remote.script = [{"respuesta": "Listo."}]
    status, state = send(client, other, action="reuse", file_ids=[file])
    assert status in (200, "completed"), state
    assert len(store.data["project_files"]) == 1


def test_xls_reads_every_sheet_dates_and_saved_values(ready):
    client, store, remote, path, files = ready
    data = xls(BOOK)
    file, context = dataset(client, path, "libro.xls", data)
    assert "T1 = " in context and "T2 = " in context and "Personas" in context and "Visitas" in context
    metadata = client.get(f"{files}/{file}/profile").json()
    columns = {c["name"]: c for c in metadata["sheet_profiles"][0]["profile"]["columns"]}
    assert columns["ingreso"]["statistical_type"] == "temporal" and columns["peso"]["max"] == 68.5
    page = client.get(f"{files}/{file}/rows", params={"sheet": "Visitas"})
    assert page.status_code == 200 and "P8" in page.text
    assert client.get(f"{files}/{file}/download").content == data
    remote.script = ["python", ('statia.descriptivos("T2", ["puntaje"])', {"respuesta": "Listo."})]
    assert send(client, path, "Describe el puntaje")[0] == "completed"
    assert last(client, path)["analyses"][0]["manifest"]["n_usado"] == 9


@pytest.mark.parametrize(("kind", "write"), [("xls", xls), ("xlsx", xlsx)])
def test_excel_role_depends_on_where_it_is_attached(ready, kind, write):
    client, store, remote, path, files = ready
    file = client.post(
        path + "/files", files={"file": (f"form.{kind}", write(FORM))}, data={"file_role": "instrument"}
    ).json()
    assert file["file_role"] == "instrument" and file["metadata"]["xlsform"]
    _, context = dataset(client, path, f"form.{kind}", write(FORM))
    # Adjunto como dataset, sus preguntas llegan enteras desde el primer mensaje.
    assert "formulario XLSForm adjunto como dataset; aquí están todas sus preguntas" in context
    assert context.count("miembros (número entero): How many members? / ¿Cuántos miembros?") == 2
    reply = last(client, path)["content"]
    assert f"«form.{kind}» parece un instrumento" in reply and "Uso sus preguntas" in reply
    remote.script = [{"respuesta": "Hola."}]
    assert send(client, path, "Hola")[0] == "completed"
    assert last(client, path)["content"] == "Hola."  # El aviso sale una sola vez.


@pytest.mark.parametrize(("kind", "write"), [("xls", xls), ("xlsx", xlsx)])
def test_xlsform_keeps_questions_codes_and_languages(kind, write):
    metadata = extract(kind, write(FORM))
    assert "\n".join(f["text"] for f in metadata["fragments"]).split("\n")[1:] == [
        "Sección: Household / Hogar",
        "tiene__agua (una opción; opciones «si_no»: 1=Yes / Sí | 0=No): Do you have water? / ¿Tiene agua?",
        "fuente (varias opciones; opciones «fuentes»: rio=River / Río | pozo=Well / Pozo): Which sources? / ¿Qué fuentes?",
        "tiene_luz (una opción; opciones «si_no»): Do you have power? / ¿Tiene luz?",
        "miembros (número entero): How many members? / ¿Cuántos miembros?",
    ]


def test_other_excel_instrument_is_read_in_sheet_order():
    sheets = {"Sección A": [["P1", "¿Edad?"], [], ["P2", "¿Sexo?", "1=F"]], "Sección B": [["P3", "¿Distrito?"]]}
    for kind, write in (("xls", xls), ("xlsx", xlsx)):
        text = "\n".join(f["text"] for f in extract(kind, write(sheets))["fragments"])
        assert text.index("Sección A") < text.index("P1 | ¿Edad?") < text.index("P2 | ¿Sexo? | 1=F")
        assert text.index("P2") < text.index("Sección B") < text.index("P3 | ¿Distrito?")


def instrument(name, size, **metadata):
    text = (name * size)[:size]
    return {
        "id": name,
        "original_name": f"{name}.pdf",
        "file_role": "instrument",
        "metadata": {"fragments": [{"text": text}], **metadata},
    }


def test_instrument_budget_is_shared_and_cut_is_marked():
    short, long = instrument("a", 1000), instrument("b", INSTRUMENT_CHARS - 1000)
    assert INSTRUMENT_CHARS == 80_000 and not notices([short, long])
    assert [limit for *_, limit in shared_instruments([long, short])] == [79_000, 1000]
    longer = instrument("c", 90_000)
    assert [limit for *_, limit in shared_instruments([short, longer])] == [1000, 79_000]
    # No falta nada que avisar a la persona: el modelo sabe que debe leer el archivo completo.
    assert not notices([short, longer])
    for cut in (longer, instrument("d", 10, warnings=[TRUNCATED]), instrument("e", 10, pages_failed=[2])):
        assert incomplete([short, cut]) == [cut]
        context = files_context([short, cut], [], [])
        assert f'statia.leer_instrumento("{cut["original_name"]}")' in context and 'instrumento("a.pdf")' not in context


@pytest.mark.parametrize("name", ["guia.doc", "datos.ods", "foto.png", "foto.jpeg"])
def test_unsupported_formats_say_what_to_convert_to(ready, corrections, name):
    client, _, _, path, _ = ready
    for role in ("instrument", "dataset"):
        response = client.post(path + "/files", files={"file": (name, b"x")}, data={"file_role": role})
        assert (response.status_code, response.json()["detail"]) == (422, CONVERT[name.split(".")[1]])
    response = corrections[0].post(corrections[4], files={"file": (name, b"x")})
    assert response.json()["detail"] == CONVERT[name.split(".")[1]]
    assert any(target in CONVERT[name.split(".")[1]] for target in ("DOCX", "XLSX"))


def test_unknown_and_damaged_files_are_rejected(ready):
    client, _, _, path, _ = ready
    response = client.post(path + "/files", files={"file": ("a.xyz", b"x")}, data={"file_role": "dataset"})
    assert response.json()["detail"] == ACCEPTED
    for kind in ("xlsx", "xls", "sav", "dta"):
        file = {"file": (f"roto.{kind}", b"no es un archivo valido" * 50)}
        response = client.post(path + "/files", files=file, data={"file_role": "dataset"})
        assert response.status_code == 422 and "uárdalo" in response.json()["detail"], kind


def test_limits_apply_to_statistical_files(tmp_path):
    from app.services.statfiles import StatFile

    sav(tmp_path)
    base = {"max_rows": 100, "max_columns": 100, "max_xlsx_expanded_bytes": 10**6}
    for limit in ({"max_rows": 7}, {"max_columns": 2}, {"max_xlsx_expanded_bytes": 100}):
        with pytest.raises(HTTPException) as error:
            StatFile(tmp_path / "encuesta.sav", "sav", SimpleNamespace(**{**base, **limit}))
        assert error.value.status_code == 422


def corrected(api, name, data, selected=None):
    client, _, remote, _, base = api
    remote.review = {"summary": "Revisado.", "corrections": [], "merges": []}
    url = test_correction_api.start(client, base, data, name)
    job = test_correction_api.wait(client, url)
    assert job["status"] == "listo", job
    found = [c["id"] for sheet in job["diagnosis"]["sheets"] for c in sheet["corrections"]]
    client.post(url + "/corrections", json={"selected": selected or found})
    job = test_correction_api.wait(client, url)
    assert job["status"] == "corregido", job
    return job, found, client.get(url + "/file")


def test_correction_delivers_xlsx_for_sav_with_labels_and_keeps_declared_codes(corrections, tmp_path):
    data = frame().assign(lugar=["Lima", " lima", "Lima", "Cusco", "Cusco", "Lima", "Lima", "NA"])
    path = tmp_path / "e.sav"
    pyreadstat.write_sav(data, path, **LABELS, missing_ranges={"sexo": [9], "edad": [{"lo": -9, "hi": -1}]})
    job, found, file = corrected(corrections, "e.sav", path.read_bytes())
    assert (job["file_type"], job["converted_from"]) == ("xlsx", "sav")
    assert "e-corregido.xlsx" in file.headers["content-disposition"]
    book = load_workbook(io.BytesIO(file.content))
    assert book.sheetnames == ["Datos", "Etiquetas"]
    rows = list(book["Datos"].iter_rows(values_only=True))
    assert [r[1] for r in rows[1:]] == SEX and [r[2] for r in rows[1:]] == AGES
    assert rows[2][3] == "Lima" and rows[8][3] is None
    assert ("sexo", "Sexo del encuestado", "9", "No responde", "Sí") in list(book["Etiquetas"].values)


def test_correction_reads_xls_and_writes_tsv(corrections):
    sheets = {"Uno": [["id", "lugar"], *[[i, v] for i, v in enumerate(["Lima", " Lima", "NA", "Lima", "Cusco"])]]}
    job, _, file = corrected(corrections, "libro.xls", xls(sheets))
    assert job["converted_from"] == "xls"
    assert [r[1] for r in load_workbook(io.BytesIO(file.content))["Uno"].values][1:4] == ["Lima", "Lima", None]
    job, _, file = corrected(corrections, "d.tsv", b"id\tlugar\n1\tLima, sur\n2\tNA\n3\tLima, sur\n4\tCusco\n")
    assert (job["file_type"], job["converted_from"]) == ("tsv", None)
    assert file.content == b"id\tlugar\n1\tLima, sur\n2\t\n3\tLima, sur\n4\tCusco\n"
