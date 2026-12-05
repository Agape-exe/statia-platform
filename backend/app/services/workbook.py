"""Hojas de un libro como tablas independientes, en una lectura incremental, sin uniones."""

import re
import zipfile

from fastapi import HTTPException
from openpyxl import load_workbook

# Aviso de la vista Datos; no se envía al proveedor (ver profiling.TYPE_DISCLAIMER).
WORKBOOK_DISCLAIMER = "Los tipos son tentativos. Las hojas se examinan por separado; no se combinan ni se presupone correspondencia entre filas."
# openpyxl carga completa la tabla de cadenas compartidas: se acota su tamaño expandido.
SHARED_STRINGS_LIMIT = 128 * 1024 * 1024
FORMULA = re.compile(rb"<(?:[A-Za-z_][\w.-]*:)?f[\s>/]")


def validate_archive(path, settings):
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        if len(entries) > 500 or sum(x.file_size for x in entries) > settings.max_xlsx_expanded_bytes:
            raise HTTPException(422, "El XLSX supera el tamaño expandido o la cantidad de entradas permitida.")
        if any(
            x.filename.lower().endswith("sharedstrings.xml") and x.file_size > SHARED_STRINGS_LIMIT for x in entries
        ):
            raise HTTPException(
                422, "El XLSX contiene demasiado texto compartido para leerlo de forma acotada. Guárdalo como CSV."
            )
        return any(has_formula(archive, x) for x in entries if x.filename.lower().startswith("xl/worksheets/"))


def has_formula(archive, entry):
    """Busca celdas con fórmula en el XML de la hoja, en bloques y sin cargarla completa."""
    tail = b""
    with archive.open(entry) as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            if FORMULA.search(tail + chunk):
                return True
            tail = chunk[-64:]
    return False


def workbook_tables(path, settings, workdir, sheet=None, progress=None):
    """Valores calculados para el perfil y, solo si hay fórmulas, su texto original en paralelo."""
    from app.services.derivation import (
        Table,
        preview_header,
        profile_headers,
        write_rows,
    )

    formulas = validate_archive(path, settings)
    book = load_workbook(path, read_only=True, data_only=True, keep_links=False)
    raw_book = load_workbook(path, read_only=True, data_only=False, keep_links=False) if formulas else None
    try:
        names = book.sheetnames
        if len(names) > 30:
            raise HTTPException(422, "El libro supera las 30 hojas permitidas.")
        if sheet is not None and sheet not in names:
            raise HTTPException(422, "La hoja seleccionada no existe en el libro.")
        entries = []
        # Presupuesto agregado configurable (MAX_WORKBOOK_CELLS) para la inspección global.
        remaining = min(settings.max_workbook_cells, settings.max_rows * settings.max_columns)
        selected = names if sheet is None else [sheet]
        for position, name in enumerate(selected):
            tab = book[name]
            entry = {"sheet": name, "status": "unavailable", "warnings": [], "table": None}
            try:
                if (tab.max_row or 0) > settings.max_rows + 1 or (tab.max_column or 0) > settings.max_columns:
                    raise HTTPException(422, "La hoja supera los límites preliminares de filas o columnas.")
                if max(0, (tab.max_row or 0) - 1) * (tab.max_column or 0) > remaining:
                    raise HTTPException(422, "La hoja supera el límite agregado de celdas para examinar el libro.")
                iterator = tab.iter_rows(values_only=True)
                headers = next(iterator, [])
                raw = raw_book[name].iter_rows(values_only=True) if raw_book else None
                raw_headers = (next(raw, None) or ()) if raw else headers

                def records():
                    nonlocal remaining
                    for count, record in enumerate(iterator):
                        remaining -= max(1, len(record))
                        if remaining < 0:
                            raise HTTPException(422, "Se agotó el límite agregado de celdas para examinar el libro.")
                        if progress and count % 20000 == 0:
                            progress((position + 0.5) / len(selected))
                        yield record

                if remaining < 0:
                    raise HTTPException(422, "Se agotó el límite agregado de celdas para examinar el libro.")
                columns = profile_headers(headers, settings)
                writer = write_rows(columns, records(), settings, workdir, f"hoja-{position}", source="xlsx", raw=raw)
                entry["table"] = Table(
                    name,
                    columns,
                    "xlsx",
                    writer,
                    exec_headers=[str(h).strip() for h in raw_headers],
                    preview_headers=[preview_header(h) for h in raw_headers],
                ).finish()
                entry["status"] = "available"
            except HTTPException as exc:
                entry["warnings"] = [str(exc.detail)]
            entries.append(entry)
        return names, entries
    finally:
        book.close()
        if raw_book is not None:
            raw_book.close()


def workbook_metadata(names, entries, sheet=None):
    """Mismo contrato que antes: sheet_profiles v1 y, con una hoja, su perfil seleccionado."""
    profiles = [{k: v for k, v in entry.items() if k != "table"} for entry in entries]
    selected = sheet if sheet is not None else names[0] if len(names) == 1 else None
    metadata = {
        "file_type": "xlsx",
        "sheets": names,
        "selected_sheet": selected,
        "needs_sheet_selection": selected is None,
        "workbook_profile_version": 1,
        "sheet_profiles": profiles,
        "warnings": [WORKBOOK_DISCLAIMER],
    }
    if selected is not None:
        metadata = select_profile(metadata, selected)
    if sheet is not None:
        metadata.pop("sheet_profiles")
        metadata.pop("workbook_profile_version")
    return metadata


def select_profile(metadata, sheet):
    entry = next((p for p in metadata.get("sheet_profiles", []) if p["sheet"] == sheet), None)
    if entry is None:
        raise HTTPException(422, "La hoja seleccionada no existe en el libro.")
    if entry["status"] != "available":
        raise HTTPException(422, "No se puede perfilar esta hoja: " + " ".join(entry["warnings"]))
    sheet_warnings = {warning for item in metadata.get("sheet_profiles", []) for warning in item["warnings"]}
    return {
        **metadata,
        "selected_sheet": sheet,
        "needs_sheet_selection": False,
        "profile": entry["profile"],
        "warnings": list(
            dict.fromkeys([*(w for w in metadata.get("warnings", []) if w not in sheet_warnings), *entry["warnings"]])
        ),
    }
