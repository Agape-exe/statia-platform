"""Hojas de un libro como tablas independientes, en una lectura incremental, sin uniones."""

import re
import zipfile
from contextlib import suppress

from fastapi import HTTPException

from app.services.xls import NOT_A_BOOK

# Aviso de la vista Datos; no se envía al proveedor (ver profiling.TYPE_DISCLAIMER).
WORKBOOK_DISCLAIMER = (
    "Los tipos son tentativos. Las hojas se examinan por separado; solo se combinan con un plan aceptado "
    "y nunca se presupone correspondencia entre filas."
)
# Texto guardado en libros perfilados antes de las vistas declaradas; se sigue reconociendo.
LEGACY_WORKBOOK_DISCLAIMER = (
    "Los tipos son tentativos. Las hojas se examinan por separado; no se combinan ni se presupone correspondencia "
    "entre filas."
)
LIMIT_ERROR = re.compile(r"l[ií]mite|supera|el máximo es", re.IGNORECASE)
# Versión 2: lectura tolerante (`layout`) y rol de cada hoja. La 1 se amplía de forma efímera.
WORKBOOK_PROFILE_VERSION = 2
# openpyxl carga completa la tabla de cadenas compartidas: se acota su tamaño expandido.
SHARED_STRINGS_LIMIT = 128 * 1024 * 1024
FORMULA = re.compile(rb"<(?:[A-Za-z_][\w.-]*:)?f[\s>/]")


def load_workbook(*args, **kwargs):
    """openpyxl diferido: trae NumPy (~25 MiB) y solo lo necesita el proceso que lee el libro."""
    from openpyxl import load_workbook as load

    return load(*args, **kwargs)


def validate_archive(path, settings):
    if not zipfile.is_zipfile(path):
        raise HTTPException(422, NOT_A_BOOK)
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


def header_row_for(metadata, sheet):
    """Corrección explícita del usuario para la fila de encabezado de una hoja."""
    value = ((metadata or {}).get("header_overrides") or {}).get(sheet)
    return value if isinstance(value, int) else None


def has_text(tab, rows=50, columns=50):
    """Si las primeras celdas de una hoja sin tabla contienen texto; no se guarda su contenido."""
    for row in tab.iter_rows(values_only=True, max_row=rows, max_col=columns):
        if any(isinstance(value, str) and value.strip() for value in row):
            return True
    return False


def principal_sheet(entries):
    """Hoja principal elegida por el sistema, sin preguntar al usuario.

    Regla determinista: entre las hojas de datos legibles (las auxiliares e ilegibles no cuentan)
    se elige la que tiene más registros; ante un empate, la que aparece antes en el libro.
    Con una sola hoja de datos es esa. Sin hojas de datos devuelve None. Las demás hojas de datos
    siguen disponibles para los planes (por hoja, apiladas o en vistas).
    """
    from app.services.sheet_roles import roles_for

    candidates = [
        e
        for e in roles_for({"sheet_profiles": entries})
        if e.get("role") == "datos" and e.get("status") == "available" and e.get("profile")
    ]
    if not candidates:
        return None
    best = max(candidates, key=lambda e: (e["profile"]["row_count"], -candidates.index(e)))
    return best["sheet"]


def workbook_tables(path, settings, workdir, sheets=None, progress=None, header_rows=None):
    """Deriva cada hoja (o solo ``sheets``) a su propio Parquet con la lectura tolerante.

    Usa los valores calculados para el perfil y, solo si hay fórmulas, su texto original en paralelo.
    """
    from app.services.derivation import Table, profile_headers, write_rows
    from app.services.sheet_layout import (
        layout_notes,
        merged_ranges,
        merged_summary,
        read_table,
    )
    from app.services.sheet_roles import first_column_terms
    from app.services.xls import XlsBook, is_xls
    from app.services.xls import merged_ranges as xls_merged

    old = is_xls(path)
    formulas = not old and validate_archive(path, settings)
    header_rows = header_rows or {}
    book = XlsBook(path) if old else load_workbook(path, read_only=True, data_only=True, keep_links=False)
    raw_book = load_workbook(path, read_only=True, data_only=False, keep_links=False) if formulas else None
    try:
        names = book.sheetnames
        if len(names) > 30:
            raise HTTPException(422, "El libro supera las 30 hojas permitidas.")
        if sheets is not None and not set(sheets) <= set(names):
            raise HTTPException(422, "La hoja seleccionada no existe en el libro.")
        merged = xls_merged(path) if old else merged_ranges(path)
        entries = []
        # Presupuesto agregado configurable (MAX_WORKBOOK_CELLS) para la inspección global.
        remaining = min(settings.max_workbook_cells, settings.max_rows * settings.max_columns)
        selected = names if sheets is None else sheets
        for position, name in enumerate(selected):
            tab = book[name]
            entry = {"sheet": name, "status": "unavailable", "warnings": [], "table": None}
            region = None
            try:
                if (tab.max_row or 0) > settings.max_rows + 101 or (tab.max_column or 0) > settings.max_columns:
                    maximum = f"{settings.max_rows:,}".replace(",", " ")
                    raise HTTPException(
                        422,
                        f"La hoja es demasiado grande: el máximo es de {maximum} filas y "
                        f"{settings.max_columns} columnas por hoja. Divide la hoja o elimina las que no uses.",
                    )
                if max(0, (tab.max_row or 0) - 1) * (tab.max_column or 0) > remaining:
                    raise HTTPException(422, "La hoja supera el límite agregado de celdas para examinar el libro.")
                count = 0

                def cells(record):
                    nonlocal remaining, count
                    remaining -= max(1, len(record))
                    if remaining < 0:
                        raise HTTPException(422, "Se agotó el límite agregado de celdas para examinar el libro.")
                    if progress and count % 20000 == 0:
                        progress((position + 0.5) / len(selected))
                    count += 1

                if remaining < 0:
                    raise HTTPException(422, "Se agotó el límite agregado de celdas para examinar el libro.")
                region = read_table(
                    tab,
                    settings.max_rows,
                    settings.max_columns,
                    raw_tab=raw_book[name] if raw_book else None,
                    header_row=header_rows.get(name),
                    cells=cells,
                    workdir=workdir,
                )
                if (summary := merged_summary(merged.get(name), region.layout)) is not None:
                    region.layout["merged_cells"] = summary
                columns = profile_headers(region.headers, settings)
                writer = write_rows(
                    columns, region.records, settings, workdir, f"hoja-{position}", source="xlsx", pairs=True
                )
                entry["table"] = Table(
                    name,
                    columns,
                    "xlsx",
                    writer,
                    exec_headers=region.raw_headers,
                    preview_headers=region.raw_headers,
                    # Encabezados calculados con fórmulas fuera de la fila 1: la ejecución los rechaza.
                    exec_error=None
                    if region.layout["legacy"] or region.raw_headers == region.headers
                    else "Los encabezados del original ya no coinciden con la estructura registrada de la hoja.",
                ).finish()
                entry.update(
                    status="available",
                    layout=region.layout,
                    warnings=layout_notes(region.layout),
                    terms=first_column_terms(region.headers, region.first_values),
                )
            except HTTPException as exc:
                entry["warnings"] = [str(exc.detail)]
                if region is not None:
                    # Completar las notas de lectura de una hoja legible cuyos valores no se admiten.
                    with suppress(HTTPException):
                        for _ in region.records:
                            pass
                    if "total_rows" in region.layout:
                        entry["layout"] = region.layout
                # Una hoja con texto pero sin tabla (una cita, instrucciones) es auxiliar, no ilegible.
                # Los fallos por límites no se examinan de nuevo.
                if not LIMIT_ERROR.search(str(exc.detail)):
                    entry["textual"] = has_text(tab)
            entries.append(entry)
        return names, entries
    finally:
        book.close()
        if raw_book is not None:
            raw_book.close()


def workbook_metadata(names, entries, sheet=None, header_rows=None, file_type="xlsx"):
    """Roles de cada hoja, hoja interna de compatibilidad y contrato de `sheet_profiles`."""
    from app.services.sheet_roles import classify
    from app.services.xlsform import is_xlsform

    terms = {e["sheet"]: e.pop("terms", None) for e in entries}
    textual = {e["sheet"]: e.pop("textual", False) for e in entries}
    profiles = [{k: v for k, v in entry.items() if k != "table"} for entry in entries]
    for entry in profiles:
        others = [c["name"] for e in profiles if e is not entry and e.get("profile") for c in e["profile"]["columns"]]
        entry.update(classify(entry, terms[entry["sheet"]], others, textual[entry["sheet"]]))
        if entry["role"] == "auxiliar":
            # Las notas de lectura (encabezados renombrados, notas al pie) no aplican a una hoja de contexto.
            entry["warnings"] = []
    selected = sheet if sheet is not None else principal_sheet(profiles) or (names[0] if len(names) == 1 else None)
    metadata = {
        "file_type": file_type,
        "sheets": names,
        "selected_sheet": selected,
        "needs_sheet_selection": selected is None,
        "workbook_profile_version": WORKBOOK_PROFILE_VERSION,
        "sheet_profiles": profiles,
        "warnings": [WORKBOOK_DISCLAIMER],
    }
    columns = {e["sheet"]: [c["name"] for c in (e.get("profile") or {}).get("columns", [])] for e in profiles}
    if is_xlsform(columns):
        metadata["looks_like_instrument"] = True
    if header_rows:
        metadata["header_overrides"] = {k: v for k, v in header_rows.items() if k in names}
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
    selected = {
        **metadata,
        "selected_sheet": sheet,
        "needs_sheet_selection": False,
        "profile": entry["profile"],
        "warnings": list(
            dict.fromkeys([*(w for w in metadata.get("warnings", []) if w not in sheet_warnings), *entry["warnings"]])
        ),
    }
    # La región leída queda congelada junto al perfil, para leer siempre la misma tabla.
    if entry.get("layout") and not entry["layout"].get("legacy"):
        selected["layout"] = entry["layout"]
    return selected
