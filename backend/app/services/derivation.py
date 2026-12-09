"""Lectura incremental de originales hacia el derivado columnar, sin alterar el original.

Reproduce exactamente las validaciones por fila del perfilador anterior (encabezados,
ancho, longitud de celdas, valores escalares, filas máximas) y sus mensajes. Cada tabla
(CSV, JSON tabular u hoja examinable de un XLSX) se escribe en su propio Parquet.
"""

import csv
import json
from pathlib import PurePath

from fastapi import HTTPException

from app.services.columnar import SCHEMA_VERSION, TableWriter, encode
from app.services.sheet_layout import rows_error


def invalid(message):
    raise HTTPException(422, message)


def mib(value):
    return f"{value / 1048576:g}"


def size_error(settings):
    return HTTPException(
        413,
        f"El archivo es demasiado grande: el máximo es de {mib(settings.max_file_bytes)} MB por archivo. "
        "Divide el archivo o elimina las columnas que no vayas a usar y vuelve a subirlo.",
    )


class Table:
    """Una tabla derivada: nombres de columnas para el perfil, la ejecución y la vista Datos."""

    def __init__(self, sheet, headers, source, writer, exec_headers=None, preview_headers=None, exec_error=None):
        self.sheet, self.headers, self.source, self.writer = sheet, headers, source, writer
        self.exec_headers = exec_headers or headers
        self.preview_headers = preview_headers if preview_headers is not None else headers
        self.exec_error = exec_error
        # Etiquetas y perdidos declarados por columna (SAV y DTA); acaban en el perfil.
        self.labels, self.labels_shortened = {}, False
        self.result = None

    def finish(self):
        self.result = self.writer.finish(
            {
                "schema_version": SCHEMA_VERSION,
                "sheet": self.sheet,
                "source": self.source,
                "headers": self.headers,
                "exec_headers": self.exec_headers,
                "preview_headers": self.preview_headers,
                "preview_error": self.exec_error or self.writer.preview_error,
                "exec_error": self.exec_error,
            }
        )
        return self

    def describe(self):
        return {
            "sheet": self.sheet,
            "headers": self.headers,
            "source": self.source,
            "typed": self.writer.typed,
            **({"labels": self.labels} if self.labels else {}),
            **self.result,
        }


def profile_headers(headers, settings):
    from app.services.profiling import invalid as profile_invalid

    if not headers or len(headers) > settings.max_columns:
        profile_invalid(f"La tabla debe tener entre 1 y {settings.max_columns} columnas.")
    headers = [str(h).strip() if h is not None else "" for h in headers]
    if any(not h or len(h) > 240 for h in headers) or len(set(headers)) != len(headers):
        profile_invalid("Las columnas deben tener nombres únicos, no vacíos y de hasta 240 caracteres.")
    return headers


def preview_header(value):
    from app.services.data_preview import cell

    try:
        return cell(value)
    except HTTPException as exc:
        return {"invalid": exc.detail}


def preview_error(cells, overlay):
    """Primer error que la vista Datos anterior habría encontrado en esta fila, si existe."""
    from app.services.data_preview import preview_check, shown

    try:
        for i, (text, tag) in enumerate(cells):
            shown(text, tag, (overlay or {}).get(i))
        for i, (text, tag) in enumerate(cells):
            preview_check(text, tag, (overlay or {}).get(i))
    except HTTPException as exc:
        return exc.detail
    return None


def write_rows(headers, records, settings, workdir, name, *, source, pairs=False, typed=None):
    """Primera parte del perfil anterior: validar fila a fila y escribir sin convertir.

    Con ``pairs`` cada registro llega como (valores calculados, celdas con fórmulas).
    """
    from app.services.profiling import clean

    width = len(headers)
    typed = source != "csv" if typed is None else typed
    writer = TableWriter(settings, workdir, name, width, typed=typed)
    try:
        for record in records:
            record, original = record if pairs else (record, record)
            if writer.rows >= settings.max_rows:
                rows_error(settings.max_rows)
            if (writer.rows + 1) * width > settings.max_table_cells:
                invalid(
                    f"La tabla supera el máximo de {settings.max_table_cells:,} celdas configurado (MAX_TABLE_CELLS). "
                    "Divide el archivo o elimina columnas que no vayas a usar.".replace(",", " ")
                )
            if len(record) != width:
                invalid("Hay filas con un número de celdas diferente al encabezado.")
            if not typed:
                if any(len(value) > 2000 for value in record):
                    clean("x" * 2001)
                writer.append(record)
                continue
            cells = []
            for value in record:
                value = value.value if isinstance(value, Literal) else value
                clean(value)
                cells.append(encode(value))
            overlay = None
            if source == "json":
                overlay = {i: "n" + v.text for i, v in enumerate(record) if isinstance(v, Literal) and v.differs}
            elif original is not record:
                overlay = formula_overlay(record, original)
            if writer.preview_error is None:
                writer.preview_error = preview_error(cells, overlay)
            writer.append(cells, overlay or None)
        if not writer.rows:
            from app.services.profiling import invalid as profile_invalid

            profile_invalid("La tabla no contiene registros.")
    except BaseException:
        writer.close()
        raise
    return writer


def formula_overlay(cached, raw):
    """Celdas cuyo valor sin data_only (fórmula) difiere del valor calculado guardado."""
    overlay = {}
    for i, value in enumerate(raw):
        current = cached[i] if i < len(cached) else None
        if type(value) is type(current) and value == current:
            continue
        if isinstance(value, str):
            overlay[i] = "s" + value
        elif value is not None:
            overlay[i] = "x" + str(getattr(value, "text", None) or value)
    return overlay


class Literal:
    """Número JSON con su literal: el valor es el de json.loads y el literal, el de «Ver datos»."""

    __slots__ = ("text", "value", "differs")

    def __init__(self, text, value):
        self.text, self.value = text, value
        self.differs = text != encode(value)[0]


def csv_dialect(handle):
    """Mismo delimitador que el perfil anterior: Sniffer sobre 16 000 caracteres."""
    prefix = handle.read(16000)
    try:
        return csv.Sniffer().sniff(prefix, delimiters=",;\t").delimiter
    except csv.Error:
        first = prefix
        # text.splitlines()[0] del texto completo: leer hasta encontrar el fin de la primera línea.
        while len(first.splitlines()) < 2:
            more = handle.read(65536)
            if not more:
                break
            first += more
        line = first.splitlines()[0]
        return ";" if line.count(";") > line.count(",") else ","


def csv_table(path, settings, workdir, delimiter=None):
    with open(path, encoding="utf-8-sig", newline="\n") as handle:
        delimiter = delimiter or csv_dialect(handle)
        handle.seek(0)
        iterator = csv.reader(handle, delimiter=delimiter, strict=True)
        raw_headers = next(iterator, [])
        headers = profile_headers(raw_headers, settings)
        writer = write_rows(headers, iterator, settings, workdir, "tabla", source="csv")
    return Table("tabla", headers, "csv", writer, preview_headers=[preview_header(h) for h in raw_headers]).finish()


def json_rows(path, settings):
    """Encabezados originales y filas de un JSON tabular; los números conservan su literal."""
    from app.services.profiling import invalid as profile_invalid

    with open(path, "rb") as source:
        data = source.read(settings.max_json_bytes + 1)
    if len(data) > settings.max_json_bytes:
        raise HTTPException(
            413,
            f"El archivo JSON es demasiado grande: el máximo es de {mib(settings.max_json_bytes)} MB. "
            "Para tablas grandes usa CSV o XLSX.",
        )
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        profile_invalid("No se pudo leer la codificación. Guarda el archivo como UTF-8 o UTF-8 con BOM.")
    del data
    records = json.loads(
        text,
        parse_constant=lambda x: profile_invalid("El JSON contiene valores no finitos."),
        parse_int=lambda s: Literal(s, int(s)),
        parse_float=lambda s: Literal(s, float(s)),
    )
    del text
    if not isinstance(records, list) or not records or not all(isinstance(r, dict) for r in records):
        profile_invalid("El JSON debe ser un array no vacío de objetos tabulares.")
    if len(records) > settings.max_rows:
        rows_error(settings.max_rows, "El JSON")
    raw_headers = list(dict.fromkeys(k for record in records for k in record))
    return raw_headers, ([record.get(h) for h in raw_headers] for record in records)


def json_table(path, settings, workdir):
    raw_headers, rows = json_rows(path, settings)
    headers = profile_headers(raw_headers, settings)
    writer = write_rows(headers, rows, settings, workdir, "tabla", source="json")
    return Table("tabla", headers, "json", writer, preview_headers=[preview_header(h) for h in raw_headers]).finish()


def file_extension(name):
    return PurePath(name).suffix.lower().lstrip(".")
