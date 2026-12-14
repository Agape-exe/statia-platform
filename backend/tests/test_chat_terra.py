"""Chat con Terra: OpenAI simulado, pero el contenedor ejecuta aquí el módulo verificado sobre los datos exportados."""

import contextlib
import io
import json
import math
import re
import time
import zipfile
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from scipy import stats
from test_chat_api import MemoryStore
from workbook_fixtures import save, sheet

from app.core.auth import Identity, authenticated
from app.core.config import Settings
from app.main import create_app
from app.models.chat_analysis import Manifest
from app.services.chat import FIXED, FIXED_WITH_RESULTS
from app.services.chat_context import (
    GENERAL,
    OPEN_PYTHON,
    THESIS,
    files_context,
    instructions,
)
from app.services.chat_figures import unsupported

F, M = [60.5, 61, 62, 64, 65, 58], [70, 72.5, 69, 75, 71]
CSV = "id,sexo,peso,edad\n" + "".join(
    f"{i:03d},{sex},{weight},{20 + i}\n"
    for i, (sex, weight) in enumerate([*[("F", v) for v in F], *[("M", v) for v in M]])
)
CSV = (CSV + "090,F,NA,40\n").encode()
WELCH = 'statia.comparar_grupos("T1", respuesta="peso", grupo="sexo")'


class FakeOpenAI:
    """`script` tiene un elemento por solicitud: respuesta HTTP, texto, código a ejecutar o petición de Python."""

    def __init__(self, folder):
        self.folder, self.containers, self.script, self.bodies, self.created = folder, {}, [], [], 0

    def __call__(self, request):
        path, method = request.url.path.removeprefix("/v1"), request.method
        if path == "/responses":
            return self.respond(json.loads(request.content))
        if path == "/containers":
            self.created += 1
            name = f"cntr_{self.created}"
            self.containers[name] = self.folder / name
            self.containers[name].mkdir()
            return httpx.Response(200, json={"id": name})
        _, _, name, *rest = path.split("/")
        if name not in self.containers:
            return httpx.Response(404, json={"error": {"message": f"Container {name} not found"}})
        folder = self.containers[name]
        if method == "DELETE":
            del self.containers[name]
            return httpx.Response(200, json={})
        if method == "POST":
            head, body = request.content.split(b"\r\n\r\n", 1)
            file = f"{len(list(folder.iterdir()))}-{re.search(rb'filename="([^"]+)"', head)[1].decode()}"
            data = body.rsplit(b"\r\n--", 1)[0]
            if file.endswith((".py", ".json")):
                data = data.replace(b"/mnt/data", folder.as_posix().encode())
            (folder / file).write_bytes(data)
            return httpx.Response(200, json={"path": f"/mnt/data/{file}"})
        if len(rest) == 1:
            files = [{"id": f.name, "path": f"/mnt/data/{f.name}"} for f in folder.iterdir()]
            return httpx.Response(200, json={"data": files, "has_more": False})
        return httpx.Response(200, content=(folder / rest[1]).read_bytes())

    def respond(self, body):
        assert body["store"] is False and "cntr_" not in json.dumps(body["input"])
        self.bodies.append(body)
        step = self.script.pop(0)
        if isinstance(step, httpx.Response):
            return step
        if step == "python":
            return stream({"type": "function_call", "name": "usar_python", "arguments": "{}"})
        code, answer = step if isinstance(step, tuple) else (None, step)
        items = []
        if code:
            container = body["tools"][0]["container"]
            if container not in self.containers:
                return httpx.Response(404, json={"error": {"message": f"Container {container} not found"}})
            setup = re.search(r"import importlib\.util.*?statia\.iniciar\([^\n]+", body["instructions"], re.S)[0]
            logs = execute(f"{setup}\n{code}".replace("/mnt/data", self.containers[container].as_posix()))
            output = [{"type": "logs", "logs": logs}]
            items = [{"type": "code_interpreter_call", "code": f"{setup}\n{code}", "outputs": output}]
        answer = {"titulo": "Peso según el sexo", **answer}
        return stream(*items, {"type": "message", "content": [{"type": "output_text", "text": json.dumps(answer)}]})


def execute(code):
    with contextlib.redirect_stdout(io.StringIO()) as output:
        try:
            exec(code, {"__name__": "contenedor"})
        except Exception as exc:
            print(f"ERROR_STATIA {type(exc).__name__}: {exc}")
    return output.getvalue()


def stream(*items):
    events = [{"type": "response.output_item.done", "item": item} for item in items]
    events.append({"type": "response.completed", "response": {"status": "completed", "usage": {}}})
    return httpx.Response(200, text="".join(f"event: x\ndata: {json.dumps(e)}\n\n" for e in events))


@pytest.fixture
def api(tmp_path):
    app = create_app(Settings(_env_file=None, openai_api_key="sintetica", openai_terra_enabled=True, legacy_chat=False))
    store, remote = MemoryStore(), FakeOpenAI(tmp_path)
    app.dependency_overrides[authenticated] = lambda: Identity(store.user_id, store)
    app.state.code_interpreter.transport = httpx.MockTransport(remote)
    with TestClient(app) as client:
        created = client.post(f"/projects/{store.project_id}/conversations", json={})
        assert created.status_code == 201, created.text
        yield client, store, remote, f"/projects/{store.project_id}/conversations/{created.json()['id']}"


def send(client, path, content="", action="message", request_id=None, **extra):
    request_id = request_id or str(uuid4())
    body = {"request_id": request_id, "content": content, "action": action, **extra}
    response = client.post(path + "/turns", json=body)
    if response.status_code != 202:
        return response.status_code, response.json()
    for _ in range(600):
        state = client.get(f"{path}/turns/{request_id}").json()
        if state["status"] != "processing":
            return state["status"], state
        time.sleep(0.05)
    raise AssertionError("El turno no terminó.")


def attach(client, path, name="pesos.csv", data=CSV):
    response = client.post(path + "/files", files={"file": (name, data)}, data={"file_role": "dataset"})
    assert response.status_code == 201, response.text
    return response.json()


def last(client, path):
    return client.get(path).json()["messages"][-1]


def measures(analysis, title):
    return {row[0]: row[1] for t in analysis["manifest"]["tablas"] if t["titulo"] == title for row in t["filas"]}


@pytest.mark.parametrize(
    "code",
    [
        'statia.descriptivos("T1", ["edad"])',
        """
d = statia.cargar("T1", ["edad"])
statia.registrar("descriptivo", "Resumen de edad", d, ["edad"], "Resumen numérico", len(d),
                 {"Edad": [{"n": 58, "Perdidos": 2, "Media": 29.5}]})
""",
    ],
)
def test_descriptivo_corrige_el_conteo_guardado_aunque_terra_envie_el_total(api, code):
    client, store, remote, path = api
    data = "id,edad\n" + "".join(f"{i},{i if i <= 58 else ''}\n" for i in range(1, 61))
    attach(client, path, "edad.csv", data.encode())
    remote.script = ["python", (code, {"respuesta": "Aquí está el resumen. {{tabla:1.1}}"})]
    assert send(client, path, "Describe la edad")[0] == "completed"
    manifest = store.data["chat_analyses"][0]["manifest"]
    assert (manifest["n_usado"], manifest["n_excluido"]) == (58, 2)
    table = manifest["tablas"][0]
    cells = dict(zip(table["columnas"], table["filas"][0]))
    assert cells["n"] == 58 and cells.get("Ausentes", cells.get("Perdidos")) == 2 and cells["Media"] == 29.5
    visible = last(client, path)["analyses"][0]["manifest"]
    assert (visible["n_usado"], visible["n_excluido"]) == (58, 2)


def test_descriptivo_verifica_conteo_vertical_y_conserva_las_exclusiones_por_filtro():
    raw = {
        "version": 1,
        "tipo": "descriptivo",
        "titulo": "Edad",
        "datos": [{"tabla": "T1", "archivo": "edad.csv", "hoja": None, "filas": 60}],
        "variables": ["edad"],
        "filtros": ["grupo = A"],
        "metodo": "Resumen",
        "n_usado": 40,
        "n_excluido": 20,
        "exclusiones": [],
        "confianza": None,
        "graficos": [],
        "limitaciones": [],
        "tablas": [
            {"titulo": "Resumen", "columnas": ["Estadístico", "Valor"], "filas": [["N válido", 38], ["Ausentes", 2]]}
        ],
    }
    manifest = Manifest.model_validate(raw)
    assert (manifest.n_usado, manifest.n_excluido) == (38, 22)
    with pytest.raises(ValueError, match="no cuadran"):
        Manifest.model_validate({**raw, "filtros": []})
    raw["tablas"] = [
        {
            "titulo": "Frecuencias",
            "columnas": ["Categoría", "Frecuencia"],
            "filas": [["n", 4], ["Ausentes", 2], ["Otra", 34]],
        }
    ]
    frequencies = Manifest.model_validate(raw)
    assert (frequencies.n_usado, frequencies.n_excluido) == (40, 20)


def test_setup_description_execution_and_saved_answer(api):
    client, store, remote, path = api
    # El inicio guiado no usa el modelo.
    assert send(client, path, "No")[0] == 200
    assert client.get(path).json()["conversation"]["current_stage"] == "upload_dataset"
    attach(client, path)
    # Al adjuntar solo se describe: sin Python, sin contenedor y sin análisis guardado.
    remote.script = [{"respuesta": "Hay 12 filas y 1 ausente. ¿Qué análisis quieres hacer?"}]
    assert send(client, path, action="files_ready")[0] == "completed"
    assert not remote.bodies[0].get("tools") and remote.created == 0
    assert "Hay 12 filas" in last(client, path)["content"] and "analyses" not in last(client, path)
    remote.script = [{"respuesta": "1. Comparar el peso por sexo\n2. Describir la edad"}]
    assert send(client, path, "Recomiéndame algo")[0] == "completed"

    welch = stats.ttest_ind(F, M, equal_var=False)
    text = f"El valor p es {welch.pvalue:.4f}.\n{{{{tabla:1.2}}}}\nEso es todo. {{{{tabla:1.2}}}} {{{{tabla:7.1}}}}"
    remote.script = ["python", (WELCH[:-1] + ", grafico=True)", {"respuesta": text})]
    assert send(client, path, "Haz el primero")[0] == "completed"
    assert "1. Comparar el peso por sexo" in json.dumps(remote.bodies[-1]["input"], ensure_ascii=False)
    # El gráfico que el texto olvidó va al final; los marcadores repetidos o desconocidos desaparecen.
    placed = f"El valor p es {welch.pvalue:.4f}.\n\n{{{{tabla:1.2}}}}\n\nEso es todo.\n\n{{{{grafico:1.1}}}}"
    assert last(client, path)["content"] == placed
    analysis = last(client, path)["analyses"][0]
    found, interval = measures(analysis, "Comparación"), welch.confidence_interval()
    assert math.isclose(found["p"], welch.pvalue) and math.isclose(found["t de Welch"], welch.statistic)
    assert math.isclose(found["IC 95 % inferior"], interval.low) and math.isclose(
        found["IC 95 % superior"], interval.high
    )
    assert (analysis["manifest"]["n_usado"], analysis["manifest"]["n_excluido"]) == (11, 1)
    # El código se guarda, pero no llega a la interfaz.
    assert "code" not in analysis and "comparar_grupos" in store.data["chat_analyses"][0]["code"]
    assert "png" not in analysis["manifest"]["graficos"][0]
    chart = client.get(f"{path}/analyses/{analysis['id']}/charts/1")
    assert chart.content.startswith(b"\x89PNG") and chart.headers["cache-control"] == "private, no-store"

    # Reabierta (contenedor ya olvidado): contesta con lo guardado sin crear otro.
    client.app.state.chat.environments.clear()
    remote.script = [{"respuesta": f"El valor p fue {welch.pvalue:.4f}."}]
    assert send(client, path, "¿Cuál fue el valor p?")[0] == "completed"
    assert remote.created == 1 and "analyses" not in last(client, path)
    assert remote.bodies[-1]["tools"][0]["name"] == "usar_python"
    assert "t de Welch" in json.dumps(remote.bodies[-1]["input"], ensure_ascii=False)

    # Borrar la conversación borra sus gráficos.
    assert any(name.endswith(".png") for name in store.objects)
    assert client.delete(path).status_code == 204
    assert not any(name.endswith(".png") for name in store.objects)


def test_expired_container_is_replaced_and_filters_start_from_the_data(api):
    client, store, remote, path = api
    attach(client, path)
    remote.script = ["python", (WELCH, {"respuesta": "Listo."})]
    assert send(client, path, "Compara el peso")[0] == "completed"
    remote.containers.clear()
    again = WELCH[:-1] + ', filtros=[("edad", ">", 22)])'
    remote.script = [(again, {"respuesta": "x"}), (again, {"respuesta": "Listo, solo mayores de 22."})]
    status, state = send(client, path, "Repite eso solo para los mayores de 22")
    assert status == "completed", state
    assert remote.created == 2 and "se reinició" in json.dumps(remote.bodies[-1]["input"], ensure_ascii=False)
    manifest = last(client, path)["analyses"][0]["manifest"]
    assert manifest["filtros"] == ["edad > 22"] and manifest["n_usado"] == 8


def test_invented_figure_is_corrected_once_and_then_replaced(api):
    client, store, remote, path = api
    attach(client, path)
    remote.script = ["python", (WELCH, {"respuesta": "La diferencia es 987,6."}), {"respuesta": "Hay diferencia."}]
    assert send(client, path, "Compara")[0] == "completed"
    # La respuesta no colocó ninguna tabla: la principal va al final en lugar de perderse.
    assert last(client, path)["content"] == "Hay diferencia.\n\n{{tabla:1.1}}"
    assert len(last(client, path)["analyses"]) == 1
    assert "987,6" in remote.bodies[-1]["input"][-1]["content"]
    remote.script = [(WELCH, {"respuesta": "Son 987,6."}), {"respuesta": "Son 987,7."}]
    assert send(client, path, "Otra vez")[0] == "completed"
    assert (
        last(client, path)["content"] == f"{FIXED_WITH_RESULTS}\n\n{{{{tabla:1.1}}}}\n\n{{{{tabla:1.2}}}}"
        and len(last(client, path)["analyses"]) == 1
    )
    remote.script = [{"respuesta": "Son 987,6."}, {"respuesta": "Son 987,7."}]
    assert send(client, path, "Dime algo")[0] == "completed"
    assert last(client, path)["content"] == FIXED
    # Al adjuntar, la descripción sale del perfil aunque el contenedor siga abierto.
    remote.script = [{"respuesta": "Son 987,6."}, {"respuesta": "Son 987,7."}]
    assert send(client, path, action="files_ready")[0] == "completed"
    assert "12 filas" in last(client, path)["content"] and not remote.bodies[-1].get("tools")


def test_errors_keep_the_message_and_allow_retry(api):
    client, store, remote, path = api
    attach(client, path)
    remote.script = [httpx.Response(500, json={"error": {"message": "x"}})] * 3
    request_id = str(uuid4())
    status, state = send(client, path, "Compara", request_id=request_id)
    assert status == "failed" and state["error"]
    retry = client.get(path).json()["retry_turn"]
    assert retry["request_id"] == request_id and retry["content"] == "Compara"
    no_balance = {"type": "insufficient_quota", "code": "credit_balance_exhausted", "message": "x"}
    event = f"data: {json.dumps({'type': 'error', 'error': no_balance})}\n\n"
    for response in (httpx.Response(200, text=event), httpx.Response(429, json={"error": no_balance})):
        remote.script = [response]
        assert "no tiene saldo" in send(client, path, "Compara", request_id=request_id)[1]["error"]
    # Un error de Python no deja resultados inventados.
    remote.script = ["python", ('statia.cargar("T9")', {"respuesta": "No pude hacerlo."})]
    assert send(client, path, "Compara", request_id=request_id)[0] == "completed"
    assert last(client, path)["content"] == "No pude hacerlo." and "analyses" not in last(client, path)
    assert len([m for m in client.get(path).json()["messages"] if m["role"] == "user"]) == 1


def test_interrupted_turn_is_released(api):
    client, store, remote, path = api
    request_id, conversation = str(uuid4()), store.data["conversations"][0]
    store.data["chat_requests"].append(
        {"conversation_id": conversation["id"], "request_id": request_id, "status": "pending", "payload": {}}
    )
    now = datetime.now(timezone.utc)
    conversation.update(active_request_id=request_id, active_since=now.isoformat())
    assert client.get(f"{path}/turns/{request_id}").json()["status"] == "processing"
    conversation["active_since"] = (now - timedelta(seconds=100)).isoformat()
    state = client.get(f"{path}/turns/{request_id}").json()
    assert state["status"] == "failed" and "interrumpió" in state["error"]
    assert conversation["active_request_id"] is None


def test_other_user_missing_key_and_historical_engine(api):
    client, store, remote, path = api
    attach(client, path)
    remote.script = ["python", (WELCH, {"respuesta": "Listo."})]
    assert send(client, path, "Compara")[0] == "completed"
    analysis = last(client, path)["analyses"][0]["id"]
    proposal = f"{path}/proposals/{uuid4()}"
    assert client.patch(proposal, json={"status": "accepted"}).status_code == 410
    run = f"/projects/{store.project_id}/analysis-runs/{uuid4()}/narration"
    assert client.post(run).status_code == 410
    assert send(client, path, action="prepare_execution")[0] == 410
    client.app.state.settings.openai_terra_enabled = False
    status, body = send(client, path, "Hola")
    assert status == 503 and "deshabilitada" in body["detail"] and "Gemini" not in body["detail"]
    client.app.dependency_overrides[authenticated] = lambda: Identity(str(uuid4()), store)
    assert client.get(f"{path}/analyses/{analysis}/charts/1").status_code == 404
    assert client.get(f"{path}/turns/{uuid4()}").status_code == 404
    assert send(client, path, "Hola")[0] == 404


def test_results_module_lists_filters_and_exports_without_code(api):
    client, store, remote, path = api
    attach(client, path)
    title = "Peso | según *sexo*"
    described = 'statia.descriptivos("T1", ["peso"], filtros=[("sexo", "==", "F")], titulo="' + title + '")'
    remote.script = ["python", (WELCH[:-1] + ", grafico=True)\n" + described, {"respuesta": "Listo."})]
    assert send(client, path, "Compara y describe")[0] == "completed"
    results = f"/projects/{store.project_id}/chat-analyses"
    page = client.get(results).json()
    assert {i["analysis_type"] for i in page["items"]} == {"comparacion_grupos", "descriptivo"} and not page["has_more"]
    assert not any({"code", "manifest"} & set(item) for item in page["items"])
    first, second = (client.get(results, params={"limit": 1, "offset": i}).json() for i in (0, 1))
    assert (first["has_more"], second["has_more"]) == (True, False)
    assert first["items"] + second["items"] == page["items"]
    item = client.get(results, params={"analysis_type": "descriptivo"}).json()["items"][0]
    # Hay siete filas del grupo F, una sin peso. Las cinco del otro grupo también se excluyen.
    assert (item["title"], item["filtros"], item["n_usado"], item["n_excluido"]) == (title, ["sexo = F"], 6, 6)
    assert item["datos"][0]["archivo"] == "pesos.csv"
    assert client.get(results, params={"conversation_id": str(uuid4())}).json()["items"] == []
    assert client.get(results, params={"analysis_type": "inventado"}).status_code == 422

    compared = client.get(results, params={"analysis_type": "comparacion_grupos"}).json()["items"][0]["id"]
    detail = client.get(f"{results}/{compared}").json()
    assert "code" not in detail and len(detail["manifest"]["tablas"]) == 2
    response = client.get(f"{results}/{compared}/download")
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    assert list(files) == [
        "resumen.md",
        "tablas/01_Grupos.csv",
        "tablas/02_Comparación.csv",
        "graficos/01_peso_según_sexo.png",
    ]
    assert files["graficos/01_peso_según_sexo.png"].startswith(b"\x89PNG")
    assert files["tablas/02_Comparación.csv"].startswith(b"\xef\xbb\xbfMedida,Valor\r\n")
    summary = files["resumen.md"].decode()
    assert "11 usados y 1 excluidos" in summary and "| p | < 0.001 |" in summary and "## Limitaciones" in summary
    assert not any(b"comparar_grupos" in data for data in files.values())
    other = client.get(f"{results}/{item['id']}/download").content
    with zipfile.ZipFile(io.BytesIO(other)) as archive:
        assert archive.read("resumen.md").decode().startswith("# Peso \\| según \\*sexo\\*\n")

    # Otro usuario, o el mismo análisis pedido desde otro proyecto: 404.
    mine = str(uuid4())
    store.data["projects"].append({"id": mine, "user_id": str(uuid4()), "project_type": "general"})
    intruder = Identity(store.data["projects"][-1]["user_id"], store)
    client.app.dependency_overrides[authenticated] = lambda: intruder
    for suffix in ("", f"/{compared}", f"/{compared}/download"):
        assert client.get(results + suffix).status_code == 404
    assert client.get(f"/projects/{mine}/chat-analyses").json()["items"] == []
    for suffix in ("", "/download"):
        assert client.get(f"/projects/{mine}/chat-analyses/{compared}{suffix}").status_code == 404


def test_every_sheet_with_the_headers_of_the_data_view_and_known_alpha(api):
    client, store, remote, path = api
    book, items = Workbook(), [(4, 5, 2), (3, 3, 3), (5, 5, 1), (2, 1, 4), (4, 4, 2), (1, 2, 5)]
    sheet(book, "Encuesta", [("Encuesta 2026",), (), ("código", "P1", "P2", "P3")], first=True)
    for number, answers in enumerate(items):
        book["Encuesta"].append([f"{number:03d}", *answers])
    sheet(book, "Notas", [("alumno", "antes", "después"), ("a", 10, 12), ("b", 11, 14), ("c", 9, 13), ("d", 12, None)])
    attach(client, path, "libro.xlsx", save(book))
    code = """
tabla = statia.cargar("T1")
print(list(tabla.columns), tabla["código"].iloc[0])
statia.alfa_cronbach("T1", ["P1", "P2", "P3"], inversos=["P3"], minimo=1, maximo=5)
statia.comparar_pareadas("T2", "antes", "después")"""
    remote.script = ["python", (code, {"respuesta": "Listo."})]
    status, state = send(client, path, "Calcula la fiabilidad y compara las notas")
    assert status == "completed", state
    alpha, paired = last(client, path)["analyses"]
    rows = [(a, b, 6 - c) for a, b, c in items]
    variance = lambda values: stats.tvar(values)  # noqa: E731
    expected = 3 / 2 * (1 - sum(variance(c) for c in zip(*rows)) / variance([sum(r) for r in rows]))
    assert math.isclose(measures(alpha, "Fiabilidad")["Alfa de Cronbach"], expected)
    assert alpha["manifest"]["datos"][0]["hoja"] == "Encuesta" and alpha["manifest"]["n_usado"] == 6
    assert paired["manifest"]["datos"][0]["hoja"] == "Notas" and paired["manifest"]["n_excluido"] == 1
    assert math.isclose(measures(paired, "Comparación")["p"], stats.ttest_rel([12, 14, 13], [10, 11, 9]).pvalue)


def test_figures_accept_rounding_and_reject_inventions():
    manifest = {
        **{k: [] for k in ("datos", "variables", "filtros", "exclusiones", "limitaciones")},
        **{"titulo": "Peso", "metodo": "Welch", "n_usado": 11, "n_excluido": 1},
        "tablas": [{"titulo": "C", "columnas": ["Medida", "Valor"], "filas": [["Media", 1234.567], ["p", 0.00021]]}],
    }
    good = "1. La media es 1 234,6 (p < 0,001) con 11 casos. El umbral habitual es 0,05. Tengo P12 y 25 años."
    assert unsupported(good, [manifest], ["mayores de 25"]) == []
    assert unsupported("La media es 1 235,9.", [manifest], []) == ["1235,9"]
    assert unsupported("p < 0,0001", [manifest], []) == ["p < 0,0001"]


def test_project_type_and_context_reach_every_conversation(api):
    client, store, remote, path = api
    attach(client, path)
    remote.script = [{"respuesta": "Hola."}]
    assert send(client, path, "Hola")[0] == "completed"
    general = remote.bodies[-1]
    assert GENERAL in general["instructions"] and THESIS not in general["instructions"]
    assert "Contexto de la tesis" not in general["input"][0]["content"]

    # Tesis sin contexto: funciona y lo sabe, también al corregir una cifra.
    store.data["projects"][0]["project_type"] = "thesis"
    remote.script = [{"respuesta": "Hay 777 casos."}, {"respuesta": "Hola."}]
    assert send(client, path, "Hola")[0] == "completed"
    for body in remote.bodies[-2:]:
        assert THESIS in body["instructions"] and GENERAL not in body["instructions"]
        assert "todavía no se ha guardado" in body["input"][0]["content"]

    # Con contexto, lo recibe también otra conversación, incluso con Python.
    document = {"schema_version": 1, "general_objective": "Comparar el peso por sexo"}
    store.data["research_contexts"] = [{"project_id": store.project_id, "document": document, "revision": 1}]
    second = client.post(f"/projects/{store.project_id}/conversations", json={}).json()["id"]
    path = path.rsplit("/", 1)[0] + f"/{second}"
    attach(client, path)
    remote.script = ["python", (WELCH, {"respuesta": "Listo."})]
    assert send(client, path, "Compara")[0] == "completed"
    assert THESIS in remote.bodies[-1]["instructions"]
    assert "Comparar el peso por sexo" in remote.bodies[-1]["input"][0]["content"]


@pytest.mark.parametrize("project_type", ["general", "thesis"])
def test_ambiguous_comparisons_require_clarification_before_python(project_type):
    prompt = instructions({"project_type": project_type})
    assert "no ejecutes código ni guardes resultados, ni siquiera descriptivos" in prompt
    assert "opciones concretas basadas en las columnas del dataset" in prompt
    assert "aclaración antes de usar Python" in prompt
    assert "pregunta primero sin llamar" in OPEN_PYTHON["description"]


def test_instrument_text_says_when_it_is_missing_or_incomplete():
    def described(**metadata):
        return files_context(
            [{"id": "i", "file_role": "instrument", "original_name": "i.pdf", "metadata": metadata}], [], []
        )

    whole = described(fragments=[{"text": "1. Duermo bien"}])
    assert "1. Duermo bien" in whole and "incompleto" not in whole
    assert "no pudo extraer su texto" in described(fragments=[], pages_without_text=[1])
    assert "texto incompleto" in described(fragments=[{"text": "1. Duermo bien"}], pages_without_text=[2])
    assert "texto incompleto" in described(fragments=[{"text": "a" * 90_000}])


def test_original_travels_with_the_copy_and_reading_is_declared(api):
    client, store, remote, path = api
    # Como los CSV reales de la tesis: la primera columna es un índice sin encabezado.
    data = (",KEY,peso\n" + "".join(f"{i},k{i},{'NA' if i == 3 else 60 + i}\n" for i in range(8))).encode()
    attach(client, path, "hogares.csv", data)
    # Ni la vista previa ni el chat pueden leer esta celda: se guarda igual y se analiza desde el original.
    only = attach(client, path, "largo.csv", b"id,nota\n1," + b"x" * 2001 + b"\n2,corta\n")
    rows = client.get(f"/projects/{store.project_id}/files/{only['id']}/rows")
    assert rows.status_code == 422 and "desde el original" in rows.json()["detail"]

    remote.script = [{"respuesta": "Hay dos tablas. ¿Qué análisis quieres hacer?"}]
    assert send(client, path, action="files_ready")[0] == "completed"
    described = json.dumps(remote.bodies[-1]["input"], ensure_ascii=False)
    assert "Ajustes de la copia de T1" in described and "«columna_1»" in described
    assert "T2 = largo.csv: sin copia preparada" in described
    content = last(client, path)["content"]
    assert "Cómo preparé «hogares.csv»" in content and "«columna_1»" in content and "«NA»" in content
    assert "no pude preparar una vista previa de «largo.csv»" in content
    remote.script = [{"respuesta": "De acuerdo."}]
    assert send(client, path, "Gracias")[0] == "completed"
    assert "Cómo preparé" not in last(client, path)["content"]

    code = """
original, solo = statia.cargar_original("T1"), statia.cargar_original("T2")
medidas = {"Filas": len(original), "NA": int((original["peso"] == "NA").sum()), "Largas": int(solo["nota"].str.len().max())}
statia.registrar("exploracion", "Original", original, ["peso"], "conteo", len(original), {"Original": medidas})"""
    remote.script = ["python", (code, {"respuesta": "Listo."})]
    status, state = send(client, path, "Comprueba el original")
    assert status == "completed", state
    analysis = last(client, path)["analyses"][0]
    assert measures(analysis, "Original") == {"Filas": 8, "NA": 1, "Largas": 2001}
    folder = next(iter(remote.containers.values()))
    uploaded = {f.name.split("-", 1)[1]: f.read_bytes() for f in folder.iterdir() if "original-" in f.name}
    assert sorted(uploaded) == sorted(
        f"original-{f['id'][:8]}-{f['original_name']}" for f in store.data["project_files"]
    )
    assert data in uploaded.values()
    index = json.loads(next(f for f in folder.iterdir() if f.name.endswith("indice.json")).read_text("utf-8"))
    assert [(t["id"], t.get("solo_original", False)) for t in index["tablas"]] == [("T1", False), ("T2", True)]
    assert {o["archivo"] for o in index["originales"]} == {"hogares.csv", "largo.csv"}
