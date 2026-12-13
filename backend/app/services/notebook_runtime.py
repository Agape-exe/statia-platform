"""Funciones de los notebooks: van en la celda de preparación de cada .ipynb y corren en Colab, no en el servidor.

En el notebook solo usa la biblioteca estándar e IPython: pide los archivos originales, crea un entorno con las mismas
versiones que usó el chat y muestra las tablas y los gráficos. Cada cálculo se hace en un proceso aparte de ese entorno.
"""

import base64
import glob
import hashlib
import html
import io
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

DATA = "/mnt/data"
BASE = Path("statia_archivos").absolute()
CODE, ENVIRONMENTS, OUTPUT = BASE / "codigo", BASE / "entornos", BASE / "salida"
SETUP = re.compile(r"^import importlib\.util\r?\nspec = importlib\.util\.spec_from_file_location\(\"statia\"", re.M)
MODULE_PATH = re.compile(r"spec_from_file_location\(\"statia\", \"(/mnt/data/[\w.-]+)\"\)")
START = re.compile(r"statia\.iniciar\(\"(/mnt/data/[\w.-]+)\", \"(\w+)\"\)")
EMPTY = {"archivos": {}, "copias": {}, "distintas": [], "resultados": {}, "fallos": {}, "listo": False}
STATE = {"notebook": None, **EMPTY}


class Detenido(Exception):
    """Detiene «Ejecutar todo» con un mensaje de una línea, sin el rastro de Python."""

    def _render_traceback_(self):
        return [f"✘ {self}"]


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


# En el notebook


def abrir(notebook):
    """Recibe qué archivos, versiones y análisis tiene este notebook. No contiene datos ni resultados."""
    STATE.update({"notebook": notebook, **{k: type(v)(v) for k, v in EMPTY.items()}})
    if shell := get_shell():
        shell.register_magic_function(analisis, "cell", "analisis")


def get_shell():
    try:
        from IPython import get_ipython
    except ImportError:
        return None
    return get_ipython()


def quoted(files):
    names = [f"«{f['nombre']}»" for f in files]
    return " y ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)


def find_files():
    """Reconoce los archivos por su huella, no por su nombre (Colab renombra los repetidos). Devuelve los que faltan."""
    found, files = STATE["archivos"], STATE["notebook"]["archivos"]
    for path in sorted(p for p in Path().iterdir() if p.is_file()):
        size = path.stat().st_size
        for file in [f for f in files if f["id"] not in found]:
            # Statia no guardó la huella de algunos archivos antiguos: de esos solo se conoce el nombre.
            same = file["bytes"] in (None, size) and sha256(path) == file["sha256"]
            if same if file["sha256"] else path.name == file["nombre"]:
                found[file["id"]] = str(path.absolute())
                print(f"✔ «{file['nombre']}»")
    return [f for f in files if f["id"] not in found]


def reject(names):
    """Descarta lo que se subió y no es ninguno de los archivos del chat."""
    used = set(STATE["archivos"].values())
    accepted = {f["sha256"] for f in STATE["notebook"]["archivos"]}
    for name in names:
        path = Path(name)
        if str(path.absolute()) in used or not path.exists():
            continue
        if sha256(path) not in accepted:
            same = any(f["nombre"].lower() == path.name.lower() for f in STATE["notebook"]["archivos"])
            reason = "se llama igual, pero no es el mismo archivo" if same else "no es un archivo"
            print(f"✘ «{path.name}» {reason} que usó este chat. No se acepta.")
        path.unlink()


def cargar_datos():
    """Pide los archivos del chat hasta tenerlos todos y los prepara. Sin ellos no deja continuar."""
    STATE.update({k: type(v)(v) for k, v in EMPTY.items()})
    try:
        from google.colab import files
    except ImportError:
        files = None
    while missing := find_files():
        if not files:
            raise Detenido(f"Falta {quoted(missing)}. Cópialo junto a este notebook y vuelve a ejecutar esta celda.")
        print(f"Sube {quoted(missing)}, sin cambios:")
        uploaded = list(files.upload())
        if not uploaded:
            raise Detenido(f"Falta {quoted(missing)}. Vuelve a ejecutar esta celda y súbelo para continuar.")
        find_files()
        reject(uploaded)
    print("Preparando los datos. La primera vez tarda uno o dos minutos…")
    prepare()
    STATE["listo"] = True
    print("✔ Datos listos.")


def clean_environment():
    """Sin variables de Colab que cambien uv, Python o el dibujo de los gráficos."""
    dropped = ("UV_", "PIP_", "PYTHON", "MPL", "VIRTUAL_ENV", "CONDA")
    return {**{k: v for k, v in os.environ.items() if not k.startswith(dropped)}, "MPLBACKEND": "Agg"}


def run(command, **options):
    done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", env=clean_environment(), **options)
    if done.returncode:
        raise RuntimeError((done.stderr or done.stdout or "").strip()[-1500:])
    return done.stdout


def interpreter(name):
    folder = ENVIRONMENTS / name
    return str(folder / ("Scripts/python.exe" if os.name == "nt" else "bin/python"))


def create_environment(name, wanted, extra):
    """Entorno aislado con las versiones del chat. Las de Colab no se usan ni se cambian."""
    mark = ENVIRONMENTS / name / "statia.json"
    if mark.exists():
        return
    packages = {k: v for k, v in {**extra, **wanted}.items() if k != "python"}
    try:
        uv = shutil.which("uv")
        if not uv:
            run([sys.executable, "-m", "pip", "install", "-q", "uv"])
            uv = shutil.which("uv") or str(Path(sys.executable).with_name("uv"))
        run([uv, "venv", "-q", "--clear", "--python", wanted["python"], str(ENVIRONMENTS / name)])
        needed = [f"{k}=={v}" for k, v in packages.items()]
        run([uv, "pip", "install", "-q", "--python", interpreter(name), *needed])
    except RuntimeError as error:
        raise Detenido(f"No se pudieron instalar las librerías. Vuelve a ejecutar esta celda.\n{error}") from None
    mark.write_text(json.dumps(wanted), encoding="utf-8")


def task(environment, name, **data):
    """Ejecuta una tarea en un proceso nuevo del entorno aislado y devuelve su resultado."""
    OUTPUT.mkdir(parents=True, exist_ok=True)
    request, answer = OUTPUT / "tarea.json", OUTPUT / "respuesta.json"
    answer.unlink(missing_ok=True)
    request.write_text(json.dumps({"tarea": name, "respuesta": str(answer), **data}), encoding="utf-8")
    command = [interpreter(environment), "-I", str(CODE / "statia_notebook.py"), str(request)]
    done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", env=clean_environment())
    if not answer.exists():
        raise RuntimeError("El proceso de cálculo se detuvo:\n" + (done.stderr or done.stdout)[-1500:])
    return json.loads(answer.read_text(encoding="utf-8"))


def prepare():
    """Crea los entornos y lee los originales igual que el servidor: el código recibe lo mismo que en el chat."""
    book = STATE["notebook"]
    try:
        os.makedirs(DATA, exist_ok=True)
    except OSError:
        raise Detenido(
            f"El código usa la carpeta {DATA}, que aquí no se puede crear. Abre el notebook en Colab."
        ) from None
    for name, wanted in book["entornos"].items():
        create_environment(name, wanted, book["lectura"])
    first, names = next(iter(book["entornos"])), {f["id"]: f["nombre"] for f in book["archivos"]}
    for key, table in book["copias"].items():
        name, path = names[table["archivo"]], STATE["archivos"][table["archivo"]]
        try:
            found = task(first, "copia", clave=key, ruta=path, nombre=name, tabla=table, limites=book["limites"])
        except RuntimeError as error:
            found = {"error": str(error)}
        if found.get("error"):
            print(f"✘ No se pudo leer «{name}»: {found['error']}")
            continue
        STATE["copias"][key] = found["entrada"]
        if table["copia"] and table["copia"] != found["huella"]:
            STATE["distintas"].append(key)


def ready():
    if not STATE["listo"]:
        raise Detenido("Faltan los datos. Ejecuta antes la celda «Carga de datos» y sube el archivo que pide.")
    return STATE["notebook"]


def analisis(line, cell):
    """%%analisis n: ejecuta el código del chat tal cual y muestra sus tablas y gráficos."""
    number, book = line.strip(), ready()
    execution = book["ejecuciones"][number]
    own = {n: a for n, a in book["analisis"].items() if a["ejecucion"] == number}
    for name in own:
        STATE["resultados"].pop(name, None)
    names, tables = {f["id"]: f["nombre"] for f in book["archivos"]}, {}
    for table, key in execution["tablas"].items():
        if key not in STATE["copias"]:
            print(f"✘ No se pudo repetir: falta leer «{names[book['copias'][key]['archivo']]}».")
            return
        copy = book["copias"][key]
        tables[table] = {"archivo": names[copy["archivo"]], "hoja": copy["hoja"], **STATE["copias"][key]}
        if key in STATE["distintas"]:
            print(f"Puede salir distinto: «{names[copy['archivo']]}» no se leyó igual que en el chat.")
    readings = [
        {"archivo": f["nombre"], "formato": f["formato"], "ruta": STATE["archivos"][f["id"]]}
        for f in book["archivos"]
        if f["id"] in execution["archivos"]
    ]
    try:
        found = task(execution["entorno"], "ejecutar", codigo=cell, tablas=tables, instrumentos=readings)
    except RuntimeError as error:
        found = {"manifiestos": [], "errores": [str(error)]}
    reason = found["errores"][-1] if found["errores"] else "el código no registró este resultado."
    for name, wanted in own.items():
        if manifest := matching(wanted, found["manifiestos"], len(own)):
            STATE["resultados"][name] = manifest
        STATE["fallos"][name] = reason
    mostrar(number)


def matching(wanted, manifests, count):
    """El resultado de un análisis. Si el código lo registró dos veces vale el último, como en el chat."""
    for names in (("tipo", "titulo", "tablas", "variables", "filtros"), ("tipo", "titulo")):
        described = [({**m, "tablas": [d["tabla"] for d in m["datos"]]}, m) for m in manifests]
        if found := [m for seen, m in described if all(seen[n] == wanted[n] for n in names)]:
            return found[-1]
    return manifests[wanted["orden"]] if len(manifests) == count else None


def mostrar(number):
    """Tablas y gráficos de un análisis, recién calculados."""
    ready()
    manifest = STATE["resultados"].get(str(number))
    if not manifest:
        print(f"✘ No se pudo repetir: {STATE['fallos'].get(str(number), 'ejecuta antes la celda con su código.')}")
        return
    for table in manifest["tablas"]:
        show(html_table(table))
    for chart in manifest["graficos"]:
        title = html.escape(chart["titulo"])
        show(f'<p>{title}</p><img alt="{title}" src="data:image/png;base64,{chart["png"]}">')


def show(content):
    from IPython.display import HTML, display

    display(HTML(content))


def html_table(table):
    from app.services.chat_exports import cell

    def row(values, tag):
        return "<tr>" + "".join(f"<{tag}>{html.escape(v)}</{tag}>" for v in values) + "</tr>"

    def shown(values):
        # El mismo redondeo que la pantalla del chat; el CSV del ZIP conserva todos los decimales.
        columns = ["p"] * len(values) if values[0] == "p" else table["columnas"]
        return [v if isinstance(v, str) else cell(v, c) for v, c in zip(values, columns)]

    rows = "".join(row(shown(values), "td") for values in table["filas"])
    return f"<table><caption>{html.escape(table['titulo'])}</caption>{row(table['columnas'], 'th')}{rows}</table>"


def descargar():
    """ZIP con las tablas y los gráficos calculados aquí, con la estructura de la descarga de Resultados."""
    book = ready()
    items = [
        {"numero": number, "tipo": analysis["tipo"], "manifiesto": STATE["resultados"][number]}
        for number, analysis in book["analisis"].items()
        if number in STATE["resultados"]
    ]
    if not items:
        raise Detenido("Todavía no hay resultados. Ejecuta antes las celdas de los análisis.")
    if lost := [a["titulo"] for n, a in book["analisis"].items() if n not in STATE["resultados"]]:
        print("El ZIP no incluye, porque no se calculó: " + "; ".join(lost))
    target = BASE.parent / "resultados.zip"
    first = next(iter(book["entornos"]))
    task(first, "zip", ruta=str(target), conversacion=book["conversacion"], analisis=items)
    try:
        from google.colab import files
    except ImportError:
        print(f"✔ {target}")
    else:
        files.download(str(target))


# En el entorno aislado


def build_copy(job):
    """Lee el original y prepara la copia con el mismo código que el servidor."""
    from types import SimpleNamespace

    from app.services.chat_export_worker import export, original_entry, prepared_entry
    from app.services.data_preview import empty_unnamed_columns
    from app.services.profiling import inspect_path

    table, path, key = job["tabla"], Path(job["ruta"]), job["clave"]
    work = OUTPUT / "copias" / key
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    settings, sheet = SimpleNamespace(**job["limites"]), table["hoja"]
    kind = table["formato"]
    original = path
    if kind == "sav":
        from app.services.correction_convert import convert

        # El chat abre un SAV en su copia XLSX completa, con códigos y etiquetas.
        original = work / "original.sav.xlsx"
        convert(path, kind, original, settings)
    file = {"id": "1", "file_type": kind, "metadata": {}}
    if table["solo_original"]:
        entry = {"filas": None, "columnas": [], "partes": [], "solo_original": True}
        return {"entrada": {**entry, **original_entry({"file": file}, {"1": str(original)})}, "huella": None}
    rows = {sheet: table["fila_encabezado"]} if table["fila_encabezado"] else None
    metadata, tables = inspect_path(job["nombre"], path, "dataset", settings, workdir=work, header_rows=rows)
    name = sheet or metadata["selected_sheet"]
    entries = metadata.get("sheet_profiles") or [{"sheet": name, "profile": metadata["profile"]}]
    profile = next((e.get("profile") for e in entries if e["sheet"] == name), None)
    found = next((t for t in tables if t["sheet"] == name), None)
    if not profile or not found:
        raise ValueError("la hoja no se pudo leer como tabla.")
    item = {
        "table": {"path": found["path"]},
        "omit": empty_unnamed_columns(metadata, name),
        "columns": profile["columns"],
        "output": str(work / "copia"),
    }
    output = export(found["path"], item, settings, work)
    source = {"file": {**file, "metadata": metadata}, "sheet": name, "profile": profile}
    entry = prepared_entry(source, output, output["parts"])
    return {"entrada": {**entry, **original_entry(source, {"1": str(original)})}, "huella": output["sha256"]}


def run_code(job):
    """Ejecuta el código tal cual: pone el módulo y el índice en las rutas que cita, y recoge lo que registra."""
    import contextlib

    code, errors = job["codigo"], []
    for path in set(MODULE_PATH.findall(code)):
        shutil.copyfile(CODE / "statia.py", path)
    tables = [{"id": key, **entry} for key, entry in job["tablas"].items()]
    originals = [{**item, "rol": "instrumento"} for item in job["instrumentos"]]
    seen = set()
    for table in tables:
        if table.get("original") and table["original"] not in seen:
            seen.add(table["original"])
            originals.append(
                {
                    "archivo": table["archivo"],
                    "rol": "dataset",
                    "formato": table["formato"],
                    "ruta": table["original"],
                }
            )
    turns = []
    for path, turn in START.findall(code):
        turns.append(turn)
        index = {"tablas": tables, "originales": originals, "lector_xls": None}
        Path(path).write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
        for old in glob.glob(f"{DATA}/analisis-{turn}-*") + glob.glob(f"{DATA}/lectura-{turn}-*"):
            os.remove(old)
    # Si el chat guardó juntas varias ejecuciones seguidas, cada una empieza con su bloque inicial.
    starts = [m.start() for m in SETUP.finditer(code)]
    cuts = sorted({0, *starts, len(code)})
    log, space = io.StringIO(), {"__name__": "__main__"}
    with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
        for start, end in zip(cuts, cuts[1:]):
            try:
                exec(compile(code[start:end], "analisis", "exec"), space)
            except Exception as error:
                errors.append(f"{type(error).__name__}: {error}"[:600])
    manifests = []
    for turn in dict.fromkeys(turns):
        for path in sorted(glob.glob(f"{DATA}/analisis-{turn}-*.json")):
            manifests.append(json.loads(Path(path).read_text(encoding="utf-8")))
    return {"manifiestos": manifests, "errores": errors}


def build_archive(job):
    """Una carpeta por análisis, con los mismos archivos que su descarga en Resultados."""
    import zipfile
    from datetime import datetime, timezone

    from app.services.chat_exports import build_zip, file_name

    now = datetime.now(timezone.utc).isoformat()
    with zipfile.ZipFile(job["ruta"], "w", compression=zipfile.ZIP_DEFLATED) as output:
        for item in job["analisis"]:
            manifest = item["manifiesto"]
            analysis = {
                "title": manifest["titulo"],
                "analysis_type": item["tipo"],
                "created_at": now,
                "manifest": manifest,
            }
            charts = [base64.b64decode(chart["png"]) for chart in manifest["graficos"]]
            folder = file_name(int(item["numero"]), manifest["titulo"], "zip").removesuffix(".zip")
            with zipfile.ZipFile(io.BytesIO(build_zip(analysis, job["conversacion"], charts))) as own:
                for name in own.namelist():
                    output.writestr(f"{folder}/{name}", own.read(name))
    return {}


TASKS = {"copia": build_copy, "ejecutar": run_code, "zip": build_archive}


def main():
    sys.path.insert(0, str(CODE))
    job = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    try:
        answer = TASKS[job["tarea"]](job)
    except Exception as error:
        detail = str(getattr(error, "detail", None) or error)
        if job["tarea"] != "copia":
            raise
        answer = {"error": detail[:500]}
    Path(job["respuesta"]).write_text(json.dumps(answer, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    BASE = Path(sys.argv[1]).parents[1]
    CODE, ENVIRONMENTS, OUTPUT = BASE / "codigo", BASE / "entornos", BASE / "salida"
    main()
