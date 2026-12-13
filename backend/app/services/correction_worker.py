"""Proceso hijo de «Corregir dataset»: revisa el original y verifica el archivo corregido.

La verificación no usa pandas ni confía en el contenedor: lee los dos archivos en streaming y compara
celda a celda con la lista de cambios. Si algo no cuadra, el archivo no se entrega.
"""

import json
import re
import sys
import zipfile
from datetime import date, datetime, time, timedelta
from itertools import zip_longest

from app.services.correction_functions import Problem, blank, csv_format, csv_rows, same

# Celda con fórmula y sin resultado guardado. Con t="str" el resultado puede ser un texto vacío.
UNSAVED = re.compile(rb"<c\b([^>]*)>\s*(?:<f\b[^>]*/>|<f\b[^>]*>[^<]*</f>)\s*(?:<v\s*/>|<v>\s*</v>)?\s*</c>", re.DOTALL)


class Mismatch(Exception):
    """El archivo corregido no coincide con la lista de cambios."""


def check(condition, reason):
    if not condition:
        raise Mismatch(reason)


def precheck(path, settings):
    """Límites del XLSX y fórmulas sin valor guardado, que se perderían al escribir solo valores."""
    from app.services.workbook import validate_archive

    if not path.endswith(".xlsx"):
        csv_format(path)
        return
    if not zipfile.is_zipfile(path):
        raise Problem("El archivo no es un XLSX válido. Ábrelo en Excel y guárdalo de nuevo.")
    if not validate_archive(path, settings):
        return
    with zipfile.ZipFile(path) as archive:
        for entry in archive.namelist():
            if not entry.lower().startswith("xl/worksheets/") or not entry.lower().endswith(".xml"):
                continue
            pending = b""
            with archive.open(entry) as source:
                while chunk := source.read(1024 * 1024):
                    pending += chunk
                    if any(b't="str"' not in match[1] for match in UNSAVED.finditer(pending)):
                        raise Problem(
                            "El libro tiene fórmulas sin resultado guardado. Ábrelo en Excel, guárdalo y vuelve a subirlo."
                        )
                    pending = pending[pending.rfind(b"</c>") + 4 :] if b"</c>" in pending else pending[-65536:]


def cell_value(cell):
    # Los errores de Excel (#N/A, #DIV/0!) no se pueden conservar como tales: quedan vacíos.
    value = None if cell.data_type == "e" else cell.value
    return None if value == "" else value


class Tables:
    """Hojas de un CSV o XLSX como listas de valores, en streaming."""

    def __init__(self, path, form=None):
        self.path, self.book, self.form = path, None, form
        if path.endswith(".xlsx"):
            from openpyxl import load_workbook

            self.book = load_workbook(path, read_only=True, data_only=True, keep_links=False)
            self.names = [tab.title for tab in self.book.worksheets]
        else:
            self.form = {**csv_format(path), **({"delimiter": form["delimiter"]} if form else {})}
            self.names = ["tabla"]

    def rows(self, name):
        if self.book is None:
            yield from csv_rows(self.path, self.form)
            return
        tab = self.book[name]
        tab.reset_dimensions()
        for row in tab.rows:
            yield [cell_value(cell) for cell in row]

    def close(self):
        if self.book is not None:
            self.book.close()


def equal(a, b):
    """Igualdad tras guardar y releer: las fechas y horas de Excel pierden fracciones de segundo."""
    if same(a, b):
        return True
    if isinstance(a, datetime) and isinstance(b, datetime):
        return abs(a - b) < timedelta(seconds=1)
    if isinstance(a, timedelta) and isinstance(b, timedelta):
        return abs(a - b) < timedelta(seconds=1)
    if isinstance(a, time) and isinstance(b, time):
        return abs(datetime.combine(date.min, a) - datetime.combine(date.min, b)) < timedelta(seconds=1)
    return isinstance(a, float) and isinstance(b, (int, float)) and abs(a - b) <= 1e-12 * abs(a)


def trimmed(values):
    while values and values[-1] is None:
        values.pop()
    return values


def row_key(row):
    """Contenido de una fila para comprobar que una repetida lo era."""
    return tuple((isinstance(v, bool), isinstance(v, str), v) for v in trimmed(list(row)))


def verify(original, corrected, changes, selected, adjusted):
    """Comprueba el archivo corregido contra el original y la lista de cambios."""
    allowed = set(selected)
    source = Tables(original)
    target = Tables(corrected, source.form)
    try:
        check(source.names == target.names, "hojas")
        check([s["sheet"] for s in changes["sheets"]] == source.names, "lista de hojas")
        for index, sheet in enumerate(changes["sheets"]):
            check(sheet["index"] == index, "orden de hojas")
            kinds = [*sheet["removed_rows"], *(c["kind"] for c in sheet["removed_columns"])]
            kinds += [kind for column in sheet["columns"] for kind in column["actions"]]
            kinds += ["encabezados"] if sheet["renamed"] else []
            for kind in kinds:
                check(adjusted if kind == "indicacion" else f"h{index}.{kind}" in allowed, f"cambio no elegido: {kind}")
            verify_sheet(source.rows(sheet["sheet"]), target.rows(sheet["sheet"]), sheet)
    finally:
        source.close()
        target.close()


def verify_sheet(before, after, sheet):
    removed_rows = {}
    for kind, positions in sheet["removed_rows"].items():
        for position in positions:
            check(position not in removed_rows and position > sheet["header_row"], "filas quitadas")
            removed_rows[position] = kind
    removed_columns = {c["position"]: c["kind"] for c in sheet["removed_columns"]}
    check(len(removed_columns) == len(sheet["removed_columns"]), "columnas quitadas")
    renamed = {r["position"]: r["after"] for r in sheet["renamed"]}
    changed, seen = {}, set()
    remember = "filas_repetidas" in sheet["removed_rows"]
    pending = len(removed_rows)

    def kept():
        nonlocal pending
        for position, row in enumerate(before):
            kind = removed_rows.get(position)
            if remember and (kind == "filas_repetidas" or position > sheet["header_row"]):
                key = hash(row_key(row))
                check(kind != "filas_repetidas" or key in seen, "fila no repetida")
                seen.add(key)
            check(kind != "filas_vacias" or all(blank(v) for v in row), "fila no vacía")
            for column, reason in removed_columns.items():
                value = row[column] if column < len(row) else None
                is_title = position == sheet["header_row"] and reason == "columnas_sin_datos"
                check(reason == "indicacion" or is_title or blank(value), "columna no vacía")
            if kind is not None:
                pending -= 1
                continue
            if removed_columns:
                yield position, [(c, v) for c, v in enumerate(row) if c not in removed_columns]
            else:
                yield position, list(enumerate(row))

    for item, result in zip_longest(kept(), after):
        position, row = item if item is not None else (None, [])
        result = result or []
        check(not trimmed(list(result[len(row) :])), "celdas añadidas")
        for offset, (column, old) in enumerate(row):
            new = result[offset] if offset < len(result) else None
            if position == sheet["header_row"] and column in renamed:
                check(new == renamed.pop(column), "encabezados")
            elif not equal(old, new):
                check(position > (-1 if sheet["header_row"] is None else sheet["header_row"]), "encabezado alterado")
                changed[column] = changed.get(column, 0) + 1
    check(not pending and not renamed, "filas o encabezados sin aplicar")
    check(changed == {c["position"]: c["total"] for c in sheet["columns"]}, "celdas cambiadas")
    check(all(sum(c["actions"].values()) == c["total"] for c in sheet["columns"]), "cuenta de cambios")


def main():
    from fastapi import HTTPException

    from app.core.config import Settings

    failed = {"error": "No se pudo leer el archivo. Comprueba que se abre bien y vuelve a subirlo.", "status": 422}
    try:
        job = json.loads(sys.stdin.buffer.read())
        declared = {}
        if job["action"] == "convertir":
            from app.services.correction_convert import convert

            convert(job["original"], job["kind"], job["source"], Settings(_env_file=None, **job["limits"]))
        elif job["action"] == "revisar":
            settings = Settings(_env_file=None, **job["limits"])
            if job.get("original"):
                from app.services.correction_convert import convert

                declared = convert(job["original"], job["kind"], job["source"], settings)
            precheck(job["source"], settings)
        else:
            with open(job["changes"], encoding="utf-8") as handle:
                verify(job["source"], job["corrected"], json.load(handle), job["selected"], job["adjusted"])
        response = {"ok": True, "declared": declared}
    except Problem as exc:
        response = {"error": str(exc), "status": 422}
    except HTTPException as exc:
        response = {"error": exc.detail, "status": exc.status_code}
    except Mismatch as exc:
        response = {"mismatch": str(exc)}
    except Exception:
        response = {"mismatch": "lectura"} if "job" in locals() and job.get("action") == "verificar" else failed
    sys.stdout.buffer.write(json.dumps(response, ensure_ascii=False).encode("utf-8"))


if __name__ == "__main__":
    main()
