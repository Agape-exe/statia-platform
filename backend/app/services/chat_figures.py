"""Comprobación de las cifras del texto contra los resultados guardados y los mensajes."""

import json
import re

from app.services.analysis_context import NUMBER, number_candidates

# Una cifra pegada a letras es un nombre (P12, v0); «1.º» es un ordinal.
FIGURE = re.compile(r"(?<![\w.,])" + NUMBER + r"(?!\w|[ºª°])(\s*%)?", re.I)
LIST_NUMBER = re.compile(r"^(\s*(?:#+\s*|\*\*|[-*]\s+)*)\d{1,2}[.)](?=\s)", re.M)
P_CLAIM = re.compile(r"\bp\b[^\d.!?\n]{0,12}?<\s*" + NUMBER, re.I)
P_LABEL = re.compile(r"^(?:p|valor p|p[- ]valor|p[- ]?value|p[ _>(|].*|pr\(.*)$", re.I)
ALWAYS = (0.0, 1.0, 2.0, 100.0)
# Criterios generales: solo valen en una frase que los presente como referencia.
REFERENCES = (0.001, 0.01, 0.05, 0.1, 0.2, 0.5, 0.6, 0.7, 0.8, 0.9, 5.0, 30.0, 90.0, 95.0, 99.0)
REFERENCE_WORDS = re.compile(
    r"umbral|criterio|convenci|referencia|orientativ|suele|habitual|nivel de (?:significa|confianza)"
    r"|(?:menor|mayor|inferior|superior) (?:que|de|a)\b|por (?:debajo|encima)|[<>≤≥]",
    re.I,
)


def prepared(text):
    text = text.replace("−", "-").replace("–", "-")
    # «1 234» con espacio normal es una sola cifra.
    text = re.sub(r"(?<![\w.,])\d{1,3}(?: \d{3})+(?![\w]|[.,]\d{3}\b)", lambda m: m[0].replace(" ", ""), text)
    return LIST_NUMBER.sub(r"\1", text)


def text_values(text):
    """Cifras escritas en un texto; aquí sí cuentan las de nombres y categorías («18-25», «P12»)."""
    return {abs(value) for m in re.finditer(NUMBER, prepared(text), re.I) for value, _ in number_candidates(m[1])}


def manifest_values(manifest):
    """(cifras, valores p) de un análisis guardado, con los tamaños de sus listas."""
    values, p_values = set(), set()
    values |= {float(len(manifest["variables"])), float(len(manifest["tablas"])), float(len(manifest["filtros"]))}
    values |= {float(manifest["n_usado"]), float(manifest["n_excluido"])}
    values |= {float(manifest["n_usado"] + manifest["n_excluido"])}
    for table in manifest["tablas"]:
        values.add(float(len(table["filas"])))
        for row in table["filas"]:
            for name, cell in zip(table["columnas"], row):
                if isinstance(cell, (int, float)) and not isinstance(cell, bool):
                    values.add(abs(float(cell)))
                    if P_LABEL.match(name.strip()) or (isinstance(row[0], str) and P_LABEL.match(row[0].strip())):
                        p_values.add(float(cell))
    texts = [
        [row[i] for t in manifest["tablas"] for row in t["filas"] for i in range(len(row)) if isinstance(row[i], str)],
        [t["columnas"] for t in manifest["tablas"]],
        [manifest[k] for k in ("titulo", "datos", "variables", "filtros", "metodo", "exclusiones", "limitaciones")],
    ]
    return values | text_values(json.dumps(texts, ensure_ascii=False)), p_values


def unsupported(text, manifests, sources):
    """Cifras del texto que no están en los resultados guardados ni en `sources`."""
    allowed, p_values = set(ALWAYS), set()
    for manifest in manifests:
        values, found = manifest_values(manifest)
        allowed |= values
        p_values |= found
    for source in sources:
        allowed |= text_values(source)
    text = prepared(text)
    checked, wrong = set(), []
    for match in P_CLAIM.finditer(text):
        limit = number_candidates(match[1])[0][0]
        checked.add(match.start(1))
        if not any(value < limit for value in p_values):
            wrong.append(match[0].strip())
    for match in FIGURE.finditer(text):
        if match.start(1) in checked:
            continue
        readings = [(abs(value), tolerance) for value, tolerance in number_candidates(match[1])]
        if match[2]:  # «16,7 %» puede estar guardado como 0,167.
            readings += [(value / 100, tolerance / 100) for value, tolerance in readings]
        if any(abs(value - known) <= tolerance + 1e-9 * known for value, tolerance in readings for known in allowed):
            continue
        reference = any(value == known for value, _ in readings for known in REFERENCES)
        around = text[max(0, match.start(1) - 90) : match.start(1) + 50]
        if not (reference and REFERENCE_WORDS.search(around)):
            wrong.append(match[0].strip())
    return list(dict.fromkeys(wrong))
