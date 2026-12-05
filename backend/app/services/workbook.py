"""Perfiles independientes en una sola apertura incremental del libro, sin uniones."""

import io
import re
import zipfile

from fastapi import HTTPException
from openpyxl import load_workbook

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
LIMIT_ERROR = re.compile(r"l[ií]mite|supera", re.IGNORECASE)
# Versión 2: lectura tolerante (`layout`) y rol de cada hoja. La 1 se amplía de forma efímera.
WORKBOOK_PROFILE_VERSION = 2


def validate_archive(data, settings):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = archive.infolist()
        if len(entries) > 500 or sum(x.file_size for x in entries) > settings.max_expanded_bytes:
            raise HTTPException(422, "El XLSX supera el tamaño expandido o la cantidad de entradas permitida.")


def header_row_for(metadata, sheet):
    """Corrección explícita del usuario para la fila de encabezado de una hoja."""
    value = ((metadata or {}).get("header_overrides") or {}).get(sheet)
    return value if isinstance(value, int) else None


def stored_layout(metadata, sheet):
    """Región ya registrada de la hoja; None en libros perfilados antes de la lectura tolerante."""
    metadata = metadata or {}
    if metadata.get("selected_sheet") == sheet and metadata.get("layout"):
        return metadata["layout"]
    entry = next((e for e in metadata.get("sheet_profiles") or [] if e.get("sheet") == sheet), None)
    return (entry or {}).get("layout")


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


def inspect_workbook(data, settings, sheet=None, header_rows=None):
    from app.services.profiling import table_profile
    from app.services.sheet_layout import (
        annotate,
        layout_notes,
        merged_ranges,
        merged_summary,
        read_table,
    )
    from app.services.sheet_roles import classify, first_column_terms

    validate_archive(data, settings)
    header_rows = header_rows or {}
    book = load_workbook(io.BytesIO(data), read_only=True, data_only=True, keep_links=False)
    try:
        names = book.sheetnames
        if len(names) > 30:
            raise HTTPException(422, "El libro supera las 30 hojas permitidas.")
        if sheet is not None and sheet not in names:
            raise HTTPException(422, "La hoja seleccionada no existe en el libro.")
        merged = merged_ranges(data)
        profiles, terms, textual = [], {}, {}
        # Presupuesto agregado, coherente con las 400 000 celdas del motor.
        remaining = min(400000, settings.max_rows * settings.max_columns)
        # La revalidación de una hoja explícita (preparación/ejecución histórica)
        # no necesita volver a perfilar todas las demás.
        for name in names if sheet is None else [sheet]:
            tab = book[name]
            entry = {"sheet": name, "status": "unavailable", "warnings": []}
            try:
                if (tab.max_row or 0) > settings.max_rows + 101 or (tab.max_column or 0) > settings.max_columns:
                    raise HTTPException(422, "La hoja supera los límites preliminares de filas o columnas.")
                if max(0, (tab.max_row or 0) - 1) * (tab.max_column or 0) > remaining:
                    raise HTTPException(422, "La hoja supera el límite agregado de celdas para examinar el libro.")

                def count(record):
                    nonlocal remaining
                    remaining -= max(1, len(record))
                    if remaining < 0:
                        raise HTTPException(422, "Se agotó el límite agregado de celdas para examinar el libro.")

                if remaining < 0:
                    raise HTTPException(422, "Se agotó el límite agregado de celdas para examinar el libro.")
                headers, records, layout = read_table(
                    tab, settings.max_rows, settings.max_columns, header_row=header_rows.get(name), cells=count
                )
                annotate(layout, headers, records)
                if (summary := merged_summary(merged.get(name), layout)) is not None:
                    layout["merged_cells"] = summary
                entry["layout"] = layout
                entry["profile"] = table_profile(headers, iter(records), settings, "xlsx")
                entry["status"] = "available"
                terms[name] = first_column_terms(headers, records)
                entry["warnings"] = layout_notes(layout) + [
                    warning for c in entry["profile"]["columns"] for warning in c["warnings"]
                ]
            except HTTPException as exc:
                entry["warnings"] = [str(exc.detail)]
                # Una hoja con texto pero sin tabla (una cita, instrucciones) es auxiliar, no ilegible.
                # Los fallos por límites no se examinan de nuevo.
                if not LIMIT_ERROR.search(str(exc.detail)):
                    textual[name] = has_text(tab)
            profiles.append(entry)
        for entry in profiles:
            others = [
                c["name"] for e in profiles if e is not entry and e.get("profile") for c in e["profile"]["columns"]
            ]
            entry.update(classify(entry, terms.get(entry["sheet"]), others, textual.get(entry["sheet"], False)))
            if entry["role"] == "auxiliar":
                # Las notas de lectura (encabezados renombrados, notas al pie) no aplican a una hoja de contexto.
                entry["warnings"] = []
        selected = sheet if sheet is not None else principal_sheet(profiles) or (names[0] if len(names) == 1 else None)
        metadata = {
            "file_type": "xlsx",
            "sheets": names,
            "selected_sheet": selected,
            "needs_sheet_selection": selected is None,
            "workbook_profile_version": WORKBOOK_PROFILE_VERSION,
            "sheet_profiles": profiles,
            "warnings": [WORKBOOK_DISCLAIMER],
        }
        if header_rows:
            metadata["header_overrides"] = {k: v for k, v in header_rows.items() if k in names}
        if selected is not None:
            metadata = select_profile(metadata, selected)
        if sheet is not None:
            metadata.pop("sheet_profiles")
            metadata.pop("workbook_profile_version")
        return metadata
    finally:
        book.close()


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
