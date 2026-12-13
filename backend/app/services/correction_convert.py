"""Copia temporal en XLSX de los datasets que «Corregir dataset» no puede escribir en su formato original.

El chat la usa también para SAV, que Code Interpreter no sabe abrir.

Solo valores. Los de SPSS y Stata conservan sus códigos y añaden la hoja «Etiquetas», que no se corrige.
"""

import math
import shutil
from itertools import chain

from app.services.correction_functions import ERROR_CODES
from app.services.formats import STATISTICAL

LABELS_SHEET = "Etiquetas"


def writable(tab, value, error=False):
    """Celda de openpyxl equivalente: ni fórmulas nuevas ni números que Excel redondearía."""
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

    if isinstance(value, int) and not isinstance(value, bool) and abs(value) >= 10**15:
        return str(value)
    if getattr(value, "year", 1900) < 1900:
        return value.isoformat()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if not isinstance(value, str):
        return value
    value = ILLEGAL_CHARACTERS_RE.sub("", value)
    if error or value.startswith("=") or value in ERROR_CODES:
        value = WriteOnlyCell(tab, value)
        value.data_type = "e" if error else "s"
    return value


def label_rows(source):
    from app.services.correction_functions import is_declared
    from app.services.profiling import numeric

    yield "Variable", "Etiqueta", "Valor", "Etiqueta del valor", "Perdido declarado"
    for name in source.headers:
        entry = source.labels.get(name, {})
        missing, title = entry.get("missing"), entry.get("label")
        listed = dict(entry.get("values", {}))
        for code in (missing or {}).get("values", ()):
            listed.setdefault(code, None)
        rows = [
            (code, text, "Sí" if is_declared(code, missing) or is_declared(numeric(code), missing) else None)
            for code, text in listed.items()
        ]
        for low, high in (missing or {}).get("ranges", ()):
            rows.append((f"{'mínimo' if low is None else low} a {'máximo' if high is None else high}", None, "Sí"))
        for row in rows or ([(None, None, None)] if title else []):
            yield name, title, *row


def convert(path, kind, target, settings):
    """Escribe `target` y devuelve los perdidos declarados por columna."""
    from openpyxl import Workbook

    from app.services.derivation import Literal, json_rows
    from app.services.profiling import clean
    from app.services.statfiles import StatFile
    from app.services.workbook import validate_archive
    from app.services.xls import XlsBook, is_xls

    if kind == "xls" and not is_xls(path):
        validate_archive(path, settings)  # Un XLSX con extensión .xls.
        shutil.copyfile(path, target)
        return {}
    book, declared = Workbook(write_only=True), {}

    def add(name, rows):
        tab = book.create_sheet(name)
        for row in rows:
            tab.append([writable(tab, value) for value in row])

    if kind == "xls":
        source = XlsBook(path)
        for name in source.sheetnames:
            sheet, tab = source[name], book.create_sheet(name)
            tab.sheet_state = sheet.sheet_state
            for row in sheet.typed_rows():
                tab.append([writable(tab, value, error) for error, value in row])
        source.close()
    elif kind in STATISTICAL:
        source = StatFile(path, kind, settings)
        add("Datos", chain([source.headers], source.rows()))
        add(LABELS_SHEET, label_rows(source))
        declared = {name: entry["missing"] for name, entry in source.labels.items() if "missing" in entry}
    else:
        headers, rows = json_rows(path, settings)

        def scalar(value):
            value = value.value if isinstance(value, Literal) else value
            clean(value)  # Rechaza objetos y listas anidados.
            return value

        add("Datos", chain([headers], ([scalar(value) for value in row] for row in rows)))
    book.save(target)
    return declared
