"""Formularios XLSForm (Kobo, ODK, SurveyCTO) como texto: variable, enunciado y códigos de respuesta."""

import re

METADATA = set(
    "start end today deviceid subscriberid simserial phonenumber username email audit start-geopoint "
    "background-audio background-geopoint note calculate hidden xml-external csv-external".split()
)
TYPES = {
    "integer": "número entero",
    "decimal": "número",
    "range": "número",
    "text": "texto",
    "date": "fecha",
    "time": "hora",
    "datetime": "fecha y hora",
    "geopoint": "ubicación",
    "geotrace": "ubicación",
    "geoshape": "ubicación",
    "image": "imagen",
    "barcode": "código de barras",
    "acknowledge": "confirmación",
}
SELECT = re.compile(
    r"(?P<kind>select[ _]one|select[ _]multiple|select[ _]all[ _]that[ _]apply|rank)(?P<file>_from_file)?\s+(?:from\s+)?"
    r"(?P<list>.+?)(?P<other>[ _]or[ _](?:specify[ _])?other)?$",
    re.I,
)
CONSENT = re.compile(r"consent|consient|asentimiento|\bassent", re.I)
INTRODUCTION = re.compile(r"consent|consient|confiden|information sheet|hoja (?:informativa|de informaci[oó]n)", re.I)
JOIN = re.compile(
    r"particip|encuesta|entrevista|survey|interview|enqu[eê]te|estudio|study|investigaci[oó]n|research", re.I
)
# Hojas propias de un formulario (XLSForm y SurveyCTO). Cualquier otra hoja del mismo libro son datos.
SHEETS = set(
    "survey choices settings external_choices entities osm cascades help-survey help-choices help-settings".split()
)
# Una lista muy larga (comunidades, centros) va al final: si algo no cabe, que no sean las preguntas.
LONG_LIST = 60


def key(value):
    return re.sub(r"\s+", "_", str(value or "").strip().lower())


def clean(value):
    """Texto en una línea, sin etiquetas HTML ni marcas de formato."""
    text = re.sub(r"</?[a-zA-Z][^>]*>|\*\*|__", "", "" if value is None else str(value))
    return re.sub(r"^#+\s*", "", " ".join(text.split()))


def is_xlsform(columns):
    """`columns`: nombres de las columnas de cada hoja."""
    sheets = {key(name): {key(c) for c in found} for name, found in columns.items()}
    return "choices" in sheets and {"type", "name"} <= sheets.get("survey", set())


def is_form_sheet(name):
    return key(name) in SHEETS


def has_data_sheets(metadata):
    """Si un libro con un formulario trae además otras tablas, también las que no se pudieron leer."""

    def data(entry):
        if is_form_sheet(entry["sheet"]):
            return False
        unread = entry.get("role") == "ilegible" and entry.get("warnings") != ["La hoja está vacía."]
        return bool(entry.get("profile") or unread)

    return any(map(data, metadata.get("sheet_profiles") or []))


def records(rows):
    """Filas de una hoja como diccionarios; los enunciados de todos los idiomas quedan juntos en `label`."""
    rows = iter(rows)
    header = next(([key(v) for v in row] for row in rows if any(v is not None for v in row)), [])
    labels = [i for i, name in enumerate(header) if name == "label" or name.startswith("label:")]
    for row in rows:
        # Solo los enunciados llevan formato: en una variable, «__» es parte del nombre.
        values = [clean(v) if i in labels else " ".join(str("" if v is None else v).split()) for i, v in enumerate(row)]
        record = {name: value for name, value in zip(header, values) if name and value}
        record["label"] = " / ".join(dict.fromkeys(values[i] for i in labels if i < len(values) and values[i]))
        yield record


def consent(record, listed):
    """Consentimiento o presentación de la encuesta, no una pregunta sobre el tema."""
    if any(CONSENT.search(text.replace("_", " ")) for text in (record.get("name", ""), listed)):
        return True
    label = record["label"]
    if len(label) > 250 and INTRODUCTION.search(label):
        return True
    return bool(CONSENT.search(label) and JOIN.search(label))


class Choices:
    """Listas de opciones que se escriben una sola vez, aunque el formulario las repita con otro nombre."""

    def __init__(self, rows):
        self.lists, self.written, self.long = {}, {}, []
        for record in records(rows):
            name, code = record.get("list_name") or record.get("list"), record.get("name") or record.get("value")
            if name and code:
                label = record["label"]
                self.lists.setdefault(name, []).append(f"{code}={label}" if label and label != code else code)

    def describe(self, name):
        options = tuple(self.lists.get(name, ()))
        if not options:
            return "opciones fuera del formulario"
        if options in self.written:
            return f"opciones «{self.written[options]}»"
        self.written[options] = name
        text = " | ".join(options)
        if len(options) > LONG_LIST:
            self.long.append(f"Opciones «{name}»: {text}")
            return f"opciones «{name}», al final"
        return f"opciones «{name}»: {text}"


def form_lines(survey, choices, settings=()):
    """Una línea por pregunta, con los títulos de sección que las agrupan."""
    choices, lines, sections = Choices(choices), [], []
    title = next((r.get("form_title") for r in records(settings) if r.get("form_title")), None)
    lines.append(f"Formulario{f' «{title}»' if title else ''}. Cada línea: variable (tipo de respuesta): enunciado")
    for record in records(survey):
        kind = record.get("type", "")
        plain = key(kind)
        if plain.startswith("begin"):
            sections.append(record["label"])
            continue
        if plain.startswith("end_"):
            if sections:
                sections.pop()
            continue
        name = record.get("name") or record.get("$autoname")
        if not name or not plain or plain in METADATA:
            continue
        select = SELECT.fullmatch(kind)
        if consent(record, select["list"] if select else ""):
            continue
        answer = TYPES.get(plain, kind)
        if select:
            words = key(select["kind"])
            answer = "una opción" if words == "select_one" else "orden" if words == "rank" else "varias opciones"
            answer += "; " + ("opciones en otro archivo" if select["file"] else choices.describe(select["list"]))
            answer += " | other" if select["other"] else ""
        for position, section in enumerate(sections):
            if section:
                lines.append(f"Sección: {section}")
                sections[position] = None
        lines.append(f"{name} ({answer}): {record['label']}".rstrip(": "))
    return lines + choices.long
