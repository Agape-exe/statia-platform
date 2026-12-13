"""Módulo Notebooks: qué se puede repetir, qué lleva el cuaderno y su ejecución de principio a fin.

La ejecución es la del cuaderno real, con el código que embebe y en procesos sin acceso al repositorio. Solo se imita
lo que pone Google Colab (subir y descargar) y se usa este intérprete en lugar de instalar el entorno del chat.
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
from scipy import stats
from test_chat_terra import CSV, WELCH, F, M, attach, send
from test_formats import sav, xls
from test_instruments import docx
from workbook_fixtures import save, sheet

from app.core.auth import Identity, authenticated
from app.services import notebook_runtime as runtime
from app.services import notebooks
from app.services.chat import tables_in

api = test_chat_terra.api
SETUP = (
    'import importlib.util\nspec = importlib.util.spec_from_file_location("statia", "/mnt/data/1-statia.py")\n'
    'statia = importlib.util.module_from_spec(spec)\nstatia.iniciar("/mnt/data/2-indice.json", "abc12345")\n'
)


def base(store, suffix=""):
    return f"/projects/{store.project_id}/notebooks{suffix}"


def conversation(path):
    return "/" + path.rsplit("/", 1)[1]


def asked(api, code, name="pesos.csv", data=CSV, text="Analiza"):
    client, _, remote, path = api
    if data:
        attach(client, path, name, data)
    remote.script = ["python", (code, {"respuesta": "Listo."})]
    status, state = send(client, path, text)
    assert status == "completed", state


def downloaded(api):
    client, store, _, path = api
    response = client.get(base(store, conversation(path) + "/download"))
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "private, no-store"
    return json.loads(response.content)


# Ejecutar el cuaderno


class Colab:
    """`uploads` tiene una lista de archivos por cada vez que el cuaderno los pide; después, se cancela."""

    def __init__(self, folder, monkeypatch, uploads):
        self.folder, self.uploads, self.downloads = folder, list(uploads), []
        self.real = runtime.task
        base = folder / "statia_comprobacion"
        (folder / "datos").mkdir(parents=True)
        for name, value in {"BASE": base, "CODE": base / "codigo", "OUTPUT": base / "salida"}.items():
            monkeypatch.setattr(runtime, name, value)
        monkeypatch.setattr(runtime, "DATA", str(folder / "datos"))
        monkeypatch.setattr(runtime, "create_environment", lambda *_: None)
        monkeypatch.setattr(runtime, "interpreter", lambda _: sys.executable)
        monkeypatch.setattr(runtime, "show", lambda _: None)
        monkeypatch.setattr(runtime, "task", self.task)
        files = types.SimpleNamespace(upload=self.upload, download=self.downloads.append)
        monkeypatch.setitem(sys.modules, "google.colab", types.SimpleNamespace(files=files))
        monkeypatch.chdir(folder)

    def upload(self):
        chosen = self.uploads.pop(0) if self.uploads else {}
        for name, data in chosen.items():
            (self.folder / name).write_bytes(data)
        return chosen

    def task(self, environment, name, **data):
        """El proceso real, con la carpeta de datos de la prueba en lugar de /mnt/data."""
        here = (self.folder / "datos").as_posix()
        for file in (runtime.CODE / "statia_notebook.py", runtime.CODE / "statia.py"):
            file.write_text(file.read_text(encoding="utf-8").replace("/mnt/data", here), encoding="utf-8")
        if "codigo" in data:
            data["codigo"] = data["codigo"].replace("/mnt/data", here)
        return self.real(environment, name, **data)

    def run(self, notebook, change=lambda source: source):
        space = {"cuaderno": runtime}
        for cell in notebook["cells"]:
            source = change(cell["source"])
            if cell["cell_type"] != "code" or source.startswith("%%writefile"):
                continue
            if source.startswith("%%"):
                first, _, body = source.partition("\n")
                magic, _, line = first[2:].partition(" ")
                getattr(runtime, magic)(line, body + "\n")
            else:
                exec("\n".join(row for row in source.splitlines() if not row.startswith(("%", "import"))), space)
        return {k: (v["estado"], v["detalle"]) for k, v in runtime.STATE["comprobaciones"].items()}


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
        ("peso según sexo", "comprobable", None),
        ("Remuestreo", "comprobable", 1),
    ]
    assert detail["downloadable"] and detail["files"] == ["pesos.csv"] and detail["items"][0]["notes"] == []
    assert "comparar_grupos" in detail["items"][0]["code"] and "copias" not in detail["items"][0]["manifest"]

    notebook = downloaded(api)
    colab = Colab(tmp_path / "colab", monkeypatch, [{"pesos (1).csv": CSV}])
    result = colab.run(notebook)
    output = capsys.readouterr().out
    assert {state for state, _ in result.values()} == {"COINCIDE"}, output
    assert "La copia es idéntica a la que leyó el chat" in output and "Código íntegro" in output
    assert "COINCIDEN 2 de 2 análisis." in output and "MODIFICADO" not in output
    assert "Gráficos comparados píxel a píxel: 1." in result["1"][1]
    with zipfile.ZipFile(colab.downloads[0]) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    # Cada carpeta tiene la estructura de la descarga de Resultados, con las mismas tablas y el mismo gráfico.
    compared = detail["items"][0]["id"]
    mine = client.get(f"/projects/{store.project_id}/chat-analyses/{compared}/download").content
    with zipfile.ZipFile(io.BytesIO(mine)) as archive:
        for name in archive.namelist():
            if name.endswith(".csv"):
                assert files[f"01_peso_según_sexo/{name}"] == archive.read(name)
            assert f"01_peso_según_sexo/{name}" in files
    assert "comprobacion.txt" in files and any(name.startswith("02_Remuestreo/") for name in files)


def change_saved(before, after):
    def change(source):
        return source.replace(before, after) if source.startswith("%%comparar") else source

    return change


def test_a_different_number_is_reported_with_its_place_and_is_never_copied(api, tmp_path, monkeypatch, capsys):
    asked(api, WELCH)
    p = float(stats.ttest_ind(F, M, equal_var=False).pvalue)
    notebook = downloaded(api)
    saved = next(c["source"] for c in notebook["cells"] if c["source"].startswith("%%comparar"))
    exact = next(v for v in re.findall(r"\d\.\d+(?:e-?\d+)?", saved) if abs(float(v) - p) < 1e-15)
    colab = Colab(tmp_path / "colab", monkeypatch, [{"pesos.csv": CSV}])
    state, detail = colab.run(notebook, change_saved(exact, "0.5"))["1"]
    assert state == "NO COINCIDE"
    assert f"Tabla «Comparación», fila 6 (p), columna «Valor»: el chat guardó 0.5 y ahora sale {exact}." in detail
    with zipfile.ZipFile(colab.downloads[0]) as archive:
        table = archive.read("01_peso_según_sexo/tablas/02_Comparación.csv").decode()
        assert exact in table and "0.5\r" not in table
        assert "NO COINCIDE" in archive.read("comprobacion.txt").decode()
    # Cambiar el código también se nota.
    again = Colab(tmp_path / "otro", monkeypatch, [{"pesos.csv": CSV}])
    result = again.run(notebook, lambda s: s.replace('grupo="sexo"', 'grupo="sexo", filtros=[("edad", ">", 21)]'))
    assert result["1"][0] == "NO COINCIDE" and "este código fue MODIFICADO" in capsys.readouterr().out


def test_a_wrong_file_is_rejected_even_with_the_same_name(api, tmp_path, monkeypatch, capsys):
    asked(api, WELCH)
    changed = CSV.replace(b"60.5", b"60.6")
    colab = Colab(tmp_path / "colab", monkeypatch, [{"pesos.csv": changed}, {}])
    result = colab.run(downloaded(api))
    output = capsys.readouterr().out
    assert "AVISO: «pesos.csv» no es ninguno de los archivos que usó el chat" in output
    assert "Se llama igual que «pesos.csv», pero su contenido es otro" in output
    assert result["1"][0] == "SIN COMPROBAR" and "COINCIDEN 0 de 1" in output and not colab.downloads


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
    files = {"notas.xlsx": book, "viejo.xls": old, "encuesta.sav": survey}
    result = Colab(tmp_path / "colab", monkeypatch, [{"notas.xlsx": book}, files]).run(downloaded(api))
    output = capsys.readouterr().out
    assert len(result) == 3 and {state for state, _ in result.values()} == {"COINCIDE"}, output
    assert "La copia NO es idéntica" not in output and "«notas.xlsx», hoja «Horas»: 12 filas" in output


# Qué lleva y quién lo ve


def test_the_notebook_is_valid_and_has_no_data_keys_or_links(api):
    asked(api, WELCH)
    client, store, _, path = api
    notebook = downloaded(api)
    text = json.dumps(notebook, ensure_ascii=False)
    assert (notebook["nbformat"], notebook["nbformat_minor"]) == (4, 5)
    assert len({c["id"] for c in notebook["cells"]}) == len(notebook["cells"])
    assert all(c["outputs"] == [] and c["execution_count"] is None for c in notebook["cells"] if "outputs" in c)
    for cell in notebook["cells"]:
        if cell["cell_type"] == "code" and not cell["source"].startswith("%%comparar"):
            compile(re.sub(r"^%.*", "", cell["source"], flags=re.M), cell["id"], "exec")
    # Ni los datos, ni identificadores de la cuenta, ni el contenedor, ni claves o enlaces firmados.
    private = [store.user_id, store.project_id, conversation(path)[1:], "sintetica", "cntr_", "token=", "Bearer "]
    assert not any(value in text for value in [*private, "003,F,64"])
    # El código va íntegro: solo se le añade la línea %%ejecutar.
    code = store.data["chat_analyses"][0]["code"]
    assert any(c["source"] == f"%%ejecutar 1\n{code}".rstrip("\n") for c in notebook["cells"])
    introduction = notebook["cells"][0]["source"]
    assert "## Qué no demuestra" in introduction and "interpretación" in introduction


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
        (analysis(), [FILE], "comprobable", None),
        (analysis(code=""), [FILE], "no", "no guardó el código"),
        (analysis(code=SETUP + "x = 1\n" * 20_000), [FILE], "no", "cortado a 60 000"),
        (analysis(code='statia.descriptivos("T1", ["peso"])'), [FILE], "no", "incompleto"),
        (analysis(), [], "comprobable", "se borró de Statia. Necesitas tu propia copia"),
        (analysis(copias=[]), [], "no", "no consta su huella"),
        (analysis(code=SETUP + 'statia.cargar("T2")'), [FILE], "no", "una tabla (T2)"),
        (analysis(code=BOOTSTRAP), [FILE], "comprobable", None),
        (analysis(code=BOOTSTRAP, entorno={"modulo": notebooks.module_digest()}), [FILE], "reservas", "Usa el azar"),
        (analysis(entorno={}), [FILE], "comprobable", "anterior a que Statia guardara las versiones"),
        (analysis(entorno={}, graficos=[{"titulo": "Cajas"}]), [FILE], "reservas", "otro aspecto"),
        (analysis(entorno={"modulo": "c" * 64, "semilla": "1"}), [FILE], "reservas", "actualizó su módulo"),
        (analysis(code=SETUP + "1/0\n" + SETUP + 'statia.cargar("T1")'), [FILE], "comprobable", "juntas 2 ejecuciones"),
        (analysis(code="x = tabla.mean()\n" + SETUP), [FILE], "reservas", "a mitad de una ejecución"),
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
    # El cuaderno instala lo que dice el manifiesto: solo se admiten nombres y números de versión.
    strange = {**saved, "x --index-url http": "1", "y": "1; rm"}
    assert notebooks.environment_of({"entorno": strange}) == notebooks.environment_of({"entorno": saved})


def test_tables_cited_by_the_code_are_included_even_if_the_result_does_not_name_them():
    manifest = {"datos": [{"tabla": "T1"}]}
    assert tables_in('statia.cargar("T1"); statia.cargar(\'T12\'); "T1x"', manifest) == {"T1", "T12"}


def test_numbers_match_up_to_the_last_digits_and_text_exactly():
    manifest = {
        "titulo": "t", "n_usado": 3, "n_excluido": 0, "confianza": None, "variables": [], "filtros": [],
        "metodo": "m", "exclusiones": [], "limitaciones": [], "datos": [], "graficos": [],
        "tablas": [{"titulo": "A", "columnas": ["Grupo", "Valor"], "filas": [["x", 0.1234567890123], ["y", None]]}],
    }  # fmt: skip

    def against(value, other=None):
        rows = [["x", value], ["y", other]]
        return runtime.compare(manifest, {**manifest, "tablas": [{**manifest["tablas"][0], "filas": rows}]})

    count, problems = against(0.1234567890124)
    assert not problems and "iguales salvo en sus últimos decimales" in runtime.counted(count)
    assert len(against(0.123457)[1]) == 1 and len(against("0.1234567890123")[1]) == 1
    assert "fila 2 (y), columna «Valor»: el chat guardó vacío y ahora sale 0.0" in against(0.1234567890123, 0.0)[1][0]


def test_embedded_runtime_uses_only_the_standard_library_outside_its_tasks():
    source = Path(runtime.__file__).read_text(encoding="utf-8")
    top = {m[1] for m in re.finditer(r"^(?:import|from) (\w+)", source, re.M)}
    assert top <= set(sys.stdlib_module_names)


def test_a_questionnaire_read_by_the_code_is_requested_too(api, tmp_path, monkeypatch, capsys):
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
    notebook = downloaded(api)
    result = Colab(tmp_path / "colab", monkeypatch, [{"pesos.csv": CSV, "cuestionario.docx": survey}]).run(notebook)
    assert result["1"][0] == "COINCIDE", capsys.readouterr().out
    missing = Colab(tmp_path / "otro", monkeypatch, [{"pesos.csv": CSV}]).run(notebook)
    assert missing["1"][0] == "SIN COMPROBAR" and "«cuestionario.docx»" in missing["1"][1][0]
