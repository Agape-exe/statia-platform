"""Lectura tolerante de la región tabular de una hoja de Excel.

Si la fila 1 ya es un encabezado válido se conserva exactamente la lectura histórica
(fila 1, todo el ancho). En otro caso se detecta la fila de encabezado y se nombran de
forma determinista los encabezados vacíos o repetidos. Las filas de totales, notas al pie
y celdas combinadas solo se señalan: nunca se eliminan ni se rellenan valores. La lectura es
incremental y ocurre una vez, al derivar el Parquet de la hoja: perfilado, «Ver datos»,
relaciones, vistas y ejecución leen ese derivado y por tanto la misma región.
"""

import itertools
import pickle
import re
import tempfile
import zipfile
from datetime import date, datetime

from fastapi import HTTPException

LAYOUT_VERSION = 1
HEAD_SCAN_ROWS = 30
MAX_HEADER_ROW = 100
MAX_LISTED_ROWS = 20
# Registros cuya primera celda se conserva en memoria para reconocer diccionarios de variables.
FIRST_VALUES = 300
TOTAL = re.compile(r"^(?:total(?:es)?|sub ?total|suma|promedio|media|average|sum|totals?)\b", re.I)
NOTE = re.compile(r"^(?:nota|notas|fuente|source|note|elaboraci[oó]n|\*|\(\*\))", re.I)


def invalid(message):
    raise HTTPException(422, message)


def rows_error(max_rows, subject="La tabla"):
    maximum = f"{max_rows:,}".replace(",", " ")
    invalid(f"{subject} tiene demasiadas filas: el máximo es de {maximum} filas por tabla. Divide el archivo.")


def present(value):
    return value is not None and not (isinstance(value, str) and not value.strip())


NUMERIC_TEXT = re.compile(r"\s*[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][+-]?\d+)?\s*")


def textual(value, text=False):
    # Una fórmula sin calcular no cuenta como texto de encabezado; en un CSV, tampoco un número.
    if not isinstance(value, str) or not value.strip() or value.startswith("="):
        return False
    return not (text and NUMERIC_TEXT.fullmatch(value))


def legacy_header(row, max_columns):
    """Regla histórica de `table_profile`: nombres únicos, no vacíos y de hasta 240 caracteres."""
    if not row or len(row) > max_columns:
        return False
    names = [str(h).strip() if h is not None else "" for h in row]
    return all(names) and all(len(n) <= 240 for n in names) and len(set(names)) == len(names)


def choose_header(head, max_columns, text=False, regular=True):
    """Fila de encabezado (índice 0) en las primeras filas, o None si la hoja está vacía.

    `text`: todas las celdas son texto (CSV), así que los números escritos no cuentan como títulos.
    """
    # En un CSV irregular, una primera línea con una sola celda (un título) no es el encabezado.
    if head and legacy_header(head[0], max_columns) and (regular or not text):
        return 0
    filled = [sum(present(v) for v in row) for row in head]
    for index, row in enumerate(head):
        count = filled[index]
        if count < 2:
            continue
        texts = sum(textual(v, text) for v in row)
        distinct = len({str(v).strip() for v in row if textual(v, text)})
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
    """Nombres deterministas para vacíos, repetidos o demasiado largos, con su registro.

    Un nombre automático nunca coincide con el título real de otra columna.
    """
    names, renamed, used = [], [], set()
    taken = {header_name(value) for value in raw}
    for offset, value in enumerate(raw):
        column = first_column + offset
        original = header_name(value)
        name, reason = original, None
        if not original:
            name, reason = f"columna_{column}", "empty"
        elif len(original) > 240:
            name, reason = original[:236].rstrip() + " (…)", "too_long"
        base, copy = name, 2
        while name in used or (reason and name in taken):
            name, reason = f"{base} ({copy})", reason or "duplicate"
            copy += 1
        used.add(name)
        names.append(name)
        if reason:
            renamed.append({"column": column, "original": original or None, "name": name, "reason": reason})
    return names, renamed


def sheet_rows(tab, raw_tab, max_rows, header_row=None):
    """Pares (valores calculados, celdas con fórmulas) de una hoja, dentro del límite vigente.

    Sin libro de fórmulas ambos elementos son la misma fila.
    """
    limit = (header_row or HEAD_SCAN_ROWS) + max_rows + 1
    originals = raw_tab.iter_rows(values_only=True) if raw_tab is not None else None
    for count, row in enumerate(tab.iter_rows(values_only=True), 1):
        if count > limit:
            rows_error(max_rows, "La hoja")
        row = tuple(row)
        yield row, row if originals is None else tuple(next(originals, None) or ())


def any_present(rows):
    return any(present(v) for row, _ in rows for v in row)


class Region:
    """Tabla de una hoja: encabezados y registros en streaming; nunca se cargan todas las filas."""

    def __init__(self, headers, raw_headers, records, layout, *, max_rows, cells=None):
        self.headers, self.raw_headers, self.layout = headers, raw_headers, layout
        self.first_values = []
        self.records = self.annotated(records, max_rows, cells)

    def annotated(self, records, max_rows, cells):
        """Entrega cada par de filas y, al terminar, señala totales, notas al pie y columnas vacías."""
        start = self.layout["header_row"] + 1
        totals, notes, used, count = [], [], set(), 0
        for i, pair in enumerate(records):
            # None: fila vacía omitida (solo en CSV); cuenta para numerar las filas de la hoja.
            if pair is None:
                continue
            record, raw = pair
            count += 1
            if count > max_rows:
                rows_error(max_rows)
            if cells is not None:
                cells(record)
            filled = [j for j, value in enumerate(record) if present(value)]
            used.update(filled)
            if len(filled) >= 2:
                notes.clear()  # Una nota al pie solo puede ir después del último registro con datos.
            if len(self.first_values) <= FIRST_VALUES:
                self.first_values.append(record[:1])
            lead = record[filled[0]] if filled else None
            if isinstance(lead, str):
                text = lead.strip()
                if len(filled) == 1:
                    if len(notes) < MAX_LISTED_ROWS and (NOTE.match(text) or len(text) >= 25):
                        notes.append(start + i)
                elif (
                    len(totals) < MAX_LISTED_ROWS
                    and TOTAL.match(text)
                    and any(isinstance(record[j], (int, float)) and not isinstance(record[j], bool) for j in filled)
                ):
                    totals.append(start + i)
            yield record, raw
        empty = {name for j, name in enumerate(self.headers) if j not in used}
        self.layout.update(
            total_rows=totals,
            note_rows=notes,
            empty_unnamed_columns=[
                r["name"] for r in self.layout["renamed_headers"] if r["reason"] == "empty" and r["name"] in empty
            ],
        )


class Spool:
    """Registros en un temporal de disco mientras se averigua el ancho real de la tabla."""

    def __init__(self, records, workdir, skip_empty=False):
        self.file, self.skip_empty = tempfile.TemporaryFile(dir=workdir), skip_empty
        self.first, self.last, self.total, self.filled, self.width, self.empty = None, 0, 0, 0, 0, 0
        batch = []
        for record, raw in records:
            self.total += 1
            self.width = max(self.width, len(record))
            positions = [i for i, value in enumerate(record) if present(value)]
            if positions:
                self.first = positions[0] if self.first is None else min(self.first, positions[0])
                self.last = max(self.last, positions[-1])
            # Una fila final con fórmulas sin valor guardado no está vacía: la ejecución la revisa.
            filled = bool(positions) or (raw is not record and any(present(v) for v in raw))
            if filled:
                self.filled = self.total
            else:
                self.empty += 1
            batch.append((record, None if raw is record else raw, filled))
            if len(batch) == 1000:
                pickle.dump(batch, self.file, pickle.HIGHEST_PROTOCOL)
                batch = []
        pickle.dump(batch, self.file, pickle.HIGHEST_PROTOCOL)

    @property
    def inner_empty(self):
        """Filas completamente vacías entre registros: en un CSV se omiten con aviso; en Excel se conservan."""
        return self.empty - (self.total - self.filled)

    def read(self, cut):
        """Registros sin las filas vacías del final, recortados a las columnas de la tabla."""
        self.file.seek(0)
        pending = self.filled
        with self.file:
            while pending:
                for record, raw, filled in pickle.load(self.file)[:pending]:
                    pending -= 1
                    if not filled and self.skip_empty:
                        yield None
                        continue
                    record = cut(record)
                    yield record, record if raw is None else cut(raw)


def read_table(
    tab, max_rows, max_columns, *, raw_tab=None, header_row=None, cells=None, workdir=None, text=False, regular=True
):
    """Región tabular de una hoja. `header_row` es la corrección explícita del usuario.

    `text`: hoja de texto (CSV). `regular=False`: hay filas de distinto ancho, así que nunca se usa la lectura
    histórica, que exige el mismo número de celdas en todas.
    """
    if header_row is not None and not 1 <= header_row <= MAX_HEADER_ROW:
        invalid(f"La fila de encabezado debe estar entre 1 y {MAX_HEADER_ROW}.")
    rows = sheet_rows(tab, raw_tab, max_rows, header_row)
    top = list(itertools.islice(rows, max(HEAD_SCAN_ROWS, header_row or 0)))
    if header_row is None:
        index = choose_header([row for row, _ in top], max_columns, text, regular)
    else:
        index = header_row - 1 if header_row <= len(top) and any_present(top[header_row - 1 : header_row]) else None
    if index is None:
        if not any_present(itertools.chain(top, rows)):
            invalid("La hoja está vacía.")
        if header_row is None:
            invalid(f"No se encontraron encabezados en las primeras {HEAD_SCAN_ROWS} filas de la hoja.")
        invalid(f"La fila {header_row} está vacía o fuera de la hoja; elige la fila que contiene los encabezados.")
    head, raw_head = top[index]
    records = itertools.chain(top[index + 1 :], rows)
    legacy = index == 0 and legacy_header(head, max_columns) and regular
    layout = {
        "version": LAYOUT_VERSION,
        "header_row": index + 1,
        "legacy": legacy,
        "override": header_row is not None,
        "first_column": 1,
        "last_column": len(head),
        "skipped_rows_above": sum(any_present([pair]) for pair in top[:index]),
        "renamed_headers": [],
        "trailing_empty_rows": 0,
    }
    if legacy:
        headers = [str(h).strip() for h in head]
        raw_headers = [str(h).strip() for h in raw_head]
        return Region(headers, raw_headers, records, layout, max_rows=max_rows, cells=cells)
    spool = Spool(records, workdir, skip_empty=text)
    used = [i for i, value in enumerate(head) if present(value)]
    first = min(used[0], used[0] if spool.first is None else spool.first) + 1
    last = max(used[-1], spool.last) + 1
    width = last - first + 1
    if width > max_columns:
        invalid(f"La tabla debe tener entre 1 y {max_columns} columnas.")

    def cut(row):
        values = row[first - 1 : last]
        return values + (None,) * (width - len(values))

    headers, renamed = normalize_headers(cut(head), first)
    layout.update(
        first_column=first,
        last_column=last,
        renamed_headers=renamed,
        trailing_empty_rows=spool.total - spool.filled,
        headers=headers,
    )
    if text and spool.inner_empty:
        layout["empty_rows"] = spool.inner_empty
    if text:
        layout["edge_columns"] = max(len(head), spool.width) - width
    raw_headers = normalize_headers(cut(raw_head), first)[0]
    return Region(headers, raw_headers, spool.read(cut), layout, max_rows=max_rows, cells=cells)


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


def merged_ranges(path, limit=200):
    """Rangos combinados por hoja, por búsqueda acotada en el XML (sin cargar estilos)."""
    found = {}
    try:
        with zipfile.ZipFile(path) as archive:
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
    from app.services.text_tables import text_notes

    if not layout:
        return []
    notes = text_notes(layout)
    if layout.get("override"):
        notes.append(f"La tabla empieza en la fila {layout['header_row']}, según tu indicación.")
    elif not layout.get("legacy") and layout.get("header_row", 1) > 1:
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
    if layout.get("empty_rows"):
        count = layout["empty_rows"]
        notes.append(
            "Se omitió 1 fila vacía dentro de la tabla."
            if count == 1
            else f"Se omitieron {count} filas vacías dentro de la tabla."
        )
    if layout.get("trailing_empty_rows"):
        notes.append(f"Se ignoraron {layout['trailing_empty_rows']} filas vacías al final de la tabla.")
    return notes
