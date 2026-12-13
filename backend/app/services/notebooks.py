"""Notebook de una conversación: el código que ejecutó el chat, listo para ejecutarlo en Google Colab.

Aquí nada se ejecuta: se ordena lo guardado, se dice qué se puede repetir y se escribe el .ipynb. El notebook lleva el
código, la interpretación que escribió el chat y el código de Statia que lee los archivos; nunca los datos, los
resultados guardados, claves ni enlaces.
"""

import ast
import hashlib
import json
import re
from functools import cache
from importlib.metadata import version
from pathlib import Path
from pprint import pformat
from textwrap import shorten

from app.services.chat import (
    FIXED,
    FIXED_WITH_RESULTS,
    source_of,
    tables_in,
)
from app.services.chat_context import (
    PLACED,
    data_tables,
    is_notice,
    original_tables,
)
from app.services.chat_exports import NAMES, line
from app.services.formats import STATISTICAL, WORKBOOKS
from app.services.ingestion_worker import limits
from app.services.notebook_runtime import SETUP, START

ROOT = Path(__file__).resolve().parents[2]
MODULE = "app/services/chat_functions.py"
KIT, KIT_SOURCE = "statia_notebook.py", "app/services/notebook_runtime.py"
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
CHANCE = re.compile(
    r"random|\.sample\(|shuffle|permut|bootstrap|resample|monte_?carlo|\.rvs\(|train_test_split|KMeans|GaussianMixture"
    r"|TSNE|MDS\(|IsolationForest|MLP|SGD",
    re.I,
)
READING = re.compile(r"statia\.leer_instrumento\(")
OK, DOUBT, NO = "repetible", "reservas", "no"
WARNINGS = {DOUBT: "Puede salir distinto", NO: "No se puede repetir"}
UNKNOWN_VERSIONS = (
    "Es anterior a que Statia guardara las versiones de las librerías: se usan las que tenía el chat el 7 de "
    "diciembre de 2026."
)
OLD_CHARTS = "El gráfico puede tener otro aspecto, porque Statia no guardó con qué estilo lo dibujó."
NO_SEED = "Usa el azar y Statia no guardó con qué semilla: sus cifras pueden cambiar."
OTHER_MODULE = "Statia se actualizó después de este análisis: pueden cambiar títulos, columnas o gráficos."
NO_CODE = "Statia no guardó el código Python de este análisis."
CUT_CODE = "El código guardado está cortado a 60 000 caracteres, así que no se puede ejecutar."
NO_START = "El código guardado está incompleto: falta el bloque inicial que carga los datos."
JOINED = (
    "El chat guardó juntas {count} ejecuciones seguidas, que pueden incluir intentos fallidos. Se repiten en orden."
)
EARLIER = "Su código puede depender de cálculos de mensajes anteriores."
DELETED = "El archivo «{name}» se borró de Statia y no hay forma de reconocer otra copia."
DELETED_KNOWN = "El archivo «{name}» se borró de Statia. Para ejecutarlo necesitas tu propia copia."
NO_DIGEST = "Statia no guardó cómo reconocer «{name}»: asegúrate de subir el mismo archivo."
NO_TABLE = "El código usa una tabla ({table}) que ya no está en la conversación."
OTHER_ROWS = "La tabla de «{name}» tiene ahora {now} filas y en el análisis tenía {then}: su lectura cambió."
NO_READING = "El código lee un cuestionario que ya no está en la conversación."
OCR = "Lee un cuestionario en PDF. Si está escaneado, el notebook no incluye el reconocimiento de texto."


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
    """Código de Statia que necesita el notebook: (ruta, título, contenido). Solo lo que piden sus formatos."""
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
    return {"estado": NO, "notas": [note], "aviso": note, "tablas": [], "instrumentos": []}


def review(analysis, files, listing):
    """Estado de un análisis, con sus motivos, y las tablas y archivos que necesita."""
    code, manifest = analysis.get("code") or "", analysis["manifest"]
    saved, environment = manifest.get("copias") or [], manifest.get("entorno") or {}
    notes, doubts = [], []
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
            doubts.append(NO_DIGEST.format(name=name))
        elif digest not in known:
            notes.append(DELETED_KNOWN.format(name=name))
    for entry in manifest["datos"] if not saved else ():
        now = next(t.get("filas") for t in tables if t["tabla"] == entry["tabla"])
        if now is not None and now != entry["filas"] and "cargar_original" not in code:
            doubts.append(OTHER_ROWS.format(name=entry["archivo"], now=now, then=entry["filas"]))
    instruments = []
    if READING.search(code):
        instruments = [f for f in files if f["original_name"] in code]
        if not instruments:
            return refused(NO_READING)
        if any(f["file_type"] == "pdf" for f in instruments):
            doubts.append(OCR)
    starts = [m.start() for m in SETUP.finditer(code)]
    if len(starts) > 1:
        notes.append(JOINED.format(count=len(starts)))
    if not starts or code[: starts[0]].strip():
        doubts.append(EARLIER)
    if CHANCE.search(code) and not environment.get("semilla"):
        doubts.append(NO_SEED)
    if not environment:
        notes.append(UNKNOWN_VERSIONS)
        if manifest["graficos"]:
            doubts.append(OLD_CHARTS)
    elif environment.get("modulo") != module_digest():
        doubts.append(OTHER_MODULE)
    return {
        "estado": DOUBT if doubts else OK,
        "notas": [*notes, *doubts],
        "aviso": " ".join(doubts),  # Lo único que el notebook dice junto al análisis.
        "tablas": tables,
        "instrumentos": instruments,
    }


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
            # Un mismo código puede registrar varios análisis: se ejecuta una vez y cada uno muestra lo suyo.
            key = (analysis["request_id"], analysis["code"])
            owner = owners.setdefault(key, number)
            item["comparte"] = owner if owner != number else None
        found.append(item)
    return found


# El notebook

# Primera parte de la celda de preparación.
PREPARATION = r"""#@title Preparación (no hace falta abrirla)
# Código con el que Statia lee tus archivos y hace los cálculos. Sin él, los resultados podrían cambiar.
import sys
from pathlib import Path

CODIGO = Path("statia_archivos/codigo").absolute()


def guardar(ruta, texto):
    destino = CODIGO / ruta
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(texto.lstrip("\n"), encoding="utf-8", newline="\n")


"""


def ficha(title, items, settings):
    """Archivos, versiones y tablas que necesita el notebook. Sin datos ni resultados."""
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
            **{name: manifest[name] for name in ("variables", "filtros")},
            "tablas": [d["tabla"] for d in manifest["datos"]],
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
    }


def name_of(items):
    """Título del notebook: los análisis que contiene."""
    titles = list(dict.fromkeys(line(i["analisis"]["title"]) for i in items))
    if len(titles) <= 2:
        return " · ".join(titles)
    return f"{titles[0]} · {titles[1]} y {len(titles) - 2} más"


def summary(title, items):
    several = f"los {len(items)} análisis" if len(items) > 1 else "el análisis"
    lines = [f"Este notebook vuelve a hacer con Python {several} del chat «{line(title)}»:", ""]
    for item in items:
        method = shorten(item["analisis"]["manifest"]["metodo"], 180, placeholder="…")
        lines.append(f"{item['numero']}. **{line(item['analisis']['title'])}.** {line(method)}")
    return "\n".join([*lines, "", "Para usarlo, elige **Entorno de ejecución → Ejecutar todo**."])


def listed(names):
    names = [f"«{line(name)}»" for name in names]
    return " y ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)


def preparation(book):
    """Una sola celda con el código de Statia que necesita el notebook, copiado tal cual en archivos."""
    files = [
        *support({f["formato"] for f in book["archivos"]}),
        (KIT, "Funciones de este notebook", source(KIT_SOURCE)),
    ]
    parts = [PREPARATION]
    for path, title, text in files:
        if "'''" in text:
            raise ValueError(f"{path} no se puede copiar como texto literal.")
        parts.append(f"# {title}\nguardar(\"{path}\", r'''\n{text.rstrip()}\n''')\n")
    start = [
        f'sys.path.insert(0, str(CODIGO))\nsys.modules.pop("{KIT.removesuffix(".py")}", None)',
        f"import {KIT.removesuffix('.py')} as notebook  # noqa: E402\n",
        f"# Archivos, versiones y análisis de este chat\nnotebook.abrir({pformat(book, width=110, sort_dicts=False)})",
    ]
    return "\n".join([*parts, *start])


def interpretation(content):
    """Lo que escribió el chat, sin marcadores de tablas ni avisos del servidor. Vacío si no llegó a explicarlo."""
    paragraphs = [p for p in PLACED.sub("", content or "").split("\n\n") if p.strip()]
    text = "\n\n".join(p.strip("\n") for p in paragraphs if not is_notice(p))
    return "" if text.strip() in (FIXED, FIXED_WITH_RESULTS) else text


def interpretations(items, messages):
    """Una celda por respuesta del chat, con los análisis que explica."""
    groups, cells = {}, []
    for item in items:
        groups.setdefault(item["analisis"]["message_id"], []).append(item)
    for message, own in groups.items():
        titles = [f"{i['numero']}. {line(i['analisis']['title'])}" for i in own]
        if len(own) == 1:
            head = f"### {titles[0]}"
        else:
            numbers = [str(i["numero"]) for i in own]
            head = f"### Análisis {', '.join(numbers[:-1])} y {numbers[-1]}\n\n" + "\n".join(f"- {t}" for t in titles)
        text = interpretation(messages.get(message)) or "El chat no guardó una interpretación de este resultado."
        cells.append(f"{head}\n\n{text}")
    return cells


def build(title, analyses, files, messages, settings):
    """Notebook .ipynb (nbformat 4.5) en bytes. `messages` son las respuestas del chat: {id: texto}."""
    items = reviewed(analyses, files)
    book, cells = ficha(title, items, settings), []

    def markdown(text):
        cells.append({"cell_type": "markdown", "metadata": {}, "source": text})

    def code(text, folded=False):
        hidden = {"cellView": "form", "jupyter": {"source_hidden": True}} if folded else {}
        cell = {"cell_type": "code", "execution_count": None, "metadata": hidden, "outputs": []}
        cells.append({**cell, "source": text.rstrip("\n")})

    markdown(f"# {name_of(items)}")
    markdown(summary(title, items))
    if book["analisis"]:
        names = [f["nombre"] for f in book["archivos"]]
        many = len(names) > 1
        asked = "Sube esos mismos archivos, sin cambios" if many else "Sube ese mismo archivo, sin cambios"
        markdown(f"## Carga de datos\n\nEste chat usó {listed(names)}. {asked}: no se acepta otro.")
        code(preparation(book), folded=True)
        code("notebook.cargar_datos()")
    markdown("## Análisis")
    for item in items:
        analysis, number = item["analisis"], item["numero"]
        note = f"\n\n**{WARNINGS[item['estado']]}:** {item['aviso']}" if item["aviso"] else ""
        if item["comparte"]:
            note += f"\n\nLo calculó el mismo código que el análisis {item['comparte']}."
        markdown(f"### {number}. {line(analysis['title'])}{note}")
        if item["estado"] == NO:
            if analysis.get("code") and len(analysis["code"]) < CODE_LIMIT:
                markdown(fenced(analysis["code"]))
        elif item["comparte"]:
            code(f"notebook.mostrar({number})")
        else:
            code(f"%%analisis {number}\n{analysis['code']}")
    markdown("## Interpretación de los resultados\n\nEs la que escribió el chat.")
    for text in interpretations(items, messages):
        markdown(text)
    if book["analisis"]:
        markdown("## Descarga\n\nUn ZIP con las tablas y los gráficos calculados en este notebook.")
        code("notebook.descargar()")
    for number, cell in enumerate(cells, 1):
        cell["id"] = f"statia-{number}"
    metadata = {
        "colab": {"provenance": [], "toc_visible": True},
        "kernelspec": {"name": "python3", "display_name": "Python 3"},
        "language_info": {"name": "python"},
    }
    result = {"cells": cells, "metadata": metadata, "nbformat": 4, "nbformat_minor": 5}
    return json.dumps(result, ensure_ascii=False, indent=1).encode("utf-8")


def fenced(code):
    longest = max([2, *(len(m) for m in re.findall(r"`+", code))])
    return f"{'`' * (longest + 1)}python\n{code}\n{'`' * (longest + 1)}"
