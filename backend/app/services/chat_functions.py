"""Módulo verificado del chat: se sube al contenedor de Code Interpreter y lo usa el código de Terra.

Depende de pandas, numpy, scipy y matplotlib; para leer instrumentos, de pypdf, PyMuPDF y Tesseract. Los datos llegan como CSV por hoja que exporta el
servidor desde el mismo derivado que la vista Datos: mismos encabezados, nombres y ausencias. Cada análisis
registrado escribe un manifiesto JSON en /mnt/data; las tablas que ve el usuario salen de ahí.
"""

import base64
import glob
import hashlib
import io
import json
import math
import os
import random
import re
import subprocess
import sys
import traceback
import zipfile
from xml.etree import ElementTree

DATA = "/mnt/data"
TYPES = (
    "exploracion",
    "descriptivo",
    "comparacion_grupos",
    "comparacion_pareada",
    "fiabilidad",
    "correlacion",
    "asociacion",
    "regresion",
    "factorial",
    "otro",
)
MAX_ROWS, MAX_COLUMNS, MAX_TABLES, MAX_CHARTS = 200, 30, 12, 6
COLOR, FILL, DEEP = "#7e2e66", "#ebd3e2", "#3f1233"
# Estilo común: iniciar() lo aplica en cada ejecución, también a los gráficos que escribe el modelo.
STYLE = {
    "axes.prop_cycle": "cycler('color', ['7e2e66', 'c77d1e', '2a78d6', 'd1578f', '6f8f00', '6a5acd', 'd9663f', '1793a5'])",
    "image.cmap": "PuRd",
    "text.color": "#2b1a26",
    "axes.labelcolor": "#6e5a68",
    "axes.edgecolor": "#947d8c",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.spines.left": False,
    "axes.grid": True,
    "axes.grid.axis": "y",
    "axes.axisbelow": True,
    "grid.color": "#f0e8ed",
    "grid.linewidth": 1,
    "xtick.color": "#947d8c",
    "ytick.color": "#947d8c",
    "xtick.labelcolor": "#2b1a26",
    "ytick.labelcolor": "#6e5a68",
    "xtick.major.size": 0,
    "ytick.major.size": 0,
    "legend.edgecolor": "white",
    "patch.facecolor": FILL,
    "patch.edgecolor": "white",
    "patch.force_edgecolor": True,
    "boxplot.patchartist": True,
    "boxplot.boxprops.color": COLOR,
    "boxplot.boxprops.linewidth": 1.5,
    "boxplot.whiskerprops.color": COLOR,
    "boxplot.whiskerprops.linewidth": 1.5,
    "boxplot.capprops.color": COLOR,
    "boxplot.capprops.linewidth": 1.5,
    "boxplot.medianprops.color": DEEP,
    "boxplot.medianprops.linewidth": 3,
    "boxplot.flierprops.markerfacecolor": "white",
    "boxplot.flierprops.markeredgecolor": COLOR,
}
STATE = {"index": None, "turn": None, "cell": None, "space": {}}
# Semilla de todo cálculo con azar: la misma ejecución da siempre el mismo resultado.
SEMILLA = 20260101
# Librerías cuya versión se guarda con cada análisis, para repetirlo después con las mismas.
LIBRARIES = (
    "pandas",
    "numpy",
    "scipy",
    "statsmodels",
    "scikit-learn",
    "matplotlib",
    "pillow",
    "seaborn",
    "openpyxl",
)
# Nombres que conserva iniciar(): los del intérprete y los de su propio bloque.
KEPT = ("In", "Out", "get_ipython", "exit", "quit", "open", "importlib", "statia")


def iniciar(indice, turno):
    """Punto de partida de cada ejecución: borra lo que dejaron las anteriores y muestra los errores.

    Sin sus variables, funciones ni importaciones, el código de un análisis se puede repetir solo.
    """
    space = sys._getframe(1).f_globals
    for name in [n for n in space if not n.startswith("_") and n not in KEPT]:
        del space[name]
    with open(indice, encoding="utf-8") as handle:
        STATE.update(index=json.load(handle), turn=turno, cell=current_cell(), space=space)
    if (reader := STATE["index"].get("lector_xls")) and reader not in sys.path:
        sys.path.append(reader)  # xlrd comprimido: el entorno no lo trae y no tiene internet.
    sembrar()
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.close("all")
    matplotlib.rcParams.update(STYLE)
    if "get_ipython" in space:

        def show(shell, kind, error, trace, tb_offset=None):
            # La API no devuelve las excepciones: se imprimen para que las vean el modelo y el servidor.
            detail = "".join(traceback.format_exception(kind, error, trace)[-2:])
            print(f"ERROR_STATIA {kind.__name__}: {error}\n{detail[-1200:]}")

        space["get_ipython"]().set_custom_exc((Exception,), show)


def current_cell():
    """Número de la ejecución en curso, o None fuera de un intérprete interactivo."""
    shell = getattr(sys.modules.get("IPython"), "get_ipython", lambda: None)()
    return getattr(shell, "execution_count", None)


def entorno():
    """Versiones con las que se calculó un análisis y huella de este módulo."""
    from importlib.metadata import (
        PackageNotFoundError,
        packages_distributions,
        version,
    )

    found = {"python": ".".join(map(str, sys.version_info[:3]))}
    # Además de las habituales, las que importó el propio código.
    imported = {str(getattr(v, "__module__", None) or getattr(v, "__name__", "")) for v in STATE["space"].values()}
    roots = {name.split(".")[0] for name in imported} - {*LIBRARIES, *sys.stdlib_module_names, "sklearn", "statia", ""}
    packages = packages_distributions() if roots else {}
    for name in [*LIBRARIES, *sorted({p for root in roots for p in packages.get(root, ())})[:20]]:
        try:
            found[name] = version(name)
        except PackageNotFoundError:
            continue
    with open(__file__, "rb") as handle:
        found["modulo"] = hashlib.sha256(handle.read().replace(b"\r\n", b"\n")).hexdigest()
    return {**found, "semilla": str(SEMILLA)}


def sembrar():
    """Fija el azar de random, numpy, scipy y scikit-learn, también el de default_rng() sin semilla."""
    import numpy as np

    random.seed(SEMILLA)
    np.random.seed(SEMILLA)
    original = getattr(np.random.default_rng, "original", np.random.default_rng)
    calls = iter(range(sys.maxsize))

    def default_rng(seed=None):
        # Cada generador sin semilla recibe la suya, para que dos muestras seguidas no salgan iguales.
        return original([SEMILLA, next(calls)] if seed is None else seed)

    default_rng.original = original
    np.random.default_rng = default_rng


def tablas():
    """Todas las tablas disponibles con sus columnas y tipos."""
    for table in STATE["index"]["tablas"]:
        if table.get("solo_original"):
            print(
                f'{table["id"]} · {source_name(table)} · sin copia preparada: statia.cargar_original("{table["id"]}")'
            )
            continue
        columns = ", ".join(column_text(c) for c in table["columnas"])
        print(f"{table['id']} · {source_name(table)} · {table['filas']} filas: {columns}")


def originales():
    """Archivos originales intactos: sirven para verificar dudas y, si no coinciden con la copia, mandan ellos."""
    for item in STATE["index"].get("originales", []):
        tables = [t["id"] for t in STATE["index"]["tablas"] if t.get("original") == item["ruta"]]
        where = f" → {', '.join(tables)}" if tables else ""
        copied = " (copia XLSX completa, con las hojas «Datos» y «Etiquetas»)" if item["formato"] == "sav" else ""
        print(f"{item['archivo']} · {item['rol']} · {item['formato']}{where}: {item['ruta']}{copied}")


def cargar_original(tabla, hoja=None, fila_encabezado=None):
    """DataFrame leído del archivo original, con sus valores tal cual (texto), sin la preparación de la copia.

    Sirve para comprobar dudas: espacios, marcadores de ausencia, filas o columnas que la copia omitió.
    `fila_encabezado` (desde 1) cambia la fila que se usa como nombres de columna. De un archivo de SPSS abre su
    copia XLSX: hoja="Etiquetas" da las etiquetas y los perdidos declarados.
    """
    import pandas as pd

    table = find_table(tabla)
    if not table.get("original"):
        advice = "dilo en la respuesta" if table.get("solo_original") else "usa statia.cargar"
        raise ValueError(f"El original de {tabla} no está disponible ahora; {advice}.")
    kind, path = table["formato"], table["original"]
    header = (fila_encabezado or table.get("fila_encabezado") or 1) - 1
    if kind == "dta":
        frame = pd.read_stata(path, convert_categoricals=False)
    elif kind == "json":
        frame = json_frame(path)
    else:
        rows = text_rows(path, table) if kind in ("csv", "tsv") else excel_rows(path, hoja or table.get("hoja"))
        if header >= len(rows):
            raise ValueError(f"El original tiene {len(rows)} filas: no hay encabezado en la fila {header + 1}.")
        width = max((len(r) for r in rows), default=0)
        names = [("" if v is None else str(v)) for v in rows[header]] + [""] * (width - len(rows[header]))
        frame = pd.DataFrame([list(r) + [None] * (width - len(r)) for r in rows[header + 1 :]], dtype=object)
        frame.columns = names if frame.shape[1] == len(names) else names[: frame.shape[1]]
    frame.attrs["statia"] = {
        "tabla": tabla,
        "archivo": table["archivo"],
        "hoja": table["hoja"],
        "filas": len(frame),
        "filtradas": len(frame),
        "etiquetas": {},
        "filtros": [],
        "original": True,
    }
    return frame


def text_rows(path, table):
    import csv
    import io

    with open(path, "rb") as handle:
        raw = handle.read()
    encoding = table.get("codificacion")
    if not encoding:
        encoding = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
    try:
        text = raw.decode(encoding)
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")
    delimiter = table.get("separador") or ("\t" if table["formato"] == "tsv" else ",")
    return [row for row in csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)]


def is_xls(path):
    with open(path, "rb") as handle:
        return handle.read(8) == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


def excel_rows(path, sheet):
    import openpyxl

    if is_xls(path):
        return xls_rows(path, sheet)
    # Abierto como flujo: openpyxl rechaza por su nombre un XLSX guardado con extensión .xls.
    with open(path, "rb") as handle:
        book = openpyxl.load_workbook(handle, read_only=True, data_only=True)
        tab = book[sheet] if sheet else book.worksheets[0]
        return [list(row) for row in tab.iter_rows(min_row=1, values_only=True)]


def xls_rows(path, sheet=None):
    import xlrd

    with open(os.devnull, "w") as silent:
        book = xlrd.open_workbook(path, logfile=silent, on_demand=True)

    def value(cell):
        if cell.ctype == xlrd.XL_CELL_DATE and cell.value >= 1:
            return xlrd.xldate_as_datetime(cell.value, book.datemode)
        if cell.ctype == xlrd.XL_CELL_ERROR:
            return xlrd.error_text_from_code.get(cell.value, "#N/A")
        if cell.ctype == xlrd.XL_CELL_BOOLEAN:
            return bool(cell.value)
        if cell.ctype == xlrd.XL_CELL_NUMBER and cell.value.is_integer():
            return int(cell.value)
        return None if cell.value == "" else cell.value

    try:
        tab = book.sheet_by_name(sheet) if sheet else book.sheet_by_index(0)
        return [[value(cell) for cell in tab.row(i)] for i in range(tab.nrows)]
    finally:
        book.release_resources()


def sheet_names(path):
    if is_xls(path):
        import xlrd

        with open(os.devnull, "w") as silent:
            return xlrd.open_workbook(path, logfile=silent, on_demand=True).sheet_names()
    import openpyxl

    with open(path, "rb") as handle:
        return openpyxl.load_workbook(handle, read_only=True).sheetnames


def leer_instrumento(archivo):
    """Texto completo de un cuestionario (PDF, DOCX o Excel) leído de su original, con OCR si está escaneado.

    Deja constancia de lo leído para que el servidor acepte sus cifras en la respuesta.
    """
    found = [o for o in STATE["index"].get("originales", []) if o["archivo"] == archivo]
    if not found:
        names = [o["archivo"] for o in STATE["index"].get("originales", [])]
        raise ValueError(f"No está disponible el original de «{archivo}». Disponibles: {names}")
    kind, path = found[-1]["formato"], found[-1]["ruta"]
    readers = {"pdf": pdf_text, "docx": docx_text, "xls": book_text, "xlsx": book_text}
    if kind not in readers:
        raise ValueError(f"«{archivo}» es un dataset {kind}: usa statia.cargar_original.")
    name = f"{hashlib.md5(path.encode()).hexdigest()[:10]}.json"
    if saved := glob.glob(f"{DATA}/lectura-*-{name}"):  # Ya se leyó: no se repite el OCR.
        with open(saved[0], encoding="utf-8") as handle:
            text = json.load(handle)["texto"]
    else:
        text = readers[kind](path)[:1_000_000]
    with open(f"{DATA}/lectura-{STATE['turn']}-{name}", "w", encoding="utf-8") as handle:
        json.dump({"archivo": archivo, "texto": text}, handle, ensure_ascii=False)
    print(f"LEIDO «{archivo}»: {len(text)} caracteres")
    return text


def pdf_text(path):
    from pypdf import PdfReader

    pages = []
    for number, page in enumerate(PdfReader(path).pages, 1):
        text = (page.extract_text() or "").strip() or ocr(path, number)
        pages.append(f"[Página {number}]\n{text}")
    return "\n".join(pages)


def ocr(path, number):
    """Texto de una página escaneada con Tesseract, en español si está instalado."""
    import fitz

    languages = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True, check=True)
    spanish = ["-l", "spa"] if "spa" in languages.stdout.split() else []
    with fitz.open(path) as document:
        image = document[number - 1].get_pixmap(dpi=200).tobytes("png")
    command = ["tesseract", "stdin", "stdout", *spanish]
    return subprocess.run(command, input=image, capture_output=True, check=True).stdout.decode("utf-8").strip()


def docx_text(path):
    """Párrafos y celdas del documento en orden, con encabezados, pies y notas al final."""
    lines = []
    with zipfile.ZipFile(path) as archive:
        others = sorted(n for n in archive.namelist() if re.fullmatch(r"word/(header|footer|footnotes)\d*\.xml", n))
        for name in ["word/document.xml", *others]:
            root = ElementTree.fromstring(archive.read(name))
            space = root.tag.split("}")[0] + "}"
            for paragraph in root.iter(space + "p"):
                text = "".join(node.text or "" for node in paragraph.iter(space + "t")).strip()
                if text:
                    lines.append(text)
    return "\n".join(lines)


def book_text(path):
    lines = []
    for name in sheet_names(path):
        lines.append(f"Hoja «{name}»")
        for row in excel_rows(path, name):
            if cells := [" ".join(str(v).split()) for v in row if v not in (None, "")]:
                lines.append(" | ".join(cells))
    return "\n".join(lines)


def json_frame(path):
    import pandas as pd

    with open(path, "rb") as handle:
        raw = handle.read()
    encoding = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
    text = raw.decode(encoding)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = [json.loads(line) for line in text.splitlines() if line.strip()]
    if isinstance(data, dict):
        lists = [v for v in data.values() if isinstance(v, list) and v]
        data = max(lists, key=len) if lists else [data]
    return pd.json_normalize(data) if all(isinstance(r, dict) for r in data) else pd.DataFrame(data)


def column_text(column):
    title = f" «{column['etiqueta']}»" if column.get("etiqueta") else ""
    values = " | ".join(f"{code}={name}" for code, name in list(column.get("valores", {}).items())[:12])
    return f"{column['nombre']}{title} ({column['tipo']}{': ' + values if values else ''})"


def etiquetas(tabla, columna):
    """{código: etiqueta} de una columna de SPSS o Stata, con el mismo tipo que sus datos."""
    for column in find_table(tabla)["columnas"]:
        if column["nombre"] == columna:
            convert = float if column["tipo"] == "numero" else str
            return {convert(code): name for code, name in column.get("valores", {}).items() if usable(code, convert)}
    raise ValueError(f"No existe la columna {columna} en {tabla}.")


def usable(code, convert):
    try:
        return convert(code) is not None
    except ValueError:
        return False


def namer(frame, name):
    """Función que muestra una categoría por su etiqueta, o por su código si no tiene."""
    names = frame.attrs["statia"]["etiquetas"].get(name, {})
    texts = list(names.values())
    repeated = {v for v in texts if texts.count(v) > 1} if len(set(texts)) < len(texts) else ()

    def shown(value):
        code = label(value)
        text = names.get(code, code)
        return f"{text} ({code})" if text in repeated else text

    return shown


def source_name(table):
    return table["archivo"] + (f" / {table['hoja']}" if table["hoja"] else "")


def find_table(table_id):
    for table in STATE["index"]["tablas"]:
        if table["id"] == table_id:
            return table
    raise ValueError(f"No existe la tabla {table_id}. Usa statia.tablas() para ver las disponibles.")


def cargar(tabla, columnas=None, filtros=None):
    """DataFrame recién leído, con los filtros aplicados sobre los datos completos."""
    import pandas as pd

    table = find_table(tabla)
    if table.get("solo_original"):
        raise ValueError(f'{tabla} no tiene copia preparada: usa statia.cargar_original("{tabla}").')
    known = {c["nombre"]: c for c in table["columnas"]}
    filtros = [tuple(f) for f in filtros or []]
    names = list(known) if columnas is None else list(dict.fromkeys(columnas))
    needed = list(dict.fromkeys([*names, *(f[0] for f in filtros)]))
    if unknown := [n for n in needed if n not in known]:
        raise ValueError(f"No existen estas columnas en {tabla}: {unknown}. Nombres exactos: {list(known)[:80]}")
    frames = []
    for part, path in enumerate(table["partes"]):
        chosen = [known[n] for n in needed if known[n]["parte"] == part]
        if chosen:
            frames.append(read_part(path, chosen))
    frame = pd.concat(frames, axis=1) if len(frames) > 1 else frames[0]
    if len(frame) != table["filas"]:
        raise ValueError("La tabla no se leyó completa.")
    frame = frame[needed]
    for condition in filtros:
        frame = frame[matches(frame[condition[0]], *condition[1:])]
    frame = frame[names].copy()
    frame.attrs["statia"] = {
        "tabla": tabla,
        "archivo": table["archivo"],
        "hoja": table["hoja"],
        "filas": table["filas"],
        "filtradas": len(frame),
        "etiquetas": {n: known[n]["valores"] for n in needed if known[n].get("valores")},
    }
    frame.attrs["statia"]["filtros"] = [describe_filter(f, namer(frame, f[0])) for f in filtros]
    return frame


def read_part(path, columns):
    import pandas as pd

    options = {
        "usecols": [c["clave"] for c in columns],
        "keep_default_na": False,
        "na_values": [""],
        "skip_blank_lines": False,
        "compression": "gzip",
        "encoding": "utf-8",
    }
    kinds = {c["clave"]: "float64" if c["tipo"] == "numero" else "str" for c in columns}
    try:
        frame = pd.read_csv(path, dtype=kinds, **options)
    except ValueError:
        # Números que Python admite y el lector rápido no (por ejemplo 1_000).
        frame = pd.read_csv(path, dtype=str, **options)
        for column in columns:
            if column["tipo"] == "numero":
                frame[column["clave"]] = frame[column["clave"]].map(float, na_action="ignore").astype("float64")
    for column in columns:
        key = column["clave"]
        if column["tipo"] == "fecha":
            dates = pd.to_datetime(frame[key], format="ISO8601", errors="coerce")
            if dates.notna().sum() == frame[key].notna().sum():
                frame[key] = dates
        elif column["tipo"] == "numero" and frame[key].notna().all() and (frame[key] % 1 == 0).all():
            if frame[key].abs().max() < 2**53:
                frame[key] = frame[key].astype("int64")
    return frame.rename(columns={c["clave"]: c["nombre"] for c in columns})


def matches(series, operator, value=None):
    import pandas as pd

    if operator in ("in", "not in"):
        found = series.isin([adapted(series, v) for v in value])
        return found if operator == "in" else ~found & series.notna()
    if operator in ("vacio", "no vacio"):
        return series.isna() if operator == "vacio" else series.notna()
    value = pd.Timestamp(value) if pd.api.types.is_datetime64_any_dtype(series) else adapted(series, value)
    comparisons = {
        "==": series.eq,
        "!=": series.ne,
        ">": series.gt,
        ">=": series.ge,
        "<": series.lt,
        "<=": series.le,
    }
    if operator not in comparisons:
        raise ValueError(f"Operador de filtro desconocido: {operator}")
    return comparisons[operator](value) & series.notna()


def adapted(series, value):
    """Un filtro puede llegar como texto para una columna numérica, o al revés."""
    import pandas as pd

    if pd.api.types.is_numeric_dtype(series):
        return float(value)
    return value if pd.api.types.is_datetime64_any_dtype(series) else label(value)


def describe_filter(condition, show=None):
    name, operator, *value = condition
    words = {"in": "es uno de", "not in": "no es ninguno de", "vacio": "está vacío", "no vacio": "no está vacío"}
    text = words.get(operator, {"==": "=", "!=": "≠", ">=": "≥", "<=": "≤"}.get(operator, operator))
    shown = [(show or label)(v) for v in (value[0] if operator in ("in", "not in") else value)]
    return " ".join([str(name), text, ", ".join(shown)]).strip()


# Registro de resultados


def plain(value):
    """Valor JSON: números finitos, textos o None."""
    if value is None or isinstance(value, (str, bool)):
        return value if not isinstance(value, str) else value[:300]
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    return None if str(value) in ("NaT", "<NA>") else str(value)[:300]


def label(value):
    """Nombre de una categoría: un código entero no se muestra como 1.0."""
    value = plain(value)
    return str(int(value)) if isinstance(value, float) and value.is_integer() else str(value)


def as_table(title, content):
    """Acepta un DataFrame, una lista de diccionarios o un diccionario de medidas."""
    import pandas as pd

    if isinstance(content, dict):
        content = [{"Medida": k, "Valor": v} for k, v in content.items()]
    frame = content.to_frame() if isinstance(content, pd.Series) else pd.DataFrame(content)
    if not (isinstance(frame.index, pd.RangeIndex) or len(frame) == 0):
        taken = {str(c) for c in frame.columns}
        frame.index.names = [
            str(n) if n is not None and str(n) not in taken else f"Grupo {i + 1}" if frame.index.nlevels > 1 else "Fila"
            for i, n in enumerate(frame.index.names)
        ]
        frame = frame.reset_index()
    if len(frame) > MAX_ROWS or len(frame.columns) > MAX_COLUMNS:
        raise ValueError(f"La tabla «{title}» supera {MAX_ROWS} filas o {MAX_COLUMNS} columnas: resúmela.")
    names = [" · ".join(map(str, c)) if isinstance(c, tuple) else str(c) for c in frame.columns]
    if len(set(names)) != len(names) or not names:
        raise ValueError(f"La tabla «{title}» necesita nombres de columna únicos.")
    rows = [[plain(v) for v in row] for row in frame.itertuples(index=False, name=None)]
    return {"titulo": str(title)[:200], "columnas": [n[:200] for n in names], "filas": rows}


def as_png(figure):
    figure = getattr(figure, "figure", figure)
    for axes in figure.axes:
        # En los mapas de calor la cuadrícula taparía las celdas.
        if axes.images or any(type(c).__name__ == "QuadMesh" for c in axes.collections):
            axes.grid(False)
    for dpi in (130, 90, 60):
        buffer = io.BytesIO()
        figure.savefig(buffer, format="png", dpi=dpi, bbox_inches="tight", facecolor="white")
        if buffer.tell() <= 1_500_000:
            return base64.b64encode(buffer.getvalue()).decode()
    raise ValueError("El gráfico es demasiado grande: simplifícalo.")


def registrar(
    tipo,
    titulo,
    datos,
    variables,
    metodo,
    n_usado,
    tablas,
    graficos=None,
    limitaciones=None,
    exclusiones=None,
    filtros=None,
    confianza=None,
    n_total=None,
):
    """Guarda un análisis ejecutado. `datos` es lo que devolvió cargar() (o una lista si combina tablas)."""
    if tipo not in TYPES:
        raise ValueError(f"tipo debe ser uno de {TYPES}")
    if current_cell() != STATE["cell"]:
        raise ValueError("Repite todo en una sola ejecución que empiece con el bloque inicial y cargue sus datos.")
    sources = [frame.attrs.get("statia") for frame in (datos if isinstance(datos, (list, tuple)) else [datos])]
    if not sources or None in sources:
        raise ValueError("Pasa en datos el DataFrame que devolvió statia.cargar(), sin transformar.")
    if len(sources) > 1 and n_total is None:
        raise ValueError("Al combinar tablas, indica n_total: los casos que había antes de excluir ninguno.")
    total = int(sources[0]["filas"] if n_total is None else n_total)
    n_usado = int(n_usado)
    if not 0 <= n_usado <= total:
        raise ValueError(f"n_usado debe estar entre 0 y {total}.")
    if not tablas or len(tablas) > MAX_TABLES or len(graficos or {}) > MAX_CHARTS:
        raise ValueError(f"Registra entre 1 y {MAX_TABLES} tablas y como máximo {MAX_CHARTS} gráficos.")
    # Un solo texto es un motivo, no una lista de letras.
    exclusiones = [exclusiones] if isinstance(exclusiones, str) else exclusiones
    limitaciones = [limitaciones] if isinstance(limitaciones, str) else limitaciones
    if len(sources) == 1 and (dropped := total - sources[0]["filtradas"]):
        exclusiones = [f"{dropped} fuera de los filtros", *(exclusiones or [])]
    manifest = {
        "version": 1,
        "tipo": tipo,
        "titulo": str(titulo)[:160],
        "datos": [{k: s[k] for k in ("tabla", "archivo", "hoja", "filas")} for s in sources],
        "variables": [str(v)[:240] for v in variables][:60],
        "filtros": list(dict.fromkeys([f for s in sources for f in s["filtros"]] + [str(f) for f in filtros or []])),
        "metodo": str(metodo)[:400],
        "n_usado": n_usado,
        "n_excluido": total - n_usado,
        "exclusiones": [str(e)[:300] for e in exclusiones or []][:12],
        "confianza": confianza,
        "tablas": [as_table(name, content) for name, content in tablas.items()],
        "graficos": [{"titulo": str(k)[:200], "png": as_png(v)} for k, v in (graficos or {}).items()],
        "limitaciones": [str(item)[:500] for item in limitaciones or []][:12],
        "entorno": entorno(),
    }
    number = len(glob.glob(f"{DATA}/analisis-{STATE['turn']}-*.json")) + 1
    path = f"{DATA}/analisis-{STATE['turn']}-{number:02d}.json"
    with open(path + ".tmp", "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, ensure_ascii=False, allow_nan=False)
    os.replace(path + ".tmp", path)
    print(f"REGISTRADO {number}: {manifest['titulo']}")
    for kind, name in (("tabla", "tablas"), ("grafico", "graficos")):
        for position, item in enumerate(manifest[name], 1):
            print(f"{{{{{kind}:{number}.{position}}}}} = {item['titulo']}")
    print(json.dumps(summary(manifest), ensure_ascii=False)[:9000])


def summary(manifest):
    def short(value):
        return float(f"{value:.6g}") if isinstance(value, float) else value

    tables = [
        {**t, "filas": [[short(v) for v in row] for row in t["filas"][:60]], "filas_totales": len(t["filas"])}
        for t in manifest["tablas"]
    ]
    keys = ("filtros", "metodo", "n_usado", "n_excluido", "exclusiones", "confianza", "limitaciones")
    return {**{k: manifest[k] for k in keys}, "tablas": tables, "graficos": [g["titulo"] for g in manifest["graficos"]]}


# Funciones comprobadas


def new_figure(width=6.4, height=3.8):
    import matplotlib.pyplot as plt

    return plt.subplots(figsize=(width, height))


def numeric_column(frame, name):
    import pandas as pd

    if not pd.api.types.is_numeric_dtype(frame[name]):
        raise ValueError(f"«{name}» no es numérica en los datos: contiene texto.")
    return frame[name].astype("float64")


def mean_interval(values, confidence):
    from scipy import stats

    if len(values) < 2:
        return None, None
    margin = stats.t.ppf((1 + confidence) / 2, len(values) - 1) * values.std(ddof=1) / math.sqrt(len(values))
    return values.mean() - margin, values.mean() + margin


def interval_name(confidence, end):
    return f"IC {confidence * 100:g} % {end}"


def numeric_row(values, confidence):
    present = values.dropna()
    low, high = mean_interval(present, confidence)
    return {
        "n": len(present),
        "Ausentes": len(values) - len(present),
        "Media": present.mean(),
        "Desviación estándar": present.std(ddof=1),
        interval_name(confidence, "inferior"): low,
        interval_name(confidence, "superior"): high,
        "Mínimo": present.min(),
        "Q1": present.quantile(0.25),
        "Mediana": present.median(),
        "Q3": present.quantile(0.75),
        "Máximo": present.max(),
    }


def frequency_rows(values, name, show):
    counts = values.dropna().map(show).value_counts()
    valid, shown = int(counts.sum()), counts.iloc[:15]
    rows = [{name: k, "Frecuencia": int(c), "Porcentaje válido": 100 * c / valid} for k, c in shown.items()]
    if len(counts) > 15:
        rest = int(counts.iloc[15:].sum())
        rows.append({name: f"Otras ({len(counts) - 15})", "Frecuencia": rest, "Porcentaje válido": 100 * rest / valid})
    rows.append({name: "Ausentes", "Frecuencia": int(values.isna().sum()), "Porcentaje válido": None})
    return rows


def descriptivos(
    tabla, variables, filtros=None, por=None, categoricas=None, tipo="descriptivo", titulo=None, graficos=None
):
    """Resumen numérico y frecuencias. `categoricas`: columnas numéricas que son códigos (sexo 1/2).

    `graficos`: variables cuya distribución se dibuja, cuatro como máximo; ninguna por defecto ni con `por`.
    """
    import pandas as pd

    confidence = 0.95
    variables = list(dict.fromkeys(variables))
    frame = cargar(tabla, [*variables, *([por] if por else [])], filtros)
    codes = set(categoricas or [])
    numbers = [v for v in variables if v not in codes and pd.api.types.is_numeric_dtype(frame[v])]
    others = [v for v in variables if v not in numbers and v != por]
    if len(others) > MAX_TABLES - 1:
        raise ValueError(f"Pide como máximo {MAX_TABLES - 1} variables categóricas a la vez.")
    tables, charts = {}, {}
    if numbers and por:
        tables[f"Resumen por {por}"] = [
            {"Variable": v, por: namer(frame, por)(key), **numeric_row(group[v].astype("float64"), confidence)}
            for v in numbers
            for key, group in frame.groupby(por)
        ]
    elif numbers:
        tables["Resumen numérico"] = [
            {"Variable": v, **numeric_row(frame[v].astype("float64"), confidence)} for v in numbers
        ]
    for name in others:
        if por:
            pairs = frame[[name, por]].dropna()
            counts = pd.crosstab(pairs[name].map(namer(frame, name)), pairs[por].map(namer(frame, por)))
            tables[f"{name} por {por} (frecuencias)"] = counts.rename_axis(index=name, columns=None)
        else:
            tables[f"Frecuencias de {name}"] = frequency_rows(frame[name], name, namer(frame, name))
    for name in [v for v in variables if not por and v in (graficos or [])][:4]:
        present = frame[name].dropna()
        if not len(present) or (name in others and present.nunique() > 12):
            continue
        figure, axes = new_figure()
        if name in numbers:
            axes.hist(present.astype("float64"), bins="sturges", color=FILL, edgecolor=COLOR)
            axes.set(xlabel=name, ylabel="Casos")
        else:
            counts = present.map(namer(frame, name)).value_counts()[::-1]
            axes.barh([str(k)[:40] for k in counts.index], counts.to_numpy(), color=FILL, edgecolor=COLOR)
            axes.grid(False, axis="y")
            axes.grid(True, axis="x")
            axes.set(xlabel="Casos", ylabel=name)
        charts[f"Distribución de {name}"] = figure
    used, exclusions = len(frame), []
    if len(variables) == 1 and por is None:
        used = int(frame[variables[0]].notna().sum())
        if missing := len(frame) - used:
            exclusions.append(f"{missing} sin {variables[0]}")
    registrar(
        tipo,
        titulo or "Descriptivos de " + ", ".join(variables[:4]) + ("…" if len(variables) > 4 else ""),
        frame,
        [*variables, *([por] if por else [])],
        "Estadística descriptiva; las ausencias se excluyen variable a variable",
        used,
        tables,
        charts,
        exclusiones=exclusions,
        confianza=confidence if numbers else None,
    )


def comparar_grupos(tabla, respuesta, grupo, grupos=None, filtros=None, confianza=0.95, grafico=False):
    """t de Welch para dos grupos independientes, con intervalo y tamaño del efecto."""
    from scipy import stats

    frame = cargar(tabla, [respuesta, grupo], filtros)
    show = namer(frame, grupo)
    values, groups = numeric_column(frame, respuesta), frame[grupo].map(show, na_action="ignore")
    names = [show(g) for g in grupos] if grupos else sorted(groups.dropna().unique())
    if len(names) != 2 or len(set(names)) != 2 or not set(names) <= set(groups.dropna()):
        raise ValueError(f"Se necesitan dos grupos existentes; hay: {sorted(groups.dropna().unique())[:20]}")
    a, b = (values[(groups == n)].dropna() for n in names)
    if min(len(a), len(b)) < 2 or a.var() + b.var() == 0:
        raise ValueError("Cada grupo necesita al menos 2 casos válidos y alguna variación.")
    test = stats.ttest_ind(a, b, equal_var=False)
    difference = a.mean() - b.mean()
    va, vb = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
    df = (va + vb) ** 2 / (va**2 / (len(a) - 1) + vb**2 / (len(b) - 1))
    margin = stats.t.ppf((1 + confianza) / 2, df) * math.sqrt(va + vb)
    pooled = math.sqrt(((len(a) - 1) * a.var() + (len(b) - 1) * b.var()) / (len(a) + len(b) - 2))
    cohen = difference / pooled
    charts = {}
    if grafico:
        figure, axes = new_figure()
        axes.boxplot([a, b], tick_labels=names, widths=0.4)
        axes.set(xlabel=grupo, ylabel=respuesta)
        charts[f"{respuesta} según {grupo}"] = figure
    limits = []
    if min(len(a), len(b)) < 30:
        limits.append("Algún grupo tiene pocos casos: el resultado depende más de la forma de la distribución.")
    registrar(
        "comparacion_grupos",
        f"{respuesta} según {grupo}",
        frame,
        [respuesta, grupo],
        "t de Welch para dos grupos independientes (bilateral)",
        len(a) + len(b),
        {
            "Grupos": [
                {grupo if grupo not in ("n", "Media") else "Grupo": n, **numeric_row(g, confianza)}
                for n, g in zip(names, (a, b))
            ],
            "Comparación": {
                f"Diferencia de medias ({names[0]} − {names[1]})": difference,
                interval_name(confianza, "inferior"): difference - margin,
                interval_name(confianza, "superior"): difference + margin,
                "t de Welch": test.statistic,
                "Grados de libertad": df,
                "p": test.pvalue,
                "d de Cohen": cohen,
                "g de Hedges": cohen * (1 - 3 / (4 * (len(a) + len(b)) - 9)),
            },
        },
        charts,
        ["Supone casos independientes entre sí; no demuestra causalidad.", *limits],
        missing_note(len(frame) - len(a) - len(b), "con datos ausentes o de otros grupos"),
        confianza=confianza,
    )


def comparar_pareadas(tabla, antes, despues, filtros=None, confianza=0.95, grafico=False):
    """t pareada (después − antes) con las filas que tienen ambas medidas."""
    from scipy import stats

    frame = cargar(tabla, [antes, despues], filtros)
    pairs = frame.assign(**{antes: numeric_column(frame, antes), despues: numeric_column(frame, despues)}).dropna()
    changes = pairs[despues] - pairs[antes]
    if len(changes) < 2 or changes.std() == 0:
        raise ValueError("Se necesitan al menos 2 pares completos y cambios que varíen.")
    test = stats.ttest_rel(pairs[despues], pairs[antes])
    low, high = mean_interval(changes, confianza)
    charts = {}
    if grafico:
        figure, axes = new_figure()
        axes.hist(changes, bins="sturges", color=FILL, edgecolor=COLOR)
        axes.axvline(0, color=DEEP, linewidth=2)
        axes.set(xlabel=f"{despues} − {antes}", ylabel="Casos")
        charts["Distribución de los cambios"] = figure
    registrar(
        "comparacion_pareada",
        f"{despues} frente a {antes}",
        frame,
        [antes, despues],
        "t para muestras relacionadas (bilateral)",
        len(pairs),
        {
            "Medidas": [{"Medida": n, **numeric_row(pairs[n], confianza)} for n in (antes, despues)],
            "Comparación": {
                f"Cambio medio ({despues} − {antes})": changes.mean(),
                interval_name(confianza, "inferior"): low,
                interval_name(confianza, "superior"): high,
                "t": test.statistic,
                "Grados de libertad": len(changes) - 1,
                "p": test.pvalue,
                "d_z de Cohen": changes.mean() / changes.std(ddof=1),
            },
        },
        charts,
        ["Cada fila debe ser la misma persona o unidad en ambas medidas."],
        missing_note(len(frame) - len(pairs), "sin ambas medidas"),
        confianza=confianza,
    )


def alfa(items):
    """Alfa de Cronbach sobre filas completas."""
    k = items.shape[1]
    return k / (k - 1) * (1 - items.var(ddof=1).sum() / items.sum(axis=1).var(ddof=1))


def alfa_cronbach(tabla, items, inversos=None, minimo=None, maximo=None, filtros=None, confianza=0.95):
    """Fiabilidad de una escala. `inversos` exige el mínimo y el máximo posibles de la respuesta."""
    from scipy import stats

    items, inverse = list(dict.fromkeys(items)), list(inversos or [])
    if len(items) < 2 or not set(inverse) <= set(items):
        raise ValueError("Indica al menos 2 ítems; los inversos deben estar entre ellos.")
    if inverse and (minimo is None or maximo is None):
        raise ValueError("Para invertir ítems indica minimo y maximo de la escala de respuesta.")
    frame = cargar(tabla, items, filtros)
    scale = frame.assign(**{i: numeric_column(frame, i) for i in items}).dropna()
    for item in inverse:
        scale[item] = minimo + maximo - scale[item]
    if len(scale) < 2 or scale.sum(axis=1).var() == 0:
        raise ValueError("Se necesitan al menos 2 casos completos y variación en el total.")
    n, k, value = len(scale), len(items), alfa(scale)
    tail = (1 - confianza) / 2
    df = (n - 1, (n - 1) * (k - 1))
    rows, negative = [], []
    for item in items:
        rest = scale.drop(columns=item)
        total = rest.sum(axis=1)
        varies = scale[item].std() > 0 and total.std() > 0
        link = float(scale[item].corr(total)) if varies else None
        if link is not None and link < 0:
            negative.append(item)
        rows.append(
            {
                "Ítem": item + (" (invertido)" if item in inverse else ""),
                "Media": scale[item].mean(),
                "Desviación estándar": scale[item].std(ddof=1),
                "Correlación ítem-resto": link,
                "Alfa sin el ítem": alfa(rest) if k > 2 and total.var() > 0 else None,
            }
        )
    limits = ["El alfa no demuestra que la escala mida una sola dimensión."]
    if negative:
        limits.append("Correlación negativa con el resto, posible ítem inverso: " + ", ".join(negative))
    registrar(
        "fiabilidad",
        f"Fiabilidad de {k} ítems",
        frame,
        items,
        "Alfa de Cronbach con casos completos; intervalo de Feldt",
        n,
        {
            "Fiabilidad": {
                "Alfa de Cronbach": value,
                interval_name(confianza, "inferior"): 1 - (1 - value) * stats.f.ppf(1 - tail, *df),
                interval_name(confianza, "superior"): 1 - (1 - value) * stats.f.ppf(tail, *df),
                "Número de ítems": k,
                "Casos completos": n,
            },
            "Ítems": rows,
        },
        None,
        limits,
        missing_note(len(frame) - n, "con algún ítem sin responder"),
        confianza=confianza,
    )


def missing_note(count, reason):
    return [f"{count} {reason}"] if count else []
