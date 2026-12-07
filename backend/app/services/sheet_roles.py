"""Rol de cada hoja: datos, auxiliar o ilegible, con un motivo legible.

Heurística determinista: nombre de la hoja, forma de la tabla y, para diccionarios, cuántos
nombres de columna de otras hojas aparecen en su primera columna. Las hojas auxiliares no
se analizan; solo aportan contexto. El usuario puede elegir cualquier hoja igualmente.
"""

import re
import unicodedata

AUX_NAMES = [
    (
        "diccionario",
        r"diccionario|dictionary|codebook|libro de codigos|code ?book|variables|glosario|glossary|definiciones",
    ),
    ("leyenda", r"leyenda|legend|codigos|codes"),
    (
        "instrucciones",
        r"instrucciones|instructions|readme|leeme|ayuda|help|como usar|portada|cover|indice|index|contenido|contents",
    ),
    ("notas", r"notas?|notes?|comentarios|observaciones generales|fuentes?|sources?|acerca|about"),
    ("resumen", r"resumen|summary|totales|dashboard|tablero|pivot|tabla dinamica|graficos?|charts?"),
    ("metadatos", r"metadata|metadatos|meta|info|informacion|ficha tecnica|descripcion"),
]
DICTIONARY_HEADERS = re.compile(
    r"^(?:variable|variables|campo|field|columna|column|nombre|name|descripcion|description|definicion|definition"
    r"|significado|meaning|etiqueta|label|unidad|unidades|unit|units|valores|values|codigo|code|tipo|type)$"
)
ROLE_LABELS = {"datos": "Hoja de datos", "auxiliar": "Hoja auxiliar", "ilegible": "Hoja ilegible"}


def plain(text):
    text = unicodedata.normalize("NFD", str(text).casefold())
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in text if not unicodedata.combining(c))).strip()


def aux_kind_by_name(name):
    text = plain(name)
    for kind, pattern in AUX_NAMES:
        if re.search(rf"\b(?:{pattern})\b", text):
            return kind
    return None


def first_column_terms(headers, records, limit=300):
    """Textos de la primera columna de una hoja pequeña (solo para contarlos, no se guardan)."""
    if not headers or len(records) > limit:
        return set()
    return {plain(r[0]) for r in records if r and isinstance(r[0], str) and r[0].strip()}


def classify(entry, terms=None, other_columns=None, textual=False):
    """Asigna role, role_reason y aux_kind a una entrada de `sheet_profiles`.

    `textual` indica que la hoja sin tabla legible contiene texto (una cita, instrucciones):
    se trata como auxiliar. `ilegible` queda para fallos reales de lectura o límites.
    """
    name = entry["sheet"]
    profile = entry.get("profile")
    kind = aux_kind_by_name(name)
    dictionary_hits = 0
    if terms and other_columns:
        dictionary_hits = len(terms & {plain(c) for c in other_columns})
    if profile:
        headers = [plain(c["name"]) for c in profile["columns"]]
        dictionary_headers = sum(bool(DICTIONARY_HEADERS.match(h)) for h in headers)
        text_columns = sum(c["physical_type"] in ("text", "empty") for c in profile["columns"])
        if dictionary_hits >= 2 or (dictionary_headers >= 2 and profile["row_count"] <= 300):
            return dict(
                role="auxiliar",
                aux_kind="diccionario",
                role_reason=(
                    f"Su primera columna nombra {dictionary_hits} columnas de otras hojas: parece un diccionario de variables."
                    if dictionary_hits >= 2
                    else "Sus encabezados describen variables (nombre, descripción, unidad): parece un diccionario."
                ),
            )
        if kind and profile["row_count"] <= 300 and text_columns >= max(1, len(headers) // 2):
            return dict(
                role="auxiliar",
                aux_kind=kind,
                role_reason=f"El nombre «{name}» y su contenido mayoritariamente textual indican una hoja de {kind}.",
            )
        if profile["column_count"] == 1 and text_columns == 1 and profile["row_count"] <= 50:
            return dict(
                role="auxiliar",
                aux_kind=kind or "notas",
                role_reason="Tiene una sola columna de texto y pocas filas: parece una hoja de notas o instrucciones.",
            )
        if profile["row_count"] < 2:
            return dict(
                role="auxiliar",
                aux_kind=kind or "notas",
                role_reason="Tiene menos de dos registros: no se considera una tabla de datos para analizar.",
            )
        return dict(
            role="datos",
            aux_kind=None,
            role_reason=f"Tabla de {profile['row_count']} registros y {profile['column_count']} columnas.",
        )
    if kind:
        return dict(
            role="auxiliar",
            aux_kind=kind,
            role_reason=f"El nombre «{name}» indica una hoja de {kind} y no contiene una tabla de datos legible.",
        )
    if textual:
        return dict(
            role="auxiliar",
            aux_kind="notas",
            role_reason="Contiene texto (por ejemplo una cita o instrucciones) pero no una tabla de datos: "
            "se usa solo como contexto.",
        )
    reason = " ".join(entry.get("warnings", [])) or "No se encontró una tabla legible."
    return dict(role="ilegible", aux_kind=None, role_reason=reason)


def roles_for(metadata):
    """Roles de libros perfilados antes de esta versión, calculados de forma efímera."""
    entries = metadata.get("sheet_profiles") or []
    result = []
    for entry in entries:
        if "role" in entry:
            result.append(entry)
            continue
        result.append({**entry, **classify(entry)})
    return result


def data_sheets(metadata):
    return [e["sheet"] for e in roles_for(metadata) if e.get("role") == "datos" and e.get("status") == "available"]
