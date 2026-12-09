"""Datasets de SPSS (SAV) y Stata (DTA): códigos, etiquetas y valores perdidos declarados.

Los valores se guardan como códigos, igual que en el original. Las etiquetas y los perdidos declarados
viajan aparte para el perfil, la vista Datos, el chat y «Corregir dataset». Se lee por bloques de filas.
"""

import math
from datetime import time

from fastapi import HTTPException

from app.services.correction_functions import code_text
from app.services.sheet_layout import rows_error

LABEL_CHARS, COLUMN_LABELS, TOTAL_LABEL_CHARS = 240, 1000, 400_000
BLOCK_CELLS, BLOCK_BYTES = 400_000, 48 * 1024 * 1024
DAMAGED = (
    "No se pudo leer el archivo de {name}: está dañado o usa una variante no compatible. Guárdalo de nuevo en {name}."
)
LABELS_SHORTENED = (
    "Algunas listas de etiquetas son demasiado largas y no se guardaron: esas columnas muestran solo sus códigos."
)
PROGRAMS = {"sav": "SPSS", "dta": "Stata"}


def read(path, kind, **options):
    import pyreadstat

    reader = pyreadstat.read_sav if kind == "sav" else pyreadstat.read_dta
    try:
        return reader(str(path), user_missing=True, output_format="dict", **options)
    except MemoryError:
        raise
    except Exception:
        raise HTTPException(422, DAMAGED.format(name=PROGRAMS[kind])) from None


def plain(value, number):
    """Los enteros no se muestran como 1.0; un perdido de Stata («a») se escribe como en Stata: «.a»."""
    if isinstance(value, float):
        if not math.isfinite(value):
            return None
        return int(value) if value.is_integer() and abs(value) < 2**53 else value
    if isinstance(value, time):
        return value.isoformat()
    if isinstance(value, str):
        return f".{value}" if number and value else value or None
    return value


class StatFile:
    def __init__(self, path, kind, settings):
        self.path, self.kind = path, kind
        _, meta = read(path, kind, metadataonly=True)
        self.headers, self.total = list(meta.column_names), meta.number_rows
        if not self.headers or len(self.headers) > settings.max_columns:
            raise HTTPException(422, f"La tabla debe tener entre 1 y {settings.max_columns} columnas.")
        if (self.total or 0) > settings.max_rows:
            rows_error(settings.max_rows)
        width = sum(meta.variable_storage_width.get(name) or 8 for name in self.headers)
        if (self.total or 0) * width > settings.max_xlsx_expanded_bytes:
            raise HTTPException(422, "El archivo supera el tamaño expandido permitido. Quita columnas que no uses.")
        self.block = max(1, min(BLOCK_CELLS // len(self.headers), BLOCK_BYTES // width))
        self.numeric = {n for n in self.headers if meta.readstat_variable_types.get(n) != "string"}
        self.labels, self.shortened = self.read_labels(meta)

    def read_labels(self, meta):
        """Por columna: etiqueta, etiquetas de valores y perdidos declarados (valores sueltos o rangos)."""
        labels, used, shortened = {}, 0, False
        for name in self.headers:
            number, entry = name in self.numeric, {}
            if title := (meta.column_names_to_labels.get(name) or "").strip():
                entry["label"] = title[:LABEL_CHARS]
                used += len(entry["label"])
            values = {
                code_text(plain(value, number)): str(label).strip()[:LABEL_CHARS]
                for value, label in (meta.variable_value_labels.get(name) or {}).items()
                if plain(value, number) is not None and str(label).strip()
            }
            size = sum(len(k) + len(v) for k, v in values.items())
            if len(values) > COLUMN_LABELS or used + size > TOTAL_LABEL_CHARS:
                values, shortened = {}, True
            elif values:
                entry["values"], used = values, used + size
            # Stata reserva de .a a .z para los perdidos con significado propio.
            missing = {"extended": True} if self.kind == "dta" and number else {}
            for item in meta.missing_ranges.get(name) or []:
                low, high = item["lo"], item["hi"]
                if low == high:
                    missing.setdefault("values", []).append(
                        code_text(plain(low, number)) if number else str(low).strip()
                    )
                else:
                    missing.setdefault("ranges", []).append([v if math.isfinite(v) else None for v in (low, high)])
            if missing:
                entry["missing"] = missing
            if entry:
                labels[name] = entry
        return labels, shortened

    def rows(self):
        offset = 0
        while self.total is None or offset < self.total:
            data, _ = read(self.path, self.kind, row_offset=offset, row_limit=self.block)
            columns = [data[name] for name in self.headers]
            count = len(columns[0])
            for row in zip(*columns):
                yield [plain(value, name in self.numeric) for name, value in zip(self.headers, row)]
            offset += count
            if count < self.block:
                return


def stat_table(path, kind, settings, workdir):
    from app.services.derivation import Table, profile_headers, write_rows

    source = StatFile(path, kind, settings)
    headers = profile_headers(source.headers, settings)
    writer = write_rows(headers, source.rows(), settings, workdir, "tabla", source=kind)
    table = Table("tabla", headers, kind, writer).finish()
    table.labels, table.labels_shortened = source.labels, source.shortened
    return table
