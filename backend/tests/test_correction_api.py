"""API de «Corregir dataset» con OpenAI simulado: el contenedor ejecuta aquí el módulo verificado."""

import json
import re
import subprocess
import sys
import time
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from test_chat_api import MemoryStore

from app.core.auth import Identity, authenticated
from app.core.config import Settings
from app.main import create_app
from app.services import code_interpreter, correction
from app.services import correction_functions as functions

CSV = b"id,sexo,peso\n1,F,60.5\n2,Femenino,61\n3,femenino,62\n4,M,63\n5,M,NA\n6,F,64\n7,F,65\n"
REVIEW = {
    "summary": "Conviene arreglar la columna sexo.",
    "corrections": [
        {"id": "h0.categorias", "recommended": True, "reason": "Hay 3 formas."},
        {"id": "h0.marcadores", "recommended": False, "reason": "Falta un peso."},
    ],
    "merges": [
        {"sheet": 0, "position": 1, "from": ["F"], "to": "Femenino"},
        {"sheet": 0, "position": 1, "from": ["Inventado"], "to": "M"},
    ],
}


class FakeOpenAI:
    """Contenedores y Responses API en memoria; `tamper` altera el trabajo del contenedor."""

    def __init__(self, folder):
        self.folder, self.containers, self.requests = folder, {}, []
        self.review, self.adjust, self.omit, self.tamper, self.fail = REVIEW, None, None, None, []

    def __call__(self, request):
        path, method = request.url.path.removeprefix("/v1"), request.method
        self.requests.append((method, path))
        if path == "/responses":
            return self.respond(json.loads(request.content))
        if path == "/containers":
            assert json.loads(request.content)["memory_limit"] == "1g"
            name = f"cntr_{len(self.requests)}"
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
            file = f"{len(self.requests)}-{re.search(rb'filename="([^"]+)"', head)[1].decode()}"
            (folder / file).write_bytes(body.rsplit(b"\r\n--", 1)[0])
            return httpx.Response(200, json={"path": f"/mnt/data/{file}"})
        if len(rest) == 1:
            files = [{"id": f.name, "path": f"/mnt/data/{f.name}"} for f in folder.iterdir()]
            return httpx.Response(200, json={"data": files, "has_more": False})
        return httpx.Response(200, content=(folder / rest[1]).read_bytes())

    def respond(self, body):
        assert body["store"] is False and body["stream"] is True
        self.prompt = body["input"][0]["content"]
        if self.fail:
            return self.fail.pop(0)
        folder = self.containers[body["tools"][0]["container"]]
        order = re.search(r'ejecutar\("/mnt/data/([^"]+)"', self.prompt)[1]
        local = (folder / order).read_text(encoding="utf-8").replace("/mnt/data/", folder.as_posix() + "/")
        job = {**json.loads(local), "adjust": self.adjust, "omit": self.omit}
        functions.work(job)
        if self.tamper:
            self.tamper(job)
        text = json.dumps(self.review if job["action"] == "diagnosticar" else {"applied": True, "note": "Hecho."})
        message = {"type": "message", "content": [{"type": "output_text", "text": text}]}
        return stream(
            {"type": "response.output_item.done", "item": {"type": "code_interpreter_call", "code": "x"}},
            {"type": "response.output_item.done", "item": message},
            {"type": "response.completed", "response": {"status": "completed", "usage": {}}},
        )


def stream(*events):
    return httpx.Response(200, text="".join(f"event: x\ndata: {json.dumps(e)}\n\n" for e in events))


@pytest.fixture
def api(tmp_path):
    app = create_app(Settings(_env_file=None, openai_api_key="sintetica", openai_terra_enabled=True))
    store, remote = MemoryStore(), FakeOpenAI(tmp_path)
    app.dependency_overrides[authenticated] = lambda: Identity(store.user_id, store)
    app.state.code_interpreter.transport = httpx.MockTransport(remote)
    with TestClient(app) as client:
        yield client, store, remote, app, f"/projects/{store.project_id}/dataset-correction"


def wait(client, url):
    for _ in range(200):
        job = client.get(url).json()
        if job["status"] not in ("revisando", "corrigiendo"):
            return job
        time.sleep(0.1)
    raise AssertionError("El trabajo no terminó.")


def start(client, base, data=CSV, name="encuesta.csv"):
    response = client.post(base, files={"file": (name, data)})
    assert response.status_code == 202, response.text
    return f"{base}/{response.json()['id']}"


def test_full_flow_keeps_figures_from_files_and_saves_nothing(api):
    client, store, remote, app, base = api
    before = json.dumps(store.data)
    url = start(client, base)
    job = wait(client, url)
    assert job["status"] == "listo", job
    found = {c["id"]: c for c in job["diagnosis"]["sheets"][0]["corrections"]}
    assert {key: c["count"] for key, c in found.items()} == {"h0.marcadores": 1, "h0.categorias": 1, "h0.variantes": 3}
    # Una explicación con cifras del modelo se sustituye; la unión con valores inexistentes se descarta.
    assert found["h0.categorias"]["reason"] == correction.TEXTS["categorias"][1]
    assert found["h0.marcadores"]["reason"] == "Falta un peso."
    assert found["h0.marcadores"]["recommended"]  # Columna numérica: el modelo no puede desaconsejarla.
    assert not found["h0.variantes"]["recommended"] and job["diagnosis"]["ok"] is False
    assert client.get(url + "/file").status_code == 409
    assert client.post(url + "/corrections", json={"selected": []}).status_code == 422
    assert client.post(url + "/corrections", json={"selected": ["h0.otra"]}).status_code == 422

    remote.adjust = "def ajustar(hoja, tabla):\n    return tabla[tabla['id'] != '7']\n"
    body = {"selected": ["h0.variantes", "h0.marcadores"], "instruction": "Quita el registro 7"}
    assert client.post(url + "/corrections", json=body).json()["status"] == "corrigiendo"
    job = wait(client, url)
    assert job["status"] == "corregido", job
    assert "Quita el registro 7" in remote.prompt
    assert [(c["column"], c["count"], c["unit"]) for c in job["result"]["changes"]] == [
        (None, 1, "filas eliminadas"),
        ("sexo", 3, "celdas"),
        ("peso", 1, "celdas"),
    ]
    # Lo no elegido solo se lista si sigue en el archivo: unir variantes ya igualó «femenino».
    assert [(c["text"], c["column"], c["count"], c["review"]) for c in job["result"]["unchanged"]] == [
        (correction.ABSENT, "peso", 1, True)
    ]
    file = client.get(url + "/file")
    assert "encuesta-corregido.csv" in file.headers["content-disposition"]
    expected = b"id,sexo,peso\n1,Femenino,60.5\n2,Femenino,61\n3,Femenino,62\n4,M,63\n5,M,\n6,Femenino,64\n"
    assert file.content == expected
    assert client.get(base).json()["job"]["id"] == job["id"]

    workdir = next(iter(app.state.corrections.jobs.values())).workdir
    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404 and not remote.containers and not workdir.exists()
    assert json.dumps(store.data) == before and not store.objects
    assert not any(path.startswith("/files") for _, path in remote.requests)


def test_similar_options_differ_and_what_stays_the_same_is_listed(api):
    client, _, remote, _, base = api
    remote.review = {
        **REVIEW,
        "corrections": [
            {"id": "h0.categorias", "recommended": True, "reason": "Une F y Femenino."},
            {"id": "h0.fechas_dia_mes", "recommended": True, "reason": "Son fechas."},
        ],
    }
    days = ["05/05/2026", "02/03/2026", "03/04/2026", "04/05/2026", "05/06/2026", "06/07/2026", "07/08/2026"]
    lines = CSV.decode().splitlines()
    data = "\n".join([lines[0] + ",fecha", *[f"{line},{day}" for line, day in zip(lines[1:], days)]]) + "\n"
    url = start(client, base, data.encode())
    found = {c["id"]: c for c in wait(client, url)["diagnosis"]["sheets"][0]["corrections"]}
    same, merge, dates = (found[f"h0.{kind}"] for kind in ("categorias", "variantes", "fechas_dia_mes"))
    assert "mayúsculas, tildes y espacios" in same["title"] and "No une palabras distintas" in same["reason"]
    assert "abreviaturas" in merge["title"] and merge["columns"][0]["examples"] == [["F", "Femenino"]]
    assert "«02/03/2026» se leería como 2 de marzo de 2026" in dates["reason"] and not dates["recommended"]
    client.post(url + "/corrections", json={"selected": ["h0.categorias"]})
    result = wait(client, url)["result"]
    assert {(c["text"], c["count"], c["review"]) for c in result["unchanged"]} == {
        (correction.TEXTS["marcadores"][0], 1, False),
        (merge["title"], 3, False),
        (dates["title"], 7, False),
        (correction.ABSENT, 1, True),
    }
    assert b"02/03/2026" in client.get(url + "/file").content


def test_other_user_and_other_project_cannot_see_the_job(api):
    client, store, _, app, base = api
    url = start(client, base)
    wait(client, url)
    other = MemoryStore()
    app.dependency_overrides[authenticated] = lambda: Identity(other.user_id, other)
    assert client.get(url).status_code == 404  # Proyecto ajeno.
    mine = url.replace(store.project_id, other.project_id)
    for response in (client.get(mine), client.get(mine + "/file"), client.delete(mine)):
        assert response.status_code == 404
    assert client.get(f"/projects/{other.project_id}/dataset-correction").json()["job"] is None
    assert client.get(url.replace(store.project_id, str(uuid4()))).status_code == 404


def test_job_expires_and_cleans_up(api, monkeypatch):
    client, _, remote, app, base = api
    url = start(client, base)
    wait(client, url)
    job = next(iter(app.state.corrections.jobs.values()))
    monkeypatch.setattr(correction, "TTL_SECONDS", 0.05)
    client.post(url + "/corrections", json={"selected": ["h0.categorias"]})
    for _ in range(100):
        if not remote.containers and not job.workdir.exists():
            break
        time.sleep(0.1)
    response = client.get(url)
    assert response.status_code == 404 and "caducó" in response.json()["detail"]
    assert not remote.containers and not job.workdir.exists()


def altered(job):
    if job["action"] == "corregir":
        with open(job["output"], "r+b") as file:
            data = file.read().replace(b"60.5", b"99.5")
            file.seek(0)
            file.write(data)


def unlisted(job):
    """Quita una fila y la declara, pero nadie lo eligió."""
    if job["action"] == "corregir":
        with open(job["result"], encoding="utf-8") as file:
            changes = json.load(file)
        changes["sheets"][0]["removed_rows"] = {"filas_repetidas": [7]}
        with open(job["result"], "w", encoding="utf-8") as file:
            json.dump(changes, file)
        with open(job["output"], "rb") as file:
            rows = file.read().splitlines(keepends=True)
        with open(job["output"], "wb") as file:
            file.writelines(rows[:-1])


@pytest.mark.parametrize("tamper", [altered, unlisted])
def test_corrected_file_that_does_not_match_is_not_delivered(api, tamper):
    client, _, remote, _, base = api
    url = start(client, base)
    wait(client, url)
    remote.tamper = tamper
    client.post(url + "/corrections", json={"selected": ["h0.categorias"]})
    job = wait(client, url)
    assert (job["status"], job["error"]) == ("error", correction.NOT_VERIFIED)
    assert job["result"] is None and client.get(url + "/file").status_code == 409
    remote.tamper = None  # La selección se puede reintentar sobre el mismo diagnóstico.
    client.post(url + "/corrections", json={"selected": ["h0.categorias"]})
    assert wait(client, url)["status"] == "corregido"


def test_errors_memory_retry_and_expired_container(api, monkeypatch):
    client, _, remote, _, base = api
    generic = httpx.Response(400, json={"error": {"message": "There was an issue with your request."}})
    remote.fail = [generic]
    monkeypatch.setattr(code_interpreter, "MEMORY_SUSPECT_SECONDS", 0)
    url = start(client, base)
    job = wait(client, url)
    assert (job["status"], job["error"], job["retryable"]) == ("error", correction.MEMORY, True)
    assert not remote.containers
    monkeypatch.undo()
    remote.fail = [stream({"type": "response.failed", "response": {"status": "failed", "error": {"code": "x"}}})]
    assert client.post(url + "/retry").status_code == 202
    assert wait(client, url)["error"] == "OpenAI no pudo completar la consulta."
    no_balance = {"type": "insufficient_quota", "code": "credit_balance_exhausted"}
    remote.fail = [stream({"type": "error", "error": no_balance})]
    client.post(url + "/retry")
    assert "no tiene saldo disponible" in wait(client, url)["error"]
    client.post(url + "/retry")
    assert wait(client, url)["status"] == "listo"
    remote.containers.clear()  # Caducó el contenedor: se crea otro y se vuelve a subir el archivo.
    client.post(url + "/corrections", json={"selected": ["h0.categorias"]})
    assert wait(client, url)["status"] == "corregido"


def test_rejected_files_and_disabled_terra(api):
    client, _, remote, app, base = api
    assert client.post(base, files={"file": ("datos.json", b"[]")}).status_code == 422
    assert client.post(base, files={"file": ("datos.csv", b"")}).status_code == 422
    job = wait(client, start(client, base, b"no es un libro", "datos.xlsx"))
    assert job["status"] == "error" and "XLSX válido" in job["error"] and not job["retryable"]
    assert remote.requests == []
    app.state.settings.openai_terra_enabled = False
    state = client.get(base).json()
    assert state["available"] is False and "deshabilitada" in state["message"]
    assert client.post(base, files={"file": ("d.csv", CSV)}).status_code == 503


def test_formulas_without_saved_result_are_rejected(tmp_path):
    from openpyxl import Workbook

    from app.services.correction_worker import Problem, precheck

    book = Workbook()
    book.active.append(["a", "b"])
    book.active.append([1, "=A2+1"])
    path = tmp_path / "formulas.xlsx"
    book.save(path)
    with pytest.raises(Problem, match="fórmulas sin resultado"):
        precheck(str(path), Settings(_env_file=None))


def test_api_never_loads_pandas():
    code = "import sys, app.main; print({'pandas', 'numpy', 'openpyxl'} & set(sys.modules))"
    output = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert output.stdout.strip() == "set()"
