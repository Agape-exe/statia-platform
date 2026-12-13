"""Comprobación del nombre de cada medida: que una mediana no se presente como «media».

`chat_figures` ya exige que la cifra exista. Aquí solo se rechaza una cifra cuando el texto la une con claridad
a una medida y en los resultados consta únicamente como otra. Ante la duda se acepta: cada rechazo cuesta una
solicitud más. No comprueba a qué variable o grupo pertenece la cifra.
"""

import re
import unicodedata
from itertools import pairwise

from app.services.analysis_context import NUMBER, number_candidates
from app.services.chat_figures import prepared

NAMES = {
    "media": "la media",
    "mediana": "la mediana",
    "minimo": "el mínimo",
    "maximo": "el máximo",
    "desviacion": "la desviación estándar",
    "error": "el error estándar",
    "varianza": "la varianza",
    "moda": "la moda",
    "q1": "el primer cuartil",
    "q3": "el tercer cuartil",
    "ric": "el rango intercuartílico",
    "suma": "la suma",
}
# Expresiones que nombran una medida sin dar su valor: diferencias, intervalos, topes de una escala, categorías.
CENTRAL = r"(?:medi[oa]s?|medianas?|promedios?|minim[oa]s?|maxim[oa]s?)"
OTHER = (
    rf"(?:intervalos?|\bic\b|margen|diferencias?|cambios?|compar\w+|igualdad|pruebas?|test|contraste|aumento|incremento"
    rf"|reduccion|distancia|relacion|encima|debajo|respecto|alrededor)\b[^;\n]{{0,45}}?\b{CENTRAL}\b"
    rf"|\b{CENTRAL} (?:diferencias?|cambios?|variacion|aumento|incremento|reduccion)\b"
    r"|\b(?:como|al|lo) (?:minimo|maximo)\b|\bpor termino medio\b"
    r"|\b(?:minim|maxim)[oa]s? (?:posible|teoric|permitid|admitid|recomendad|exigid|necesari|requerid|de la escala)\w*"
    r"|\b(?:clase|educacion|ensenanza|escuela|escolaridad|gama|nivel|categoria|grupo) medi[oa]s?\b"
    r"|\bmedia (?:hora|jornada|docena|noche|manana|tarde|superior|alta|baja)\b|\ba medias\b"
)
IN_TEXT = {
    "error": r"error(?:es)? (?:estandar|tipicos?)(?: de (?:la |las )?medias?)?",
    "desviacion": r"desviacion(?:es)? (?:estandar|tipicas?)|desv\.? (?:est|tip)\w*\.?",
    "ric": r"rango intercuartil\w*|ric|iqr",
    "q1": r"primer cuartil|cuartil (?:1|inferior)|percentil 25|q1|p25",
    "q3": r"tercer cuartil|cuartil (?:3|superior)|percentil 75|q3|p75",
    "mediana": r"medianas?",
    "media": r"medias?|promedios?|(?:valor|puntaje|ingreso|gasto|tiempo|peso|salario|sueldo|costo|precio)(?:es|s)? medios?",
    "minimo": r"minim[oa]s?",
    "maximo": r"maxim[oa]s?",
    "varianza": r"varianzas?",
    "moda": r"modas?",
}
TERM = re.compile(
    f"(?P<otro>{OTHER})|" + "|".join(rf"(?P<{name}>\b(?:{pattern})(?!\w))" for name, pattern in IN_TEXT.items())
)
IN_LABEL = {
    **IN_TEXT,
    "media": r"medi[oa]s?|promedios?|prom|mean|average|avg",
    "mediana": r"medianas?|median|mdn|percentil 50|p50",
    "desviacion": IN_TEXT["desviacion"] + r"|desviacion|std|sd",
    "varianza": r"varianzas?|variance",
    "moda": r"modas?|mode",
    "suma": r"sumas?|sumatoria|sum",
}
LABELS = {name: re.compile(rf"\b(?:{pattern})(?!\w)") for name, pattern in IN_LABEL.items()}
# «min» también es minutos: solo vale como nombre completo, igual que las columnas de pandas.describe().
EXACT = {"min": "minimo", "max": "maximo", "25%": "q1", "50%": "mediana", "75%": "q3"}
# Recuentos, porcentajes, contrastes e intervalos: ni confirman ni desmienten una medida.
NEUTRAL = re.compile(
    r"^n\b|\bcasos\b|frecuencia|ausentes|porcentaje|%|^p\b|valor p\b|libertad|^gl\b|^t\b|^f\b|^z\b|conteo|recuento"
    r"|^numero de|\bic\b|intervalo"
)
FIGURE = re.compile(r"(?<![\w.,])" + NUMBER + r"(?!\w|[ºª°])(\s*%)?", re.I)
RANGE = re.compile(r"\d\s*(?:-|a|y|e|hasta)\s*$")
BEFORE = re.compile(
    r"(?:\b(?:los|las|est[oa]s|primer[oa]s|ultim[oa]s|grupos?|items?|preguntas?|nivel(?:es)?|ano|mes|semana|fase|ciclo"
    r"|estrato|tabla|codigo|categoria|semestre|grado|desde|hasta|entre|del)|(?:mayor|menor|superior|inferior)(?:es)?"
    r" (?:de|a|que)|(?:mas|menos) (?:de|que)|al menos|escala de|\bn ?=)\s*$"
)
COUNTED = re.compile(
    r"\s*(?:casos?|personas?|participantes?|encuestad[oa]s?|alumn[oa]s?|estudiantes?|pacientes?|hogares|respuestas?"
    r"|registros?|filas?|observaciones|sujetos?|mujeres|hombres|grupos?|paises|meses|items?|preguntas?|variables?"
    r"|columnas?|categorias?|veces)\b"
)
# Entre la medida y su cifra no puede empezar otra idea.
BREAK = re.compile(
    r"^\s*(?:y|e|o)\b|\b(?:pero|aunque|mientras|porque|cuando|sino|donde|excepto|salvo|frente|super\w+|mayor|menor|inferior|cercan\w+ al?)\b"
    r"|\S\s*,\s*[a-z]|[;:]\s*[a-z]"
)
REVERSED = re.compile(r"\s*(?:[a-z/]+ ){0,2}?(?:de|en|como)\s+$")
COORDINATED = re.compile(r"\s*(?:,|y|e|/|±|frente a|vs\.?)?\s*(?:y\s+)?(?:(?:la|el|las|los|su|un|una)\s+)?$")
SENTENCE = re.compile(r"[.!?;](?=\s|$)|\n")
LEVELS = re.compile(r"\b(?:alt[oa]|baj[oa]|leve|severo|severa)\b")
# Tablas cuyas filas son medidas o variables distintas: su mayor valor no es el máximo de nada.
LISTED = re.compile(r"^(?:variables?|medidas?|items?|estadistico|indicador)$")


def plain(text):
    """Minúsculas, sin tildes ni marcas de Markdown."""
    text = re.sub(r"\b(?:DE|DS|DT|SD)\b", "desviacion estandar", text)
    text = unicodedata.normalize("NFD", text)
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    return re.sub(r"[*`]|(?<!\w)_|_(?!\w)", "", text.replace("−", "-").replace("–", "-"))


def without_names(text, names):
    """Quita los nombres de variables que contienen una medida («promedio_final»): ahí no nombran el resultado."""
    for name in names:
        text = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", "variable", text)
    return text


def measured_names(manifests):
    names = {plain(str(v)).strip() for m in manifests for v in m["variables"]}
    found = [n for n in names if any(p.search(n.replace("_", " ")) for p in LABELS.values())]
    return sorted(found, key=len, reverse=True)


def families(label, names):
    """Medidas que nombra un rótulo, o `None` si nombra un recuento, un contraste o un intervalo."""
    label = without_names(plain(label).strip(), names)
    last = label.split(" · ")[-1].replace(" ", "").rstrip(".")
    if last in EXACT:
        return {EXACT[last]}
    words = re.sub(r"[_·/()\[\]-]+", " ", label)
    return {name for name, pattern in LABELS.items() if pattern.search(words)} or (
        None if NEUTRAL.search(words.strip()) else set()
    )


def labeled_cells(manifests, names):
    """(valor, medidas, extremos) de cada cifra; sin medidas es una cifra cuyo rótulo no se reconoce.

    Los extremos (mayor o menor valor de una columna que compara grupos) apoyan un «máximo» o un «mínimo».
    """
    for manifest in manifests:
        for table in manifest["tablas"]:
            heads = [families(name, names) for name in table["columnas"]]
            title = families(table["titulo"], names) or set()
            comparable = len(table["filas"]) > 1 and not LISTED.match(plain(table["columnas"][0]).strip())
            for position, head in enumerate(heads):
                column = [row[position] for row in table["filas"] if is_number(row[position])]
                for row in table["filas"]:
                    value = row[position]
                    if isinstance(value, str):  # «4» como categoría: vale para cualquier medida.
                        for match in FIGURE.finditer(plain(value)):
                            yield from ((abs(number), set(), set()) for number, _ in number_candidates(match[1]))
                    if not is_number(value):
                        continue
                    found = head
                    if found is not None and not found:
                        texts = [families(cell, names) for cell in row if isinstance(cell, str)]
                        found = set().union(*(t for t in texts if t), title)
                        if not found and None in texts:
                            found = None
                    if found is not None:
                        extremes = {"maximo": max(column), "minimo": min(column)} if comparable else {}
                        yield abs(float(value)), found, {name for name, v in extremes.items() if v == value}


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def bindable(text, figure):
    before = text[max(0, figure.start(1) - 30) : figure.start(1)]
    after = text[figure.end() : figure.end() + 30]
    if RANGE.search(before) and not re.search(r"\by\s*$", before):
        return False
    if re.match(r"\s*(?:-|a|hasta)\s*\d", after):
        return False
    return not (BEFORE.search(before) or (not figure[2] and COUNTED.match(after)))


def claims(text):
    """(medidas posibles, cifra) que una frase une con claridad. Un grupo de medidas puede compartir cifras."""
    for sentence in SENTENCE.split(text):
        terms = list(TERM.finditer(sentence))
        if not terms:
            continue
        figures = [
            f
            for f in FIGURE.finditer(sentence)
            if not any(t.start() <= f.start(1) < t.end() for t in terms) and bindable(sentence, f)
        ]
        taken = set()
        # «45 de media», «45 (mediana)»: la cifra va delante.
        group = []
        for event in sorted([*terms, *figures], key=lambda m: m.start()):
            if event.re is TERM:
                previous = next((f for f in reversed(figures) if f.end() <= event.start()), None)
                if previous is not None and previous.start() not in taken:
                    gap = sentence[previous.end() : event.start()]
                    named = re.fullmatch(r"\s*(?:[a-z]+ )?\(", gap) and sentence[event.end() :].startswith(")")
                    if named or REVERSED.fullmatch(gap):
                        taken.add(previous.start())
                        if event.lastgroup != "otro":
                            yield {event.lastgroup}, previous
                        continue
                group.append(event)
                continue
            if event.start() in taken or not group:
                continue
            gap = sentence[group[-1].end() : event.start(1)]
            current, group = group, []
            if len(gap) > 90 or BREAK.search(gap) or any(t.lastgroup == "otro" for t in current):
                continue
            if is_reversed(sentence, event, terms):
                continue
            following = [event]
            plural = len(current) == 1 and current[0][0].endswith("s")
            for figure in figures:
                if figure.start() > following[-1].start() and (plural or len(following) < len(current)):
                    between = sentence[following[-1].end() : figure.start(1)]
                    if not COORDINATED.fullmatch(between) or is_reversed(sentence, figure, terms):
                        break
                    following.append(figure)
            taken |= {f.start() for f in following}
            joined = all(COORDINATED.fullmatch(sentence[a.end() : b.start()]) for a, b in pairwise(current))
            if len(current) > 1 and joined and len(following) == len(current):
                yield from (({t.lastgroup}, f) for t, f in zip(current, following))
            else:
                yield from (({t.lastgroup for t in current}, f) for f in following)


def is_reversed(sentence, figure, terms):
    """La cifra pertenece a la medida que la sigue («30 de media»)."""
    after = next((t for t in terms if t.start() >= figure.end()), None)
    return after is not None and bool(REVERSED.fullmatch(sentence[figure.end() : after.start()]))


def readings(figure):
    found = [(abs(value), tolerance) for value, tolerance in number_candidates(figure[1])]
    return found + [(v / 100, t / 100) for v, t in found] if figure[2] else found


def mislabeled(text, manifests, statements):
    """Cifras presentadas con otra medida. `statements`: lo que afirma la persona o sus archivos, que se respeta."""
    names = measured_names(manifests)
    cells = list(labeled_cells(manifests, names))
    if not cells:
        return []
    statements = [plain(s) for s in statements]
    strings = [
        plain(c) for m in manifests for t in m["tablas"] for row in t["filas"] for c in row if isinstance(c, str)
    ]
    # «Media» puede ser un nivel (baja, media, alta); entonces solo cuenta «la media», «una media» o «promedio».
    ordinal = any(c.strip() in ("medio", "media") for c in strings) and any(
        LEVELS.fullmatch(c.strip()) for c in strings
    )
    ordinal = ordinal or any(re.search(r"valores: [^;\n]*\bmedi[oa]\b", s) for s in statements)
    stated = {(name, v) for s in statements for found, f in claims(s) for name in found for v, _ in readings(f)}
    wrong = []
    text = without_names(plain(prepared(text)), names)
    if ordinal:
        text = re.sub(r"(?<!\bla )(?<!\blas )(?<!\buna )(?<!\bsu )(?<!\bde )\bmedias?\b", "nivel", text)
    for found, figure in claims(text):
        options = readings(figure)
        if any((name, value) in stated for name in found for value, _ in options):
            continue
        matching = [
            (kinds, extremes)
            for known, kinds, extremes in cells
            if any(abs(value - known) <= tolerance + 1e-9 * known for value, tolerance in options)
        ]
        if not matching or any(not kinds or (kinds | extremes) & found for kinds, extremes in matching):
            continue
        claimed = " o ".join(NAMES[n] for n in sorted(found))
        actual = " o ".join(NAMES[n] for n in sorted(set().union(*(kinds for kinds, _ in matching))))
        wrong.append(f"{figure[0].strip()} no es {claimed}, sino {actual}")
    return list(dict.fromkeys(wrong))
