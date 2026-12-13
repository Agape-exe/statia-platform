"""Notebook de una conversación: el código que ejecutó el chat, listo para repetirlo y compararlo en Google Colab.

Aquí nada se ejecuta: se ordena lo guardado, se dice qué se puede repetir y se escribe el .ipynb. El cuaderno lleva
el código, los resultados guardados para comparar y el código de Statia que prepara las copias; nunca los datos,
claves ni enlaces.
"""

import ast
import base64
import hashlib
import json
import re
from functools import cache
from importlib.metadata import version
from pathlib import Path

from app.services.chat import source_of, tables_in, visible
from app.services.chat_context import data_tables, original_tables
from app.services.chat_exports import NAMES, line
from app.services.formats import STATISTICAL, WORKBOOKS
from app.services.ingestion_worker import limits
from app.services.notebook_runtime import SETUP, START, code_digest

ROOT = Path(__file__).resolve().parents[2]
MODULE = "app/services/chat_functions.py"
# Contenedor del chat medido el 7 de diciembre de 2026 (docs/VIABILIDAD_CODE_INTERPRETER.md): los análisis
# anteriores a este módulo no guardaron sus versiones.
VERSIONS = {
    "python": "3.13.5",
    "pandas": "2.2.3",
    "numpy": "2.3.5",
    "scipy": "1.17.0",
    "statsmodels": "0.14.6",
    "scikit-learn": "1.8.0",
    "matplotlib": "3.10.8",
    "seaborn": "0.13.2",
    "openpyxl": "3.1.5",
}
VERSION = re.compile(r"\d[\w.+!-]{0,40}")
PACKAGE = re.compile(r"[A-Za-z0-9][\w.-]{0,60}")
CODE_LIMIT = 60_000
# Imágenes que caben en un cuaderno sin que Colab deje de abrirlo.
CHART_BYTES = 12 * 1024 * 1024
CHANCE = re.compile(
    r"random|\.sample\(|shuffle|permut|bootstrap|resample|monte_?carlo|\.rvs\(|train_test_split|KMeans|GaussianMixture"
    r"|TSNE|MDS\(|IsolationForest|MLP|SGD",
    re.I,
)
READING = re.compile(r"statia\.leer_instrumento\(")
OK, DOUBT, NO = "comprobable", "reservas", "no"
UNKNOWN_VERSIONS = (
    "Es anterior a que Statia guardara las versiones de las librerías: se usan las del entorno del chat medidas el "
    "7 de diciembre de 2026."
)
OLD_CHARTS = "Tampoco consta con qué versión de su módulo se dibujó: el gráfico puede tener otro aspecto."
NO_SEED = (
    "Usa el azar y se ejecutó antes de que Statia guardara con cada análisis la semilla usada: sus cifras pueden no "
    "repetirse."
)
OTHER_MODULE = (
    "Statia actualizó su módulo de cálculo después de este análisis: pueden cambiar títulos, columnas o el aspecto de "
    "los gráficos."
)
NO_CODE = "Statia no guardó el código Python de este análisis."
CUT_CODE = "El código guardado está cortado a 60 000 caracteres, así que no se puede ejecutar."
NO_START = "El código guardado está incompleto: falta el bloque inicial que carga los datos."
JOINED = (
    "El chat guardó juntas {count} ejecuciones seguidas, que pueden incluir intentos fallidos. Se repiten en orden."
)
EARLIER = "El código empieza a mitad de una ejecución y puede depender de variables de mensajes anteriores."
DELETED = "El archivo «{name}» se borró de Statia y no consta su huella: no se puede saber si otro archivo es el mismo."
DELETED_KNOWN = "El archivo «{name}» se borró de Statia. Necesitas tu propia copia, que se comprueba por su huella."
NO_DIGEST = "No consta la huella de «{name}»: no se puede asegurar que el archivo que subas sea el mismo."
NO_TABLE = "El código usa una tabla ({table}) que ya no está en la conversación."
OTHER_ROWS = "La tabla de «{name}» tiene ahora {now} filas y en el análisis tenía {then}: su lectura cambió."
NO_READING = "El código lee un cuestionario que ya no está en la conversación."
OCR = "Lee un cuestionario en PDF. Si está escaneado, el cuaderno no incluye el reconocimiento de texto."


@cache
def module_digest():
    return hashlib.sha256((source(MODULE).rstrip("\n") + "\n").encode("utf-8")).hexdigest()


@cache
def source(path):
    return (ROOT / path).read_text(encoding="utf-8")


def only(path, names):
    """Solo algunas funciones o constantes de un módulo del servidor, copiadas literalmente, con sus importaciones."""
    text = source(path)
    body = ast.parse(text).body
    chosen = [
        node
        for node in body
        if getattr(node, "name", None) in names
        or (isinstance(node, ast.Assign) and any(getattr(t, "id", None) in names for t in node.targets))
    ]
    used = {n.id for node in chosen for n in ast.walk(node) if isinstance(n, ast.Name)}
    imports = [
        node
        for node in body
        if isinstance(node, (ast.Import, ast.ImportFrom))
        and any((a.asname or a.name).split(".")[0] in used for a in node.names)
    ]
    parts = [ast.get_source_segment(text, node) for node in [*imports, *chosen]]
    return f"# Extracto literal de {Path(path).name}.\n" + "\n\n\n".join(parts) + "\n"


CONFIG = '''"""Sustituye a la configuración del servidor: aquí solo hay límites de lectura, sin claves."""

from types import SimpleNamespace as Settings  # noqa: F401
'''


def support(kinds):
    """Código de Statia que necesita el cuaderno: (ruta, título, contenido). Solo lo que piden sus formatos."""
    service = "app/services/{}.py".format
    files = [("statia.py", "Módulo «statia» que usa el código del chat", source(MODULE))]
    whole = [
        ("chat_export_worker", "copia de trabajo de cada tabla"),
        ("profiling", "tipo y ausencias de cada columna"),
        ("derivation", "lectura de cada formato"),
        ("text_tables", "lectura de CSV, TSV y JSON"),
        ("sheet_layout", "encabezados y límites de una tabla"),
        ("columnar", "almacén de columnas"),
        ("data_preview", "columnas visibles"),
        ("formats", "formatos admitidos"),
        ("chat_exports", "ZIP de resultados"),
    ]
    if kinds & set(WORKBOOKS):
        whole += [
            ("workbook", "libros de Excel"),
            ("xls", "libros XLS"),
            ("sheet_roles", "función de cada hoja"),
            ("xlsform", "formularios"),
        ]
    if kinds & set(STATISTICAL):
        whole += [
            ("statfiles", "archivos de SPSS y Stata"),
            ("correction_convert", "copia en Excel de un SAV"),
            ("xls", "libros XLS"),
            ("workbook", "libros de Excel"),
        ]
    for name, title in dict(whole).items():
        files.append((service(name), f"Código de Statia: {title}", source(service(name))))
    parts = {"correction_functions": ("ERROR_CODES", "code_text", "is_declared"), "analysis_exports": ("csv_value",)}
    for name, names in parts.items():
        files.append((service(name), "Código de Statia: funciones auxiliares", only(service(name), names)))
    files.append(("app/core/config.py", "Código de Statia: límites de lectura", CONFIG))
    return files


# Qué se puede repetir


def environment_of(manifest):
    """Versiones guardadas con el análisis, o las medidas del contenedor si no constan."""
    saved = manifest.get("entorno") or {}
    found = {
        name: value
        for name, value in saved.items()
        if name not in ("modulo", "semilla") and PACKAGE.fullmatch(name) and VERSION.fullmatch(value)
    }
    return found if {"python", "pandas", "numpy"} <= set(found) else VERSIONS


def refused(note):
    return {"estado": NO, "notas": [note], "tablas": [], "instrumentos": []}


def review(analysis, files, listing):
    """Estado de un análisis, con sus motivos, y las tablas y archivos que necesita."""
    code, manifest = analysis.get("code") or "", analysis["manifest"]
    saved, environment = manifest.get("copias") or [], manifest.get("entorno") or {}
    notes, doubt = [], False
    if not code.strip():
        return refused(NO_CODE)
    if len(code) >= CODE_LIMIT:
        return refused(CUT_CODE)
    if not START.search(code):
        return refused(NO_START)
    known = {f["metadata"].get("content_sha256") for f in files}
    tables = saved or [found for d in manifest["datos"] if (found := located(d, listing))]
    tables = tables + [
        listed
        for listed in listing
        if not saved and listed["tabla"] in tables_in(code, manifest) - {t["tabla"] for t in tables}
    ]
    names = {t["archivo"] for t in tables}
    if lost := [d["archivo"] for d in manifest["datos"] if d["archivo"] not in names]:
        return refused(DELETED.format(name=lost[0]))
    if lost := sorted(tables_in(code, manifest) - {t["tabla"] for t in tables}):
        return refused(NO_TABLE.format(table=lost[0]))
    for name, digest in dict.fromkeys((t["archivo"], t["original"]) for t in tables):
        if not digest:
            notes.append(NO_DIGEST.format(name=name))
            doubt = True
        elif digest not in known:
            notes.append(DELETED_KNOWN.format(name=name))
    for entry in manifest["datos"] if not saved else ():
        now = next(t.get("filas") for t in tables if t["tabla"] == entry["tabla"])
        if now is not None and now != entry["filas"] and "cargar_original" not in code:
            notes.append(OTHER_ROWS.format(name=entry["archivo"], now=now, then=entry["filas"]))
            doubt = True
    instruments = []
    if READING.search(code):
        instruments = [f for f in files if f["original_name"] in code]
        if not instruments:
            return refused(NO_READING)
        if any(f["file_type"] == "pdf" for f in instruments):
            notes.append(OCR)
            doubt = True
    starts = [m.start() for m in SETUP.finditer(code)]
    if len(starts) > 1:
        notes.append(JOINED.format(count=len(starts)))
    if not starts or code[: starts[0]].strip():
        notes.append(EARLIER)
        doubt = True
    if CHANCE.search(code) and not environment.get("semilla"):
        notes.append(NO_SEED)
        doubt = True
    if not environment:
        notes.append(UNKNOWN_VERSIONS)
        if manifest["graficos"]:
            notes.append(OLD_CHARTS)
            doubt = True
    elif environment.get("modulo") != module_digest():
        notes.append(OTHER_MODULE)
        doubt = True
    return {"estado": DOUBT if doubt else OK, "notas": notes, "tablas": tables, "instrumentos": instruments}


def located(entry, listing):
    """Tabla actual de la conversación que corresponde a la de un análisis antiguo, con el nombre que cita su código."""
    same = [t for t in listing if (t["archivo"], t["hoja"]) == (entry["archivo"], entry["hoja"])]
    found = next((t for t in same if t["tabla"] == entry["tabla"]), None) or (same[0] if same else None)
    return found and {**found, "tabla": entry["tabla"]}


def current_tables(files):
    """Tablas de la conversación tal como están hoy, con sus filas."""
    tables, _ = data_tables(files)
    return [
        {**source_of(t, None), "filas": (t.get("profile") or {}).get("row_count")}
        for t in [*tables, *original_tables(files, tables)]
    ]


def reviewed(analyses, files):
    """Análisis por tipo y, dentro de cada tipo, por fecha; cada uno con su número, su estado y su ejecución."""
    listing, kinds = current_tables(files), list(NAMES)
    place = {name: i for i, name in enumerate(kinds)}
    ordered = sorted(
        analyses, key=lambda a: (place.get(a["analysis_type"], len(kinds)), a["created_at"], a["position"])
    )
    owners, found = {}, []
    for number, analysis in enumerate(ordered, 1):
        state = review(analysis, files, listing)
        item = {"numero": number, "analisis": analysis, **state, "comparte": None}
        if state["estado"] != NO:
            # Un mismo código puede registrar varios análisis: se ejecuta una vez y cada uno se compara aparte.
            key = (analysis["request_id"], analysis["code"])
            owner = owners.setdefault(key, number)
            item["comparte"] = owner if owner != number else None
        found.append(item)
    return found


# El cuaderno


def ficha(title, items, settings):
    """Archivos, versiones y tablas que necesita el cuaderno. Sin datos ni resultados."""
    files, copies, environments, runs, analyses = {}, {}, {}, {}, {}

    def file_id(name, digest, size, kind):
        key = digest or name
        files.setdefault(
            key, {"id": f"A{len(files) + 1}", "nombre": name, "sha256": digest, "bytes": size, "formato": kind}
        )
        return files[key]["id"]

    def environment_id(manifest):
        wanted = environment_of(manifest)
        for name, known in environments.items():
            if known == wanted:
                return name
        environments[f"E{len(environments) + 1}"] = wanted
        return f"E{len(environments)}"

    usable = [i for i in items if i["estado"] != NO]
    orders = {}
    for item in usable:
        number = str(item["numero"])
        owner, manifest = str(item["comparte"] or number), item["analisis"]["manifest"]
        if owner == number:
            chosen = {}
            for table in item["tablas"]:
                entry = {
                    "archivo": file_id(table["archivo"], table["original"], table["bytes"], table["formato"]),
                    "hoja": table["hoja"],
                    "formato": table["formato"],
                    "fila_encabezado": table["fila_encabezado"],
                    "solo_original": table["solo_original"],
                    "copia": table["copia"],
                }
                key = next((k for k, v in copies.items() if v == entry), f"C{len(copies) + 1}")
                copies[key] = entry
                chosen[table["tabla"]] = key
            runs[number] = {
                "codigo": code_digest(item["analisis"]["code"]),
                "entorno": environment_id(manifest),
                "tablas": chosen,
                "archivos": [
                    file_id(f["original_name"], f["metadata"].get("content_sha256"), f["file_size"], f["file_type"])
                    for f in item["instrumentos"]
                ],
            }
        orders.setdefault(owner, []).append((item["analisis"]["position"], number))
        analyses[number] = {
            "titulo": item["analisis"]["title"],
            "tipo": item["analisis"]["analysis_type"],
            "ejecucion": owner,
            "entorno": runs[owner]["entorno"],
        }
    for group in orders.values():
        for order, (_, number) in enumerate(sorted(group)):
            analyses[number]["orden"] = order
    readers = ["duckdb", "openpyxl", "xlrd", "pyreadstat", "defusedxml", "fastapi"]
    if any(f["formato"] == "pdf" for f in files.values()):
        readers.append("pypdf")
    return {
        "conversacion": title,
        "archivos": list(files.values()),
        "copias": copies,
        "entornos": environments,
        "lectura": {name: version(name) for name in readers},
        "limites": limits(settings),
        "ejecuciones": runs,
        "analisis": analyses,
        "no_reproducibles": [
            {"titulo": i["analisis"]["title"], "motivo": i["notas"][0]} for i in items if i["estado"] == NO
        ],
    }


INTRO = """# Comprobación de los análisis de «{title}»

Este cuaderno vuelve a ejecutar, con **tu propio archivo**, el código Python con el que el chat de Statia calculó sus
tablas y gráficos, y compara cada cifra con la que se guardó.

## Qué demuestra

- Que las tablas y los gráficos del chat salieron de ejecutar código Python sobre tus datos, no de un texto inventado.
- Que al repetir el mismo código, con el mismo archivo y las mismas versiones de las librerías, se obtiene lo mismo.

## Qué no demuestra

- Que el método elegido sea el adecuado ni que se cumplan sus supuestos.
- Que la interpretación que escribió el chat sea correcta.
- Que los datos sean correctos, completos o representativos.
- No es un cálculo independiente: repite el mismo código. Un error en el código se repetiría igual.

## Cómo usarlo

1. En Google Colab, elige **Entorno de ejecución → Ejecutar todo**.
2. Cuando lo pida, sube {files}.
3. Cada análisis dice **COINCIDE** o **NO COINCIDE**, con la cifra que difiere.
4. Al final se descarga `resultados_recalculados.zip`, con las tablas y los gráficos calculados aquí.

## Qué contiene

- **El código del chat, completo y sin adaptar ninguna línea.** Solo se añade encima `%%ejecutar n`, que lo ejecuta en
  un proceso aparte. Si lo cambias, el cuaderno lo avisa.
- **El código de Statia** que prepara la copia de tus datos, en celdas plegadas que puedes abrir.
- **Los resultados guardados por el chat**, solo para comparar. El proceso que calcula no los recibe.
- **No contiene tus archivos de datos**, ni claves ni enlaces. Los resultados guardados sí son tuyos: tenlo en cuenta si
  compartes el cuaderno.
- Dos cifras coinciden si difieren en menos de una parte en mil millones: según el procesador puede cambiar el último de
  sus 16 dígitos."""

STATES = {OK: "Se puede comprobar", DOUBT: "Puede no coincidir", NO: "No reproducible"}


def quantity(count):
    return "1 caso" if count == 1 else f"{count} casos"


def heading(item):
    analysis, manifest = item["analisis"], item["analisis"]["manifest"]
    facts = {
        "Método": manifest["metodo"],
        "Variables": ", ".join(manifest["variables"]),
        "Filtros": "; ".join(manifest["filtros"]),
        "Datos": "; ".join(
            dict.fromkeys(d["archivo"] + (f" / {d['hoja']}" if d["hoja"] else "") for d in manifest["datos"])
        ),
        "Casos": f"{quantity(manifest['n_usado'])} usados y {manifest['n_excluido']} excluidos",
        "Fecha (UTC)": str(analysis["created_at"])[:16].replace("T", " "),
    }
    lines = [f"### {item['numero']}. {line(analysis['title'])}", ""]
    lines += [f"- **{name}:** {line(value)}" for name, value in facts.items() if value]
    if item["estado"] != OK or item["notas"]:
        lines += ["", f"**{STATES[item['estado']]}.** " + " ".join(line(note) for note in item["notas"])]
    if item["comparte"]:
        lines += ["", f"Lo calculó el mismo código que el análisis {item['comparte']}: aquí solo se compara."]
    return "\n".join(lines)


def build(title, analyses, files, charts, settings):
    """Cuaderno .ipynb (nbformat 4.5) en bytes. `charts` son los PNG guardados: {(id del análisis, número): bytes}."""
    items = reviewed(analyses, files)
    book, cells = ficha(title, items, settings), []

    def markdown(text):
        cells.append({"cell_type": "markdown", "metadata": {}, "source": text})

    def code(text, name=None):
        """Con `name`, la celda aparece plegada en Colab y en Jupyter, y solo se ve su título."""
        if name:
            first, _, rest = text.partition("\n")
            text = f"{first}\n#@title {name}\n{rest}" if first.startswith("%%") else f"#@title {name}\n{text}"
        hidden = {"cellView": "form", "jupyter": {"source_hidden": True}} if name else {}
        cells.append(
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": hidden,
                "outputs": [],
                "source": text.rstrip("\n"),
            }
        )

    wanted = ", ".join(f"«{line(f['nombre'])}»" for f in book["archivos"]) or "los archivos del chat"
    markdown(INTRO.format(title=line(title), files=wanted))
    if book["analisis"]:
        code(f"%%writefile statia_notebook.py\n{source('app/services/notebook_runtime.py')}", "Funciones del cuaderno")
        code(
            "%load_ext statia_notebook\nimport statia_notebook as cuaderno\n\n" + f"cuaderno.abrir({literal(book)})",
            "Archivos, versiones y análisis de este cuaderno",
        )
        lines = [
            f"- «{line(f['nombre'])}»"
            + (f", huella SHA-256 `{f['sha256']}`" if f["sha256"] else ", sin huella guardada")
            for f in book["archivos"]
        ]
        markdown("## 1. Sube tus datos\n\nHacen falta los archivos originales, sin cambios:\n\n" + "\n".join(lines))
        code("cuaderno.subir_datos()")
        markdown(
            "## 2. Código de Statia\n\nEs el que usa el servidor para leer tus archivos, y el módulo `statia` que usa "
            "el código del chat. Está plegado; abre cualquier celda para leerlo."
        )
        for path, name, text in support({f["formato"] for f in book["archivos"]}):
            code(f"%%archivo {path}\n{text}", name)
        markdown(
            "## 3. Prepara el entorno\n\nInstala aparte las versiones que usó el chat, sin tocar las de Colab, y "
            "reconstruye las copias de trabajo desde tus archivos."
        )
        code("cuaderno.preparar()")
        markdown("## 4. Análisis")
    used, kind = 0, None
    for item in items:
        analysis, number = item["analisis"], item["numero"]
        if analysis["analysis_type"] != kind:
            kind = analysis["analysis_type"]
            markdown(f"## {NAMES.get(kind, NAMES['otro'])}")
        markdown(heading(item))
        if item["estado"] == NO:
            if analysis.get("code"):
                markdown("Código guardado, solo para consulta:\n\n" + fenced(analysis["code"]))
            continue
        if not item["comparte"]:
            code(f"%%ejecutar {number}\n{analysis['code']}")
        manifest = visible(analysis["manifest"])
        images = []
        for position in range(1, len(manifest["graficos"]) + 1):
            data = charts.get((analysis["id"], position))
            used += len(data or b"")
            images.append(base64.b64encode(data).decode() if data and used <= CHART_BYTES else None)
        saved = json.dumps({"resultado": manifest, "graficos": images}, ensure_ascii=False, indent=1)
        code(f"%%comparar {number}\n{saved}", "Comparar con lo que guardó el chat")
    if book["analisis"]:
        markdown("## 5. Resumen y descarga\n\nEl ZIP solo contiene lo que se acaba de calcular aquí.")
        code("cuaderno.resumen()")
        code("cuaderno.descargar()")
    for number, cell in enumerate(cells, 1):
        cell["id"] = f"statia-{number}"
    metadata = {
        "colab": {"provenance": [], "toc_visible": True},
        "kernelspec": {"name": "python3", "display_name": "Python 3"},
        "language_info": {"name": "python"},
    }
    notebook = {"cells": cells, "metadata": metadata, "nbformat": 4, "nbformat_minor": 5}
    return json.dumps(notebook, ensure_ascii=False, indent=1).encode("utf-8")


def literal(book):
    from pprint import pformat

    return pformat(book, width=110, sort_dicts=False)


def fenced(code):
    longest = max([2, *(len(m) for m in re.findall(r"`+", code))])
    return f"{'`' * (longest + 1)}python\n{code}\n{'`' * (longest + 1)}"
