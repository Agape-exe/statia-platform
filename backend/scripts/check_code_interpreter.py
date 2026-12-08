"""Comprobación real de gpt-6.1-terra con Code Interpreter, solo con datos sintéticos.

Uso (gasta dinero): python scripts/check_code_interpreter.py --salida DIRECTORIO --fases auto,entorno,base
Lee OPENAI_API_KEY del entorno o de backend/.env y nunca la imprime. Cada fase crea y elimina su
contenedor. El gasto estimado se acumula en DIRECTORIO/gasto.json y detiene el script en el tope.
La salida (informe, código recuperado y PNG) se guarda fuera del repositorio.
"""

import argparse
import json
import math
import os
import random
import re
import sys
import time
import zipfile
from pathlib import Path
from statistics import fmean, variance

import httpx
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
API = "https://api.openai.com/v1"
MODEL = "gpt-6.1-terra"
# US$ por millón de tokens; la entrada sin caché se estima como escritura de caché (la más cara).
INPUT, CACHED, OUTPUT, CONTAINER = 1.25, 0.05, 5.0, 0.03
BUDGET, RESERVE = 1.80, 0.15
INCLUDE = ["code_interpreter_call.outputs", "reasoning.encrypted_content"]

MODULE = '''"""Funciones verificadas de prueba."""
VERSION = "prueba-1"


def alfa_cronbach(datos):
    datos = datos.dropna()
    k = datos.shape[1]
    return k / (k - 1) * (1 - datos.var(ddof=1).sum() / datos.sum(axis=1).var(ddof=1))
'''

ENVIRONMENT = """import importlib.metadata as m, json, os, platform, socket, urllib.request
out = {"python": platform.python_version(), "cpus": os.cpu_count(), "librerias": {}}
for name in ("pandas", "numpy", "scipy", "statsmodels", "pingouin", "scikit-learn", "openpyxl", "matplotlib",
             "pyarrow", "duckdb", "polars", "python-calamine", "seaborn", "factor-analyzer"):
    try:
        out["librerias"][name] = m.version(name)
    except m.PackageNotFoundError:
        out["librerias"][name] = None
for path in ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes"):
    if os.path.exists(path):
        out["limite_memoria"] = open(path).read().strip()
out["memoria_total_kb"] = open("/proc/meminfo").readline().split()[1]
socket.setdefaulttimeout(8)
for url in ("https://pypi.org/simple/pingouin/", "https://example.com"):
    try:
        out[url] = urllib.request.urlopen(url).status
    except Exception as exc:
        out[url] = type(exc).__name__ + ": " + str(exc)[:120]
out["archivos"] = sorted(os.listdir("/mnt/data"))
print("<<<" + json.dumps(out) + ">>>")
"""

# Cada libro se lee en un proceso aparte: si falta memoria, muere ese proceso y no el intérprete.
BOOK = """import json, resource, subprocess, sys, time
CHILD = '''
import json, resource, sys, time
import pandas as pd
start = time.time()
out = {"hojas": {}}
if sys.argv[2] == "todas":
    frames = pd.read_excel(sys.argv[1], sheet_name=None)
    items = frames.items()
elif sys.argv[2] == "openpyxl_completo":
    import openpyxl
    book = openpyxl.load_workbook(sys.argv[1], data_only=True)
    items = ((sheet.title, pd.DataFrame(list(sheet.values)[1:])) for sheet in book)
else:
    book = pd.ExcelFile(sys.argv[1])
    items = ((name, book.parse(name)) for name in book.sheet_names)
for name, frame in items:
    out["hojas"][name] = [*frame.shape, float(frame.iloc[:, 0].mean())]
out["segundos"] = round(time.time() - start, 1)
out["pico_mib"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
print(json.dumps(out))
'''
result = {}
for mode in MODES:
    start = time.time()
    done = subprocess.run([sys.executable, "-c", CHILD, BOOK_PATH, mode], capture_output=True, text=True)
    result[mode] = {"codigo": done.returncode, "segundos": round(time.time() - start, 1),
                    "salida": json.loads(done.stdout) if done.returncode == 0 else done.stderr[-300:]}
    print("<<<" + json.dumps({mode: result[mode]}) + ">>>", flush=True)
"""


class Client:
    def __init__(self, out):
        key = os.environ.get("OPENAI_API_KEY") or dotenv_values(ROOT / ".env").get("OPENAI_API_KEY")
        if not key:
            sys.exit("Falta OPENAI_API_KEY.")
        self.http = httpx.Client(
            headers={"Authorization": f"Bearer {key}"},
            timeout=httpx.Timeout(900, connect=20),
        )
        self.out, self.ledger = out, out / "gasto.json"
        self.spent = json.loads(self.ledger.read_text())["usd"] if self.ledger.exists() else 0.0

    def charge(self, amount):
        self.spent += amount
        self.ledger.write_text(json.dumps({"usd": round(self.spent, 5)}))

    def call(self, method, path, **options):
        response = self.http.request(method, API + path, **options)
        if response.is_error:
            error = response.json().get("error", {}) if "json" in response.headers.get("content-type", "") else {}
            raise ApiError(response.status_code, error.get("code"), str(error.get("message"))[:300])
        return response

    def container(self, **extra):
        self.charge(CONTAINER)
        return self.call(
            "POST",
            "/containers",
            json={"name": "statia-viabilidad", "memory_limit": "1g", **extra},
        ).json()

    def upload(self, container, name, data):
        """Ruta real en el contenedor: la API antepone un prefijo al nombre del archivo."""
        started = time.monotonic()
        path = self.call("POST", f"/containers/{container}/files", files={"file": (name, data)}).json()["path"]
        show("subida", {"archivo": name, "segundos": round(time.monotonic() - started, 1)})
        return path

    def delete(self, container):
        return self.call("DELETE", f"/containers/{container}").status_code

    def turn(self, label, history, text, container, **options):
        if self.spent + RESERVE > BUDGET:
            sys.exit(f"Tope de gasto alcanzado: US${self.spent:.3f}.")
        history = [*history, {"role": "user", "content": text}]
        body = {
            "model": MODEL,
            "input": history,
            "tools": [{"type": "code_interpreter", "container": container}],
            "tool_choice": "required",
            # En segundo plano la respuesta se conserva y la API rechaza el razonamiento cifrado.
            "include": INCLUDE[:1] if options.get("background") else INCLUDE,
            "reasoning": {"effort": "low"},
            "max_output_tokens": 8000,
            "store": False,
            **options,
        }
        started = time.monotonic()
        data = self.call("POST", "/responses", json=body).json()
        accepted = round(time.monotonic() - started, 1)
        while data["status"] in ("queued", "in_progress"):
            time.sleep(2)
            data = self.call("GET", f"/responses/{data['id']}", params={"include[]": INCLUDE[:1]}).json()
        usage = data.get("usage") or {}
        cached = (usage.get("input_tokens_details") or {}).get("cached_tokens", 0)
        fresh = usage.get("input_tokens", 0) - cached
        cost = (fresh * INPUT + cached * CACHED + usage.get("output_tokens", 0) * OUTPUT) / 1e6
        self.charge(cost)
        calls = [item for item in data["output"] if item["type"] == "code_interpreter_call"]
        logs = "\n".join(o["logs"] for c in calls for o in c.get("outputs") or [] if o["type"] == "logs")
        messages = [p for i in data["output"] if i["type"] == "message" for p in i["content"]]
        report = {
            "estado": data["status"],
            "error": data.get("error") or data.get("incomplete_details"),
            "segundos": round(time.monotonic() - started, 1),
            "segundos_hasta_aceptar": accepted,
            "llamadas": [
                {
                    "estado": c["status"],
                    "codigo": c["code"],
                    "salidas": c.get("outputs"),
                }
                for c in calls
            ],
            "contenedor": calls[0]["container_id"] if calls else None,
            "tokens": usage,
            "usd_tokens": round(cost, 5),
            "texto": "".join(p.get("text", "") for p in messages),
            "citas": [a.get("filename") for p in messages for a in p.get("annotations", [])],
        }
        (self.out / f"{label}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
        brief = {
            k: report[k]
            for k in (
                "estado",
                "error",
                "segundos",
                "segundos_hasta_aceptar",
                "usd_tokens",
                "citas",
            )
        }
        tokens = {k: usage.get(k) for k in ("input_tokens", "output_tokens")} | {"cached": cached}
        show(label, {**brief, "llamadas": len(calls), "tokens": tokens})
        return (
            report,
            [*history, *data["output"]],
            [json.loads(x) for x in re.findall(r"<<<(.*?)>>>", logs)],
        )


class ApiError(Exception):
    pass


def show(label, value):
    print(label, json.dumps(value, ensure_ascii=False, default=str), flush=True)


def sample():
    """120 casos: dos grupos con varianzas distintas y cuatro ítems correlacionados."""
    rng = random.Random(20261207)
    rows = []
    for i in range(120):
        group = "A" if i < 50 else "B"
        trait = rng.gauss(0, 1)
        items = [min(5, max(1, round(3 + trait + rng.gauss(0, 0.8)))) for _ in range(4)]
        rows.append(
            [
                i + 1,
                group,
                round(rng.gauss(50, 6) if group == "A" else rng.gauss(54, 12), 3),
                *items,
            ]
        )
    return ["caso", "grupo", "puntaje", "i1", "i2", "i3", "i4"], rows


def local_reference(rows):
    """Fórmulas directas con la biblioteca estándar; SciPy solo aporta la cola de la t."""
    from scipy.special import stdtr

    a, b = ([r[2] for r in rows if r[1] == g] for g in "AB")
    va, vb = variance(a) / len(a), variance(b) / len(b)
    t = (fmean(a) - fmean(b)) / math.sqrt(va + vb)
    df = (va + vb) ** 2 / (va**2 / (len(a) - 1) + vb**2 / (len(b) - 1))
    items = [r[3:] for r in rows]
    alpha = 4 / 3 * (1 - sum(variance(c) for c in zip(*items)) / variance([sum(r) for r in items]))
    return {"t": t, "gl": df, "p": 2 * stdtr(df, -abs(t)), "alfa": alpha}


def csv_bytes(header, rows):
    return "\n".join(",".join(map(str, row)) for row in [header, *rows]).encode()


def workbook(path, sheets):
    """XLSX mínimo escrito en streaming: sheets = {nombre: (encabezado, iterable de filas numéricas)}."""
    main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    office = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    package = "http://schemas.openxmlformats.org/package/2006"
    kind = "application/vnd.openxmlformats-officedocument.spreadsheetml"
    numbers = range(1, len(sheets) + 1)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as book:
        book.writestr(
            "[Content_Types].xml",
            f'<Types xmlns="{package}/content-types"><Default Extension="rels" '
            'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            f'<Override PartName="/xl/workbook.xml" ContentType="{kind}.sheet.main+xml"/>'
            + "".join(
                f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="{kind}.worksheet+xml"/>'
                for i in numbers
            )
            + "</Types>",
        )
        book.writestr(
            "_rels/.rels",
            f'<Relationships xmlns="{package}/relationships"><Relationship Id="rId1" '
            f'Type="{office}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        )
        book.writestr(
            "xl/workbook.xml",
            f'<workbook xmlns="{main}" xmlns:r="{office}"><sheets>'
            + "".join(f'<sheet name="{n}" sheetId="{i}" r:id="rId{i}"/>' for i, n in enumerate(sheets, 1))
            + "</sheets></workbook>",
        )
        book.writestr(
            "xl/_rels/workbook.xml.rels",
            f'<Relationships xmlns="{package}/relationships">'
            + "".join(
                f'<Relationship Id="rId{i}" Type="{office}/worksheet" Target="worksheets/sheet{i}.xml"/>'
                for i in numbers
            )
            + "</Relationships>",
        )
        for i, (header, rows) in enumerate(sheets.values(), 1):
            with book.open(f"xl/worksheets/sheet{i}.xml", "w", force_zip64=True) as sheet:
                titles = "".join(f'<c t="inlineStr"><is><t>{h}</t></is></c>' for h in header)
                sheet.write(f'<worksheet xmlns="{main}"><sheetData><row>{titles}</row>'.encode())
                for row in rows:
                    sheet.write(("<row>" + "".join(f"<c><v>{v}</v></c>" for v in row) + "</row>").encode())
                sheet.write(b"</sheetData></worksheet>")


def book_file(out, kind):
    """pequeno: 4×100×10; decimales: medidas de 15 cifras; likert: enteros 1-5 (más celdas por MB)."""
    path = out / f"{kind}.xlsx"
    if not path.exists():
        rng = random.Random(7)
        rows = {"pequeno": 100, "decimales": 66_000, "likert": 200_000}[kind]
        width = 37 if kind == "likert" else 10

        def value():
            return rng.randint(1, 5) if kind == "likert" else rng.gauss(50, 9)

        def sheet():
            return [f"v{i}" for i in range(width)], ([value() for _ in range(width)] for _ in range(rows))

        workbook(path, {f"Hoja{i}": sheet() for i in range(1, 5)})
    show(kind, {"mb": round(path.stat().st_size / 2**20, 1)})
    return path


def phase_auto(client):
    report, _, _ = client.turn(
        "auto",
        [],
        "Calcula con Python 12345 * 6789.",
        {"type": "auto", "memory_limit": "1g"},
    )
    client.charge(CONTAINER)
    info = client.call("GET", f"/containers/{report['contenedor']}").json()
    show(
        "contenedor_auto",
        {
            "texto": report["texto"],
            **{k: info.get(k) for k in ("memory_limit", "expires_after")},
        },
    )
    show("borrado", client.delete(report["contenedor"]))


def phase_base(client):
    header, rows = sample()
    box = client.container()
    show("contenedor", {k: v for k, v in box.items() if k != "id"})
    box = box["id"]
    try:
        client.upload(box, "datos.csv", csv_bytes(header, rows))
        client.upload(box, "libro.xlsx", book_file(client.out, "pequeno").read_bytes())
        client.upload(box, "statia_verificado.py", MODULE.encode())
        listed = client.call("GET", f"/containers/{box}/files").json()["data"]
        show(
            "archivos_contenedor",
            [{k: f.get(k) for k in ("path", "bytes", "source")} for f in listed],
        )
        stored = {f["filename"] for f in client.call("GET", "/files", params={"limit": 1000}).json()["data"]}
        show(
            "tambien_en_files_api",
            sorted(stored & {"datos.csv", "libro.xlsx", "statia_verificado.py"}),
        )
        question = (
            "Con /mnt/data/datos.csv: 1) t de Welch de puntaje entre los grupos A y B (A menos B). 2) alfa de Cronbach "
            "de i1 a i4 importando alfa_cronbach de /mnt/data/statia_verificado.py. 3) guarda /mnt/data/resultado.json "
            "con las claves t, gl, p, alfa, version_modulo y media_hoja2 (media de v0 en Hoja2 de libro.xlsx), sin "
            "redondear. 4) guarda /mnt/data/grafico.png con un diagrama de cajas. Resume en dos frases en español."
        )
        report, history, _ = client.turn("analisis", [], question, box)
        show("respuesta", report["texto"])
        files = {f["path"]: f for f in client.call("GET", f"/containers/{box}/files").json()["data"]}

        def content(name):
            return client.call(
                "GET",
                f"/containers/{box}/files/{files['/mnt/data/' + name]['id']}/content",
            ).content

        result, reference = json.loads(content("resultado.json")), local_reference(rows)
        show("resultado_json", result)
        show("referencia_local", reference)
        show("diferencias", {k: abs(result[k] - v) for k, v in reference.items()})
        image = content("grafico.png")
        (client.out / "grafico.png").write_bytes(image)
        show("png", {"bytes": len(image), "valido": image.startswith(b"\x89PNG")})
        report, history, _ = client.turn(
            "segundo_turno",
            history,
            "Sin volver a leer archivos, usa las variables que ya tienes en memoria y dime la mediana de puntaje por grupo.",
            box,
        )
        show(
            "segundo_turno_codigo",
            {
                "codigo": [c["codigo"] for c in report["llamadas"]],
                "texto": report["texto"],
            },
        )
        show("borrado", client.delete(box))
        box = None
        try:
            client.turn(
                "contenedor_borrado",
                history,
                "Calcula ahora la media de puntaje.",
                report["contenedor"],
            )
        except ApiError as exc:
            show("error_contenedor_borrado", exc.args)
        box = client.container()["id"]
        client.upload(box, "datos.csv", csv_bytes(header, rows))
        report, _, _ = client.turn(
            "recuperacion",
            history,
            "El entorno se reinició; datos.csv está otra vez. Calcula la media de puntaje.",
            box,
        )
        show(
            "recuperacion_texto",
            {"texto": report["texto"], "esperado": fmean(r[2] for r in rows)},
        )
    finally:
        if box:
            client.delete(box)


def phase_book(client, kind):
    """Lectura medida en un proceso aparte y, después, un turno libre con el mismo libro."""
    path = book_file(client.out, kind)
    modes = ["una_a_una", "todas"]
    if kind == "decimales":
        modes.append("openpyxl_completo")  # La lectura que el modelo elige por su cuenta.
    box = client.container()["id"]
    try:
        remote = client.upload(box, path.name, path.read_bytes())
        script = f"BOOK_PATH = '{remote}'\nMODES = {modes}\n{BOOK}"
        probe = client.upload(box, "medir.py", script.encode())
        for mode in modes:
            text = (
                f"Ejecuta exactamente, una sola vez: exec(open('{probe}').read().replace(\"{modes}\", \"['{mode}']\"))"
            )
            report, _, found = client.turn(f"{kind}_{mode}", [], text, box)
            show(
                f"{kind}_{mode}_medido",
                found or {"llamadas": report["llamadas"], "texto": report["texto"][:500]},
            )
    finally:
        client.delete(box)


def phase_free(client, kind):
    """Pregunta abierta sobre el libro grande, sin indicación de lectura y con ella."""
    path = book_file(client.out, kind)
    hint = "Lee los XLSX solo con pandas.read_excel, una hoja cada vez; nunca con openpyxl.load_workbook."
    for label, instructions in (("sin_indicacion", None), ("con_indicacion", hint)):
        box = client.container()["id"]
        started = time.monotonic()
        try:
            remote = client.upload(box, path.name, path.read_bytes())
            text = f"Dame la media y la desviación estándar de v0 en cada hoja de {remote}."
            report, _, _ = client.turn(f"libre_{label}", [], text, box, instructions=instructions)
            show("codigo", [c["codigo"] for c in report["llamadas"]])
            show("texto", report["texto"][:1500])
        except ApiError as exc:
            show(f"error_{label}", {"error": exc.args, "segundos": round(time.monotonic() - started, 1)})
            show("contenedor", client.call("GET", f"/containers/{box}").json()["status"])
        finally:
            client.delete(box)


def phase_background(client):
    box = client.container()["id"]
    try:
        text = "Ejecuta exactamente: import time; time.sleep(170); print('fin')"
        for store in (False, True):
            try:
                report, _, _ = client.turn(
                    f"segundo_plano_store_{store}",
                    [],
                    text,
                    box,
                    background=True,
                    store=store,
                )
                show(
                    "segundo_plano",
                    {
                        "store": store,
                        "salidas": [c["salidas"] for c in report["llamadas"]],
                    },
                )
                break
            except ApiError as exc:
                show("error_segundo_plano", {"store": store, "error": exc.args})
    finally:
        client.delete(box)


def phase_environment(client):
    box = client.container()["id"]
    try:
        probe = client.upload(box, "entorno.py", ENVIRONMENT.encode())
        _, _, found = client.turn("entorno", [], f"Ejecuta exactamente: exec(open('{probe}').read())", box)
        show("entorno_medido", found)
    finally:
        client.delete(box)


PHASES = {
    "entorno": phase_environment,
    "auto": phase_auto,
    "base": phase_base,
    "pequeno": lambda client: phase_book(client, "pequeno"),
    "decimales": lambda client: phase_book(client, "decimales"),
    "likert": lambda client: phase_book(client, "likert"),
    "libre": lambda client: phase_free(client, "decimales"),
    "fondo": phase_background,
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", type=Path, required=True)
    parser.add_argument("--fases", default="auto,entorno,base", help=f"Separadas por comas: {', '.join(PHASES)}")
    args = parser.parse_args()
    if args.salida.resolve().is_relative_to(ROOT.parent):
        sys.exit("La salida debe quedar fuera del repositorio.")
    args.salida.mkdir(parents=True, exist_ok=True)
    client = Client(args.salida)
    for name in args.fases.split(","):
        print(f"== {name}", flush=True)
        try:
            PHASES[name](client)
        except (ApiError, httpx.HTTPError) as exc:
            show("fallo", [type(exc).__name__, *exc.args])
        print(f"== gasto estimado acumulado: US${client.spent:.4f}", flush=True)


if __name__ == "__main__":
    main()
