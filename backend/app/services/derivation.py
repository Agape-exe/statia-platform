"""Lectura incremental de originales hacia el derivado columnar, sin alterar el original.

Reproduce exactamente las validaciones por fila del perfilador anterior (encabezados,
ancho, longitud de celdas, valores escalares, filas máximas) y sus mensajes. Cada tabla
(CSV, JSON tabular u hoja examinable de un XLSX) se escribe en su propio Parquet.
"""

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
        # Lo interpretado al leer un CSV, TSV o JSON (codificación, filas irregulares, nombres automáticos…).
        self.layout = None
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
            **({"empty_unnamed_columns": self.layout.get("empty_unnamed_columns") or []} if self.layout else {}),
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


def write_rows(headers, records, settings, workdir, name, *, source, pairs=False, typed=None, original_only=False):
    """Primera parte del perfil anterior: validar fila a fila y escribir sin convertir.

    Con ``pairs`` cada registro llega como (valores calculados, celdas con fórmulas).
    """
    from app.services.profiling import clean

    width = len(headers)
    typed = source != "csv" if typed is None else typed
    writer = None if original_only else TableWriter(settings, workdir, name, width, typed=typed)
    count = 0
    try:
        for count, record in enumerate(records, 1):
            record, original = record if pairs else (record, record)
            if count > settings.max_rows:
                rows_error(settings.max_rows)
            if count * width > settings.max_table_cells:
                invalid(
                    f"La tabla supera el máximo de {settings.max_table_cells:,} celdas configurado (MAX_TABLE_CELLS). "
                    "Divide el archivo o elimina columnas que no vayas a usar.".replace(",", " ")
                )
            if len(record) != width:
                invalid("Hay filas con un número de celdas diferente al encabezado.")
            if not typed or original_only:
                if any(len(value) > 2000 for value in record):
                    clean("x" * 2001)
                if writer is not None:
                    writer.append(record)
                continue
            cells = []
            for value in record:
                value = value.value if isinstance(value, Literal) else value
                clean(value)
                cells.append(encode(value))
            overlay = None
            if source in ("json", "csv"):
                overlay = {i: "n" + v.text for i, v in enumerate(record) if isinstance(v, Literal) and v.differs}
            elif original is not record:
                overlay = formula_overlay(record, original)
            if writer.preview_error is None:
                writer.preview_error = preview_error(cells, overlay)
            writer.append(cells, overlay or None)
        if not count:
            from app.services.profiling import invalid as profile_invalid

            profile_invalid("La tabla no contiene registros.")
    except BaseException:
        if writer is not None:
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


def csv_table(path, settings, workdir, delimiter=None, *, check_preview_width=False):
    """CSV o TSV con lectura tolerante. Un archivo limpio en UTF-8 se lee exactamente como antes."""
    from app.services.sheet_layout import read_table
    from app.services.text_tables import (
        PreviewTooWide,
        TextRows,
        csv_delimiter,
        csv_reader,
        date_notes,
        decimal_value,
        scan_csv,
        text_encoding,
    )

    encoding = text_encoding(path)
    with open(path, encoding=encoding, newline="") as handle:
        delimiter = delimiter or csv_delimiter(handle)
    scan, strict = scan_csv(path, encoding, delimiter)
    handle, rows = csv_reader(path, encoding, delimiter, strict)
    with handle:
        region = read_table(
            TextRows(rows),
            settings.max_rows,
            settings.max_columns,
            workdir=workdir,
            text=True,
            regular=scan.regular and not scan.blank,
        )
        layout = region.layout
        offset = layout["first_column"] - 1
        headers = profile_headers(region.headers, settings)
        default = "\t" if path.suffix.lower() == ".tsv" else ","
        notable = {
            "encoding": encoding if encoding not in ("utf-8", "utf-8-sig") else None,
            "delimiter": delimiter if delimiter != default or encoding not in ("utf-8", "utf-8-sig") else None,
            "loose_quotes": not strict,
        }
        if notable["delimiter"] and not notable["encoding"]:
            notable["encoding"] = encoding
        layout.update({k: v for k, v in notable.items() if v})
        if not layout.get("legacy"):
            layout["short_rows"], layout["long_rows"] = scan.irregular_rows(layout["header_row"] - 1)
        clear, doubtful = scan.decimal_columns()
        name = {position: headers[position - offset] for position in range(offset, offset + len(headers))}
        decimals = {p - offset for p in clear if p in name}
        if decimals:
            layout["decimal_comma"] = [name[p + offset] for p in sorted(decimals)]
        if doubtful := [name[p] for p in doubtful if p in name]:
            layout["ambiguous_comma"] = doubtful
        if dates := date_notes(scan, name):
            layout["dates"] = dates

        def text(value):
            return "" if value is None else value

        # A este ancho y volumen, escribir el Parquet agotó la memoria de DuckDB. Validar
        # todos los registros y conservar el original evita el trabajo que lleva a ese fallo.
        original_only = (
            check_preview_width and len(headers) >= 1_000 and len(scan.widths) - layout["header_row"] >= 5_000
        )
        if decimals and not original_only:
            records = (
                [decimal_value(v) if j in decimals and v else text(v) for j, v in enumerate(record)]
                for record, _ in region.records
            )
        else:
            records = ([text(v) for v in record] for record, _ in region.records)
        writer = write_rows(
            headers,
            records,
            settings,
            workdir,
            "tabla",
            source="csv",
            typed=bool(decimals),
            original_only=original_only,
        )
        if original_only:
            raise PreviewTooWide()
    plain = layout.get("legacy") and not layout.get("renamed_headers")
    preview = [preview_header(h) for h in region.raw_headers] if plain else headers
    table = Table("tabla", headers, "csv", writer, preview_headers=preview).finish()
    table.layout = layout if set(layout) - LEGACY_KEYS or not layout.get("legacy") else None
    return table


# Claves que una lectura limpia siempre tiene: sin nada más, no hay nada que avisar ni guardar.
LEGACY_KEYS = {
    "version",
    "header_row",
    "legacy",
    "override",
    "first_column",
    "last_column",
    "skipped_rows_above",
    "renamed_headers",
    "trailing_empty_rows",
    "total_rows",
    "note_rows",
    "empty_unnamed_columns",
}


def json_rows(path, settings, layout=None):
    """Nombres de columna y filas de un JSON; los números conservan su literal.

    Admite una lista de objetos, una lista dentro de una clave, objetos anidados (columnas «a.b»), listas de filas
    y JSON Lines. `layout` recibe lo interpretado.
    """
    from app.services.sheet_layout import normalize_headers
    from app.services.text_tables import (
        json_document,
        json_records,
        json_shape,
        records_flat,
        text_encoding,
    )

    layout = {} if layout is None else layout
    with open(path, "rb") as source:
        data = source.read(settings.max_json_bytes + 1)
    if len(data) > settings.max_json_bytes:
        raise HTTPException(
            413,
            f"El archivo JSON es demasiado grande: el máximo es de {mib(settings.max_json_bytes)} MB. "
            "Para tablas grandes usa CSV o XLSX.",
        )
    encoding = text_encoding(path)
    if encoding not in ("utf-8", "utf-8-sig"):
        layout["encoding"] = encoding
    text = data.decode(encoding)
    del data
    document, lines = json_document(text)
    del text
    if lines:
        layout["json_lines"] = True
    records = json_shape(json_records(document, layout), layout)
    if not records:
        from app.services.profiling import invalid as profile_invalid

        profile_invalid("El JSON no contiene registros.")
    if len(records) > settings.max_rows:
        rows_error(settings.max_rows, "El JSON")
    records = records_flat(records, layout)
    raw_headers = list(dict.fromkeys(k for record in records for k in record))
    names, renamed = normalize_headers(raw_headers, 1)
    if renamed:
        layout["renamed_headers"] = renamed
    return names, ([record.get(k) for k in raw_headers] for record in records)


def json_table(path, settings, workdir):
    layout = {}
    names, rows = json_rows(path, settings, layout)
    headers = profile_headers(names, settings)
    writer = write_rows(headers, rows, settings, workdir, "tabla", source="json")
    table = Table("tabla", headers, "json", writer, preview_headers=[preview_header(h) for h in headers]).finish()
    table.layout = layout or None
    return table


def file_extension(name):
    return PurePath(name).suffix.lower().lstrip(".")
