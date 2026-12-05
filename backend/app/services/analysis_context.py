"""Resumen agregado para preguntas posteriores; jamás envía filas originales al proveedor."""

import json
import math
import re

from app.models.analysis import AnalysisResult
from app.services.planning_errors import PlanningError
from app.services.profiling import SENSITIVE
from app.services.table_views import trace_summary, trace_text

PRIVATE_VALUE = re.compile(
    r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b|(?<!\w)\+?\d[\d ()-]{7,}\d(?!\w)",
    re.I,
)


def safe_text(value):
    return PRIVATE_VALUE.sub("[valor omitido]", str(value))[:600]


def safe_aggregate(value):
    if isinstance(value, str):
        return safe_text(value)
    if isinstance(value, dict):
        return {safe_text(k): safe_aggregate(v) for k, v in value.items() if not PRIVATE_VALUE.search(str(k))}
    if isinstance(value, list):
        return [safe_aggregate(v) for v in value]
    return value


# Frecuencias con muchas categorías: no caben completas en el contexto. Se comparte un resumen
# acotado por variable: las TOP_CATEGORIES más frecuentes (solo categorías que se repiten, para no
# exponer valores únicos), cuántas hay en total y qué porcentaje agrupan las no listadas. La tabla
# completa la sigue insertando Statia con su marcador.
TOP_CATEGORIES = 10
LONG_TABLE_CATEGORIES = 20


def category_summary(table, top=TOP_CATEGORIES):
    groups = {}
    for row in table.rows:
        groups.setdefault(str(row.get("Variable / grupo", row.get("Variable", ""))), []).append(row)
    summaries = []
    for variable, rows in groups.items():
        if SENSITIVE.search(variable.split(" / ")[0]):
            continue
        listed = sorted(
            (
                r
                for r in rows
                if isinstance(r.get("Frecuencia"), (int, float))
                and isinstance(r.get("Porcentaje válido"), (int, float))
                and r["Frecuencia"] >= 2
                and len(str(r.get("Categoría"))) <= 80
                and not PRIVATE_VALUE.search(str(r.get("Categoría")))
            ),
            key=lambda r: -r["Frecuencia"],
        )[:top]
        summaries.append(
            {
                "variable": safe_text(variable),
                "categories_total": len(rows),
                "top_categories": [
                    {
                        "category": safe_text(str(r["Categoría"])),
                        "count": r["Frecuencia"],
                        "percent": r["Porcentaje válido"],
                    }
                    for r in listed
                ],
                "other_categories": len(rows) - len(listed),
                "other_percent": max(0.0, 100 - sum(r["Porcentaje válido"] for r in listed)),
            }
        )
    return summaries


def trim_category_summary(summary, top):
    """Recorta el resumen sin perder coherencia: lo retirado pasa a «otras categorías»."""
    removed = summary["top_categories"][top:]
    summary["top_categories"] = summary["top_categories"][:top]
    summary["other_categories"] += len(removed)
    summary["other_percent"] += sum(item["percent"] for item in removed)


def summary_rows(table):
    """Cifras citables del resumen, con la forma de las filas de frecuencias."""
    rows = []
    for summary in table.get("category_summary", []):
        rows += [{"Frecuencia": i["count"], "Porcentaje válido": i["percent"]} for i in summary["top_categories"]]
        rows.append({"Porcentaje válido": summary["other_percent"]})
    return rows


def result_tables(component, question):
    """Tablas calculadas agregadas; nunca observaciones ni etiquetas identificadoras."""
    tables = []
    for table in component.tables[:6]:
        if (
            "Categoría" in table.columns
            and "Frecuencia" in table.columns
            and len({str(r.get("Categoría")) for r in table.rows}) > LONG_TABLE_CATEGORIES
        ):
            tables.append(
                {
                    "title": safe_text(table.title),
                    "rows": [],
                    "rows_omitted": len(table.rows),
                    "category_summary": category_summary(table),
                }
            )
            continue
        rows = []
        for row in table.rows:
            label = str(row.get("Variable / grupo", row.get("Variable", "")))
            if SENSITIVE.search(label.split(" / ")[0]) or any(
                isinstance(v, str) and PRIVATE_VALUE.search(v) for v in row.values()
            ):
                continue
            if "Categoría" in row and (
                len(str(row["Categoría"])) > 80 or len({str(r.get("Categoría")) for r in table.rows}) > 20
            ):
                continue
            rows.append(
                {
                    k: safe_text(v) if isinstance(v, str) else v
                    for k, v in row.items()
                    if isinstance(v, (str, int, float, bool)) or v is None
                }
            )
        rows.sort(
            key=lambda row: (
                not any(
                    str(value).casefold() in question.casefold()
                    for key, value in row.items()
                    if key in {"Variable", "Variable / grupo", "Categoría"} and len(str(value)) > 1
                )
            )
        )
        selected = rows[: 20 if "Frecuencia" in table.columns else 12]
        tables.append(
            {"title": safe_text(table.title), "rows": selected, "rows_omitted": len(table.rows) - len(selected)}
        )
    return tables


def visual_question(question):
    return bool(re.search(r"\b(?:gr[aá]fic[oa]s?|diagramas?|histogramas?|figuras?|tablas?|ejes?)\b", question, re.I))


# Pedir algo nuevo nunca es leer un resultado guardado.
NEW_WORK = re.compile(
    r"\b(?:gener\w*|crea\w*|calcul\w*|prop[oó]n\w*|haz|hagamos|realiza\w*|ejecut\w*|quiero|necesito|deseo"
    r"|me gustar[ií]a|agreg\w*|añad\w*|anad\w*|inclu\w*|otr[oa]s?|nuev[oa]s?|recomi\w*|sugi\w*"
    r"|prepar\w*|planific\w*|plan(?:es)?|pruebas?|test|contrast\w*|analiz\w*|estim\w*|report\w*|aplic\w*"
    r"|obt[eé]n\w*|ajust\w*|modela\w*|estudi\w*|investig\w*|repit\w*|vuelve|rehaz\w*)\b",
    re.I,
)
CHART_REFERENCE = re.compile(
    r"\b(?:el|los|la|las|este|estos|esta|estas|cada|del|de los|de las)\s+(?:\w+\s+)?"
    r"(?:gr[aá]fic[oa]s?|diagramas?|histogramas?|figuras?|cajas?)\b",
    re.I,
)
RESULT_FEATURE = re.compile(
    r"\b(?:at[ií]pic\w*|outliers?|median\w*|medias?|promedio|cuartil\w*|asimetr\w*|sesg\w*|rangos?|dispersi\w*"
    r"|desviaci\w*|frecuenc\w*|distribu\w*|picos?|colas?|bigotes?)\b",
    re.I,
)


def saved_result_question(question, results):
    """Pregunta sobre lo ya calculado: sus gráficos o un rasgo de una variable graficada.

    Complementa las pistas de interpretación («explica», «interpreta»): «compara los histogramas»
    o «hay atípicos en CGPA» leen la ejecución guardada; no piden un análisis nuevo.
    """
    if not results or NEW_WORK.search(question):
        return False
    if CHART_REFERENCE.search(question):
        return True
    charted = {
        str(chart.get(axis)).casefold()
        for result in results
        for component in result.get("components", [])
        for chart in component.get("charts", [])
        for axis in ("x", "y")
        if chart.get(axis)
    }
    words = {word.casefold() for word in re.findall(r"[\w-]+", question)}
    # «entre géneros», «por grupo», «según»: una comparación por grupos es un análisis, no una lectura.
    grouped = re.search(r"\b(?:entre|por|seg[uú]n)\b", question, re.I)
    return bool(RESULT_FEATURE.search(question) and charted & words and not grouped)


HISTORICAL_SHAPE = (
    "Este resultado se guardó antes de registrar la forma del gráfico. El gráfico existe; "
    "solo se conservan los metadatos y agregados de esta entrada, sin descriptor de tendencia, densidad ni atípicos."
)
PRIVATE_CHART = "Gráfico guardado, omitido del contexto: sus variables o grupos pueden identificar personas."


def chart_context(component, artifacts, private=False):
    """Inventario completo de los gráficos guardados del componente, con su descriptor agregado."""
    details = []
    for index, name in enumerate(component.charts, 1):
        if private:
            details.append({"number": index, "omitted": PRIVATE_CHART})
            continue
        if name not in artifacts:
            details.append({"number": index, "missing": "El recurso gráfico no figura entre los archivos guardados."})
            continue
        chart = component.chart_details.get(name)
        if not chart and component.method in {"welch_t", "student_t", "anova", "welch_anova"}:
            chart = {
                "kind": "caja",
                "x": "Grupo",
                "y": next((v.column for v in component.variables if v.role == "outcome"), ""),
                "source": "Formato histórico del método. Consultar grupos en la tabla. Sin coordenadas guardadas.",
            }
        if not chart:
            chart = {"missing": "No se guardaron los ejes de este gráfico histórico."}
        elif "shape" not in chart:
            chart = {**chart, "shape_missing": HISTORICAL_SHAPE}
        details.append({"number": index, **safe_aggregate(chart)})
    return details


def result_files(result):
    """Archivos del resultado; una vista derivada añade su procedencia agregada (hojas, clave, conteos)."""
    files = []
    for f in result.files:
        entry = {"id": f.get("id"), "sheet": f.get("sheet"), "sha256": f.get("sha256")}
        if isinstance(f.get("view"), dict):
            entry["view"] = {**trace_summary(f["view"]), "description": trace_text(f["view"])}
        files.append(entry)
    return files


async def saved_results_context(store, conversation, question=""):
    ids = re.findall(r"\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b", question, re.I)
    filters = {
        "conversation_id": conversation["id"],
        "project_id": conversation["project_id"],
        "status": ["completed", "partial", "failed"],
    }
    if ids:
        filters["id"] = ids[:3]
    if visual_question(question) and not ids:
        # Buscar por título sin cargar resultados ajenos a la consulta.
        titles = await store.rows("analysis_runs", filters, order="created_at.desc", limit=100, select="id,title")
        named = [r for r in titles if len(r["title"]) >= 4 and r["title"].casefold() in question.casefold()]
        if named:
            ids = [max(named, key=lambda r: len(r["title"]))["id"]]
            filters["id"] = ids
    rows = await store.rows(
        "analysis_runs",
        filters,
        order="created_at.asc"
        if re.search(
            r"(?:primer[oa]?|segund[oa])\s+(?:an[aá]lisis|resultado|ejecuci[oó]n)|(?:resultado|an[aá]lisis|ejecuci[oó]n)\s+(?:m[aá]s\s+)?antigu",
            question,
            re.I,
        )
        and not ids
        else "created_at.desc",
        limit=3,
        select="id,title,created_at,status,result,error",
    )
    if visual_question(question) and not ids:
        previous = bool(re.search(r"\banterior\b|pen[uú]ltim", question, re.I))
        second = bool(re.search(r"segund[oa]\s+(?:ejecuci[oó]n|resultado|an[aá]lisis)", question, re.I))
        rows = rows[1:2] if previous or second else rows[:1]
    summaries = []
    for row in rows:
        if row.get("result") is None and row["status"] == "failed":
            failure = {
                "run_id": row["id"],
                "title": safe_text(row["title"]),
                "date": row["created_at"],
                "status": "failed",
                "error": safe_text(row.get("error") or "La ejecución falló sin resultados persistidos."),
                "components": [],
                "component_states": [],
            }
            if len(json.dumps(summaries + [failure], ensure_ascii=False)) <= 16000:
                summaries.append(failure)
            continue
        try:
            result = AnalysisResult.model_validate(row["result"])
        except (ValueError, TypeError):
            continue  # No usar JSON alterado o incompatible como evidencia numérica.

        # El inventario de gráficos acompaña cualquier consulta del resultado, no solo las visuales.
        artifacts = await artifact_names(store, conversation["project_id"], row["id"])
        ordered = sorted(
            result.components, key=lambda c: not any(str(v).casefold() in question.casefold() for v in c.scope.values())
        )
        components = [component_context(c, artifacts, question) for c in ordered[:8]]
        summary = {
            "run_id": row["id"],
            "title": safe_text(row["title"]),
            "date": row["created_at"],
            "status": row["status"],
            "proposal_id": str(result.proposal_id),
            "files": result_files(result),
            "confidence_level": result.specification.confidence_level,
            "multiplicity": result.specification.multiplicity,
            "components": components,
            "components_omitted": max(0, len(result.components) - 8),
            "component_states": component_states_context(result),
        }
        compact_summary(summary)
        if len(json.dumps(summaries + [summary], ensure_ascii=False)) <= 16000:
            summaries.append(summary)
    return summaries


async def artifact_names(store, project_id, run_id):
    return {
        a["name"]
        for a in await store.rows("analysis_artifacts", {"project_id": project_id, "run_id": run_id}, select="name")
    }


def component_context(c, artifacts, question=""):
    """Agregados de un componente guardado, con los mismos límites de privacidad para toda consulta."""

    def relevant(item):
        return any(
            len(str(value)) > 1 and str(value).casefold() in question.casefold()
            for name, value in item.items()
            if name in {"group_1", "group_2", "variable_x", "variable_y"}
        )

    sensitive_group = any(v.role == "group" and SENSITIVE.search(v.column) for v in c.variables)
    metrics = dict(c.statistics)
    for field in ["pairs", "posthoc"]:
        if field in metrics:
            values = metrics[field]
            metrics[field] = sorted(values, key=lambda item: not relevant(item))[:6]
            metrics[f"{field}_available_count"] = len(values)
            metrics[f"{field}_omitted_count"] = max(0, len(values) - 6)
    tables = [] if sensitive_group else result_tables(c, question)
    return {
        "method": c.method,
        "scope": {} if sensitive_group else {k: safe_text(v) for k, v in c.scope.items()},
        "variables": [safe_text(v.column) for v in c.variables],
        "grouping": [safe_text(v.column) for v in c.variables if v.role == "group"],
        "sample": {} if sensitive_group else safe_aggregate(c.sample),
        "statistics": {} if sensitive_group else safe_aggregate(metrics),
        "status": c.status,
        "error": safe_text(c.error) if c.error else None,
        "tables": tables,
        "charts": chart_context(
            c, artifacts, private=sensitive_group or any(SENSITIVE.search(v.column) for v in c.variables)
        ),
        "warnings": [safe_text(w) for w in c.warnings[:4]],
        "assumptions": [safe_aggregate(a.model_dump(mode="json")) for a in c.assumptions[:6]],
        "tables_omitted": max(0, len(c.tables) - len(tables)),
    }


def component_states_context(result):
    if result.component_states:
        return [
            {
                "source_index": c.source_index,
                "method": c.method,
                "status": c.status,
                "variables": [v.column for v in c.variables],
                "blockers": [safe_text(b) for b in c.blockers[:2]],
                "completed_run_id": c.completed_run_id,
            }
            for c in result.component_states
        ]
    declared = result.plan_snapshot.get("components") or [result.plan_snapshot]
    completed = {c.source_index for c in result.components if c.status == "completed"}
    return [
        {
            "source_index": i,
            "method": s.get("method", "Procedimiento histórico"),
            "status": "COMPLETED" if i in completed else "NOT_CALCULATED",
            "blockers": []
            if i in completed
            else ["El resultado histórico no registra un cálculo completado ni su motivo metodológico."],
        }
        for i, s in enumerate(declared)
    ]


def compact_summary(summary, limit=14000, hard_limit=16000, *, drop_components=True):
    """Reduce primero el detalle opcional (cuadrícula, tramos, filas) y después componentes enteros."""
    components = summary["components"]
    if len(json.dumps(summary, ensure_ascii=False)) <= limit:
        return
    for component in components:
        for chart in component["charts"]:
            shape = chart.get("shape")
            if isinstance(shape, dict) and ("density_grid" in shape or "y_by_x_bins" in shape):
                shape.pop("density_grid", None)
                shape.pop("y_by_x_bins", None)
                shape["detail_limited"] = True
        for table in component["tables"]:
            table["rows_omitted"] += len(table["rows"][3:])
            table["rows"] = table["rows"][:3]
            for item in table.get("category_summary", []):
                trim_category_summary(item, 5)
        component["context_limited"] = True
    while drop_components and components and len(json.dumps(summary, ensure_ascii=False)) > hard_limit:
        components.pop()
        summary["components_omitted"] = summary.get("components_omitted", 0) + 1


def chart_shapes(results):
    return [
        chart["shape"]
        for result in results
        for component in result.get("components", [])
        for chart in component.get("charts", [])
        if isinstance(chart.get("shape"), dict)
    ]


def shape_numbers(value):
    """Cifras agregadas de los descriptores guardados; permiten citarlas sin recalcular."""
    if isinstance(value, bool):
        return []
    if isinstance(value, (int, float)):
        return [value]
    if isinstance(value, dict):
        return [n for item in value.values() for n in shape_numbers(item)]
    if isinstance(value, list):
        return [n for item in value for n in shape_numbers(item)]
    return []


def chart_numbers(results):
    """Cifras agregadas de cada gráfico guardado: descriptor, cuartiles por grupo, tramos y conteos.

    Son las mismas que recibe el proveedor en charts; el número de orden no es una cifra.
    """
    return [
        n
        for result in results
        for component in result.get("components", [])
        for chart in component.get("charts", [])
        for n in shape_numbers({k: v for k, v in chart.items() if k != "number"})
    ]


# Una cifra en prosa: admite separador de miles («4.464», «9.669,2», «1,234.5»), coma o punto
# decimal y notación científica. La interpretación ambigua se resuelve al comparar.
NUMBER = (
    r"([-+]?(?:\d{1,3}(?:[.\u00a0\u202f]\d{3})+(?!\d)(?:,\d+)?|\d{1,3}(?:,\d{3})+(?!\d)(?:\.\d+)?"
    r"|\d+(?:[.,]\d+)?|[.,]\d+)"
    r"(?:e[-+]?\d+)?)"
)


def number_candidates(literal):
    """Valores posibles de una cifra escrita y su tolerancia de redondeo, sin suponer el idioma."""
    literal = literal.lower().replace(" ", ".").replace(" ", ".")
    coefficient, _, exponent = literal.partition("e")
    scale = int(exponent or 0)
    readings = []

    def add(text):
        decimals = len(text.split(".")[1]) if "." in text else 0
        tolerance = 0.500001 * 10.0 ** min(300, max(-300, scale - decimals))
        readings.append((float(text) * 10.0**scale, tolerance))

    if "." in coefficient and "," in coefficient:
        if coefficient.rfind(",") > coefficient.rfind("."):
            add(coefficient.replace(".", "").replace(",", "."))  # 9.669,2
        else:
            add(coefficient.replace(",", ""))  # 1,234.5
        return readings
    add(coefficient.replace(",", "."))
    grouped = re.fullmatch(r"[-+]?\d{1,3}(?:[.,]\d{3})+", coefficient)
    if grouped and len(set(re.findall(r"[.,]", coefficient))) == 1:
        add(re.sub(r"[.,]", "", coefficient))  # 4.464 o 4,464 como miles
    return readings


def matches_rounded(literal, values):
    return any(
        math.isclose(number, value, rel_tol=1e-7, abs_tol=tolerance)
        for number, tolerance in number_candidates(literal)
        for value in values
    )


def sentence_at(text, position):
    start = max(text.rfind(mark, 0, position) for mark in ".!?\n") + 1
    ends = [i for i in (text.find(mark, position) for mark in ".!?\n") if i >= 0]
    return text[start : min(ends) if ends else len(text)]


# «El 50 % central», «el 25 % de los valores»: definiciones de cuartiles, no cifras calculadas.
QUANTILE_SENTENCE = re.compile(r"cuartil|caja|central|mitad|intercuart|\bric\b|percentil|mediana|bigote", re.I)


def quantile_definition(text, match):
    literal = match.group(1).replace(",", ".")
    return literal in {"25", "50", "75", "25.0", "50.0", "75.0"} and bool(
        QUANTILE_SENTENCE.search(sentence_at(text, match.start()))
    )


def numeric_error(message, literal):
    # La cifra procede del propio texto del proveedor: identifica qué corregir sin exponer datos.
    return PlanningError("numeric_claim", f"{message} Cifra señalada: «{literal.strip()}».")


def validate_numeric_claims(text, context):
    validate_overview_claims(text, context)
    validate_descriptive_claims(text, context)
    if (context or {}).get("result_discussion") and not any(
        c.get("method") != "descriptive" and c.get("status") in {"completed", "partial"}
        for r in context.get("analysis_results", [])
        for c in r["components"]
    ):
        for sentence in re.split(r"[.;!?]|\bpero\b|\bsin embargo\b", text, flags=re.I):
            if re.search(
                r"estad[ií]sticamente significativ|diferencias? significativ|rechaz[ae]r? la hip[oó]tesis|demuestra causalidad|prueba causalidad",
                sentence,
                re.I,
            ) and not re.search(
                r"\bno (?:se (?:puede|ha|ejecut)|podemos|puede|permite|es posible|demuestra|prueba)|sin (?:poder|inferencia)",
                sentence,
                re.I,
            ):
                raise PlanningError(
                    "response_content",
                    "Solo hay resultados descriptivos disponibles. No atribuyas significación, rechazo de hipótesis o causalidad a procedimientos no ejecutados.",
                )
    claims = list(
        re.finditer(
            r"(?i)\b(p|t|f|r|rho|d|g|chi2|χ²|h|u|w|v|d_z)\s*(?:\([^)]{0,40}\))?\s*(=|<|es(?: de)?|fue(?: de)?|:)\s*"
            + NUMBER,
            text,
        )
    )
    if not claims:
        return
    results = (context or {}).get("analysis_results", [])
    if not results:
        raise numeric_error(
            "No presentes estadísticos inferenciales calculados: solo se preparan planes cuando no hay resultados guardados.",
            claims[0][0],
        )
    values = {name: [] for name in ["p", "t", "f", "r", "rho", "d", "g", "chi2", "χ²", "h", "u", "w", "v", "d_z"]}
    for result in results:
        for component in result["components"]:
            metrics = component["statistics"]
            for symbol, name in [
                ("p", "p"),
                ("p", "p_adjusted"),
                ("t", "t"),
                ("f", "F"),
                ("d", "cohen_d"),
                ("g", "hedges_g"),
                ("chi2", "chi2"),
                ("χ²", "chi2"),
                ("h", "H"),
                ("u", "U"),
                ("w", "W"),
                ("v", "cramers_v"),
                ("d_z", "cohen_dz"),
            ]:
                if isinstance(metrics.get(name), (int, float)):
                    values[symbol].append(metrics[name])
            for pair in metrics.get("pairs", []) + metrics.get("posthoc", []):
                for symbol, name in [("p", "p_holm"), ("t", "t"), ("d", "cohen_d"), ("g", "hedges_g")]:
                    if isinstance(pair.get(name), (int, float)):
                        values[symbol].append(pair[name])
                for symbol, name in [
                    ("p", "p"),
                    ("p", "p_adjusted"),
                    ("r" if component["method"] == "pearson" else "rho", "coefficient"),
                ]:
                    if isinstance(pair.get(name), (int, float)):
                        values[symbol].append(pair[name])
    for shape in chart_shapes(results):
        for symbol, name in [("r", "pearson_r"), ("rho", "spearman_rho")]:
            if isinstance(shape.get(name), (int, float)):
                values[symbol].append(shape[name])
    for claim in claims:
        symbol, operator, literal = claim.groups()
        readings = number_candidates(literal)
        valid = any(
            (v < number if operator == "<" else math.isclose(v, number, rel_tol=1e-7, abs_tol=tolerance))
            for number, tolerance in readings
            for v in values[symbol.lower()]
        )
        if symbol.lower() == "p" and operator != "<" and readings[0][0] == 0:
            valid = False  # No presentar p = 0.000, incluso si hubo underflow de float64.
        if not valid:
            raise numeric_error(
                "La explicación incluye una cifra inferencial que no coincide con los resultados guardados. Usa solo valores calculados y su redondeo correcto.",
                claim[0],
            )


# Sujeto breve opcional entre la medida y su cifra: «la media de `CGPA` es 3,2».
SUBJECT = r"(?:\s+(?:de|del)\s+(?:`[^`\n]{1,80}`|[\w-]{1,40}))?"

# La medida es el objeto de un intervalo o de un error estándar, no la cifra que sigue.
ESTIMATE_OF = re.compile(
    r"(?i)(?:intervalo de confianza|\bIC\b|error est[aá]ndar)(?:\s+del?\s+\d+(?:[.,]\d+)?\s*%)?"
    r"\s+(?:para|de)\s+(?:la|el)\s*$"
)

DESCRIPTIVE_METRICS = {
    "media": "Media",
    "promedio": "Media",
    "mediana": "Mediana",
    "desviación estándar": "DE muestral",
    "desviacion estandar": "DE muestral",
    "varianza": "Varianza muestral",
    "mínimo": "Mínimo",
    "máximo": "Máximo",
    "frecuencia": "Frecuencia",
    "porcentaje": "Porcentaje válido",
}


def validate_descriptive_claims(text, context):
    results = (context or {}).get("analysis_results", [])
    if not results:
        return
    rows = [
        row
        for result in results
        for component in result["components"]
        for table in component.get("tables", [])
        for row in table["rows"] + summary_rows(table)
    ]
    metrics = DESCRIPTIVE_METRICS
    boxes = [
        group
        for result in results
        for component in result["components"]
        for chart in component.get("charts", [])
        for group in chart.get("groups", [])
    ]
    for match in re.finditer(
        r"(?i)\b(media|mediana|q1|q3)\s+(?:del |de )?grupo\s+([^ ,;:]+)\s*(?:es|fue|=|:)\s*" + NUMBER, text
    ):
        metric, group, literal = match.groups()
        field = {"media": "mean", "mediana": "median"}.get(metric.lower(), metric.lower())
        values = [
            g[field]
            for g in boxes
            if str(g.get("group")).casefold() == group.casefold() and isinstance(g.get(field), (int, float))
        ]
        if boxes and not matches_rounded(literal, values):
            raise numeric_error("La cifra no corresponde al grupo del gráfico guardado.", match[0])
    # Toda cifra agregada de los gráficos guardados (cuartiles, conteos, límites de tramos, descriptor).
    described = chart_numbers(results)
    for match in re.finditer(
        r"(?i)\b(" + "|".join(metrics) + r")" + SUBJECT + r"\s*(?:es|fue|de|en|=|:)\s*" + NUMBER, text
    ):
        metric, literal = match.groups()
        values = [
            row[metrics[metric.lower()]] for row in rows if isinstance(row.get(metrics[metric.lower()]), (int, float))
        ] + described
        if ESTIMATE_OF.search(text[max(0, match.start() - 60) : match.start()]):
            # «intervalo de confianza para la media de 6,32 a 6,98»: la cifra es un límite del
            # intervalo, no la media; se comprueba igualmente contra las cifras guardadas.
            values += [v for row in rows for v in row.values() if isinstance(v, (int, float))]
        if not matches_rounded(literal, values):
            raise numeric_error(
                "La cifra descriptiva no coincide con las tablas ni con los gráficos guardados. Cita únicamente valores guardados, sin calcular ni inventar agregados.",
                match[0],
            )
    for match in re.finditer(NUMBER + r"\s*%", text, re.I):
        literal = match.group(1)
        if quantile_definition(text, match):
            continue
        percentages = [
            row["Porcentaje válido"] for row in rows if isinstance(row.get("Porcentaje válido"), (int, float))
        ] + [r["confidence_level"] * 100 for r in results if isinstance(r.get("confidence_level"), (int, float))]
        percentages += described
        if not matches_rounded(literal, percentages):
            raise numeric_error(
                "El porcentaje no está disponible en los resultados agregados. No lo recalcules a partir de filas o frecuencias.",
                match[0],
            )


def structure_numbers(value):
    """Valores numéricos agregados de la estructura del libro (nunca valores de observaciones)."""
    if isinstance(value, bool):
        return []
    if isinstance(value, (int, float)):
        return [value]
    if isinstance(value, dict):
        return [n for item in value.values() for n in structure_numbers(item)]
    if isinstance(value, list):
        return [n for item in value for n in structure_numbers(item)]
    return []


def validate_overview_claims(text, context):
    """Cifras de la descripción inicial: deben proceder del resumen determinista del perfil."""
    overviews = [f["overview"] for f in (context or {}).get("files", []) if isinstance(f.get("overview"), dict)]
    overviews += [
        o for f in (context or {}).get("files", []) for o in f.get("sheet_overviews") or [] if isinstance(o, dict)
    ]
    if not overviews or (context or {}).get("analysis_results"):
        return
    from app.services.dataset_overview import overview_numbers, overview_percents

    allowed = [n for overview in overviews for n in overview_numbers(overview)]
    percents = [n for overview in overviews for n in overview_percents(overview)]
    # Cifras de la estructura del libro calculadas por Python (coberturas de claves, filas por hoja).
    structure = [
        n
        for f in (context or {}).get("files", [])
        for key in ("workbook_structure", "workbook_sheets")
        for n in structure_numbers(f.get(key))
    ]
    allowed += structure
    percents += structure
    nouns = r"registros|filas|columnas|variables|observaciones|casos|duplicad\w*|ausen\w*|faltantes|niveles|categor[ií]as|valores distintos"
    patterns = [
        r"(?i)\b(?:"
        + "|".join(DESCRIPTIVE_METRICS)
        + r"|rango|asimetr[ií]a)"
        + SUBJECT
        + r"\s*(?:es|fue|de|en|=|:|≈|aproximad[ao] de)\s*"
        + NUMBER,
        NUMBER + r"\s+(?:" + nouns + r")\b",
    ]
    for pattern in patterns:
        for match in re.finditer(pattern, text):
            if not matches_rounded(match.group(1), allowed):
                raise numeric_error(
                    "La descripción cita una cifra que no figura en el resumen del dataset. Usa solo las cifras de overview, con su redondeo.",
                    match[0],
                )
    for match in re.finditer(NUMBER + r"\s*%", text):
        if quantile_definition(text, match):
            continue
        if not matches_rounded(match.group(1), percents):
            raise numeric_error(
                "El porcentaje no figura en el resumen del dataset. No lo calcules: usa los porcentajes de overview.",
                match[0],
            )
