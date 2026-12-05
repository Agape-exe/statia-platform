"""Lectura tolerante de la región tabular de una hoja de Excel.

Si la fila 1 ya es un encabezado válido se conserva exactamente la lectura histórica
(fila 1, todo el ancho). En otro caso se detecta la fila de encabezado y se nombran de
forma determinista los encabezados vacíos o repetidos. Las filas de totales, notas al pie
y celdas combinadas solo se señalan: nunca se eliminan ni se rellenan valores. El mismo
`layout` se reutiliza en perfilado, «Ver datos», preparación y ejecución.
"""

import io
import re
import zipfile
from datetime import date, datetime

from fastapi import HTTPException

LAYOUT_VERSION = 1
HEAD_SCAN_ROWS = 30
MAX_HEADER_ROW = 100
MAX_LISTED_ROWS = 20
TOTAL = re.compile(r"^(?:total(?:es)?|sub ?total|suma|promedio|media|average|sum|totals?)\b", re.I)
NOTE = re.compile(r"^(?:nota|notas|fuente|source|note|elaboraci[oó]n|\*|\(\*\))", re.I)


def invalid(message):
    raise HTTPException(422, message)


def present(value):
    return value is not None and not (isinstance(value, str) and not value.strip())


def textual(value):
    # Una fórmula sin calcular no cuenta como texto de encabezado.
    return isinstance(value, str) and bool(value.strip()) and not value.startswith("=")


def legacy_header(row, max_columns):
    """Regla histórica de `table_profile`: nombres únicos, no vacíos y de hasta 240 caracteres."""
    if not row or len(row) > max_columns:
        return False
    names = [str(h).strip() if h is not None else "" for h in row]
    return all(names) and all(len(n) <= 240 for n in names) and len(set(names)) == len(names)


def choose_header(head, max_columns):
    """Fila de encabezado (índice 0) en las primeras filas, o None si la hoja está vacía."""
    if head and legacy_header(head[0], max_columns):
        return 0
    filled = [sum(present(v) for v in row) for row in head]
    for index, row in enumerate(head):
        count = filled[index]
        if count < 2:
            continue
        texts = sum(textual(v) for v in row)
        distinct = len({str(v).strip() for v in row if textual(v)})
        if texts / count < 0.6 or distinct < 2:
            continue
        following = next((filled[j] for j in range(index + 1, min(len(head), index + 4)) if filled[j]), 0)
        if following >= max(1, count // 2):
            return index
    return next((i for i, count in enumerate(filled) if count), None)


def header_name(value):
    if value is None:
        return ""
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return str(value).strip()


def normalize_headers(raw, first_column):
    """Nombres deterministas para vacíos, repetidos o demasiado largos, con su registro."""
    names, renamed, used = [], [], set()
    for offset, value in enumerate(raw):
        column = first_column + offset
        original = header_name(value)
        name, reason = original, None
        if not original:
            name, reason = f"columna_{column}", "empty"
        elif len(original) > 240:
            name, reason = original[:236].rstrip() + " (…)", "too_long"
        base, copy = name, 2
        while name in used:
            name, reason = f"{base} ({copy})", reason or "duplicate"
            copy += 1
        used.add(name)
        names.append(name)
        if reason:
            renamed.append({"column": column, "original": original or None, "name": name, "reason": reason})
    return names, renamed


def read_rows(tab, max_rows, header_row=None):
    """Filas crudas acotadas: encabezado + registros dentro del límite vigente."""
    limit = (header_row or HEAD_SCAN_ROWS) + max_rows + 1
    rows = []
    for row in tab.iter_rows(values_only=True):
        rows.append(tuple(row))
        if len(rows) > limit:
            invalid(f"La hoja supera el límite preliminar de {max_rows} filas. Divide el archivo.")
    return rows


def read_table(tab, max_rows, max_columns, *, header_row=None, layout=None, cells=None):
    """Devuelve (encabezados, registros, layout). `layout` aplica una región ya registrada."""
    if layout is not None:
        header_row = layout["header_row"]
    if header_row is not None and not 1 <= header_row <= MAX_HEADER_ROW:
        invalid(f"La fila de encabezado debe estar entre 1 y {MAX_HEADER_ROW}.")
    rows = read_rows(tab, max_rows, header_row)
    if not rows or not any(present(v) for row in rows for v in row):
        invalid("La hoja está vacía.")
    override = header_row is not None and layout is None
    if header_row is None:
        index = choose_header(rows[:HEAD_SCAN_ROWS], max_columns)
    else:
        index = header_row - 1
        if index >= len(rows) or not any(present(v) for v in rows[index]):
            invalid(f"La fila {header_row} está vacía o fuera de la hoja; elige la fila que contiene los encabezados.")
    head = rows[index]
    legacy = index == 0 and legacy_header(head, max_columns) and (layout is None or layout.get("legacy", True))
    records = rows[index + 1 :]
    if legacy:
        headers = [str(h).strip() if h is not None else "" for h in head]
        first, last, renamed = 1, len(head), []
        trailing = 0
    else:
        width = max(len(head), *(len(r) for r in records)) if records else len(head)
        if layout is not None:
            first, last = layout["first_column"], layout["last_column"]
        else:
            used = [
                i
                for i in range(width)
                if (i < len(head) and present(head[i])) or any(i < len(r) and present(r[i]) for r in records)
            ]
            if not used:
                invalid("La hoja no contiene una tabla con encabezados.")
            first, last = used[0] + 1, used[-1] + 1
        if last - first + 1 > max_columns:
            invalid(f"La tabla debe tener entre 1 y {max_columns} columnas.")

        def cut(row):
            values = list(row[first - 1 : last])
            return tuple(values + [None] * (last - first + 1 - len(values)))

        head = cut(head)
        records = [cut(r) for r in records]
        trailing = 0
        while records and not any(present(v) for v in records[-1]):
            records.pop()
            trailing += 1
        headers, renamed = normalize_headers(head, first)
        if layout is not None and layout.get("headers") and layout["headers"] != headers:
            invalid("Los encabezados del original ya no coinciden con la estructura registrada de la hoja.")
    if len(records) > max_rows:
        invalid(f"La tabla supera el límite preliminar de {max_rows} filas. Divide el archivo.")
    if cells is not None:
        for record in records:
            cells(record)
    result = {
        "version": LAYOUT_VERSION,
        "header_row": index + 1,
        "legacy": legacy,
        "override": override,
        "first_column": first,
        "last_column": last,
        "skipped_rows_above": sum(any(present(v) for v in r) for r in rows[:index]),
        "renamed_headers": renamed,
        "trailing_empty_rows": trailing,
    }
    if not legacy:
        result["headers"] = headers
    return headers, records, result


def annotate(layout, headers, records):
    """Filas de totales, notas al pie y columnas vacías: solo se señalan."""
    start = layout["header_row"] + 1
    totals, notes, multi = [], [], [i for i, r in enumerate(records) if sum(present(v) for v in r) >= 2]
    last_data = multi[-1] if multi else -1
    for i, record in enumerate(records):
        cells = [v for v in record if present(v)]
        if not cells:
            continue
        lead = next(v for v in record if present(v))
        if (
            isinstance(lead, str)
            and TOTAL.match(lead.strip())
            and any(isinstance(v, (int, float)) and not isinstance(v, bool) for v in cells)
        ):
            totals.append(start + i)
        elif (
            len(cells) == 1
            and isinstance(lead, str)
            and i > last_data
            and (NOTE.match(lead.strip()) or len(lead.strip()) >= 25)
        ):
            notes.append(start + i)
    empty = [h for j, h in enumerate(headers) if not any(present(r[j]) for r in records)]
    unnamed_empty = [r["name"] for r in layout["renamed_headers"] if r["reason"] == "empty" and r["name"] in empty]
    layout.update(
        total_rows=totals[:MAX_LISTED_ROWS],
        note_rows=notes[:MAX_LISTED_ROWS],
        empty_unnamed_columns=unnamed_empty,
    )
    return layout


MERGE = re.compile(rb"<(?:\w+:)?mergeCell\s+ref=\"([A-Z]{1,3})(\d+)(?::([A-Z]{1,3})(\d+))?\"")


def sheet_parts(archive):
    """Nombre de hoja → parte XML, leyendo el libro con defusedxml (sin entidades)."""
    from defusedxml.ElementTree import fromstring

    ns = {
        "m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
        "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
        "p": "http://schemas.openxmlformats.org/package/2006/relationships",
    }
    book = fromstring(archive.read("xl/workbook.xml"))
    rels = fromstring(archive.read("xl/_rels/workbook.xml.rels"))
    targets = {r.get("Id"): r.get("Target", "") for r in rels.findall("p:Relationship", ns)}
    parts = {}
    for item in book.findall("m:sheets/m:sheet", ns):
        target = targets.get(item.get(f"{{{ns['r']}}}id"), "")
        target = target.lstrip("/")
        parts[item.get("name")] = target if target.startswith("xl/") else "xl/" + target
    return parts


def merged_ranges(data, limit=200):
    """Rangos combinados por hoja, por búsqueda acotada en el XML (sin cargar estilos)."""
    found = {}
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for name, part in sheet_parts(archive).items():
                ranges, tail = [], b""
                with archive.open(part) as stream:
                    while len(ranges) < limit:
                        chunk = stream.read(1 << 20)
                        if not chunk:
                            break
                        block = tail + chunk
                        ranges.extend(m.groups() for m in MERGE.finditer(block))
                        tail = block[-200:]
                # Un rango en la frontera puede aparecer dos veces: deduplicar.
                found[name] = list(dict.fromkeys(ranges))[:limit]
    except (KeyError, zipfile.BadZipFile, ValueError, SyntaxError):
        return {}
    return found


def merged_summary(ranges, layout):
    if not ranges:
        return None
    header = layout["header_row"]
    refs = []
    inside = 0
    for c1, r1, c2, r2 in ranges:
        last_row = int(r2 or r1)
        refs.append(f"{c1.decode()}{r1.decode()}" + (f":{c2.decode()}{r2.decode()}" if c2 else ""))
        inside += last_row >= header
    return {"count": len(ranges), "in_table": inside, "examples": refs[:5]}


def layout_notes(layout):
    """Avisos legibles en español, sin valores de celdas."""
    if not layout:
        return []
    notes = []
    if layout.get("override"):
        notes.append(f"La tabla empieza en la fila {layout['header_row']}, según tu indicación.")
    elif not layout.get("legacy") and layout["header_row"] > 1:
        skipped = layout.get("skipped_rows_above", 0)
        notes.append(
            f"La tabla empieza en la fila {layout['header_row']}"
            + (
                "; se omitió 1 fila superior (título o notas)."
                if skipped == 1
                else f"; se omitieron {skipped} filas superiores (título o notas)."
                if skipped
                else "."
            )
        )
    for item in layout.get("renamed_headers", []):
        if item["reason"] == "empty":
            notes.append(f"La columna {item['column']} no tenía encabezado: se nombró «{item['name']}».")
        elif item["reason"] == "duplicate":
            notes.append(
                f"El encabezado «{item['original']}» estaba repetido: esta aparición se nombró «{item['name']}»."
            )
        else:
            notes.append(f"Un encabezado de la columna {item['column']} superaba 240 caracteres: se abrevió.")
    if layout.get("empty_unnamed_columns"):
        notes.append(
            "Columnas sin encabezado y sin valores (se conservan vacías): "
            + ", ".join(f"«{n}»" for n in layout["empty_unnamed_columns"])
            + "."
        )
    if layout.get("total_rows"):
        rows = ", ".join(map(str, layout["total_rows"]))
        notes.append(
            f"La fila {rows} parece de totales; se conserva como registro: revísala antes de analizar."
            if len(layout["total_rows"]) == 1
            else f"Las filas {rows} parecen de totales; se conservan como registros: revísalas antes de analizar."
        )
    if layout.get("note_rows"):
        rows = ", ".join(map(str, layout["note_rows"]))
        notes.append(f"Filas que parecen notas al pie (se conservan): {rows}.")
    merged = layout.get("merged_cells")
    if merged:
        where = f"{merged['in_table']} dentro de la tabla" if merged["in_table"] else "fuera de la tabla"
        notes.append(
            f"Hay {merged['count']} rango(s) de celdas combinadas ({where}; por ejemplo {merged['examples'][0]}). "
            "No se rellenaron valores: solo la primera celda de cada rango conserva el dato."
        )
    if layout.get("trailing_empty_rows"):
        notes.append(f"Se ignoraron {layout['trailing_empty_rows']} filas vacías al final de la tabla.")
    return notes
