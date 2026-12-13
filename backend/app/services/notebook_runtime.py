"""Módulo de apoyo de los notebooks: va dentro de cada .ipynb y se ejecuta en Google Colab, nunca en el servidor.

En el cuaderno solo usa la biblioteca estándar e IPython: pide los originales, comprueba su huella, crea un entorno
con las mismas versiones que usó el chat y compara. Los cálculos se hacen en procesos aparte de ese entorno, que
reciben el código y los datos, nunca los resultados guardados: así no pueden copiarlos.
"""

import base64
import glob
import hashlib
import html
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import traceback
from pathlib import Path

DATA = "/mnt/data"
BASE = Path("statia_comprobacion").absolute()
CODE, ENVIRONMENTS, OUTPUT = BASE / "codigo", BASE / "entornos", BASE / "salida"
# Dos cifras coinciden si difieren menos que esto: según el procesador puede variar el último de sus 16 dígitos.
RELATIVE, ABSOLUTE = 1e-9, 1e-12
# Un gráfico coincide si como mucho uno de cada mil píxeles cambia de forma apreciable.
PIXELS, PIXEL_STEP = 0.001, 24
SETUP = re.compile(r"^import importlib\.util\r?\nspec = importlib\.util\.spec_from_file_location\(\"statia\"", re.M)
MODULE_PATH = re.compile(r"spec_from_file_location\(\"statia\", \"(/mnt/data/[\w.-]+)\"\)")
START = re.compile(r"statia\.iniciar\(\"(/mnt/data/[\w.-]+)\", \"(\w+)\"\)")
STATE = {"cuaderno": None, "archivos": {}, "copias": {}, "comprobaciones": {}, "listo": False}


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def code_digest(code):
    """Huella del código. No cuenta los espacios de las líneas en blanco, que IPython quita al leer la celda."""
    lines = [line if line.strip() else "" for line in code.strip().splitlines()]
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


# En el cuaderno


def abrir(cuaderno):
    """Recibe la ficha del cuaderno: archivos que pide, versiones y análisis. No contiene datos ni resultados."""
    STATE.update(cuaderno=cuaderno, archivos={}, copias={}, comprobaciones={}, listo=False)
    print(f"Conversación «{cuaderno['conversacion']}»: {len(cuaderno['analisis'])} análisis por comprobar.")


def megabytes(size):
    return f"{size / 1048576:.2f} MB" if size >= 100_000 else f"{size} bytes"


def find_files():
    """Busca por su huella en la carpeta del cuaderno; el nombre no importa (Colab renombra los repetidos)."""
    missing = [f for f in STATE["cuaderno"]["archivos"] if f["id"] not in STATE["archivos"]]
    for path in sorted(p for p in Path().iterdir() if p.is_file()):
        size = path.stat().st_size
        for file in [f for f in missing if f["id"] not in STATE["archivos"]]:
            if file["sha256"] and file["bytes"] in (None, size) and sha256(path) == file["sha256"]:
                STATE["archivos"][file["id"]] = str(path.absolute())
                print(f"✔ «{file['nombre']}»: es el mismo archivo que usó el chat (la huella SHA-256 coincide).")
            elif not file["sha256"] and path.name == file["nombre"]:
                STATE["archivos"][file["id"]] = str(path.absolute())
                print(f"! «{file['nombre']}»: Statia no guardó su huella; no se puede asegurar que sea el mismo.")
    return [f for f in STATE["cuaderno"]["archivos"] if f["id"] not in STATE["archivos"]]


def warn_wrong(names):
    """Avisa de cada archivo que no es ninguno de los que usó el chat."""
    used = set(STATE["archivos"].values())
    for name in names:
        if str(Path(name).absolute()) in used:
            continue
        print(f"✘ AVISO: «{name}» no es ninguno de los archivos que usó el chat.")
        print(f"   Su huella es {sha256(name)[:16]}… y mide {megabytes(os.path.getsize(name))}. No se usará.")
        for file in STATE["cuaderno"]["archivos"]:
            if file["id"] not in STATE["archivos"] and file["nombre"].lower() == Path(name).name.lower():
                print(
                    f"   Se llama igual que «{file['nombre']}», pero su contenido es otro. Se esperaba la huella "
                    f"{(file['sha256'] or '')[:16]}…"
                )


def subir_datos():
    """Pide los originales hasta tenerlos todos, o hasta que canceles la subida."""
    before = [f["nombre"] for f in find_files()]
    try:
        from google.colab import files
    except ImportError:
        files = None
    while files and before:
        print("\nSube estos archivos, tal como los adjuntaste en Statia (puedes elegir varios a la vez):")
        for name in before:
            print(f"  • {name}")
        uploaded = list(files.upload())
        if not uploaded:
            break
        before = [f["nombre"] for f in find_files()]
        warn_wrong(uploaded)
    missing = find_files()
    if missing and not files:
        names = {f["nombre"].lower() for f in missing}
        warn_wrong([p.name for p in Path().iterdir() if p.is_file() and p.name.lower() in names])
    for file in missing:
        print(f"✘ Falta «{file['nombre']}»: los análisis que lo usan quedarán SIN COMPROBAR.")
    if not missing:
        print("\nTodos los archivos son los originales. Sigue con la celda siguiente.")


def archivo(line, cell):
    """%%archivo ruta: guarda en la carpeta de trabajo un archivo del código de Statia."""
    target = (CODE / line.strip()).resolve()
    if not target.is_relative_to(CODE):
        raise ValueError("Ruta no permitida.")
    target.parent.mkdir(parents=True, exist_ok=True)
    body = cell.split("\n", 1)[1] if cell.startswith("#@title") else cell
    target.write_text(body.rstrip("\n") + "\n", encoding="utf-8", newline="\n")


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
    packages = {k: v for k, v in wanted.items() if k != "python"}
    mark = ENVIRONMENTS / name / "statia.json"
    if not mark.exists():
        uv = shutil.which("uv")
        if not uv:
            run([sys.executable, "-m", "pip", "install", "-q", "uv"])
            uv = shutil.which("uv") or str(Path(sys.executable).with_name("uv"))
        run([uv, "venv", "-q", "--clear", "--python", wanted["python"], str(ENVIRONMENTS / name)])
        needed = [f"{k}=={v}" for k, v in {**extra, **packages}.items()]
        run([uv, "pip", "install", "-q", "--python", interpreter(name), *needed])
        mark.write_text(json.dumps(wanted), encoding="utf-8")
    print("✔ Entorno con " + ", ".join(f"{k} {v}" for k, v in wanted.items()))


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


def preparar():
    """Crea los entornos y reconstruye desde tus originales las copias que leyó el chat."""
    book = STATE["cuaderno"]
    if not STATE["archivos"]:
        print("✘ No hay ningún archivo original: ejecuta antes la celda que los pide.")
        return
    try:
        os.makedirs(DATA, exist_ok=True)
    except OSError:
        raise RuntimeError(f"El código usa la carpeta {DATA}, que aquí no se puede crear. Ábrelo en Colab.") from None
    CODE.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(__file__, CODE / "statia_notebook.py")
    print("Instalando las mismas versiones que usó el chat (uno o dos minutos)…")
    for name, wanted in book["entornos"].items():
        create_environment(name, wanted, book["lectura"])
    first, names = next(iter(book["entornos"])), {f["id"]: f["nombre"] for f in book["archivos"]}
    print("\nReconstruyendo las copias de trabajo desde tus archivos, con la misma lectura que el chat:")
    for key, table in book["copias"].items():
        if table["archivo"] not in STATE["archivos"]:
            continue
        where = f"«{names[table['archivo']]}»" + (f", hoja «{table['hoja']}»" if table["hoja"] else "")
        path = STATE["archivos"][table["archivo"]]
        found = task(
            first, "copia", clave=key, ruta=path, nombre=names[table["archivo"]], tabla=table, limites=book["limites"]
        )
        if found.get("error"):
            print(f"✘ {where}: {found['error']}")
            continue
        STATE["copias"][key] = found["entrada"]
        rows = found["entrada"]["filas"]
        size = "se lee directamente del original" if rows is None else f"{rows} filas"
        if not table["copia"]:
            print(f"✔ {where}: {size}.")
        elif table["copia"] == found["huella"]:
            print(f"✔ {where}: {size}. La copia es idéntica a la que leyó el chat (huella {found['huella'][:12]}…).")
        else:
            print(f"! AVISO {where}: {size}. La copia NO es idéntica a la que leyó el chat.")
    STATE["listo"] = True


def unavailable(execution):
    """Motivo por el que una ejecución no se puede repetir aquí, o None."""
    if not STATE["listo"]:
        return "falta ejecutar la celda de preparación."
    book = STATE["cuaderno"]
    names = {f["id"]: f["nombre"] for f in book["archivos"]}
    needed = [*execution["archivos"], *(book["copias"][k]["archivo"] for k in execution["tablas"].values())]
    if lost := list(dict.fromkeys(names[i] for i in needed if i not in STATE["archivos"])):
        return "falta el archivo original " + ", ".join(f"«{n}»" for n in lost) + "."
    if any(k not in STATE["copias"] for k in execution["tablas"].values()):
        return "no se pudo reconstruir su copia de trabajo."
    return None


def ejecutar(line, cell):
    """%%ejecutar n: ejecuta el código del chat en un proceso nuevo y muestra lo que calcula."""
    number, book = line.strip(), STATE["cuaderno"]
    if book is None:
        print("✘ Ejecuta antes las celdas anteriores, en orden.")
        return
    execution = book["ejecuciones"][number]
    target = OUTPUT / f"ejecucion-{number}.json"
    target.unlink(missing_ok=True)
    if reason := unavailable(execution):
        print(f"✘ SIN EJECUTAR: {reason}")
        return
    if code_digest(cell) == execution["codigo"]:
        print("Código íntegro: es exactamente el que se ejecutó en el chat.")
    else:
        print("! AVISO: este código fue MODIFICADO; ya no es el que se ejecutó en el chat.")
    names, tables = {f["id"]: f["nombre"] for f in book["archivos"]}, {}
    for table, key in execution["tablas"].items():
        copy = book["copias"][key]
        tables[table] = {"archivo": names[copy["archivo"]], "hoja": copy["hoja"], **STATE["copias"][key]}
    readings = [
        {"archivo": f["nombre"], "formato": f["formato"], "ruta": STATE["archivos"][f["id"]]}
        for f in book["archivos"]
        if f["id"] in execution["archivos"]
    ]
    try:
        found = task(execution["entorno"], "ejecutar", codigo=cell, tablas=tables, instrumentos=readings)
    except RuntimeError as error:
        print(f"✘ {error}")
        return
    target.write_text(json.dumps(found), encoding="utf-8")
    if found["consola"].strip():
        show(
            f"<details><summary>Salida de consola</summary><pre>{html.escape(found['consola'][:20000])}</pre></details>"
        )
    for error in found["errores"]:
        print(f"! El código terminó con un error: {error}")
    if found["errores"] and found["manifiestos"]:
        print("  Los análisis que registró antes del error son válidos y se comparan.")
    if not found["manifiestos"]:
        print("✘ El código no produjo ningún resultado.")
    for manifest in found["manifiestos"]:
        show(f"<h4>Recalculado ahora: {html.escape(manifest['titulo'])}</h4>")
        for table in manifest["tablas"]:
            show(html_table(table))
        for chart in manifest["graficos"]:
            show(f'<p>{html.escape(chart["titulo"])}</p><img src="data:image/png;base64,{chart["png"]}">')


def show(content):
    from IPython.display import HTML, display

    display(HTML(content))


def html_table(table):
    def row(values, tag):
        return "<tr>" + "".join(f"<{tag}>{html.escape(text(v))}</{tag}>" for v in values) + "</tr>"

    rows = "".join(row(values, "td") for values in table["filas"])
    return f"<table><caption>{html.escape(table['titulo'])}</caption>{row(table['columnas'], 'th')}{rows}</table>"


def text(value):
    return "—" if value is None else f"{value:.6g}" if isinstance(value, float) else str(value)


def comparar(line, cell):
    """%%comparar n: contrasta los resultados guardados por el chat con los recalculados."""
    number, book = line.strip(), STATE["cuaderno"]
    if book is None:
        print("✘ Ejecuta antes las celdas anteriores, en orden.")
        return
    analysis = book["analisis"][number]
    body = cell.split("\n", 1)[1] if cell.startswith("#@title") else cell
    saved = json.loads(body)
    target = OUTPUT / f"ejecucion-{analysis['ejecucion']}.json"
    result = {"estado": "SIN COMPROBAR", "detalle": [], "manifiesto": None}
    STATE["comprobaciones"][number] = result
    if not target.exists():
        reason = unavailable(book["ejecuciones"][analysis["ejecucion"]]) or "su código no se ejecutó."
        result["detalle"] = [reason]
        print(f"— SIN COMPROBAR: {reason}")
        return
    found = matching(saved, json.loads(target.read_text(encoding="utf-8"))["manifiestos"], analysis["orden"])
    if found is None:
        result.update(estado="NO COINCIDE", detalle=["El código no volvió a registrar este análisis."])
    else:
        result["manifiesto"] = found
        checked, problems = compare(saved["resultado"], found)
        pairs = [[a, b["png"]] for a, b in zip(saved["graficos"], found["graficos"]) if a]
        charts = task(analysis["entorno"], "graficos", pares=pairs)["graficos"] if pairs else []
        wrong = iter(charts)
        for position, chart in enumerate(saved["graficos"]):
            title = saved["resultado"]["graficos"][position]["titulo"]
            if not chart:
                result["detalle"].append(f"Gráfico «{title}»: no se comparó, porque el cuaderno no incluye su imagen.")
            elif position < len(found["graficos"]) and (reason := next(wrong)):
                problems.append(f"Gráfico «{title}»: {reason}")
        result["estado"] = "NO COINCIDE" if problems else "COINCIDE"
        result["detalle"] = [
            counted(checked),
            *([f"Gráficos comparados píxel a píxel: {len(charts)}."] if charts else []),
            *result["detalle"],
            *problems,
        ]
    print(("✔ " if result["estado"] == "COINCIDE" else "✘ ") + result["estado"])
    for item in result["detalle"][:40]:
        print(f"  {item}")
    if len(result["detalle"]) > 40:
        print(f"  … y {len(result['detalle']) - 40} diferencias más.")


def matching(saved, manifests, order):
    """El análisis recalculado que corresponde al guardado. Si se registró dos veces vale el último, como en el chat."""
    wanted = saved["resultado"]
    for names in (("tipo", "titulo", "datos", "variables", "filtros"), ("tipo", "titulo")):
        if found := [m for m in manifests if all(m[n] == wanted[n] for n in names)]:
            return found[-1]
    return manifests[order] if order < len(manifests) else None


def compare(saved, new):
    """Recuento de cifras comparadas y lista de diferencias, cada una con su lugar y los dos valores."""
    count, problems = {"cifras": 0, "iguales": 0, "distintas": 0, "maxima": 0.0}, []

    def same(a, b):
        if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (a, b)):
            return a == b and isinstance(a, bool) == isinstance(b, bool)
        count["cifras"] += 1
        if a == b:
            count["iguales"] += 1
        elif math.isclose(a, b, rel_tol=RELATIVE, abs_tol=ABSOLUTE):
            count["maxima"] = max(count["maxima"], abs(a - b))
        else:
            count["distintas"] += 1
            return False
        return True

    def note(place, a, b):
        problems.append(f"{place}: el chat guardó {exact(a)} y ahora sale {exact(b)}.")

    names = {
        "titulo": "Título",
        "n_usado": "Casos usados",
        "n_excluido": "Casos excluidos",
        "confianza": "Nivel de confianza",
        "variables": "Variables",
        "filtros": "Filtros",
        "metodo": "Método",
        "exclusiones": "Motivos de exclusión",
        "limitaciones": "Limitaciones",
    }
    for key, name in names.items():
        if not same(saved[key], new[key]):
            note(name, saved[key], new[key])
    for a, b in zip(saved["datos"], new["datos"]):
        if not same(a["filas"], b["filas"]):
            note(f"Filas de «{a['archivo']}»", a["filas"], b["filas"])
    for key, name in (("tablas", "tablas"), ("graficos", "gráficos")):
        if len(saved[key]) != len(new[key]):
            problems.append(f"El chat guardó {len(saved[key])} {name} y ahora salen {len(new[key])}.")
    for chart, other in zip(saved["graficos"], new["graficos"]):
        if chart["titulo"] != other["titulo"]:
            note("Título de un gráfico", chart["titulo"], other["titulo"])
    for a, b in zip(saved["tablas"], new["tablas"]):
        place = f"Tabla «{a['titulo']}»"
        if a["titulo"] != b["titulo"]:
            note("Título de una tabla", a["titulo"], b["titulo"])
        if a["columnas"] != b["columnas"]:
            note(f"{place}, columnas", a["columnas"], b["columnas"])
            continue
        if len(a["filas"]) != len(b["filas"]):
            note(f"{place}, número de filas", len(a["filas"]), len(b["filas"]))
        for number, (row, other) in enumerate(zip(a["filas"], b["filas"]), 1):
            for column, x, y in zip(a["columnas"], row, other):
                if not same(x, y):
                    note(f"{place}, fila {number} ({text(row[0])}), columna «{column}»", x, y)
    return count, problems


def counted(checked):
    """Frase con el recuento de cifras de una comparación."""
    close = checked["cifras"] - checked["iguales"] - checked["distintas"]
    parts = [f"{checked['iguales']} idénticas"]
    if close:
        parts.append(f"{close} iguales salvo en sus últimos decimales (difieren {checked['maxima']:.1g} como mucho)")
    if checked["distintas"]:
        parts.append(f"{checked['distintas']} distintas")
    return f"Cifras comparadas: {checked['cifras']} ({', '.join(parts)})."


def exact(value):
    return "vacío" if value is None else repr(value)


def resumen():
    """Veredicto de cada análisis, también de los que Statia no permite repetir."""
    book, lines = STATE["cuaderno"], []
    for number, analysis in book["analisis"].items():
        result = STATE["comprobaciones"].get(number) or {"estado": "SIN COMPROBAR", "detalle": ["no se ejecutó."]}
        lines.append((result["estado"], f"{number}. {analysis['titulo']}", result["detalle"]))
    lines += [("NO REPRODUCIBLE", item["titulo"], [item["motivo"]]) for item in book["no_reproducibles"]]
    states = [state for state, _, _ in lines]
    print(f"COINCIDEN {states.count('COINCIDE')} de {len(lines)} análisis.\n")
    for state, title, detail in lines:
        print(f"{state:<16} {title}")
        if state not in ("COINCIDE",):
            for item in detail[:6]:
                print(f"{'':<16}   {item}")
    return None


def descargar():
    """ZIP solo con lo recalculado aquí, con la misma estructura que la descarga de Resultados."""
    book, items = STATE["cuaderno"], []
    for number, analysis in book["analisis"].items():
        result = STATE["comprobaciones"].get(number)
        if result and result["manifiesto"]:
            items.append({"numero": number, "tipo": analysis["tipo"], "manifiesto": result["manifiesto"]})
    if not items:
        print("✘ No hay resultados recalculados: ejecuta antes los análisis.")
        return
    buffer = io.StringIO()
    previous, sys.stdout = sys.stdout, buffer
    try:
        resumen()
    finally:
        sys.stdout = previous
    target = BASE.parent / "resultados_recalculados.zip"
    first = next(iter(book["entornos"]))
    task(
        first,
        "zip",
        ruta=str(target),
        conversacion=book["conversacion"],
        analisis=items,
        comprobacion=buffer.getvalue(),
    )
    print(f"✔ {target.name}: tablas y gráficos de {len(items)} análisis, recalculados con tus datos.")
    try:
        from google.colab import files

        files.download(str(target))
    except ImportError:
        print(f"Está en {target}")


def load_ipython_extension(shell):
    for function in (archivo, ejecutar, comparar):
        shell.register_magic_function(function, "cell", function.__name__)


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

    code, book = job["codigo"], []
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
                book.append(f"{type(error).__name__}: {error}"[:600])
                log.write("".join(traceback.format_exception(error)[-3:]))
    manifests = []
    for turn in dict.fromkeys(turns):
        for path in sorted(glob.glob(f"{DATA}/analisis-{turn}-*.json")):
            manifests.append(json.loads(Path(path).read_text(encoding="utf-8")))
    return {"manifiestos": manifests, "consola": log.getvalue()[:100_000], "errores": book}


def compare_charts(job):
    """Para cada par de imágenes, None si coinciden o el motivo por el que no."""
    import numpy as np
    from PIL import Image

    def pixels(data):
        return np.asarray(Image.open(io.BytesIO(base64.b64decode(data))).convert("RGB")).astype(int)

    reasons = []
    for saved, new in job["pares"]:
        a, b = pixels(saved), pixels(new)
        if a.shape != b.shape:
            reasons.append(
                f"la imagen mide {b.shape[1]}×{b.shape[0]} píxeles y la guardada, {a.shape[1]}×{a.shape[0]}."
            )
            continue
        changed = float((abs(a - b).max(axis=2) > PIXEL_STEP).mean())
        reasons.append(f"cambia el {changed:.2%} de los píxeles." if changed > PIXELS else None)
    return {"graficos": reasons}


def build_archive(job):
    """Una carpeta por análisis, con los mismos archivos que su descarga en Resultados."""
    import zipfile
    from datetime import datetime, timezone

    from app.services.chat_exports import build_zip, file_name

    now = datetime.now(timezone.utc).isoformat()
    with zipfile.ZipFile(job["ruta"], "w", compression=zipfile.ZIP_DEFLATED) as output:
        output.writestr("comprobacion.txt", job["comprobacion"])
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


TASKS = {"copia": build_copy, "ejecutar": run_code, "graficos": compare_charts, "zip": build_archive}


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
