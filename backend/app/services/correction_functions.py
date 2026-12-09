"""Funciones verificadas de «Corregir dataset»: diagnóstico y correcciones deterministas.

Este archivo se sube tal cual al contenedor de Code Interpreter: solo depende de pandas, numpy y
openpyxl, que se importan dentro de las funciones. La API nunca lo ejecuta con pandas; su verificador
solo usa las utilidades de lectura de CSV. El original se abre en lectura y el resultado es otro archivo.

Cada texto distinto de una columna recibe como máximo una regla (tipo de corrección y valor nuevo), de
modo que las cuentas del diagnóstico y de los cambios salen de la misma clasificación.
"""

import csv
import io
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import traceback
import unicodedata
from collections import Counter
from datetime import date, datetime, time, timedelta

MARKERS = set(
    "na|n/a|n.a.|nan|null|none|<na>|nd|n/d|n.d.|s/d|sin dato|sin datos|missing|#n/a|#n/d|-|--|---|?|.".split("|")
)
CODE_NAME = re.compile(
    r"(?:^|[_\W])(?:id|dni|ruc|c[oó]d(?:igo)?|tel[eé]fono|celular|documento|matr[ií]cula)(?:$|[_\W])", re.I
)
PLAIN = re.compile(r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d{1,2})?")
COMMA = re.compile(r"[+-]?\d+,\d+")
EUROPEAN = re.compile(r"[+-]?\d{1,3}(?:\.\d{3})+,\d+")
# Podría ser un separador de miles o un decimal: se señala y no se cambia.
THOUSANDS = re.compile(r"[+-]?[1-9]\d{0,2}[.,]\d{3}")
DECORATED = re.compile(r"(?:S/\.?|US\$|[$€])?\s*[+-]?\d[\d., ]*\s*[%€]?")
YEAR_FIRST = re.compile(r"(\d{4})([-/.])(\d{1,2})\2(\d{1,2})(?:[T ](\d{1,2}):(\d{2})(?::(\d{2}))?)?")
YEAR_LAST = re.compile(r"(\d{1,2})([-/.])(\d{1,2})\2(\d{4})")
# Letras que no forman una palabra: sin vocales, cuatro consonantes seguidas o un final como el de PUCP.
ACRONYM = re.compile(r"^[^aeiouy]+$|[^aeiouy]{4}|[bcdfgjmpqv][bcdfgjkmpqv]$", re.I)
MAJORITY = 0.8
HEAD_ROWS = 30
NUMERIC_TEXT = re.compile(r"\s*[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][+-]?\d+)?\s*")
CELL_KINDS = ("marcadores", "espacios", "numero_texto", "coma_decimal", "fechas", "fechas_dia_mes", "categorias")
ERROR_CODES = ("#NULL!", "#DIV/0!", "#VALUE!", "#REF!", "#NAME?", "#NUM!", "#N/A")


class Problem(Exception):
    """Motivo que se puede mostrar al usuario."""


class AdjustError(Exception):
    """La función escrita para la indicación libre no se pudo aplicar."""


# --- Lectura ---------------------------------------------------------------------------------------


def csv_format(path):
    """Codificación, separador y fin de línea de un CSV o TSV."""
    with open(path, "rb") as source:
        raw = source.read()
    # Misma detección que el módulo Datos: UTF-16 con o sin BOM, UTF-8 y Windows-1252/Latin-1.
    head = raw[:4096]
    even, odd = head[0::2].count(0), head[1::2].count(0)
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        encoding = "utf-16"
    elif len(head) >= 4 and odd > len(head) // 4 and not even:
        encoding = "utf-16-le"
    elif len(head) >= 4 and even > len(head) // 4 and not odd:
        encoding = "utf-16-be"
    elif b"\0" in raw:
        raise Problem("No se pudo leer la codificación del CSV. Guárdalo como UTF-8 y vuelve a subirlo.")
    else:
        encoding = "utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "utf-8"
    text = ""
    for candidate in (encoding, "cp1252", "latin-1"):
        try:
            text, encoding = raw.decode(candidate), candidate
            break
        except UnicodeDecodeError:
            continue
    tabbed = path.lower().endswith(".tsv")
    sample, best = text[:16000], (0, 0, "\t" if tabbed else ",")
    for delimiter in "\t" if tabbed else ",;\t|":
        rows = [row for row in csv.reader(io.StringIO(sample, newline=""), delimiter=delimiter) if row]
        rows = rows[:-1] if len(text) > len(sample) and len(rows) > 1 else rows
        # Como el módulo Datos: el ancho más frecuente, no el de la primera fila, que puede ser un título.
        width, count = Counter(len(row) for row in rows).most_common(1)[0] if rows else (0, 0)
        if width > 1:
            best = max(best, (round(count / len(rows), 2), width, delimiter))
    return {"encoding": encoding, "delimiter": best[2], "newline": "\r\n" if "\r\n" in sample else "\n"}


def csv_rows(path, form):
    with open(path, encoding=form["encoding"], newline="") as source:
        for row in csv.reader(source, delimiter=form["delimiter"]):
            yield [value or None for value in row]


def blank(value):
    return value is None or (isinstance(value, str) and not value.strip())


def code_text(value):
    return repr(value) if isinstance(value, float) else str(value)


def is_declared(value, missing):
    """Si un código figura entre los valores perdidos que declara un archivo de SPSS o Stata."""
    if not missing or value is None or isinstance(value, bool):
        return False
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = value.strip() if isinstance(value, str) else code_text(value)
    if text in missing.get("values", ()) or (missing.get("extended") and re.fullmatch(r"\.[a-z]", text)):
        return True
    if not isinstance(value, (int, float)):
        return False
    ranges = missing.get("ranges", ())
    return any((low is None or value >= low) and (high is None or value <= high) for low, high in ranges)


def plain_value(value):
    """Valor de Python sin tipos de numpy o pandas; vacío, NaN y NaT son None."""
    if value is None or type(value) is str:
        return value or None
    if type(value) is int:
        return value
    if hasattr(value, "to_pydatetime"):
        value = value.to_pydatetime()
    elif hasattr(value, "item"):
        value = value.item()
    return None if value != value else value


class Source:
    """Un CSV o un libro XLSX, leído con pandas y de hoja en hoja."""

    def __init__(self, path, limits):
        self.path, self.limits = path, limits
        self.csv = not path.lower().endswith(".xlsx")
        self.cells = 0
        if self.csv:
            self.form, self.names = csv_format(path), ["tabla"]
        else:
            import pandas as pd

            self.book = pd.ExcelFile(path, engine="openpyxl")
            self.names = list(self.book.sheet_names)
            if len(self.names) > 30:
                raise Problem("El libro supera las 30 hojas permitidas.")

    def grid(self, name):
        """Todas las celdas de una hoja, sin interpretar, y cuántas tenían un error de Excel por columna."""
        import pandas as pd

        errors = {}
        if self.csv:
            grid = pd.DataFrame(list(csv_rows(self.path, self.form)), dtype=object)
        else:
            grid = pd.read_excel(self.book, sheet_name=name, header=None, dtype=object, na_filter=False)
        grid.columns = range(grid.shape[1])
        rows, columns = grid.shape
        self.cells += rows * columns
        label = "El archivo" if self.csv else f"La hoja «{name}»"
        if rows > self.limits["rows"] + HEAD_ROWS:
            raise Problem(f"{label} supera el máximo de {self.limits['rows']} filas.")
        if columns > self.limits["columns"]:
            raise Problem(f"{label} supera el máximo de {self.limits['columns']} columnas.")
        if self.cells > self.limits["cells"]:
            raise Problem("El archivo tiene más celdas de las permitidas.")
        for column in grid.columns:
            if not self.csv:
                wrong = sum(isinstance(v, float) and v != v for v in grid[column])
                if wrong:
                    errors[column] = wrong
            grid[column] = as_objects([plain_value(v) for v in grid[column]], grid)
        return grid, errors


def as_objects(values, table):
    import pandas as pd

    return pd.Series(values, index=table.index, dtype=object)


def find_header(grid, text=False):
    """Misma regla que el módulo Datos: fila 1 si es válida; si no, la primera que parece un encabezado.

    En un CSV (`text`) todo es texto, así que un número escrito no cuenta como título.
    """
    head = list(grid.head(HEAD_ROWS + 4).itertuples(index=False, name=None))
    filled = [sum(not blank(v) for v in row) for row in head]
    if head:
        names = [str(v).strip() for v in head[0] if not blank(v)]
        if len(names) == len(head[0]) == len(set(names)):
            return 0
    for index, row in enumerate(head[:HEAD_ROWS]):
        texts = [
            v.strip() for v in row if isinstance(v, str) and v.strip() and not (text and NUMERIC_TEXT.fullmatch(v))
        ]
        if filled[index] < 2 or len(texts) / filled[index] < 0.6 or len(set(texts)) < 2:
            continue
        following = next((n for n in filled[index + 1 : index + 4] if n), 0)
        if following >= max(1, filled[index] // 2):
            return index
    return next((i for i, count in enumerate(filled) if count), None)


# --- Clasificación de los valores de una columna ---------------------------------------------------


def group_key(text):
    """Igual para mayúsculas, tildes, espacios y punto final; la ñ se conserva."""
    text = unicodedata.normalize("NFC", " ".join(text.split()).casefold()).replace("ñ", "\0")
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return text.replace("\0", "ñ").strip(" .")


def accents(text):
    """Cantidad de tildes; la ñ no cuenta."""
    text = unicodedata.normalize("NFC", text.casefold()).replace("ñ", "n")
    return sum(unicodedata.combining(c) > 0 for c in unicodedata.normalize("NFD", text))


def is_code(text):
    """Sigla o código de una sola palabra: F, UNI, PUCP, A1. Una palabra corriente, como LIMA, no lo es."""
    if " " in text or accents(text):
        return False
    return len(text) <= 3 or not text.isalpha() or (len(text) <= 5 and bool(ACRONYM.search(text)))


def sentence_case(text):
    """«SAN JUAN» → «San juan»; conserva los códigos que siguen a una palabra: «GRUPO A», «TIPO II», «SEDE B2»."""
    first, *rest = text.split(" ")
    last = len(rest) - 1
    kept = [
        word
        if (i == last and len(word) == 1) or re.fullmatch(r"[IVX]{2,}", word) or re.search(r"\d", word)
        else word.lower()
        for i, word in enumerate(rest)
    ]
    return " ".join([first[:1].upper() + first[1:].lower(), *kept])


def best_form(forms):
    """La forma mejor escrita de una categoría (inicial mayúscula y tildes); la frecuencia solo desempata."""
    if len(forms) == 1:
        return next(iter(forms))
    plain = Counter()
    for text, count in forms.items():
        plain[unicodedata.normalize("NFC", text)] += count

    def best(texts):
        return max(texts, key=lambda t: (accents(t), not t.endswith("."), plain[t], t), default=None)

    upper = [t for t in plain if t.isupper()]
    title = [t for t in plain if t[:1].isupper() and not t.isupper()]
    if upper and all(is_code(t.strip(" .")) for t in plain):
        return max([*upper, *title], key=lambda t: (plain[t], t.isupper(), t))
    # Sin mayúsculas, o todo en mayúsculas, se respeta el estilo de la columna.
    mixed = upper and len(upper) < len(plain)
    chosen = best(title) or (sentence_case(best(upper)) if mixed else best(plain))
    # La tilde puede estar solo en otra forma: «Peru» y «PERÚ» dan «Perú».
    accented = best(plain).strip(" .")
    if any(not t.endswith(".") for t in plain):
        chosen = chosen.strip(" .")
    if accents(accented) > accents(chosen) and len(accented) == len(chosen):
        pairs = zip(chosen, accented)
        chosen = "".join((a.upper() if c.isupper() else a.lower()) if accents(a) else c for c, a in pairs)
    return chosen


def to_number(text):
    return int(text) if re.fullmatch(r"[+-]?\d+", text) else float(text)


def number_like(text):
    return any(pattern.fullmatch(text) for pattern in (PLAIN, COMMA, EUROPEAN))


def date_like(text):
    return bool(YEAR_FIRST.fullmatch(text) or YEAR_LAST.fullmatch(text))


def parse_date(text, day_first):
    """datetime de un texto con forma de fecha, o None si la fecha no existe."""
    try:
        if match := YEAR_FIRST.fullmatch(text):
            year, _, month, day, *clock = match.groups()
            return datetime(int(year), int(month), int(day), *(int(part or 0) for part in clock))
        first, _, second, year = YEAR_LAST.fullmatch(text).groups()
        day, month = (first, second) if day_first else (second, first)
        return datetime(int(year), int(month), int(day))
    except ValueError:
        return None


class Column:
    def __init__(self, values, name, is_csv, declared=None):
        self.name, self.csv, self.declared = name, is_csv, declared
        # Los perdidos declarados de SPSS o Stata conservan su código y cuentan como ausentes.
        present = [v for v in values if v is not None and not is_declared(v, declared)]
        self.texts = Counter(v for v in present if type(v) is str)
        others = [v for v in present if type(v) is not str]
        self.rules, self.notes, self.categories = {}, [], []
        # Textos de cada aviso y límites de los valores extremos: sirven para contar lo que sigue igual al final.
        self.noted, self.extreme, self.usual = {}, set(), None
        for text in self.texts:
            if blank(text) or text.strip().casefold() in MARKERS:
                self.rules[text] = ("marcadores", None)
        self.missing = len(values) - len(present) + self.count(self.rules)
        self.values = {text: count for text, count in self.texts.items() if text not in self.rules}
        self.numbers = [v for v in others if isinstance(v, (int, float)) and not isinstance(v, bool)]
        self.dates = sum(isinstance(v, date) for v in others)
        self.total = sum(self.values.values()) + len(others)
        self.classify()

    def count(self, texts):
        return sum(self.texts[text] for text in texts)

    def note(self, kind, texts):
        texts = list(texts)
        if texts:
            examples = [text.strip()[:60] for text in texts[:3]]
            self.notes.append({"kind": kind, "column": self.name, "count": self.count(texts), "examples": examples})
            self.noted[kind] = {text.strip() for text in texts}

    def classify(self):
        dated = {t: None for t in self.values if date_like(t.strip())}
        numeric = {t: None for t in self.values if t not in dated and number_like(t.strip())}
        dates, numbers = self.count(dated) + self.dates, self.count(numeric) + len(self.numbers)
        code = bool(CODE_NAME.search(self.name)) or any(re.fullmatch(r"0\d+|\d{16,}", t.strip()) for t in numeric)
        if not self.total:
            self.type = "vacía"
        elif dates >= MAJORITY * self.total:
            self.type = "fecha"
            self.classify_dates(dated)
        elif numbers >= MAJORITY * self.total:
            self.type = "código" if code else "numérica"
            if not code:
                self.classify_numbers(numeric)
        else:
            self.type = "texto"
            if max(numbers, dates) >= (1 - MAJORITY) * self.total and not code:
                self.note("tipos_mezclados", [t for t in self.values if t not in numeric and t not in dated])
            else:
                self.classify_categories()
        for text in self.values:
            if text not in self.rules and text != text.strip():
                self.rules[text] = ("espacios", text.strip())

    def classify_dates(self, dated):
        parts = [match.groups() for t in dated if (match := YEAR_LAST.fullmatch(t.strip()))]
        day_first = any(int(p[0]) > 12 for p in parts)
        month_first = any(int(p[2]) > 12 for p in parts)
        unclear = bool(parts) and day_first == month_first
        invalid = []
        for text in dated:
            clean = text.strip()
            if unclear and YEAR_LAST.fullmatch(clean):
                # Sin ninguna pista se ofrece leerlas como día/mes/año; con pistas opuestas solo se avisa.
                value = None if day_first else parse_date(clean, True)
                if value:
                    self.rules[text] = ("fechas_dia_mes", value.date().isoformat() if self.csv else value)
                continue
            value = parse_date(clean, day_first)
            if value is None:
                invalid.append(text)
            elif not self.csv:
                self.rules[text] = ("fechas", value)
            elif ":" not in clean and value.date().isoformat() != clean:
                self.rules[text] = ("fechas", value.date().isoformat())
        if unclear:
            self.note("fechas_ambiguas", [t for t in dated if YEAR_LAST.fullmatch(t.strip()) and t not in self.rules])
        self.note("fechas_invalidas", invalid)
        self.note("tipos_mezclados", [t for t in self.values if t not in dated])

    def classify_numbers(self, numeric):
        clean = {text: text.strip() for text in numeric}
        commas = {t for t in numeric if COMMA.fullmatch(clean[t])}
        european = {t for t in numeric if EUROPEAN.fullmatch(clean[t])}
        dotted = {t for t in numeric if "." in clean[t]} - european
        unclear = set()
        if commas and not european and all(THOUSANDS.fullmatch(clean[t]) for t in commas):
            unclear |= commas
        if european and dotted:
            unclear |= european | dotted
        elif commas or european:
            unclear |= {t for t in dotted if THOUSANDS.fullmatch(clean[t])}
        valid = list(self.numbers)
        for text, value in clean.items():
            if text in unclear:
                continue
            if "," in value:
                value = value.replace(".", "").replace(",", ".")
                self.rules[text] = ("coma_decimal", value if self.csv else to_number(value))
            elif not self.csv:
                self.rules[text] = ("numero_texto", to_number(value))
            valid += [float(value)] * self.texts[text]
            clean[text] = value
        rest = [t for t in self.values if t not in clean]
        unclear |= {t for t in rest if DECORATED.fullmatch(t.strip())}
        self.note("numeros_ambiguos", [t for t in self.values if t in unclear])
        self.note("tipos_mezclados", [t for t in rest if t not in unclear])
        self.note_extremes(valid)
        if self.usual:
            far = {t: v for t, v in clean.items() if t not in unclear and self.is_extreme(float(v))}
            self.extreme = {*far, *far.values()}

    def note_extremes(self, valid):
        import numpy as np

        valid = np.array([v for v in valid if math.isfinite(v)], dtype=float)
        if len(valid) < 8:
            return
        low, high = np.percentile(valid, [25, 75])
        usual = low - 3 * (high - low), high + 3 * (high - low)
        far = valid[(valid < usual[0]) | (valid > usual[1])]
        if high > low and len(far):
            examples = [f"{v:g}" for v in sorted(set(far.tolist()), key=lambda v: -abs(v - low))[:3]]
            self.notes.append({"kind": "valores_raros", "column": self.name, "count": len(far), "examples": examples})
            self.usual = usual

    def is_extreme(self, value):
        return not self.usual[0] <= value <= self.usual[1]

    def pending(self, values, merges):
        """Lo que sigue igual en la columna ya corregida: celdas por corrección o aviso."""
        found, merged = Counter(), {}
        for merge in merges:
            merged.update({group_key(value): merge["to"] for value in merge["from"]})
        for value, count in Counter(v for v in values if v is not None).items():
            if isinstance(value, str):
                if value in self.rules:
                    found[self.rules[value][0]] += count
                if merged and merged.get(group_key(value), value) != value:
                    found["variantes"] += count
                for kind, texts in self.noted.items():
                    if value.strip() in texts:
                        found[kind] += count
                found["valores_raros"] += count * (value in self.extreme)
            elif self.usual and isinstance(value, (int, float)) and not isinstance(value, bool):
                found["valores_raros"] += count * (self.is_extreme(value) and not is_declared(value, self.declared))
        return found

    def classify_categories(self):
        groups = {}
        for text, count in self.values.items():
            groups.setdefault(group_key(text), Counter())[" ".join(text.split())] += count
        if not groups or len(groups) > 50 or sum(self.values.values()) < 2 * len(groups):
            return
        self.type = "categórica"
        chosen = {key: best_form(forms) for key, forms in groups.items()}
        self.categories = sorted(
            ([chosen[key], sum(forms.values())] for key, forms in groups.items()), key=lambda c: (-c[1], c[0])
        )
        if any(len(forms) > 1 for forms in groups.values()):
            for text in self.values:
                if text != chosen[group_key(text)]:
                    self.rules[text] = ("categorias", chosen[group_key(text)])


# --- Diagnóstico de una hoja -----------------------------------------------------------------------


class Sheet:
    """Problemas de una hoja. Las posiciones de filas y columnas son las de la cuadrícula, desde 0."""

    def __init__(self, index, name, grid, errors, is_csv, declared=None, context=False):
        self.index, self.name, self.grid = index, name, grid
        self.header = find_header(grid, is_csv)
        self.tabular = self.header is not None and len(grid) > self.header + 1 and (is_csv or grid.shape[1] > 1)
        self.tabular = self.tabular and not context
        self.columns, self.renamed, self.removable, self.notes = {}, [], {}, []
        if not self.tabular:
            return
        self.data = grid.iloc[self.header + 1 :]
        rest = grid.drop(index=self.header)
        # Una columna con errores de Excel no está vacía: puede tener datos recuperables.
        empty = {c for c in grid.columns if c not in errors and all(blank(v) for v in rest[c])}
        if len(empty) == grid.shape[1]:
            self.tabular = False
            return
        titles = {c: "" if blank(v) else str(v).strip() for c, v in grid.iloc[self.header].items()}
        self.removable = {
            "columnas_vacias": [c for c in titles if c in empty and not titles[c]],
            "columnas_sin_datos": [c for c in titles if c in empty and titles[c]],
        }
        self.name_columns(titles, empty)
        for column in grid.columns:
            if column not in empty:
                missing = (declared or {}).get(self.labels[column])
                self.columns[column] = Column(self.data[column], self.labels[column], is_csv, missing)
        for column, count in errors.items():
            self.notes.append({"kind": "errores_excel", "column": self.labels[column], "count": count, "examples": []})
        self.find_rows()

    def name_columns(self, titles, empty):
        self.labels, used, taken = {}, set(), set(titles.values())
        for column, title in titles.items():
            # Mismos nombres automáticos que el módulo Datos, también para los títulos de más de 240 caracteres.
            base = label = (title[:236].rstrip() + " (…)" if len(title) > 240 else title) or f"columna_{column + 1}"
            copy = 2
            while label in used or (label != title and label in taken):
                label, copy = f"{base} ({copy})", copy + 1
            used.add(label)
            self.labels[column] = label
            before = self.grid.at[self.header, column]
            if column not in empty and (label != title or (isinstance(before, str) and before != title)):
                self.renamed.append({"position": column, "before": before, "after": label})

    def find_rows(self):
        data = self.data[list(self.columns)]
        vacant = data.map(blank).all(axis=1)
        self.empty_rows = [int(i) for i in data.index[vacant]]
        filled = data[~vacant].copy()
        self.rows = len(filled)
        self.repeated_rows, self.identified = [], False
        if len(self.columns) < 2:
            return
        for column in filled:
            if any(isinstance(v, bool) for v in filled[column]):
                # Para pandas, verdadero y 1 son el mismo valor.
                filled[column] = filled[column].map(lambda v: f"\0{v}" if isinstance(v, bool) else v)
        self.repeated_rows = [int(i) for i in filled.index[filled.duplicated()]]
        # Sin un identificador, dos filas iguales pueden ser dos respuestas reales.
        unique = filled.drop(index=self.repeated_rows)
        self.identified = any(
            CODE_NAME.search(self.labels[c]) and unique[c].nunique() >= 0.9 * len(unique) for c in filled
        )

    def corrections(self):
        found = []

        def add(kind, unit, columns, count=None, recommended=True):
            count = sum(c["count"] for c in columns) if count is None else count
            if count:
                found.append(
                    {
                        "id": f"h{self.index}.{kind}",
                        "kind": kind,
                        "unit": unit,
                        "count": count,
                        "columns": columns,
                        "recommended": recommended,
                    }
                )

        for kind in CELL_KINDS:
            columns = []
            for column in self.columns.values():
                texts = [t for t, rule in column.rules.items() if rule[0] == kind]
                if texts:
                    texts.sort(key=lambda t: (-column.texts[t], t))
                    examples = [[t[:60], shown(column.rules[t][1])] for t in texts[:4]]
                    columns.append({"name": column.name, "count": column.count(texts), "examples": examples})
            add(kind, "celdas", columns, recommended=kind != "fechas_dia_mes")
        renamed = [
            {"name": r["after"], "count": 1, "examples": [[shown(r["before"]), r["after"]]]} for r in self.renamed
        ]
        add("encabezados", "encabezados", renamed)
        add("filas_vacias", "filas", [], len(self.empty_rows))
        add("filas_repetidas", "filas", [], len(self.repeated_rows), self.identified)
        for kind, positions in self.removable.items():
            names = [{"name": self.labels[p], "count": 1, "examples": []} for p in positions]
            add(kind, "columnas", names, recommended=kind == "columnas_vacias")
        return found

    def describe(self):
        result = {"index": self.index, "sheet": self.name, "tabular": self.tabular}
        if not self.tabular:
            empty = {key: [] for key in ("names", "corrections", "notes", "missing", "categories")}
            return {**result, "rows": 0, "columns": 0, **empty}
        # Los vacíos se cuentan sin las filas vacías completas.
        vacant = len(self.empty_rows)
        return {
            **result,
            "rows": self.rows,
            "columns": self.grid.shape[1],
            "header_row": self.header + 1,
            "names": [[c.name, c.type] for c in self.columns.values()],
            "corrections": self.corrections(),
            "notes": self.notes + [note for column in self.columns.values() for note in column.notes],
            "missing": [
                {"column": c.name, "type": c.type, "count": c.missing - vacant}
                for c in self.columns.values()
                if c.missing > vacant
            ],
            "categories": [
                {"position": p, "column": c.name, "values": c.categories}
                for p, c in self.columns.items()
                if c.categories
            ],
        }


def shown(value):
    if isinstance(value, datetime):
        return value.date().isoformat() if value.time() == time() else value.isoformat(" ")
    return "" if value is None else str(value)[:60]


def read_sheet(source, index, name, order):
    """`labels_sheet` es la hoja «Etiquetas» de un archivo convertido: acompaña a los datos y no se corrige."""
    grid, errors = source.grid(name)
    if order.get("labels_sheet") == name:
        return Sheet(index, name, grid, errors, source.csv, context=True)
    return Sheet(index, name, grid, errors, source.csv, order.get("declared"))


def diagnose(path, limits, order=None):
    source = Source(path, limits)
    sheets = []
    for index, name in enumerate(source.names):
        sheets.append(read_sheet(source, index, name, order or {}).describe())
    if not any(sheet["tabular"] for sheet in sheets):
        raise Problem("No se encontró una tabla con encabezado y datos en el archivo.")
    return {
        "file_type": "csv" if source.csv else "xlsx",
        "recoded": source.csv and not source.form["encoding"].startswith("utf-8"),
        "sheets": sheets,
    }


# --- Corrección ------------------------------------------------------------------------------------


def same(a, b):
    """Igualdad de celdas: 5 y 5.0 son iguales; «5» y 5, o verdadero y 1, no."""
    if isinstance(a, (bool, str)) or isinstance(b, (bool, str)):
        return type(a) is type(b) and a == b
    return a == b


def correct_sheet(sheet, selected, omit, merges, adjust, is_csv):
    """Cuadrícula corregida y detalle de los cambios de una hoja."""
    import pandas as pd

    changes = {"index": sheet.index, "sheet": sheet.name, "header_row": sheet.header, "removed_rows": {}}
    changes.update(removed_columns=[], renamed=[], columns=[], pending=[])
    if not sheet.tabular:
        return sheet.grid, changes

    def active(kind, name=None):
        key = f"h{sheet.index}.{kind}"
        return key in selected and (key, None) not in omit and (key, name) not in omit

    rows = {"filas_vacias": sheet.empty_rows, "filas_repetidas": sheet.repeated_rows}
    changes["removed_rows"] = {kind: found for kind, found in rows.items() if found and active(kind)}
    for kind, positions in sheet.removable.items():
        changes["removed_columns"] += [
            {"position": p, "name": sheet.labels[p], "kind": kind} for p in positions if active(kind, sheet.labels[p])
        ]
    gone = {c["position"] for c in changes["removed_columns"]}
    original = sheet.data.drop(index=[i for found in changes["removed_rows"].values() for i in found])
    original = original[[c for c in original.columns if c not in gone]]
    table, applied = original.copy(), {}
    for position, column in sheet.columns.items():
        rules = {t: rule for t, rule in column.rules.items() if active(rule[0], column.name)}
        for merge in merges:
            if merge["position"] == position and active("variantes", column.name):
                keys = {group_key(value) for value in [*merge["from"], merge["to"]]}
                rules.update({t: ("variantes", merge["to"]) for t in column.values if group_key(t) in keys})
        rules = {t: rule for t, rule in rules.items() if rule[1] != t}
        if rules and position in table:
            values = [rules[v][1] if type(v) is str and v in rules else v for v in original[position]]
            table[position] = as_objects(values, table)
            applied[position] = rules
    ruled = table
    if adjust:
        table = apply_adjust(adjust, sheet, ruled, changes, is_csv)
    for position in table.columns:
        # Cada celda distinta del original se atribuye una sola vez, a la última acción que la cambió.
        actions = Counter()
        rules = applied.get(position, {})
        if rules or table is not ruled:
            columns = (original[position].loc[table.index], ruled[position].loc[table.index], table[position])
            for old, middle, new in zip(*columns):
                if not same(old, new):
                    actions["indicacion" if not same(middle, new) else rules[old][0]] += 1
        if actions:
            changes["columns"].append(
                {
                    "position": int(position),
                    "name": sheet.labels[position],
                    "total": sum(actions.values()),
                    "actions": dict(actions),
                }
            )
    top = sheet.grid.iloc[: sheet.header + 1][list(table.columns)].copy()
    for item in sheet.renamed:
        if item["position"] in table.columns and active("encabezados", item["after"]):
            top.at[sheet.header, item["position"]] = item["after"]
            changes["renamed"].append({**item, "before": shown(item["before"])})
    changes["pending"] = pending_changes(sheet, table, changes, merges)
    return pd.concat([top, table]), changes


def pending_changes(sheet, table, changes, merges):
    """Correcciones sin aplicar y avisos que siguen en la tabla final."""
    found = []

    def add(kind, count, column=None):
        if count:
            found.append({"kind": kind, "column": column, "count": int(count)})

    kept, renamed = set(table.index), {item["position"] for item in changes["renamed"]}
    vacant = sum(i in kept for i in sheet.empty_rows)
    add("filas_vacias", vacant)
    add("filas_repetidas", sum(i in kept for i in sheet.repeated_rows))
    for kind, positions in sheet.removable.items():
        for position in positions:
            add(kind, position in table.columns, sheet.labels[position])
    for item in sheet.renamed:
        add("encabezados", item["position"] in table.columns and item["position"] not in renamed, item["after"])
    for note in sheet.notes:
        # La columna pudo quitarse por la indicación libre.
        if any(sheet.labels[p] == note["column"] for p in table.columns):
            add(note["kind"], note["count"], note["column"])
    for position, column in sheet.columns.items():
        if position in table.columns:
            values = list(table[position])
            for kind, count in column.pending(values, [m for m in merges if m["position"] == position]).items():
                add(kind, count, column.name)
            absent = sum(
                blank(v) or (type(v) is str and v.strip().casefold() in MARKERS) or is_declared(v, column.declared)
                for v in values
            )
            add("ausentes", max(0, absent - vacant), column.name)
    return found


def apply_adjust(adjust, sheet, table, changes, is_csv):
    """Aplica la función de la indicación libre y anota las filas y columnas que quitó."""
    positions = {sheet.labels[p]: p for p in table.columns}
    given = table.rename(columns=sheet.labels)
    given.index = given.index + 1
    result = adjust(sheet.name, given.copy())
    if result is None:
        return table
    labels, index = list(getattr(result, "columns", [])), list(getattr(result, "index", []))
    kept_labels, kept_index = set(labels), set(index)
    if labels != [c for c in given.columns if c in kept_labels] or index != [i for i in given.index if i in kept_index]:
        raise AdjustError(
            "ajustar() debe devolver la misma tabla: se pueden cambiar celdas y quitar filas o columnas, pero no "
            "añadir, renombrar ni reordenar, y el índice debe conservarse."
        )
    if not labels or not index:
        raise AdjustError("ajustar() no puede dejar la tabla vacía.")
    removed = [int(i) - 1 for i in given.index if i not in kept_index]
    if removed:
        changes["removed_rows"]["indicacion"] = removed
    changes["removed_columns"] += [
        {"position": int(p), "name": label, "kind": "indicacion"}
        for label, p in positions.items()
        if label not in kept_labels
    ]
    final = table.loc[[i - 1 for i in index], [positions[label] for label in labels]].copy()
    for label in labels:
        pairs = zip(list(final[positions[label]]), result[label])
        final[positions[label]] = as_objects([adjusted_value(old, new, is_csv) for old, new in pairs], final)
    return final


def adjusted_value(old, new, is_csv):
    new = plain_value(new)
    if new is None or isinstance(new, str):
        return new
    if not isinstance(new, (bool, int, float, date, time, timedelta)):
        raise AdjustError("ajustar() dejó en una celda un valor que no es texto, número ni fecha.")
    if not is_csv:
        return new
    if isinstance(new, (int, float)) and not isinstance(new, bool):
        # Convertir una columna a número no debe reescribir los textos que ya valían lo mismo.
        if isinstance(old, str) and PLAIN.fullmatch(old.strip()) and float(old) == new:
            return old
        return str(int(new)) if math.isfinite(new) and new == int(new) else repr(new)
    return shown(new)


class Writer:
    """Archivo nuevo en el mismo formato; el XLSX se escribe en streaming."""

    def __init__(self, source, output):
        self.source, self.output = source, output
        if not source.csv:
            from openpyxl import Workbook

            self.book = Workbook(write_only=True)

    def add(self, name, grid):
        rows = grid.itertuples(index=False, name=None)
        if self.source.csv:
            form = self.source.form
            encoding = "utf-8" if form["encoding"] == "utf-8" else "utf-8-sig"
            with open(self.output, "w", encoding=encoding, newline="") as target:
                csv.writer(target, delimiter=form["delimiter"], lineterminator=form["newline"]).writerows(rows)
            return
        from openpyxl.cell import WriteOnlyCell

        tab = self.book.create_sheet(name)
        tab.sheet_state = self.source.book.book[name].sheet_state

        def cell(value):
            # Un texto que parece fórmula o error se guarda como texto.
            if type(value) is str and (value.startswith("=") or value in ERROR_CODES):
                value = WriteOnlyCell(tab, value)
                value.data_type = "s"
            return value

        for row in rows:
            tab.append([cell(value) for value in row])

    def close(self):
        if not self.source.csv:
            self.book.save(self.output)


def correct(path, output, order, adjust=None):
    """Escribe el archivo corregido en `output` y devuelve los cambios. `path` nunca se modifica."""
    source = Source(path, order["limits"])
    writer = Writer(source, output)
    selected = set(order["selected"])
    omit = {(item[0], item[1]) for item in order.get("omit") or []}
    sheets = []
    for index, name in enumerate(source.names):
        sheet = read_sheet(source, index, name, order)
        merges = [m for m in order.get("merges") or [] if m["sheet"] == index]
        grid, changes = correct_sheet(sheet, selected, omit, merges, adjust, source.csv)
        writer.add(name, grid)
        sheets.append(changes)
    writer.close()
    return {"sheets": sheets}


# --- Entrada desde Code Interpreter ----------------------------------------------------------------


def brief(diagnosis, limit=14000):
    """Resumen del diagnóstico para el modelo, acotado en tamaño."""
    text = ""
    for columns, notes, categories in ((8, 15, 12), (3, 6, 5), (1, 2, 0)):
        sheets = [
            {
                "hoja": s["sheet"],
                "indice": s["index"],
                "filas": s["rows"],
                "correcciones": [
                    {"id": c["id"], "cantidad": c["count"], "unidad": c["unit"], "columnas": c["columns"][:columns]}
                    for c in s["corrections"]
                ],
                "avisos": s["notes"][:notes],
                "vacios": s["missing"][:notes],
                "categorias": [
                    {
                        "posicion": c["position"],
                        "columna": c["column"],
                        "valores": [v[0][:60] for v in c["values"][:25]],
                    }
                    for c in s["categories"][:categories]
                ],
            }
            for s in diagnosis["sheets"]
            if s["tabular"]
        ]
        text = json.dumps(sheets, ensure_ascii=False)
        if len(text) <= limit:
            break
    return text[:limit]


def compile_adjust(code):
    """Función `ajustar(hoja, tabla)` escrita para la indicación libre, con sus errores registrados."""
    import numpy as np
    import pandas as pd

    scope = {"pd": pd, "np": np}

    def guarded(function, *args):
        try:
            return function(*args)
        except MemoryError:
            raise
        except Exception:
            raise AdjustError(traceback.format_exc(limit=-2)) from None

    guarded(exec, code, scope)
    if not callable(scope.get("ajustar")):
        raise AdjustError("Falta la función ajustar(hoja, tabla).")
    return lambda name, table: guarded(scope["ajustar"], name, table)


def work(job):
    """Trabajo del proceso hijo: escribe siempre un JSON, también cuando falla."""
    try:
        if job["action"] == "diagnosticar":
            result = diagnose(job["source"], job["limits"], job)
            print(brief(result))
        else:
            adjust = compile_adjust(job["adjust"]) if job.get("adjust") else None
            result = correct(job["source"], job["output"], job, adjust)
            result["adjusted"] = adjust is not None
            print("Correcciones aplicadas.")
    except Problem as exc:
        result = {"error": "invalid", "message": str(exc)}
    except AdjustError as exc:
        result = {"error": "adjust", "message": str(exc)[-1500:]}
    except MemoryError:
        result = {"error": "memory"}
    except Exception:
        result = {"error": "internal", "message": traceback.format_exc()[-1500:]}
    if "error" in result:
        print("ERROR", json.dumps(result, ensure_ascii=False))
    partial = job["result"] + ".tmp"
    with open(partial, "w", encoding="utf-8") as target:
        json.dump(result, target, ensure_ascii=False)
    os.replace(partial, job["result"])


def ejecutar(order_path, ajuste=None, omitir=None):
    """Única función que llama el modelo. Trabaja en otro proceso para registrar también la falta de memoria."""
    with open(order_path, encoding="utf-8") as source:
        job = {**json.load(source), "adjust": ajuste, "omit": [list(item) for item in omitir or []]}
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "trabajo.json")
        with open(path, "w", encoding="utf-8") as target:
            json.dump(job, target, ensure_ascii=False)
        done = subprocess.run(
            [sys.executable, "-X", "utf8", __file__, path], capture_output=True, text=True, encoding="utf-8"
        )
    if done.returncode:
        # El sistema mata el proceso (código -9) cuando se agota la memoria del contenedor.
        kind = "memory" if done.returncode in (-9, 137) else "internal"
        with open(job["result"], "w", encoding="utf-8") as target:
            json.dump({"error": kind, "message": done.stderr[-1500:]}, target, ensure_ascii=False)
        print("ERROR", kind, done.stderr[-1500:])
    print(done.stdout)


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as handle:
        work(json.load(handle))
