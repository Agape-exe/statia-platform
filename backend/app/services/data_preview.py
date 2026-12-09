"""Páginas de registros desde el derivado columnar. No perfila, transforma, ejecuta fórmulas ni llama IA."""

import math
from datetime import date, datetime

from fastapi import HTTPException

from app.services.columnar import connect, fetch_columns, row_count, table_metadata
from app.services.formats import DATASETS, WORKBOOKS

NON_SCALAR = "El JSON debe contener valores escalares, sin objetos ni arrays anidados."
NON_FINITE = "El archivo contiene números no finitos."


def invalid(message):
    raise HTTPException(422, message)


def cell(value):
    if value is None:
        return None
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float) and not math.isfinite(value):
        invalid(NON_FINITE)
    if not isinstance(value, (str, int, float)):
        invalid(NON_SCALAR)
    return str(value)


def shown(text, tag, overlay):
    """Texto de una celda; con overlay, su representación en el original (fórmula o literal JSON)."""
    if overlay is not None:
        kind, raw = overlay[0], overlay[1:]
        if kind == "x":
            invalid(NON_SCALAR)
        return raw
    if text is None:
        return None
    if tag == "b":
        return "true" if text == "True" else "false"
    if tag == "f" and text in ("inf", "-inf", "nan"):
        invalid(NON_FINITE)
    return text


def preview_check(text, tag, overlay):
    """Mismo rechazo global que la lectura anterior: una celda inválida impide la vista completa."""
    value = shown(text, tag, overlay)
    if value is not None and len(value) > 2000:
        invalid("Una celda supera el límite de longitud permitido.")


def empty_unnamed_columns(metadata, sheet):
    """Columnas sin título ni valores que la lectura de la hoja ya identificó."""
    entry = next((e for e in metadata.get("sheet_profiles") or [] if e["sheet"] == sheet), None)
    if entry is None and sheet == metadata.get("selected_sheet"):
        entry = metadata
    return ((entry or {}).get("layout") or {}).get("empty_unnamed_columns") or []


def visible_columns(meta, omit):
    """Posiciones que muestra Datos. Una columna con fórmulas sin valor guardado no está vacía."""
    omit, formulas = set(omit), set(meta.get("overlay", []))
    return [i for i, name in enumerate(meta["headers"]) if name not in omit or i in formulas]


def preview_table(path, settings, offset, limit, sheet, *, memory_mb=32, omit=()):
    con = connect(settings, memory_mb=memory_mb)
    try:
        meta = table_metadata(con, path)
        # En XLSX se muestran los valores guardados, también en los encabezados: el texto de las
        # fórmulas (overlay) y los errores que provocaba no intervienen en esta vista.
        workbook = meta["source"] == "xlsx"
        headers = meta["headers"] if workbook else meta["preview_headers"]
        for header in headers:
            if isinstance(header, dict):
                invalid(header["invalid"])
        if not headers or len(headers) > settings.max_columns:
            invalid("El original no tiene encabezados válidos o supera el límite de columnas.")
        if any(h is None or not h.strip() or len(h) > 240 for h in headers) or len(
            set(h.strip() for h in headers)
        ) != len(headers):
            invalid("Los encabezados deben ser únicos y no vacíos.")
        if meta.get("preview_error") and (not workbook or meta["preview_error"] == NON_FINITE):
            invalid(meta["preview_error"])
        visible = visible_columns(meta, omit)
        width, typed, overlay = len(visible), meta["typed"], set(meta.get("overlay", []))
        select = [f"c{i}" for i in visible]
        if typed:
            select += [f"t{i}" for i in visible]
            select += [f"o{i}" if i in overlay else "NULL" for i in visible]
        total = row_count(con, path)
        records = fetch_columns(con, path, select, " LIMIT ? OFFSET ?", (limit, offset))
        rows, unsaved = [], []
        for record in records:
            if workbook:
                unsaved += [
                    (len(rows), i) for i in range(width) if record[i] is None and record[2 * width + i] is not None
                ]
                rows.append([shown(record[i], record[width + i], None) for i in range(width)])
            elif typed:
                rows.append([shown(record[i], record[width + i], record[2 * width + i]) for i in range(width)])
            else:
                rows.append(list(record))
        return {
            "columns": [headers[i] for i in visible],
            "rows": rows,
            "offset": offset,
            "limit": limit,
            "total_rows": total,
            "has_more": offset + len(rows) < total,
            "sheet": sheet,
            "omitted_columns": len(headers) - width,
            "unsaved_formulas": unsaved,
        }
    finally:
        con.close()


def requested_sheet(file, sheet):
    sheet = sheet if sheet is not None else file["metadata"].get("selected_sheet")
    if file["file_type"] in WORKBOOKS:
        if not sheet:
            invalid("Este libro no tiene una hoja de datos legible para mostrar.")
    elif sheet not in (None, "tabla"):
        invalid("La hoja solicitada no existe en esta tabla.")
    return sheet


def preview_rows(file, data, settings, offset, limit, sheet=None):
    """Compatibilidad con bytes: deriva efímeramente el original y pagina el resultado."""
    from app.services.columnar import new_workdir, remove_tree
    from app.services.derived import derive_original
    from app.services.workbook import header_row_for

    if not data or len(data) > settings.max_file_bytes:
        raise HTTPException(413, "El original supera el límite permitido para consultar registros.")
    if file["file_role"] != "dataset" or file["file_type"] not in DATASETS:
        invalid("Ver datos solo está disponible para datasets.")
    sheet = requested_sheet(file, sheet)
    workdir = new_workdir()
    try:
        source = workdir / f"original.{file['file_type']}"
        source.write_bytes(data)
        header_row = header_row_for(file["metadata"], sheet)
        table = derive_original(file["file_type"], source, settings, workdir, sheet, header_row, preview=True)
        omit = table.get("empty_unnamed_columns", [])
        return preview_table(table["path"], settings, offset, limit, sheet, omit=omit)
    finally:
        remove_tree(workdir)
