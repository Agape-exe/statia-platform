"""Lectura tolerante de CSV, TSV y JSON: codificación, separador, forma de la tabla y notas de lo interpretado.

El original nunca cambia. Todo lo que se interpreta (codificación, separador, filas irregulares, coma decimal,
columnas renombradas, JSON anidado) queda en el `layout` de la tabla y se muestra con `layout_notes`.
"""

import codecs
import csv
import io
import json
import re
from array import array
from collections import Counter

from fastapi import HTTPException

ENCODINGS = {
    "utf-8": "UTF-8",
    "utf-8-sig": "UTF-8",
    "utf-16": "UTF-16",
    "utf-16-le": "UTF-16",
    "utf-16-be": "UTF-16",
    "cp1252": "Windows-1252 (Latin-1)",
    "latin-1": "Latin-1 (ISO-8859-1)",
}
DELIMITERS = {",": "comas", ";": "punto y coma", "\t": "tabuladores", "|": "barras verticales"}
# Bytes que Windows-1252 no define: un archivo que los tiene se lee como Latin-1.
UNDEFINED_CP1252 = re.compile(rb"[\x81\x8d\x8f\x90\x9d]")
NON_TEXT = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
BINARY_SIGNATURES = (b"%PDF-", b"PK\x03\x04", b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"\xd0\xcf\x11\xe0")
BINARY_MESSAGE = "El archivo no parece de texto (contiene datos binarios). Expórtalo de nuevo como CSV o JSON."
COMMA_DECIMAL = re.compile(r"[+-]?\d*,\d+")
DOT_DECIMAL = re.compile(r"[+-]?\d*\.\d+")
# «1,234» puede ser 1.234 o 1234: con solo esa forma la coma es ambigua.
THOUSANDS = re.compile(r"[+-]?\d{1,3},\d{3}")
# Fechas como 03/04/2021: sin un día mayor que 12 no se sabe si van día/mes o mes/día.
SLASH_DATE = re.compile(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{2}|\d{4})")
SAMPLE_CHARS = 65536


class Unreadable(HTTPException):
    """El archivo es legible, pero Statia no sabe interpretarlo como tabla: se guarda y se analiza el original."""

    def __init__(self, message):
        super().__init__(422, message)


class PreviewTooWide(Unreadable):
    message = "Tabla demasiado ancha para la vista previa: se guardó y se analizará desde el original."

    def __init__(self):
        super().__init__(self.message)


def binary(chunk):
    if b"\x00" in chunk:
        raise HTTPException(422, BINARY_MESSAGE)


def text_encoding(path):
    """Codificación de un archivo de texto: BOM, UTF-16 sin BOM, UTF-8 válido o Windows-1252/Latin-1."""
    with open(path, "rb") as source:
        head = source.read(4096)
        if head.startswith(codecs.BOM_UTF8):
            return "utf-8-sig"
        if head.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
            return "utf-16"
        if len(head) >= 4:
            even, odd = head[0::2].count(0), head[1::2].count(0)
            if odd > len(head) // 4 and not even:
                return "utf-16-le"
            if even > len(head) // 4 and not odd:
                return "utf-16-be"
        source.seek(0)
        decoder = codecs.getincrementaldecoder("utf-8")()
        try:
            while chunk := source.read(1 << 20):
                binary(chunk)
                decoder.decode(chunk)
            decoder.decode(b"", final=True)
            return "utf-8"
        except UnicodeDecodeError:
            pass
        source.seek(0)
        encoding = "cp1252"
        while chunk := source.read(1 << 20):
            binary(chunk)
            if UNDEFINED_CP1252.search(chunk):
                encoding = "latin-1"
    return encoding


def validate_delimited_upload(path, extension):
    """Chequeo anterior a Storage, sin construir un perfil ni un derivado."""
    with open(path, "rb") as handle:
        if handle.read(8).startswith(BINARY_SIGNATURES):
            raise HTTPException(422, BINARY_MESSAGE)
    try:
        encoding = text_encoding(path)
        with open(path, encoding=encoding, newline="") as handle:
            while chunk := handle.read(SAMPLE_CHARS):
                if NON_TEXT.search(chunk):
                    raise HTTPException(422, BINARY_MESSAGE)
            handle.seek(0)
            delimiter = "\t" if extension == "tsv" else csv_delimiter(io.StringIO(handle.read(SAMPLE_CHARS)))
            handle.seek(0)
            present = (row for row in csv.reader(handle, delimiter=delimiter) if any(cell.strip() for cell in row))
            if next(present, None) is None or next(present, None) is None:
                raise HTTPException(422, "La tabla no contiene registros.")
    except UnicodeDecodeError:
        raise HTTPException(
            422, "No se pudo leer la codificación. Guarda el archivo como UTF-8 o UTF-8 con BOM."
        ) from None
    except csv.Error:
        # El lector tolerante todavía puede conservar este texto como original sin vista previa.
        pass


def mode_share(sample, delimiter, complete):
    """(ancho más frecuente, proporción de filas con ese ancho) en una muestra del archivo."""
    lines = sample.splitlines(keepends=True)
    if not complete and len(lines) > 1:
        lines = lines[:-1]
    try:
        widths = [len(row) for row in csv.reader(lines, delimiter=delimiter) if any(c.strip() for c in row)]
    except csv.Error:
        return 0, 0.0
    if not widths:
        return 0, 0.0
    width, count = Counter(widths).most_common(1)[0]
    return width, count / len(widths)


def legacy_delimiter(prefix, more):
    """Regla anterior (Sniffer sobre 16 000 caracteres): se conserva cuando ya daba una tabla regular."""
    try:
        return csv.Sniffer().sniff(prefix[:16000], delimiters=",;\t").delimiter
    except csv.Error:
        first = prefix
        while len(first.splitlines()) < 2:
            extra = more()
            if not extra:
                break
            first += extra
        line = first.splitlines()[0] if first else ""
        return ";" if line.count(";") > line.count(",") else ","


def csv_delimiter(handle):
    prefix = handle.read(SAMPLE_CHARS)
    complete = len(prefix) < SAMPLE_CHARS
    legacy = legacy_delimiter(prefix, lambda: handle.read(SAMPLE_CHARS))
    width, share = mode_share(prefix, legacy, complete)
    if width > 1 and share == 1:
        return legacy
    scores = {d: mode_share(prefix, d, complete) for d in DELIMITERS}
    best = max(scores, key=lambda d: (scores[d][0] > 1, round(scores[d][1], 2), scores[d][0], d == legacy))
    return best if scores[best][0] > 1 else legacy


class Scan:
    """Primera pasada: líneas en blanco, ancho de cada fila y forma de los números de cada columna."""

    def __init__(self, rows):
        self.blank, self.widths, self.lasts = 0, array("l"), array("l")
        self.comma, self.dot, self.thousands = Counter(), Counter(), Counter()
        self.dates, self.day_first, self.month_first = Counter(), Counter(), Counter()
        for row in rows:
            if not row:
                # Las líneas en blanco cuentan como filas vacías: se omiten igual que en una hoja de Excel.
                self.blank += 1
                self.widths.append(0)
                self.lasts.append(-1)
                continue
            last = -1
            for position, value in enumerate(row):
                text = value.strip()
                if not text:
                    continue
                last = position
                if "," in text and COMMA_DECIMAL.fullmatch(text):
                    self.comma[position] += 1
                    if THOUSANDS.fullmatch(text):
                        self.thousands[position] += 1
                elif "." in text and DOT_DECIMAL.fullmatch(text):
                    self.dot[position] += 1
                elif len(text) >= 6 and (date := SLASH_DATE.fullmatch(text)):
                    self.dates[position] += 1
                    first, second = int(date[1]), int(date[2])
                    self.day_first[position] += first > 12
                    self.month_first[position] += second > 12
            self.widths.append(len(row))
            self.lasts.append(last)

    @property
    def regular(self):
        return len({width for width in self.widths if width}) <= 1

    def irregular_rows(self, header_index):
        """Filas de datos con menos celdas que el encabezado y con valores más allá de él."""
        if header_index >= len(self.widths):
            return 0, 0
        width = self.widths[header_index]
        rows = range(header_index + 1, len(self.widths))
        short = sum(1 for i in rows if 0 <= self.lasts[i] and self.widths[i] < width)
        long = sum(1 for i in rows if self.lasts[i] >= width)
        return short, long

    def decimal_columns(self):
        """Columnas con coma decimal clara y columnas donde la coma es ambigua (decimal o de miles)."""
        clear, doubtful = [], []
        for position, count in self.comma.items():
            if self.dot[position] or self.thousands[position] == count:
                doubtful.append(position)
            else:
                clear.append(position)
        return sorted(clear), sorted(doubtful)


def date_notes(scan, names):
    """Columnas con fechas día/mes/año: se conservan como texto y se dice qué orden parece tener."""
    found = {}
    for position in sorted(scan.dates):
        if position not in names:
            continue
        day, month = scan.day_first[position], scan.month_first[position]
        found[names[position]] = "day" if day and not month else "month" if month and not day else "ambiguous"
    return found


def csv_reader(path, encoding, delimiter, strict):
    handle = open(path, encoding=encoding, newline="")
    return handle, csv.reader(handle, delimiter=delimiter, strict=strict)


def scan_csv(path, encoding, delimiter):
    """Primera pasada con comillas estrictas; si fallan, se lee de forma permisiva y se avisa."""
    for strict in (True, False):
        handle, rows = csv_reader(path, encoding, delimiter, strict)
        try:
            with handle:
                return Scan(rows), strict
        except csv.Error as exc:
            if "NUL" in str(exc) or "\0" in str(exc):
                raise HTTPException(
                    422, "El archivo no parece un CSV de texto (contiene datos binarios). Expórtalo de nuevo como CSV."
                ) from None
            if not strict:
                raise Unreadable(
                    "Statia no pudo separar las columnas del archivo (hay comillas sin cerrar o celdas enormes)."
                ) from None
    raise AssertionError


class TextRows:
    """Filas de texto con la interfaz de una hoja de openpyxl, para la misma lectura tolerante que Excel."""

    def __init__(self, rows):
        self.rows = rows

    def iter_rows(self, values_only=True):
        return (tuple(row) for row in self.rows)


def decimal_value(text):
    from app.services.derivation import Literal

    plain = text.strip()
    if "," in plain and COMMA_DECIMAL.fullmatch(plain):
        return Literal(text, float(plain.replace(",", ".")))
    return text


# --- JSON -----------------------------------------------------------------------------------------


def literal_text(value):
    """JSON compacto de una lista u objeto anidado; los números conservan su literal."""
    from app.services.derivation import Literal

    if isinstance(value, Literal):
        return value.text
    if isinstance(value, list):
        return "[" + ", ".join(literal_text(v) for v in value) + "]"
    if isinstance(value, dict):
        return (
            "{" + ", ".join(json.dumps(k, ensure_ascii=False) + ": " + literal_text(v) for k, v in value.items()) + "}"
        )
    return json.dumps(value, ensure_ascii=False)


def flatten(record, prefix, output, kept):
    """Objetos anidados como columnas «a.b»; listas como texto JSON en una sola columna."""
    for key, value in record.items():
        name = f"{prefix}{key}"
        if isinstance(value, dict) and value:
            flatten(value, name + ".", output, kept)
        elif isinstance(value, (list, dict)):
            output[name] = literal_text(value) if value else None
            kept.add(name)
        else:
            output[name] = value


def records_flat(records, layout):
    """Registros con los objetos anidados separados en columnas «a.b»."""
    flat, kept = [], set()
    nested = False
    for record in records:
        nested = nested or any(isinstance(v, dict) and v for v in record.values())
        output = {}
        flatten(record, "", output, kept)
        flat.append(output)
    if nested:
        layout["json_nested"] = True
    if kept:
        layout["json_lists"] = sorted(kept)
    return flat


def json_document(text):
    """Objeto JSON o, si son varias líneas con un objeto cada una (JSON Lines), su lista."""
    try:
        return json_load(text), False
    except json.JSONDecodeError as exc:
        if exc.msg != "Extra data":
            raise HTTPException(
                422,
                f"El JSON no es válido (línea {exc.lineno}, columna {exc.colno}). "
                "Ábrelo en un editor, corrige ese punto y vuelve a subirlo.",
            ) from None
    try:
        return [json_load(line) for line in text.splitlines() if line.strip()], True
    except json.JSONDecodeError as exc:
        raise HTTPException(
            422, f"El JSON no es válido (línea {exc.lineno}). Ábrelo en un editor y corrige ese punto."
        ) from None


def json_load(text):
    from app.services.derivation import Literal
    from app.services.profiling import invalid as profile_invalid

    return json.loads(
        text,
        parse_constant=lambda x: profile_invalid("El JSON contiene valores no finitos."),
        parse_int=lambda s: Literal(s, int(s)),
        parse_float=lambda s: Literal(s, float(s)),
    )


def json_records(document, layout):
    """Registros de un JSON: lista de objetos, lista dentro de una clave, objeto de objetos o lista de filas."""
    if isinstance(document, dict):
        lists = {k: v for k, v in document.items() if isinstance(v, list) and v}
        tables = {k: v for k, v in lists.items() if sum(isinstance(i, dict) for i in v) >= len(v) / 2}
        if tables:
            key = max(tables, key=lambda k: len(tables[k]))
            layout["json_key"] = key
            layout["json_other_keys"] = [k for k in document if k != key][:10]
            return tables[key]
        if document and all(isinstance(v, dict) for v in document.values()):
            layout["json_keyed"] = True
            return [{"clave": key, **value} for key, value in document.items()]
        if lists:
            key = max(lists, key=lambda k: len(lists[k]))
            layout["json_key"] = key
            layout["json_other_keys"] = [k for k in document if k != key][:10]
            return lists[key]
        layout["json_single"] = True
        return [document]
    if not isinstance(document, list):
        raise Unreadable("El JSON contiene un solo valor, no una tabla.")
    return document


def json_shape(records, layout):
    """Filas como diccionarios: listas de valores con o sin fila de títulos, o valores sueltos."""
    if records and all(isinstance(r, list) for r in records):
        head = records[0]
        if len(records) > 1 and head and all(isinstance(v, str) for v in head):
            layout["json_rows"] = "header"
            return [dict(zip(map(str, head), row)) | extra(head, row) for row in records[1:]]
        layout["json_rows"] = "plain"
        return [{f"columna_{i + 1}": v for i, v in enumerate(row)} for row in records]
    loose = sum(not isinstance(r, dict) for r in records)
    if loose:
        layout["json_loose"] = loose
    return [r if isinstance(r, dict) else {"valor": r} for r in records]


def extra(head, row):
    return {f"columna_{i + 1}": v for i, v in enumerate(row[len(head) :], len(head))}


# --- Notas ----------------------------------------------------------------------------------------


def text_notes(layout):
    """Notas propias de CSV, TSV y JSON, en español claro."""
    notes = []
    if layout.get("encoding"):
        source = f"texto {ENCODINGS.get(layout['encoding'], layout['encoding'])}"
        notes.append(
            f"Se leyó como {source}"
            + (f", separado por {DELIMITERS[layout['delimiter']]}." if layout.get("delimiter") else ".")
        )
    if layout.get("loose_quotes"):
        notes.append("Algunas comillas no estaban bien cerradas: esas celdas se leyeron tal cual; revísalas.")
    if count := layout.get("short_rows"):
        rows = "1 fila tenía" if count == 1 else f"{count} filas tenían"
        notes.append(f"{rows} menos celdas que el encabezado: se completaron con vacíos.")
    if count := layout.get("long_rows"):
        rows = "1 fila tenía" if count == 1 else f"{count} filas tenían"
        notes.append(f"{rows} más celdas que el encabezado: esos valores están en columnas nuevas.")
    if count := layout.get("edge_columns"):
        columns = "1 columna vacía" if count == 1 else f"{count} columnas vacías"
        notes.append(f"Se ignoraron {columns} en los bordes de la tabla.")
    if layout.get("decimal_comma"):
        names = ", ".join(f"«{n}»" for n in layout["decimal_comma"][:8])
        notes.append(f"Coma decimal en {names}: se usan como números (60,5 = 60.5); Ver datos muestra el original.")
    if layout.get("ambiguous_comma"):
        names = ", ".join(f"«{n}»" for n in layout["ambiguous_comma"][:8])
        notes.append(
            f"En {names} la coma puede ser decimal o de miles (por ejemplo 1,234): esos valores se dejaron como texto."
        )
    for name, order in (layout.get("dates") or {}).items():
        notes.append(
            f"«{name}» tiene fechas como 03/04/2021: "
            + (
                "parecen día/mes/año."
                if order == "day"
                else "parecen mes/día/año."
                if order == "month"
                else "no se puede saber si van día/mes o mes/día."
            )
            + " Se conservan como texto; dime el orden si vas a usarlas como fechas."
        )
    if layout.get("json_key"):
        others = layout.get("json_other_keys") or []
        notes.append(
            f"La tabla es la lista «{layout['json_key']}» del JSON"
            + (f"; no se usaron las claves {', '.join(f'«{k}»' for k in others)}." if others else ".")
        )
    if layout.get("json_keyed"):
        notes.append("El JSON es un objeto de objetos: cada clave es una fila, en la columna «clave».")
    if layout.get("json_single"):
        notes.append("El JSON es un solo objeto: se leyó como una tabla de una fila.")
    if layout.get("json_lines"):
        notes.append("El archivo tiene un objeto JSON por línea (JSON Lines).")
    if layout.get("json_rows") == "header":
        notes.append("El JSON es una lista de filas: la primera se usó como encabezado.")
    elif layout.get("json_rows") == "plain":
        notes.append("El JSON es una lista de filas sin encabezado: las columnas se nombraron columna_1, columna_2…")
    if layout.get("json_loose"):
        notes.append(f"{layout['json_loose']} elementos no eran objetos: están en la columna «valor».")
    if layout.get("json_nested"):
        notes.append("Los objetos anidados se separaron en columnas con nombres como «a.b».")
    if layout.get("json_lists"):
        names = ", ".join(f"«{n}»" for n in layout["json_lists"][:8])
        notes.append(f"{names} contienen listas u objetos: se guardan como texto JSON en una sola columna.")
    return notes
