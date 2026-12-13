"""Módulo Notebooks: qué se puede repetir, qué lleva el notebook y su ejecución de principio a fin.

La ejecución es la del notebook real, con el código que embebe y en procesos sin acceso al repositorio. Solo se imita
lo que pone Google Colab (subir y descargar) y se usa este intérprete en lugar de instalar el entorno del chat. El
notebook no compara nada: son estas pruebas las que comparan su ZIP con el que dio el chat.
"""

import io
import json
import re
import sys
import types
import zipfile
from pathlib import Path
from uuid import uuid4

import pytest
import test_chat_terra
from test_chat_terra import CSV, WELCH, attach, send
from test_formats import sav, xls
from test_instruments import docx
from workbook_fixtures import save, sheet

from app.core.auth import Identity, authenticated
from app.services import notebook_runtime as runtime
from app.services import notebooks
from app.services.chat import FIXED, FIXED_WITH_RESULTS, tables_in
from app.services.chat_context import LOST_DATA, ONLY_NOTICE, READ_NOTICE
from app.services.chat_exports import file_name

api = test_chat_terra.api
SETUP = (
    'import importlib.util\nspec = importlib.util.spec_from_file_location("statia", "/mnt/data/1-statia.py")\n'
    'statia = importlib.util.module_from_spec(spec)\nstatia.iniciar("/mnt/data/2-indice.json", "abc12345")\n'
)


def base(store, suffix=""):
    return f"/projects/{store.project_id}/notebooks{suffix}"


def conversation(path):
    return "/" + path.rsplit("/", 1)[1]


def asked(api, code, name="pesos.csv", data=CSV, text="Analiza", reply="Listo."):
    client, _, remote, path = api
    if data:
        attach(client, path, name, data)
    remote.script = ["python", (code, {"respuesta": reply})]
    status, state = send(client, path, text)
    assert status == "completed", state


def downloaded(api):
    client, store, _, path = api
    response = client.get(base(store, conversation(path) + "/download"))
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "private, no-store"
    return json.loads(response.content)


# Ejecutar el notebook


class Colab:
    """`uploads` tiene los archivos de cada vez que el notebook los pide; después, se cancela."""

    def __init__(self, folder, monkeypatch, uploads):
        self.folder, self.uploads, self.downloads, self.shown = folder, list(uploads), [], []
        (folder / "datos").mkdir(parents=True)
        files = types.SimpleNamespace(upload=self.upload, download=self.downloads.append)
        monkeypatch.setitem(sys.modules, "google.colab", types.SimpleNamespace(files=files))
        # La celda de preparación importa su propia copia y añade su carpeta: no deben quedar en las demás pruebas.
        monkeypatch.setitem(sys.modules, "statia_notebook", runtime)
        monkeypatch.setattr(sys, "path", list(sys.path))
        monkeypatch.chdir(folder)

    def upload(self):
        chosen = self.uploads.pop(0) if self.uploads else {}
        for name, data in chosen.items():
            (self.folder / name).write_bytes(data)
        return chosen

    def prepared(self, kit):
        """Lo que no se puede usar aquí: la carpeta /mnt/data y la instalación del entorno."""
        here, real = (self.folder / "datos").as_posix(), kit.task
        for file in (kit.CODE / "statia_notebook.py", kit.CODE / "statia.py"):
            file.write_text(file.read_text(encoding="utf-8").replace("/mnt/data", here), encoding="utf-8")

        def task(environment, name, **data):
            if "codigo" in data:
                data["codigo"] = data["codigo"].replace("/mnt/data", here)
            return real(environment, name, **data)

        kit.DATA, kit.task, kit.show = here, task, self.shown.append
        kit.create_environment, kit.interpreter = lambda *_: None, lambda _: sys.executable

    def cell(self, source):
        if source.startswith("%%"):
            first, _, body = source.partition("\n")
            magic, _, line = first[2:].partition(" ")
            getattr(self.space["notebook"], magic)(line, body + "\n")
            return
        exec(source, self.space)
        if source.startswith("#@title"):
            self.prepared(self.space["notebook"])

    def run(self, notebook):
        """«Ejecutar todo»: en orden y hasta el primer error."""
        self.space = {}
        for cell in notebook["cells"]:
            if cell["cell_type"] == "code":
                self.cell(cell["source"])
        return unpacked(Path(self.downloads[-1]).read_bytes())


def unpacked(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def from_the_chat(api):
    """Los ZIP que Resultados da de cada análisis del chat, con la carpeta que les pone el notebook."""
    client, store, _, path = api
    found = {}
    for item in client.get(base(store, conversation(path))).json()["items"]:
        data = client.get(f"/projects/{store.project_id}/chat-analyses/{item['id']}/download").content
        folder = file_name(item["number"], item["title"], "zip").removesuffix(".zip")
        found |= {f"{folder}/{name}": content for name, content in unpacked(data).items()}
    return found


def undated(files):
    """Solo cambia la fecha: la del notebook es la del día en que se ejecuta."""
    return {name: re.sub(rb"\*\*Fecha \(UTC\):\*\*.*", b"", data) for name, data in files.items()}


def test_a_csv_is_repeated_with_its_chart_its_random_numbers_and_the_same_archive(api, tmp_path, monkeypatch, capsys):
    code = f"""{WELCH[:-1]}, grafico=True)
import numpy as np
peso = statia.cargar("T1")["peso"].dropna()
medias = [np.random.choice(peso, len(peso)).mean() for _ in range(200)]
limites = {{"Inferior": float(np.quantile(medias, 0.025)), "Superior": max(medias)}}
statia.registrar("otro", "Remuestreo", peso, ["peso"], "bootstrap", len(peso),
                 {{"Intervalo": limites}}, n_total=12)"""
    asked(api, code)
    client, store, _, path = api
    # El doble del contenedor cambia la ruta /mnt/data dentro del módulo, y con ella su huella.
    used = store.data["chat_analyses"][0]["manifest"]["entorno"]["modulo"]
    monkeypatch.setattr(notebooks, "module_digest", lambda: used)
    detail = client.get(base(store, conversation(path))).json()
    assert [(i["title"], i["status"], i["same_code_as"]) for i in detail["items"]] == [
        ("peso según sexo", "repetible", None),
        ("Remuestreo", "repetible", 1),
    ]
    assert detail["downloadable"] and detail["files"] == ["pesos.csv"] and detail["items"][0]["notes"] == []
    assert "comparar_grupos" in detail["items"][0]["code"] and "copias" not in detail["items"][0]["manifest"]

    notebook = downloaded(api)
    colab = Colab(tmp_path / "colab", monkeypatch, [{"pesos (1).csv": CSV}])
    mine, chat = colab.run(notebook), from_the_chat(api)
    assert undated(mine) == undated(chat)
    assert sum(name.endswith(".csv") for name in mine) == 3 and sum(name.endswith(".png") for name in mine) == 1
    # Debajo de cada análisis solo salen sus tablas y gráficos, y ningún mensaje técnico.
    assert len(colab.shown) == 4 and "<caption>Intervalo</caption>" in colab.shown[-1]
    assert capsys.readouterr().out.splitlines() == [
        "Sube «pesos.csv», sin cambios:",
        "✔ «pesos.csv»",
        "Preparando los datos. La primera vez tarda uno o dos minutos…",
        "✔ Datos listos.",
    ]


def test_the_archive_has_what_the_notebook_calculates_not_what_the_chat_saved(api, tmp_path, monkeypatch):
    asked(api, WELCH)
    notebook = downloaded(api)
    for cell in notebook["cells"]:
        cell["source"] = cell["source"].replace('grupo="sexo"', 'grupo="sexo", filtros=[("edad", ">", 21)]')
    mine = Colab(tmp_path / "colab", monkeypatch, [{"pesos.csv": CSV}]).run(notebook)
    name = "01_peso_según_sexo/tablas/02_Comparación.csv"
    assert mine[name] != from_the_chat(api)[name]


def test_a_wrong_file_is_rejected_asked_again_and_stops_the_notebook(api, tmp_path, monkeypatch, capsys):
    asked(api, WELCH)
    notebook, changed = downloaded(api), CSV.replace(b"60.5", b"60.6")
    wrong = [{"pesos.csv": changed}, {"otro.csv": b"a,b\n1,2\n"}]
    colab = Colab(tmp_path / "colab", monkeypatch, wrong)
    with pytest.raises(Exception, match="Falta «pesos.csv».*súbelo para continuar") as stopped:
        colab.run(notebook)
    assert stopped.value._render_traceback_() == [f"✘ {stopped.value}"]  # Un mensaje, sin el rastro de Python.
    output = capsys.readouterr().out
    assert "✘ «pesos.csv» se llama igual, pero no es el mismo archivo que usó este chat. No se acepta." in output
    assert "✘ «otro.csv» no es un archivo que usó este chat. No se acepta." in output
    assert output.count("Sube «pesos.csv», sin cambios:") == 3 and not (colab.folder / "pesos.csv").exists()
    # Tampoco se puede seguir ejecutando las demás celdas a mano.
    rest = [c["source"] for c in notebook["cells"] if c["cell_type"] == "code"][2:]
    for source in rest:
        with pytest.raises(Exception, match="Faltan los datos"):
            colab.cell(source)
    assert len(rest) == 2 and not colab.shown and not colab.downloads
    # Con el archivo correcto después de uno equivocado, continúa.
    again = Colab(tmp_path / "otro", monkeypatch, [wrong[0], {"pesos.csv": CSV}])
    assert undated(again.run(notebook)) == undated(from_the_chat(api))


def pages():
    from openpyxl import Workbook

    book = Workbook()
    sheet(book, "Notas", [("Curso 2026",), (), ("alumno", "grupo", "nota")], first=True)
    for i in range(12):
        book["Notas"].append([f"{i:03d}", "AB"[i % 2], 10 + i * 1.5])
    sheet(book, "Horas", [("alumno", "horas"), *[(f"{i:03d}", 3 + i % 5) for i in range(12)]])
    return save(book)


def test_xlsx_xls_and_sav_of_one_conversation_are_rebuilt_from_their_originals(api, tmp_path, monkeypatch, capsys):
    client, _, _, path = api
    book, survey = pages(), sav(tmp_path)
    old = xls({"Uno": [["id", "valor"], *[[i, i * 2.5] for i in range(9)]], "Dos": [["id", "z"], [1, 2], [2, 5]]})
    attach(client, path, "notas.xlsx", book)
    attach(client, path, "viejo.xls", old)
    attach(client, path, "encuesta.sav", survey)
    code = """
notas, horas = statia.cargar("T1"), statia.cargar("T2")
juntas = notas.merge(horas, on="alumno")
statia.registrar("correlacion", "Notas y horas", [notas, horas], ["nota", "horas"], "Pearson", len(juntas),
                 {"Coeficiente": {"r": float(juntas["nota"].corr(juntas["horas"]))}}, n_total=12)
statia.descriptivos("T3", ["valor"], titulo="Libro antiguo")
original = statia.cargar_original("T5")
statia.registrar("exploracion", "Última edad", original, ["edad"], "lectura", len(original),
                 {"Fila": {"Edad": float(original["edad"].iloc[-1])}})"""
    asked(api, code, data=None)
    # Los pide todos: con uno no basta, y el que ya se aceptó no se vuelve a pedir.
    uploads = [{"notas.xlsx": book}, {"viejo.xls": old, "encuesta.sav": survey}]
    mine = Colab(tmp_path / "colab", monkeypatch, uploads).run(downloaded(api))
    output = capsys.readouterr().out
    assert undated(mine) == undated(from_the_chat(api)), output
    assert len({name.split("/")[0] for name in mine}) == 3 and "distinto" not in output
    assert "Sube «notas.xlsx», «viejo.xls» y «encuesta.sav», sin cambios:" in output
    assert "Sube «viejo.xls» y «encuesta.sav», sin cambios:" in output


# Qué lleva y quién lo ve


def test_the_notebook_has_only_its_six_parts_and_no_data_keys_or_links(api):
    asked(api, WELCH, reply="Ellos pesan más.\n\n{{tabla:1.2}}\n\nLa diferencia es **clara**.")
    client, store, _, path = api
    store.data["messages"][-1]["content"] += "\n\n" + LOST_DATA.format(name="pesos.csv")
    used = store.data["chat_analyses"][0]["manifest"]["entorno"]["modulo"]
    notebook = downloaded(api)
    text = json.dumps(notebook, ensure_ascii=False)
    assert (notebook["nbformat"], notebook["nbformat_minor"]) == (4, 5)
    cells = notebook["cells"]
    assert len({c["id"] for c in cells}) == len(cells)
    assert all(c["outputs"] == [] and c["execution_count"] is None for c in cells if "outputs" in c)
    code = store.data["chat_analyses"][0]["code"]
    method = store.data["chat_analyses"][0]["manifest"]["metodo"]
    title = store.data["conversations"][0]["title"]
    assert used != notebooks.module_digest()  # Por el doble del contenedor: aquí sirve para ver el aviso.
    assert [c["source"] for c in cells[:3] + cells[4:]] == [
        "# peso según sexo",
        f"Este notebook vuelve a hacer con Python el análisis del chat «{title}»:\n\n1. **peso según sexo.** {method}"
        "\n\nPara usarlo, elige **Entorno de ejecución → Ejecutar todo**.",
        "## Carga de datos\n\nEste chat usó «pesos.csv». Sube ese mismo archivo, sin cambios: no se acepta otro.",
        "notebook.cargar_datos()",
        "## Análisis",
        f"### 1. peso según sexo\n\n**Puede salir distinto:** {notebooks.OTHER_MODULE}",
        # El código va íntegro: solo se le añade la primera línea.
        f"%%analisis 1\n{code}".rstrip("\n"),
        "## Interpretación de los resultados\n\nEs la que escribió el chat.",
        "### 1. peso según sexo\n\nEllos pesan más.\n\nLa diferencia es **clara**.",
        "## Descarga\n\nUn ZIP con las tablas y los gráficos calculados en este notebook.",
        "notebook.descargar()",
    ]
    # Una sola celda de preparación, plegada y con el código tal cual.
    preparation = cells[3]
    assert preparation["metadata"]["cellView"] == "form" and preparation["source"].startswith("#@title Preparación")
    compile(preparation["source"], "preparación", "exec")
    assert notebooks.source(notebooks.MODULE).rstrip() in preparation["source"]
    assert not re.search("coincide|comprobaci", notebooks.source(notebooks.KIT_SOURCE), re.I)
    # Ni los datos, ni identificadores de la cuenta, ni el contenedor, ni claves o enlaces firmados.
    private = [store.user_id, store.project_id, conversation(path)[1:], "sintetica", "cntr_", "token=", "Bearer "]
    assert not any(value in text for value in [*private, "003,F,64"])


def test_the_interpretation_is_the_saved_text_without_markers_or_server_notices():
    notice = READ_NOTICE.format(name="a.csv", items="Se leen como fecha: dia.")
    only = ONLY_NOTICE.format(name="a.dta", reason="formato no reconocido")
    written = "La media es **3.2**.\n\n- Uno\n- Dos\n\n{{grafico:1.1}}\n\n**Aviso:** la muestra es pequeña."
    expected = "La media es **3.2**.\n\n- Uno\n- Dos\n\n**Aviso:** la muestra es pequeña."
    assert notebooks.interpretation("\n\n".join([written, only, notice])) == expected
    for fixed in (FIXED, FIXED_WITH_RESULTS + "\n\n{{tabla:1.1}}", "", None):
        assert notebooks.interpretation(fixed) == ""
    items = [
        {"numero": n, "analisis": {"title": t, "message_id": m}} for n, t, m in [(1, "A", 7), (2, "B", 8), (3, "C", 7)]
    ]
    assert notebooks.interpretations(items, {7: "Texto."}) == [
        "### Análisis 1 y 3\n\n- 1. A\n- 3. C\n\nTexto.",
        "### 2. B\n\nEl chat no guardó una interpretación de este resultado.",
    ]


def test_list_and_access_belong_to_the_owner_and_other_modules_hide_the_code(api):
    client, store, _, path = api
    assert client.get(base(store)).json() == {"items": []}
    asked(api, WELCH)
    old = {"project_id": store.project_id, "conversation_id": conversation(path)[1:], "title": "Anterior"}
    store.data.setdefault("analysis_runs", []).append(
        {"id": str(uuid4()), "proposal_id": None, "status": "completed", "created_at": "2026-11-01", **old}
    )
    (item,) = client.get(base(store)).json()["items"]
    assert (item["types"], item["count"], item["legacy_count"]) == (["comparacion_grupos"], 1, 1)
    detail = client.get(base(store, conversation(path))).json()
    assert [i["title"] for i in detail["legacy"]] == ["Anterior"]
    for address in (path, f"/projects/{store.project_id}/chat-analyses"):
        text = client.get(address).text
        assert "iniciar(" not in text and '"copias"' not in text and '"entorno"' not in text

    mine = str(uuid4())
    store.data["projects"].append({"id": mine, "user_id": str(uuid4()), "project_type": "general"})
    intruder = Identity(store.data["projects"][-1]["user_id"], store)
    client.app.dependency_overrides[authenticated] = lambda: intruder
    for suffix in ("", conversation(path), conversation(path) + "/download"):
        assert client.get(base(store, suffix)).status_code == 404
        assert client.get(f"/projects/{mine}/notebooks{suffix}").status_code == (200 if not suffix else 404)
    assert client.get(f"/projects/{mine}/notebooks").json()["items"] == []


# Estados


def analysis(code=SETUP + 'statia.descriptivos("T1", ["peso"])', **manifest):
    table = {
        "tabla": "T1", "archivo": "pesos.csv", "hoja": None, "formato": "csv", "original": "a" * 64, "bytes": 10,
        "solo_original": False, "fila_encabezado": None, "copia": "b" * 64,
    }  # fmt: skip
    full = {
        "datos": [{"tabla": "T1", "archivo": "pesos.csv", "hoja": None, "filas": 12}], "graficos": [],
        "copias": [table], "entorno": {"modulo": notebooks.module_digest(), "semilla": "20260101"}, **manifest,
    }  # fmt: skip
    return {"code": code, "manifest": full}


FILE = {"original_name": "pesos.csv", "file_type": "csv", "file_size": 10, "metadata": {"content_sha256": "a" * 64}}
BOOTSTRAP = SETUP + 'import numpy as np\nnp.random.normal()\nstatia.descriptivos("T1", ["peso"])'


@pytest.mark.parametrize(
    "item, files, state, note",
    [
        (analysis(), [FILE], "repetible", None),
        (analysis(code=""), [FILE], "no", "no guardó el código"),
        (analysis(code=SETUP + "x = 1\n" * 20_000), [FILE], "no", "cortado a 60 000"),
        (analysis(code='statia.descriptivos("T1", ["peso"])'), [FILE], "no", "incompleto"),
        (analysis(), [], "repetible", "se borró de Statia. Para ejecutarlo necesitas tu propia copia"),
        (analysis(copias=[]), [], "no", "no hay forma de reconocer otra copia"),
        (analysis(code=SETUP + 'statia.cargar("T2")'), [FILE], "no", "una tabla (T2)"),
        (analysis(code=BOOTSTRAP), [FILE], "repetible", None),
        (analysis(code=BOOTSTRAP, entorno={"modulo": notebooks.module_digest()}), [FILE], "reservas", "Usa el azar"),
        (analysis(entorno={}), [FILE], "repetible", "anterior a que Statia guardara las versiones"),
        (analysis(entorno={}, graficos=[{"titulo": "Cajas"}]), [FILE], "reservas", "otro aspecto"),
        (analysis(entorno={"modulo": "c" * 64, "semilla": "1"}), [FILE], "reservas", "se actualizó después"),
        (analysis(code=SETUP + "1/0\n" + SETUP + 'statia.cargar("T1")'), [FILE], "repetible", "juntas 2 ejecuciones"),
        (analysis(code="x = tabla.mean()\n" + SETUP), [FILE], "reservas", "cálculos de mensajes anteriores"),
        (analysis(code=SETUP + 'statia.leer_instrumento("x.pdf")'), [FILE], "no", "cuestionario"),
    ],
)
def test_each_analysis_says_if_it_can_be_repeated_and_why(item, files, state, note):
    found = notebooks.review(item, files, [])
    assert found["estado"] == state, found
    assert note in " ".join(found["notas"]) if note else not found["notas"]


def test_versions_come_from_the_container_only_when_they_are_credible():
    saved = {"python": "3.14.0", "pandas": "3.0.1", "numpy": "2.4.0", "modulo": "a" * 64, "semilla": "1"}
    assert notebooks.environment_of({"entorno": saved}) == {k: saved[k] for k in ("python", "pandas", "numpy")}
    assert notebooks.environment_of({"entorno": {}}) == notebooks.VERSIONS
    # El notebook instala lo que dice el manifiesto: solo se admiten nombres y números de versión.
    strange = {**saved, "x --index-url http": "1", "y": "1; rm"}
    assert notebooks.environment_of({"entorno": strange}) == notebooks.environment_of({"entorno": saved})


def test_tables_cited_by_the_code_are_included_even_if_the_result_does_not_name_them():
    manifest = {"datos": [{"tabla": "T1"}]}
    assert tables_in('statia.cargar("T1"); statia.cargar(\'T12\'); "T1x"', manifest) == {"T1", "T12"}


def test_embedded_runtime_uses_only_the_standard_library_outside_its_tasks():
    source = Path(runtime.__file__).read_text(encoding="utf-8")
    top = {m[1] for m in re.finditer(r"^(?:import|from) (\w+)", source, re.M)}
    assert top <= set(sys.stdlib_module_names)


def test_a_questionnaire_read_by_the_code_is_requested_too(api, tmp_path, monkeypatch):
    client, _, _, path = api
    survey = docx(["Cuestionario", "1. ¿Cuánto pesa?", "2. ¿Qué edad tiene?"])
    body = {"file_role": "instrument"}
    assert client.post(path + "/files", files={"file": ("cuestionario.docx", survey)}, data=body).status_code == 201
    code = """
texto = statia.leer_instrumento("cuestionario.docx")
statia.registrar("exploracion", "Preguntas", statia.cargar("T1"), ["peso"], "lectura", 12,
                 {"Preguntas": {"Total": texto.count("¿")}})"""
    asked(api, code)
    detail = client.get(base(api[1], conversation(path))).json()
    assert detail["files"] == ["pesos.csv", "cuestionario.docx"]
    notebook, uploads = downloaded(api), [{"pesos.csv": CSV}, {"cuestionario.docx": survey}]
    assert undated(Colab(tmp_path / "colab", monkeypatch, uploads).run(notebook)) == undated(from_the_chat(api))
    with pytest.raises(Exception, match="Falta «cuestionario.docx»"):
        Colab(tmp_path / "otro", monkeypatch, uploads[:1]).run(notebook)
