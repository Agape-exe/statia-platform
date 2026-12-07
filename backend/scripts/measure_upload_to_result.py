"""De la subida al resultado cerca del límite (25 MB y 200 000 filas), por HTTP y con datos sintéticos.

Levanta la API real en otro proceso, con el almacén en memoria de las pruebas (archivos en disco) y
un proveedor controlado: sin credenciales, servicios remotos ni datos de usuarios. Las barreras de
320 MiB (hijo) y 450 MiB (API + hijo) son las de producción. Mide tiempo y RSS máximo del servidor
y sus hijos en cada paso. Es una medición local, no del hosting.

Desde backend: .venv/Scripts/python scripts/measure_upload_to_result.py [csv] [xlsx]
"""

import json
import os
import random
import subprocess
import sys
import tempfile
import threading
import time
import types
from pathlib import Path
from uuid import uuid4

import httpx
import psutil

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
PORT = int(os.environ.get("MEASURE_PORT", "8097"))
ROWS = 200_000


def serve(folder):
    """API con los dobles de las pruebas; los objetos de Storage van a disco, no a la memoria medida."""
    stub = types.ModuleType("test_statistics")  # Evita importar SciPy en el proceso de la API.
    stub.job_for = None
    sys.modules["test_statistics"] = stub
    import shutil

    import uvicorn
    from fastapi import HTTPException, Request
    from test_analysis_api import ControlledProvider, ResultsStore

    from app.core.auth import Identity, authenticated
    from app.core.config import Settings
    from app.main import create_app
    from app.services.columnar import file_sha256

    class DiskStore(ResultsStore):
        def target(self, path):
            return Path(folder) / path.replace("/", "_")

        async def upload(self, path, data, mime, **kwargs):
            self.target(path).write_bytes(data)

        async def upload_file(self, path, source, mime, **kwargs):
            shutil.copyfile(source, self.target(path))

        async def download(self, path, **kwargs):
            return self.target(path).read_bytes()

        async def download_to(self, path, target, *, max_bytes, **kwargs):
            if self.target(path).stat().st_size > max_bytes:
                raise HTTPException(413, "El archivo supera el límite de descarga permitido.")
            shutil.copyfile(self.target(path), target)
            return Path(target).stat().st_size, file_sha256(target)

        async def remove_object(self, path, **kwargs):
            self.target(path).unlink(missing_ok=True)

    store, provider = DiskStore(), ControlledProvider()
    app = create_app(Settings(_env_file=None))
    app.dependency_overrides[authenticated] = lambda: Identity(store.user_id, store)
    app.state.provider = provider

    @app.get("/medicion/proyecto")
    async def project():
        return store.project_id

    @app.post("/medicion/respuestas")
    async def replies(request: Request):
        provider.replies = await request.json()

    @app.get("/medicion/vistas")
    async def views():
        from app.services.workbook_context import attach_structure, candidate_views

        conversation = store.data["conversations"][-1]
        files = attach_structure(
            [f for f in store.data["project_files"] if f["file_type"] == "xlsx"], conversation["stage_data"]
        )
        return [view["view"] for file in files for view in candidate_views(file)]

    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")


def near_limit_csv(path):
    rnd = random.Random(20261206)
    with open(path, "w", encoding="utf-8", newline="\n") as output:
        output.write("participante,grupo,puntaje,edad,ingreso,comentario\n")
        for i in range(ROWS):
            output.write(
                f"P{i:07d},{'AB'[i % 2]},{rnd.gauss(50, 9):.3f},{rnd.randint(18, 80)},{rnd.random() * 5000:.2f},"
                f"texto sintetico de relleno {rnd.getrandbits(280):070x}\n"
            )


def near_limit_xlsx(path):
    """Dos hojas relacionadas: 200 000 mediciones por 14 columnas y 40 000 participantes."""
    from openpyxl import Workbook

    rnd = random.Random(20261206)
    book = Workbook(write_only=True)
    people = book.create_sheet("Participantes")
    people.append(["id_participante", "sexo", "edad"])
    for i in range(ROWS // 5):
        people.append([f"P{i:06d}", rnd.choice("FM"), rnd.randint(18, 80)])
    measures = book.create_sheet("Mediciones")
    measures.append(["id_participante", "visita", "puntaje", *(f"medida_{j}" for j in range(11))])
    for i in range(ROWS):
        values = [round(rnd.random() * 1000, 4) for _ in range(11)]
        measures.append([f"P{i // 5:06d}", i % 5 + 1, round(rnd.gauss(50, 9), 3), *values])
    book.save(path)


class Peaks:
    """RSS máximo del servidor, de sus hijos y del conjunto en cada paso."""

    def __init__(self, pid):
        self.process, self.stop = psutil.Process(pid), threading.Event()
        self.reset()
        threading.Thread(target=self.watch, daemon=True).start()

    def reset(self):
        self.api = self.children = self.total = 0
        self.started = time.perf_counter()

    def watch(self):
        while not self.stop.wait(0.05):
            try:
                api = self.process.memory_info().rss
                children = 0
                for child in self.process.children(recursive=True):
                    try:
                        children += child.memory_info().rss
                    except psutil.NoSuchProcess:
                        pass
            except psutil.NoSuchProcess:
                return
            self.api, self.children = max(self.api, api), max(self.children, children)
            self.total = max(self.total, api + children)

    def report(self, scenario, step, **extra):
        row = {"escenario": scenario, "paso": step, "segundos": round(time.perf_counter() - self.started, 1)}
        for name in ("api", "children", "total"):
            row[f"pico_{name}_mib"] = round(getattr(self, name) / 1048576, 1)
        print(json.dumps({**row, **extra}, ensure_ascii=False), flush=True)
        self.reset()


def checked(response):
    if response.status_code >= 400:
        raise SystemExit(f"{response.request.url.path}: {response.status_code} {response.text[:600]}")
    return response.json() if response.content else None


def conversation(client, base, *actions, **body):
    created = checked(client.post(base + "/conversations", json={"provider": "gemini"}))
    path = f"{base}/conversations/{created['id']}"
    for action in actions:
        turn = {"request_id": str(uuid4()), "action": action, "content": "", **body}
        checked(client.post(path + "/turns", json=turn))
    return path


def upload(client, base, path, source):
    with open(source, "rb") as handle:
        file = checked(
            client.post(path + "/files", files={"file": (source.name, handle)}, data={"file_role": "dataset"})
        )
    while True:
        state = checked(client.get(f"{base}/files/{file['id']}/ingestion"))
        if state["status"] in ("listo", "fallido"):
            break
        time.sleep(1)
    if state["status"] != "listo":
        raise SystemExit(f"Ingesta fallida: {state}")
    return file["id"]


def run_plan(client, path, peaks, scenario, fid, sheet, columns, request, **changes):
    """Solicitud, propuesta controlada, aceptación, preparación y ejecución, como en la interfaz."""

    def act(action, **body):
        return checked(
            client.post(path + "/turns", json={"request_id": str(uuid4()), "action": action, "content": "", **body})
        )

    roles = ["outcome", "predictor"]
    variables = [{"file_id": fid, "sheet": sheet, "column": c, "role": r} for c, r in zip(columns, roles)]
    plan = {
        "title": "Análisis solicitado",
        "objective": "Describir " + " y ".join(columns),
        "variables": variables,
        "procedure": "descriptive",
        "method": "Estadística descriptiva",
        "justification": "Finalidad indicada",
        "requirements": ["Revisar el alcance"],
        "limitations": ["Describe los registros observados"],
        "expected_outputs": ["Resúmenes globales"],
        "methodology_confirmed": True,
        **changes,
    }
    answer = {"response": "Preparé una propuesta.", "suggested_stage": "proposal", "proposals": [plan]}
    # Segunda copia por si el servidor pide una corrección: la medición falla con su mensaje, no por vacío.
    checked(client.post("/medicion/respuestas", json=[answer, answer]))
    known = {p["id"] for p in checked(client.get(path))["proposals"]}
    act("message", content=request)
    created = [p for p in checked(client.get(path))["proposals"] if p["id"] not in known]
    if len(created) != 1:
        raise SystemExit(checked(client.get(path))["messages"][-1]["content"])
    peaks.report(scenario, f"propuesta ({sheet})")
    proposal = path + "/proposals/" + created[0]["id"]
    checked(client.patch(proposal, json={"status": "accepted"}))
    act("prepare_execution", proposal_id=created[0]["id"])
    for _ in range(6):
        prep = checked(client.get(path))["conversation"]["stage_data"]["execution_preparation"]["result"]
        if prep["status"] == "READY" or not prep["questions"]:
            break
        question = prep["questions"][0]
        values = {c["value"] for c in question["choices"]}
        act("clarify_execution", question_id=question["id"], answer="yes" if "yes" in values else "none")
    if prep["status"] != "READY":
        raise SystemExit(json.dumps(prep, ensure_ascii=False)[:1500])
    peaks.report(scenario, f"preparación ({sheet})")
    body = {
        "request_id": prep["request_id"],
        "specification": {**prep["specification"], "decisions_confirmed": True},
        "preparation_fingerprint": prep["fingerprint"],
    }
    result = checked(client.post(proposal + "/runs", json=body))["result"]
    used = [{"hoja": f.get("sheet"), "filas": (f.get("view") or {}).get("output_rows")} for f in result["files"]]
    peaks.report(scenario, f"ejecución ({sheet})", estado=result["status"], fuente=used)


def main(names):
    builders = {"csv": near_limit_csv, "xlsx": near_limit_xlsx}
    with tempfile.TemporaryDirectory(prefix="statia-limite-", ignore_cleanup_errors=True) as folder:
        sources = {}
        for name in names:
            sources[name] = Path(folder) / f"limite.{name}"
            builders[name](sources[name])
        server = subprocess.Popen([sys.executable, __file__, "--serve", folder], cwd=ROOT)
        try:
            with httpx.Client(base_url=f"http://127.0.0.1:{PORT}", timeout=1200, trust_env=False) as client:
                for _ in range(120):
                    try:
                        project = checked(client.get("/medicion/proyecto"))
                        break
                    except httpx.TransportError:
                        time.sleep(0.5)
                peaks, base = Peaks(server.pid), f"/projects/{project}"
                for name in names:
                    first = ["instrument_no"] if name == names[0] else ["new_files", "instrument_no"]
                    path = conversation(client, base, *first)
                    peaks.reset()
                    fid = upload(client, base, path, sources[name])
                    size = round(sources[name].stat().st_size / 1048576, 1)
                    peaks.report(name, "subida e ingesta", original_mib=size, filas=ROWS)
                    sheet = "tabla" if name == "csv" else "Mediciones"
                    params = {"offset": ROWS - 50, "sheet": sheet}
                    page = checked(client.get(f"{base}/files/{fid}/rows", params=params))
                    peaks.report(name, "ver datos", filas=page["total_rows"])
                    request = "Quiero descriptiva global de puntaje."
                    run_plan(client, path, peaks, name, fid, sheet, ["puntaje"], request)
                    if name == "csv":
                        # Dos medidas y el identificador: 600 000 celdas, el tope de ejecución.
                        request = (
                            "Quiero correlación Pearson de ingreso con puntaje. Hubo muestreo aleatorio individual, "
                            "una medición por participante, sin pareamiento ni conglomerados."
                        )
                        changes = {
                            "objective": "Relacionar puntaje e ingreso",
                            "procedure": "correlation",
                            "method": "Pearson de puntaje e ingreso",
                            "expected_outputs": ["Coeficientes de correlación", "Valores p"],
                        }
                        path = conversation(client, base, "reuse", file_ids=[fid])
                        run_plan(client, path, peaks, name, fid, sheet, ["puntaje", "ingreso"], request, **changes)
                    else:
                        # Unión de 200 000 filas: clave y una medida, el tope de 400 000 celdas por vista.
                        view = checked(client.get("/medicion/vistas"))[0]
                        run_plan(client, path, peaks, name, fid, view, ["puntaje"], request)
        finally:
            server.terminate()
            server.wait()


if __name__ == "__main__":
    if sys.argv[1:2] == ["--serve"]:
        serve(sys.argv[2])
    else:
        main([name for name in ("csv", "xlsx") if name in sys.argv[1:]] or ["csv", "xlsx"])
