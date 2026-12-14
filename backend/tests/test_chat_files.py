"""Originales, instrumentos completos, resultados mostrados y semilla del chat. Todos los datos son sintéticos."""

import hashlib
import io
import json
import re
import subprocess
import sys
from datetime import datetime

import numpy as np
import pytest
import test_chat_terra
import xlwt
from fastapi import HTTPException
from scipy import stats
from test_chat_terra import CSV, WELCH, attach, last, measures, send
from test_formats import FORM, dta, sav, xls, xlsx
from test_instruments import docx

from app.services import chat as chat_module
from app.services import chat_functions
from app.services.chat_context import displayed, shown_context

api = test_chat_terra.api
READ = """
original = statia.cargar_original("{table}"{more})
print(original.columns.tolist())
fila = original.iloc[-1]
statia.registrar("exploracion", "Última fila", original, ["{column}"], "lectura", len(original),
                 {{"Fila": {{"Filas": len(original), "Valor": fila["{column}"]}}}})"""


def context(remote):
    return json.dumps(remote.bodies[-1]["input"], ensure_ascii=False)


def uploaded(remote, ending):
    folder = next(iter(remote.containers.values()))
    return [f for f in folder.iterdir() if f.name.endswith(ending)]


@pytest.fixture(autouse=True)
def without_waits(monkeypatch):
    monkeypatch.setattr(chat_module, "RETRY_WAITS", (0, 0))


# 1. XLS y SAV


def test_xls_original_opens_in_the_container_with_the_uploaded_reader(api):
    client, store, remote, path = api
    rows = [["id", "ingreso", "peso", "nota"], *[[i, datetime(2024, 3, i + 1), 60.5 + i, None] for i in range(9)]]
    rows.append(["último", datetime(2024, 12, 31), xlwt.Formula("1/0"), True])
    data = xls({"Otra": [["a"], [1]], "Personas": rows})
    attach(client, path, "libro.xls", data)
    remote.script = ["python", (READ.format(table="T2", column="id", more=""), {"respuesta": "Listo."})]
    status, state = send(client, path, "¿Cuál es el último id?")
    assert status == "completed", state
    assert measures(last(client, path)["analyses"][0], "Fila") == {"Filas": 10, "Valor": "último"}
    assert "Aviso" not in last(client, path)["content"]

    # El original viaja intacto y el lector basta por sí solo: con -S no hay paquetes instalados.
    original, reader = uploaded(remote, "-libro.xls")[0], uploaded(remote, "xlrd.zip")[0]
    assert original.read_bytes() == data == next(iter(store.originals.values()))
    code = (
        f"import sys; sys.path.append(r'{reader}'); import xlrd; tab = xlrd.open_workbook(r'{original}')"
        ".sheet_by_name('Personas'); print(xlrd.__file__, tab.nrows, tab.cell_value(1, 2))"
    )
    output = subprocess.run([sys.executable, "-S", "-c", code], capture_output=True, text=True, check=True).stdout
    assert "xlrd.zip" in output and output.split()[-2:] == ["11", "60.5"]
    assert chat_functions.xls_rows(original, "Personas")[1] == [0, datetime(2024, 3, 1), 60.5, None]


def test_xlsx_with_xls_extension_is_recognized(tmp_path):
    (tmp_path / "falso.xls").write_bytes(xlsx({"Hoja": [["id", "peso"], [2, 99]]}))
    assert chat_functions.excel_rows(tmp_path / "falso.xls", "Hoja")[-1] == [2, 99]


def test_sav_travels_as_a_complete_workbook_with_its_labels(api, tmp_path):
    client, store, remote, path = api
    data = sav(tmp_path)
    attach(client, path, "encuesta.sav", data)
    code = READ.format(table="T1", column="edad", more="")
    code += '\netiquetas = statia.cargar_original("T1", hoja="Etiquetas")\nprint(etiquetas.to_csv())'
    code += '\nstatia.registrar("exploracion", "Etiquetas", etiquetas, ["sexo"], "lectura", 1, {"Perdidos": {"No responde": '
    code += 'etiquetas.loc[etiquetas["Etiqueta del valor"] == "No responde", "Perdido declarado"].iloc[0]}}, n_total=1)'
    remote.script = ["python", (code, {"respuesta": "Listo."})]
    status, state = send(client, path, "¿Cuál es la última edad?")
    assert status == "completed", state
    read, labels = last(client, path)["analyses"]
    # 58 está en la última fila; la copia conserva también los códigos declarados como perdidos.
    assert measures(read, "Fila") == {"Filas": 8, "Valor": 58}
    assert measures(labels, "Perdidos") == {"No responde": "Sí"}
    assert [f.suffix for f in uploaded(remote, "encuesta.sav.xlsx")] == [".xlsx"] and not uploaded(remote, ".sav")
    assert store.originals[next(iter(store.originals))] == data


def test_a_sav_that_cannot_be_converted_uses_the_copy_without_waiting_again(api, tmp_path, monkeypatch):
    client, _, remote, path = api
    attach(client, path, "encuesta.sav", sav(tmp_path))
    waits = []

    async def slow(*args):
        waits.append(args)
        raise HTTPException(504, "Tardó demasiado.")

    monkeypatch.setattr(client.app.state.chat, "as_workbook", slow)
    code = 'statia.descriptivos("T1", ["edad"])'
    remote.script = ["python", (code, {"respuesta": "Listo."}), (code, {"respuesta": "Listo."})]
    assert send(client, path, "Describe la edad")[0] == "completed"
    assert "todas las filas y columnas" in last(client, path)["content"]
    assert send(client, path, "Otra vez")[0] == "completed"
    assert last(client, path)["content"] == "Listo.\n\n{{tabla:1.1}}" and len(waits) == 1


def test_stata_original_still_opens(api, tmp_path):
    client, _, remote, path = api
    attach(client, path, "encuesta.dta", dta(tmp_path))
    remote.script = ["python", (READ.format(table="T1", column="edad", more=""), {"respuesta": "Listo."})]
    assert send(client, path, "¿Última edad?")[0] == "completed"
    assert measures(last(client, path)["analyses"][0], "Fila") == {"Filas": 8, "Valor": 58}


# Originales que no se pueden adjuntar


def failing(method, times):
    calls = []

    async def wrapped(*args, **kwargs):
        calls.append(args)
        if len(calls) <= times:
            raise HTTPException(502, "Se interrumpió la conexión.")
        return await method(*args, **kwargs)

    return wrapped, calls


def test_a_download_is_retried_before_warning(api, monkeypatch):
    client, store, remote, path = api
    attach(client, path)
    wrapped, calls = failing(store.download_to, 2)
    monkeypatch.setattr(store, "download_to", wrapped)
    remote.script = ["python", (WELCH, {"respuesta": "Listo."})]
    assert send(client, path, "Compara")[0] == "completed"
    assert len(calls) >= 3 and last(client, path)["content"] == "Listo.\n\n{{tabla:1.1}}"
    assert uploaded(remote, "pesos.csv")


def test_a_lost_original_is_announced_once_and_the_copy_is_used(api, monkeypatch):
    client, store, remote, path = api
    attach(client, path)
    upload = client.app.state.code_interpreter.upload
    calls = []

    async def without_originals(container, name, source):
        if name.startswith("original-"):
            calls.append(name)
            raise HTTPException(502, "x")
        return await upload(container, name, source)

    monkeypatch.setattr(client.app.state.code_interpreter, "upload", without_originals)
    remote.script = ["python", (WELCH, {"respuesta": "Listo."}), (WELCH, {"respuesta": "Otra vez."})]
    assert send(client, path, "Compara")[0] == "completed"
    content = last(client, path)["content"]
    assert len(calls) == 3 and len(last(client, path)["analyses"]) == 1
    assert "no pude adjuntar el archivo original de «pesos.csv»" in content and "todas las filas y columnas" in content
    assert send(client, path, "Repite")[0] == "completed"
    assert last(client, path)["content"] == "Otra vez.\n\n{{tabla:1.1}}"  # No falta ningún dato: no se repite el aviso.


def test_lost_data_or_questions_are_announced_every_time(api, monkeypatch):
    client, store, remote, path = api
    attach(client, path, "largo.csv", b"id,nota\n1," + b"x" * 2001 + b"\n2,corta\n")
    instrument = client.post(
        path + "/files", files={"file": ("largo.docx", docx(LONG))}, data={"file_role": "instrument"}
    )
    assert instrument.status_code == 201, instrument.text

    async def refuse(*args, **kwargs):
        raise HTTPException(422, "no disponible")

    monkeypatch.setattr(store, "download_to", refuse)
    for _ in range(2):
        remote.script = ["python", ('statia.cargar_original("T1")', {"respuesta": "No pude."})]
        assert send(client, path, "Cuenta las notas")[0] == "completed"
        client.app.state.chat.environments.clear()
        content = last(client, path)["content"]
        assert "no pude abrir «largo.csv»" in content and "sus datos no están incluidos" in content
        assert "puede faltar alguna pregunta" in content


# 2. Qué se mostró

SHOWN = """
datos = statia.cargar("T1")
import matplotlib.pyplot as plt
figura, ejes = plt.subplots(); ejes.plot([1, 2], [1, 2])
statia.registrar("descriptivo", "Ingresos", datos, ["peso"], "suma", len(datos), {"Ingresos por país": {"Perú": 5},
    "Detalle interno": {"x": 3}})
statia.registrar("descriptivo", "Meses", datos, ["peso"], "suma", len(datos), {"Valores por mes": {"Enero": 7}},
    {"Ingresos por mes": figura})"""


def test_the_model_knows_which_table_and_chart_were_shown(api):
    client, store, remote, path = api
    attach(client, path)
    answer = "Por país:\n{{tabla:1.1}}\nPor mes:\n{{grafico:2.1}}"
    remote.script = ["python", (SHOWN, {"respuesta": answer})]
    assert send(client, path, "Ingresos por país y un gráfico por mes")[0] == "completed"
    assert "todavía ninguna tabla" in context(remote)
    client.app.state.chat.environments.clear()
    remote.script = [{"respuesta": "Es el gráfico por mes."}]
    assert send(client, path, "Explícame el gráfico")[0] == "completed"
    found = remote.bodies[-1]["input"][-2]["content"]
    assert (
        "Al responder a «Ingresos por país y un gráfico por mes»: tabla «Ingresos por país» (Resultado 1); "
        "gráfico «Ingresos por mes» (Resultado 2)"
    ) in found
    assert "«La tabla», sin más señas, es tabla «Ingresos por país» (Resultado 1): no preguntes cuál." in found
    assert "«El gráfico», sin más señas, es gráfico «Ingresos por mes» (Resultado 2): no preguntes cuál." in found
    # Lo que no se mostró consta como tal, para no ofrecerlo.
    assert '"guardado_sin_mostrar": ["Detalle interno"]' in found
    assert '"guardado_sin_mostrar": ["Valores por mes"]' in found and '"graficos": ["Ingresos por mes"]' in found


def test_only_several_of_the_same_kind_in_the_last_answer_are_ambiguous():
    def analysis(message, tables, charts=()):
        named = {"tablas": [{"titulo": t} for t in tables], "graficos": [{"titulo": c} for c in charts]}
        return {"message_id": message, "manifest": named}

    def answer(name, content, inline=True):
        return {"id": name, "role": "assistant", "content": content, "metadata": {"inline_results": inline}}

    asked = {"id": "u", "role": "user", "content": "Pide"}
    analyses = [analysis("m1", ["A"], ["G1", "G2"]), analysis("m2", ["B"]), analysis("m2", ["C"], ["G3"])]
    first = [
        asked,
        answer("m1", "{{grafico:1.1}} {{grafico:1.2}}"),
        {"id": "m0", "role": "assistant", "content": "Hola"},
    ]
    text = shown_context(displayed(first, analyses))
    assert "«El gráfico», sin más señas, puede ser: gráfico «G1» (Resultado 1); gráfico «G2» (Resultado 1)." in text
    assert "«La tabla»: todavía no se ha mostrado." in text and "«A»" not in text
    # La última respuesta con gráfico tiene uno solo, aunque antes hubiera varios.
    text = shown_context(
        displayed([*first, asked, answer("m2", "{{tabla:2.1}} {{grafico:2.1}} {{tabla:9.9}}")], analyses)
    )
    assert "es gráfico «G3» (Resultado 3): no preguntes cuál" in text and "es tabla «C» (Resultado 3)" in text
    # Las respuestas antiguas, sin marcadores, lo mostraban todo.
    text = shown_context(displayed([asked, answer("m2", "Texto", inline=False)], analyses))
    assert "puede ser: tabla «B» (Resultado 2); tabla «C» (Resultado 3)" in text


# 3. Instrumentos completos

LONG = [f"Pregunta {i}. ¿Con qué frecuencia ocurre la situación número {i} en su hogar?" for i in range(1, 1400)]
LONG.append("Pregunta final. Escala de 1 a 7391 puntos.")


def test_a_form_attached_as_dataset_can_be_compared_from_the_first_message(api, monkeypatch):
    client, store, remote, path = api
    attach(client, path, "form.xls", xls(FORM))
    wide = ",".join(f"columna_numero_{i}" for i in range(700))
    attach(client, path, "datos.csv", f"{wide}\n{','.join('1' * 700)}\n{','.join('2' * 700)}\n".encode())
    downloads, download = [], store.download_to

    async def counted(storage_path, *args, **kwargs):
        downloads.append(storage_path)
        return await download(storage_path, *args, **kwargs)

    monkeypatch.setattr(store, "download_to", counted)
    remote.script = [{"respuesta": "Corresponde."}, {"respuesta": "Hola."}]
    assert send(client, path, action="files_ready")[0] == "completed"
    found = context(remote)
    assert (
        "aquí están todas sus preguntas" in found and "tiene__agua (una opción" in found and "que sí existen" in found
    )
    # Las hojas del formulario no quitan espacio a las columnas de los datos.
    assert "columna_numero_699" in found and "lista recortada" not in found.split("Instrumento (")[0]
    assert not remote.bodies[-1].get("tools")
    assert send(client, path, "Hola")[0] == "completed"
    assert len(downloads) == 1  # Las preguntas se leen una vez por proceso.

    # Si no se pueden leer, se ofrece Python en vez de decir que no corresponde.
    client.app.state.chat.forms.clear()

    async def refuse(*args, **kwargs):
        raise HTTPException(502, "x")

    monkeypatch.setattr(store, "download_to", refuse)
    remote.script = [{"respuesta": "Hola."}]
    assert send(client, path, action="files_ready")[0] == "completed"
    assert "texto incompleto" in context(remote) and remote.bodies[-1]["tools"][0]["name"] == "usar_python"


def test_a_form_whose_header_was_misread_is_still_an_instrument(api):
    client, store, remote, path = api
    attach(client, path, "form.xls", xls(FORM))
    # Como un formulario real cuya hoja «survey» se leyó desde la fila 4.
    store.data["project_files"][0]["metadata"].pop("looks_like_instrument")
    remote.script = [{"respuesta": "Listo."}]
    assert send(client, path, action="files_ready")[0] == "completed"
    assert "tiene__agua (una opción" in context(remote) and "parece un instrumento" in last(client, path)["content"]
    # Un libro con hojas del mismo nombre que no es un formulario sigue siendo un dataset.
    attach(client, path, "otro.xls", xls({"survey": [["id", "peso"], [1, 60]], "choices": [["a", "b"], [1, 2]]}))
    remote.script = [{"respuesta": "Listo."}]
    assert send(client, path, action="files_ready")[0] == "completed"
    found = context(remote)
    assert "preguntas) «otro.xls»" not in found and "T4 = otro.xls / hoja survey" in found
    assert "preguntas) «form.xls»" in found and "peso (" in found


@pytest.mark.parametrize("recognized", [True, False])
@pytest.mark.parametrize(("kind", "write"), [("xls", xls), ("xlsx", xlsx)])
def test_data_sheets_next_to_a_form_are_still_described_as_data(api, kind, write, recognized):
    client, store, remote, path = api
    data = [["miembros", "zona", "gasto"], [4, "norte", 20], [2, "sur", None], [5, "norte", 31], [3, "sur", 18]]
    external = [["list_name", "name"], ["aldeas", "codigo_aldea"], ["aldeas", "otra_aldea"]]
    attach(client, path, f"mixto.{kind}", write({"datos": data, **FORM, "External Choices": external}))
    metadata = store.data["project_files"][0]["metadata"]
    assert metadata["looks_like_instrument"]
    # La sección Datos tampoco dice que el libro no es un dataset.
    assert "incluye un formulario XLSForm" in metadata["ingestion"]["warning"]
    assert "no un dataset" not in metadata["ingestion"]["warning"]
    if not recognized:  # Como un formulario cuya hoja «survey» se leyó desde otra fila.
        metadata.pop("looks_like_instrument")
    remote.script = [{"respuesta": "Listo."}]
    assert send(client, path, action="files_ready")[0] == "completed"

    found = remote.bodies[-1]["input"][0]["content"]
    sheets = {m[1]: m[0] for m in re.finditer(r"^T\d+ = \S+ / hoja (\w+).*$", found, re.M)}
    # La hoja de datos conserva columnas, categorías y ausencias.
    assert "miembros (número" in sheets["datos"] and "hoja del formulario" not in sheets["datos"]
    assert "zona (texto, valores: norte | sur)" in sheets["datos"] and "gasto (número, 1 ausentes" in sheets["datos"]
    # Las del formulario no: sus preguntas llegan aparte, completas.
    assert all(sheets[name].endswith("hoja del formulario") for name in ("survey", "choices", "External"))
    assert "aquí están todas sus preguntas" in found and "tiene__agua (una opción" in found
    reply = last(client, path)["content"]
    assert f"«mixto.{kind}» incluye un formulario XLSForm" in reply and "no un dataset" not in reply


def test_only_a_book_without_data_sheets_is_announced_as_not_a_dataset(api):
    client, store, remote, path = api
    # Ni una hoja vacía ni una de notas son datos.
    attach(client, path, "form.xlsx", xlsx({**FORM, "Hoja1": [], "Notas": [["Formulario de prueba, versión 2."]]}))
    assert "no un dataset" in store.data["project_files"][0]["metadata"]["ingestion"]["warning"]
    remote.script = [{"respuesta": "Listo."}]
    assert send(client, path, action="files_ready")[0] == "completed"
    assert "«form.xlsx» parece un instrumento" in last(client, path)["content"]
    assert "no un dataset" in last(client, path)["content"]


def test_a_long_instrument_is_read_whole_before_describing_it(api):
    client, store, remote, path = api
    response = client.post(
        path + "/files", files={"file": ("largo.docx", docx(LONG))}, data={"file_role": "instrument"}
    )
    assert response.status_code == 201, response.text
    attach(client, path)
    code = 'texto = statia.leer_instrumento("largo.docx")\nprint(texto[-60:])'
    remote.script = ["python", (code, {"respuesta": "La escala final llega a 7391 puntos."})]
    status, state = send(client, path, action="files_ready")
    assert status == "completed", state
    assert "texto incompleto: aquí no cabe entero" in context(remote) and "7391" not in context(remote)
    # La cifra solo está al final del archivo: se acepta porque se leyó del original.
    assert last(client, path)["content"].startswith("La escala final llega a 7391 puntos.")
    assert "analyses" not in last(client, path) and "Aviso" not in last(client, path)["content"]
    # Una cifra que tampoco está ahí se sigue rechazando.
    remote.script = [(code, {"respuesta": "Son 98765 puntos."}), {"respuesta": "Son muchos puntos."}]
    assert send(client, path, "¿Cuántos puntos?")[0] == "completed"
    assert "98765" in remote.bodies[-1]["input"][-1]["content"]
    assert last(client, path)["content"] == "Son muchos puntos."


def test_instruments_are_read_from_every_format_and_scans_only_once(tmp_path, monkeypatch):
    from pypdf import PdfWriter

    pdf = PdfWriter()
    pdf.add_blank_page(200, 200)
    pdf.add_blank_page(200, 200)
    pdf.write(tmp_path / "escaneado.pdf")
    (tmp_path / "guia.docx").write_bytes(docx(["Uno", "Dos & tres"]))
    (tmp_path / "form.xls").write_bytes(xls(FORM))
    (tmp_path / "datos.csv").write_bytes(CSV)
    names = {"escaneado.pdf": "pdf", "guia.docx": "docx", "form.xls": "xls", "datos.csv": "csv"}
    originals = [{"archivo": n, "rol": "x", "formato": k, "ruta": str(tmp_path / n)} for n, k in names.items()]
    scans = []
    monkeypatch.setattr(chat_functions, "DATA", tmp_path.as_posix())
    monkeypatch.setattr(chat_functions, "ocr", lambda path, page: scans.append(page) or f"Texto {page}")
    monkeypatch.setattr(chat_functions, "STATE", {"index": {"tablas": [], "originales": originals}, "turn": "a"})
    assert chat_functions.leer_instrumento("escaneado.pdf") == "[Página 1]\nTexto 1\n[Página 2]\nTexto 2"
    chat_functions.STATE["turn"] = "b"
    assert "Texto 2" in chat_functions.leer_instrumento("escaneado.pdf") and scans == [1, 2]
    assert len(list(tmp_path.glob("lectura-b-*.json"))) == 1
    assert chat_functions.leer_instrumento("guia.docx") == "Uno\nDos & tres"
    text = chat_functions.leer_instrumento("form.xls")
    # A diferencia del resumen, aquí están también las validaciones y las ayudas.
    assert "Hoja «survey»" in text and "VALIDACION" in text and "calculate | calc | CALCULADO" in text
    with pytest.raises(ValueError, match="cargar_original"):
        chat_functions.leer_instrumento("datos.csv")
    with pytest.raises(ValueError, match="No está disponible"):
        chat_functions.leer_instrumento("otro.pdf")


# 4. Medida mal nombrada


def test_a_median_called_mean_is_corrected_once(api):
    client, store, remote, path = api
    attach(client, path)
    code = 'statia.descriptivos("T1", ["peso"], filtros=[("sexo", "==", "F")])'
    women = [60.5, 61, 62, 64, 65, 58]
    median, mean = np.median(women), round(float(np.mean(women)), 2)
    remote.script = [
        "python",
        (code, {"respuesta": f"La media del peso es {median}."}),
        {"respuesta": f"La mediana del peso es {median} y la media, {mean}."},
    ]
    assert send(client, path, "Describe el peso de las mujeres")[0] == "completed"
    assert f"{median} no es la media, sino la mediana" in remote.bodies[-1]["input"][-1]["content"]
    assert last(client, path)["content"] == f"La mediana del peso es {median} y la media, {mean}.\n\n{{{{tabla:1.1}}}}"


# 5. Semilla


def test_random_calculations_repeat_in_every_execution(tmp_path):
    index = tmp_path / "indice.json"
    index.write_text('{"tablas": []}', encoding="utf-8")

    def sample():
        # iniciar() borra las variables de quien la llama: aquí, las de un espacio vacío.
        exec("iniciar(indice, 'turno')", {"iniciar": chat_functions.iniciar, "indice": str(index)})
        import random

        values = np.arange(20.0)
        boot = stats.bootstrap((values,), np.mean, n_resamples=50)
        return [
            random.random(),
            np.random.normal(),
            np.random.default_rng().normal(),
            np.random.default_rng().normal(),
            float(boot.standard_error),
            float(stats.norm.rvs()),
        ]

    first = sample()
    assert first == sample()
    assert first[2] != first[3]  # Dos generadores sin semilla no devuelven la misma muestra.
    # Una semilla explícita se respeta.
    assert np.random.default_rng(5).normal() == np.random.Generator(np.random.PCG64(5)).normal()


def test_original_files_are_never_modified(api, tmp_path):
    client, store, remote, path = api
    files = {"encuesta.sav": sav(tmp_path), "libro.xls": xls(FORM), "pesos.csv": CSV}
    for name, data in files.items():
        attach(client, path, name, data)
    before = {k: hashlib.sha256(v).hexdigest() for k, v in store.originals.items()}
    remote.script = ["python", ('statia.originales()\nstatia.cargar_original("T1")', {"respuesta": "Listo."})]
    assert send(client, path, "Revisa los originales")[0] == "completed"
    assert {k: hashlib.sha256(v).hexdigest() for k, v in store.originals.items()} == before
    assert {io.BytesIO(v).read() for v in store.originals.values()} == set(files.values())
