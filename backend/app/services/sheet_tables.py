"""Varias hojas de un libro leídas por columnas desde su Parquet, en un proceso hijo.

La usan la evidencia de relaciones y las vistas declaradas: solo se cargan las columnas que
necesitan. Cada hoja llega como derivado verificado o, en libros sin derivado guardado, se
deriva antes del original con la misma lectura tolerante y las mismas correcciones de encabezado.
"""

import hashlib
from contextlib import contextmanager
from pathlib import Path

from fastapi import HTTPException

from app.services.columnar import (
    connect,
    new_workdir,
    read_values,
    remove_tree,
    row_count,
    table_metadata,
)
from app.services.workbook import header_row_for, workbook_tables

# Valores conservados entre lecturas de relaciones; al superarlos se vuelven a leer del Parquet.
CACHE_VALUES = 600_000


class SheetTable:
    """Encabezados, número de filas y columnas bajo demanda de una hoja."""

    def __init__(self, con, path, *, formulas):
        self.con, self.path, self.formulas = con, path, formulas
        self.meta = table_metadata(con, path)
        if formulas and self.meta.get("exec_error"):
            raise HTTPException(422, self.meta["exec_error"])
        self.headers = self.meta["exec_headers"] if formulas else self.meta["headers"]
        self.rows = row_count(con, path)

    def columns(self, names):
        """Una lista de valores por columna pedida, en el orden del archivo."""
        indices = [self.headers.index(name) for name in dict.fromkeys(names)]
        if not indices:
            return []
        found = {i: [] for i in indices}
        targets = list(found.values())
        for row in read_values(self.con, self.path, self.meta, indices, formulas=self.formulas):
            for target, value in zip(targets, row):
                target.append(value)
        return [found[self.headers.index(name)] for name in names]


class ColumnCache:
    """Columnas de varias hojas reutilizadas al comparar pares, con memoria acotada."""

    def __init__(self, tables):
        self.tables, self.values, self.size = tables, {}, 0

    def get(self, sheet, name):
        if (sheet, name) not in self.values:
            table = self.tables[sheet]
            if self.size + table.rows > CACHE_VALUES:
                self.values, self.size = {}, 0
            self.values[(sheet, name)] = table.columns([name])[0]
            self.size += table.rows
        return self.values[(sheet, name)]


def source_sha256(source):
    """Huella del original: bytes completos o tablas preparadas por la API."""
    if isinstance(source, bytes):
        return hashlib.sha256(source).hexdigest()
    return next(iter(source.values()))["sha256"]


@contextmanager
def opened_sheets(file, source, sheets, settings, *, formulas=False):
    """``{hoja: SheetTable}``. ``source`` son los bytes del original o ``{hoja: tabla local}``."""
    workdir = new_workdir()
    con = None
    try:
        if isinstance(source, bytes):
            original, paths = workdir / "original.xlsx", {}
            original.write_bytes(source)
        else:
            original = next((Path(t["original"]) for t in source.values() if "original" in t), None)
            paths = {name: table["path"] for name, table in source.items() if "path" in table}
        pending = [name for name in sheets if name not in paths]
        if pending:
            if original is None:
                raise HTTPException(422, f"No se puede leer la hoja «{pending[0]}» del libro.")
            overrides = {name: header_row_for(file["metadata"], name) for name in pending}
            for entry in workbook_tables(original, settings, workdir, pending, header_rows=overrides)[1]:
                if entry["table"] is None:
                    reason = " ".join(entry["warnings"])
                    raise HTTPException(422, f"No se puede leer la hoja «{entry['sheet']}»: {reason}")
                paths[entry["sheet"]] = entry["table"].describe()["path"]
        con = connect(settings, workdir)
        yield {name: SheetTable(con, paths[name], formulas=formulas) for name in sheets}
    finally:
        if con is not None:
            con.close()
        remove_tree(workdir)
