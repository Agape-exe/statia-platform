"""Libros XLS (Excel 97-2003) con la misma interfaz de lectura que openpyxl. Solo valores guardados."""

import os
from datetime import datetime, timedelta

from fastapi import HTTPException

SIGNATURE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
NOT_A_BOOK = "El archivo no es un libro de Excel válido o tiene contraseña. Ábrelo en Excel y guárdalo como XLSX."
# Los rangos combinados exigen cargar también los formatos: solo se leen en libros pequeños.
MERGED_BYTES = 5 * 1024 * 1024
VISIBILITY = {1: "hidden", 2: "veryHidden"}


def is_xls(path):
    with open(path, "rb") as source:
        return source.read(8) == SIGNATURE


def open_xls(path=None, data=None, **options):
    import xlrd

    try:
        with open(os.devnull, "w") as silent:
            return xlrd.open_workbook(path, file_contents=data, logfile=silent, on_demand=True, **options)
    except (MemoryError, OSError):
        raise
    except Exception:
        # xlrd lanza errores muy distintos con libros dañados o cifrados.
        raise HTTPException(422, NOT_A_BOOK) from None


def cell_value(kind, value, datemode):
    """Valor de Python equivalente al que entrega openpyxl con data_only."""
    import xlrd

    if kind == xlrd.XL_CELL_TEXT:
        return value or None
    if kind == xlrd.XL_CELL_NUMBER:
        return int(value) if value.is_integer() else value
    if kind == xlrd.XL_CELL_BOOLEAN:
        return bool(value)
    if kind == xlrd.XL_CELL_ERROR:
        return xlrd.error_text_from_code.get(value, "#N/A")
    if kind == xlrd.XL_CELL_DATE:
        if 0 <= value < 1:
            return (datetime.min + timedelta(seconds=round(value * 86400) % 86400)).time().isoformat()
        try:
            return xlrd.xldate_as_datetime(value, datemode)
        except (ValueError, OverflowError):
            return value
    return None


class XlsSheet:
    def __init__(self, sheet, datemode):
        self.sheet, self.datemode, self.title = sheet, datemode, sheet.name
        self.max_row, self.max_column = sheet.nrows, sheet.ncols
        self.sheet_state = VISIBILITY.get(sheet.visibility, "visible")

    def typed_rows(self):
        """Filas de pares (es un error de Excel, valor), completadas hasta el ancho de la hoja."""
        import xlrd

        for index in range(self.max_row):
            pairs = zip(self.sheet.row_types(index), self.sheet.row_values(index))
            row = [(kind == xlrd.XL_CELL_ERROR, cell_value(kind, value, self.datemode)) for kind, value in pairs]
            yield row + [(False, None)] * (self.max_column - len(row))

    def iter_rows(self, values_only=True, max_row=None, max_col=None):
        for index, row in enumerate(self.typed_rows()):
            if max_row is not None and index >= max_row:
                return
            yield tuple(value for _, value in row[:max_col])


class XlsBook:
    """Una hoja en memoria cada vez."""

    def __init__(self, path=None, data=None):
        self.book, self.loaded = open_xls(path, data, ragged_rows=True), None
        self.sheetnames = self.book.sheet_names()

    def __getitem__(self, name):
        if self.loaded not in (None, name):
            self.book.unload_sheet(self.loaded)
        self.loaded = name
        return XlsSheet(self.book.sheet_by_name(name), self.book.datemode)

    def close(self):
        self.book.release_resources()


def merged_ranges(path, limit=200):
    """Rangos combinados por hoja, con la forma de sheet_layout.merged_ranges. Solo es un aviso."""
    from xlrd import colname

    if os.path.getsize(path) > MERGED_BYTES:
        return {}
    try:
        book = open_xls(path, formatting_info=True)
        return {
            sheet.name: [
                tuple(part.encode() for part in (colname(c1), str(r1 + 1), colname(c2 - 1), str(r2)))
                for r1, r2, c1, c2 in sheet.merged_cells[:limit]
            ]
            for sheet in book.sheets()
        }
    except Exception:
        return {}
