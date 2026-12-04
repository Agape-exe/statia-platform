"""Controles finitos sobre afirmaciones observadas; no sustituyen revisión científica."""

import re

from app.services.plan_capabilities import normalized
from app.services.planning_errors import PlanningError
from app.services.statistics.chart_shape import SKEW_SYMMETRIC

UUID = r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"
PLAN_NOUN = r"(?:propuestas?|plan(?:es)?|alternativas?)"
DELIVERY = re.compile(
    r"\b(?:(?:he|hemos|se ha|se han)(?: \w+){0,2} "
    r"(?:preparad[oa]|generad[oa]|cread[oa]|elaborad[oa]|estructurad[oa]|guardad[oa]|dejado|adjuntado)|"
    r"prepare|genere|cree|elabore|estructure|guarde|preparamos|generamos|creamos|elaboramos|"
    r"(?:qued(?:a|an|o|aron)|est(?:a|an)|ya (?:hay|tienes|puedes ver))\b.{0,90}\b(?:listas?|disponibles?|guardadas?)|"
    rf"ya (?:hay|tienes|puedes ver)\b.{{0,60}}\b{PLAN_NOUN}|aqui (?:esta|estan|tienes))\b"
)
CARD_REVIEW = re.compile(
    r"\b(?:acept|aprob|confirm|revis|rechaz)\w*\b.{0,80}\b(?:en|desde) "
    r"(?:(?:la|las|su|sus|tu|tus) )?(?:propia |correspondiente )?tarjetas?\b"
)


def validate_proposal_text(reply, *, document=False):
    if not reply.proposals and (
        reply.suggested_stage == "proposal" or reply.confirmation_required and not reply.goal_change
    ):
        raise PlanningError(
            "proposal_missing", "La respuesta señala una propuesta sin devolver su objeto estructurado."
        )
    text = normalized(". ".join([reply.response, *reply.questions, *reply.warnings]))
    if document:
        text = re.sub(r"«[^»]+»", "", text)  # Las citas documentales se verifican por separado.
    for sentence in re.split(r"[.!?]", text):
        mentions_plan = re.search(rf"\b{PLAN_NOUN}\b", sentence)
        if mentions_plan:
            if (
                not re.search(r"\bno\b", sentence)
                and re.search(r"\b(?:acept|aprob|confirm)\w*", sentence)
                and re.search(r"\b(?:en|desde) (?:el )?(?:modulo )?contexto\b", sentence)
            ):
                raise PlanningError(
                    "response_content",
                    "Las propuestas estadísticas se aceptan en el asistente. En Contexto se guarda el documento de investigación.",
                )
        claim = CARD_REVIEW.search(sentence) or (DELIVERY.search(sentence) if mentions_plan else None)
        if (
            not reply.proposals
            and claim
            and not re.search(
                r"\b(?:no|nunca)\s+(?:(?:la|las|lo|los|se|te|aun|todavia)\s+)*$", sentence[: claim.start()]
            )
        ):
            raise PlanningError(
                "proposal_missing", "No anuncies propuestas listas si no devuelves sus objetos estructurados."
            )


def result_ids(context):
    ids = set()
    for result in (context or {}).get("analysis_results", []):
        ids.add(result.get("run_id"))
        ids.update(c.get("completed_run_id") for c in result.get("component_states", []))
    return {value for value in ids if isinstance(value, str) and re.fullmatch(UUID, value, re.I)}


def validate_explanation(text, context):
    context = context or {}
    literal = normalized(text)
    known = result_ids(context)
    research = context.get("research_context")
    if research and context.get("project_mode") == "thesis":
        document = research.get("document", {})
        if document.get("general_objective") or document.get("specific_objectives"):
            if re.search(r"objetivos?.{0,80}(?:no (?:estan? |se han? )?guardad|todavia no.{0,15}guardad)", literal):
                raise PlanningError(
                    "response_content",
                    "El Contexto vigente ya contiene objetivos confirmados. Reconoce su revisión; no afirmes que faltan guardar.",
                )
    for match in re.finditer(r"\brun_id`?\s*[:=]?\s*`?(" + UUID + r")", text, re.I):
        if match[1] not in known:
            raise PlanningError(
                "response_content",
                "No inventes identificadores de ejecución. Usa método y fecha disponibles u omite la referencia.",
            )
    if re.search(
        r"run_id`?\s*[:=]?\s*`?(?:archivo del proyecto|\[valor omitido\]|<[^>]+>|pendiente|desconocido)", literal
    ):
        raise PlanningError("response_content", "Omite marcadores de posición: no identifican una ejecución real.")
    if context.get("project_mode") == "general":
        for sentence in re.split(r"[.!?\n]", literal):
            if (
                re.search(r"(?:revis|confirm|acept|guard)\w*", sentence)
                and re.search(r"(?:en|desde) el modulo contexto", sentence)
                and not re.search(r"\bno\b", sentence)
            ):
                raise PlanningError(
                    "response_content",
                    "Los proyectos generales no tienen módulo Contexto. Indica revisar y aceptar la propuesta en esta conversación.",
                )
    if context.get("project_mode") == "thesis" and not context.get("research_context"):
        for sentence in re.split(r"[.!?\n]", literal):
            if (
                re.search(r"he (?:registrado|guardado|actualizado) (?:tu |el )?(?:objetivo|contexto)", sentence)
                and "conversacion" not in sentence
                and not re.search(r"\bno\b", sentence)
            ):
                raise PlanningError(
                    "response_content",
                    "Aclara que el objetivo solo se considera en esta conversación y no está guardado en el módulo Contexto.",
                )
    if not context.get("analysis_results"):
        return
    validate_chart_inventory(literal, context)
    components = [c for result in context["analysis_results"] for c in result.get("components", [])]
    computed = any(
        "skewness" in c.get("statistics", {})
        or any(
            any(
                "asimetr" in normalized(column) or "skewness" in normalized(column)
                for column in table.get("columns", [])
            )
            for table in c.get("tables", [])
        )
        for c in components
    )
    if computed:
        return
    # El descriptor del histograma respalda una asimetría solo si la afirmación coincide con la calculada.
    described = [
        chart["shape"]["skewness"]
        for c in components
        for chart in c.get("charts", [])
        if isinstance(chart.get("shape"), dict) and isinstance(chart["shape"].get("skewness"), (int, float))
    ]
    for sentence in re.split(r"[.!?\n]", literal):
        if not (
            re.search(r"asimetr", sentence)
            and re.search(r"evidencia|demuestra|confirma", sentence)
            and not re.search(r"\bno\b|insuficiente|no basta|no permite|podria|requiere|sin evidencia", sentence)
        ):
            continue
        sign = 1 if re.search(r"positiv|derecha", sentence) else -1 if re.search(r"negativ|izquierda", sentence) else 0
        if any(abs(value) >= SKEW_SYMMETRIC and (not sign or value * sign > 0) for value in described):
            continue
        detail = (
            f" El descriptor del histograma registra una asimetría de {', '.join(map(str, described))}"
            f" (aproximadamente simétrica si es menor que {SKEW_SYMMETRIC} en valor absoluto)."
            if described
            else ""
        )
        raise PlanningError(
            "response_content",
            "La media y la mediana no confirman asimetría ni su intensidad. Distingue la hipótesis de un hecho calculado y no inventes medidas."
            + detail,
        )


CHART_KINDS = {
    "dispersion": "dispersión",
    "caja": "caja",
    "cajas": "caja",
    "histograma": "histograma",
    "barras": "barras",
    "matriz": "matriz de correlaciones",
    "mapa": "mapa de frecuencias",
}
CHART_DENIAL = re.compile(
    r"\b(?:no (?:hay|existe|existen|tengo|tenemos|dispongo de|disponemos de|cuento con|contamos con|se (?:guardo|guardaron|genero|generaron|incluye|incluyen|dispone de))"
    r")\s+(?:(?:un|una|el|los|las|ningun|ninguna|algun|alguna|grafico|graficos)\s+)*"
    r"(?:grafico|graficos|histograma|diagrama|figura)s?(?:\s+de\s+(\w+))?"
)


# Una negación acotada a variables que no se representaron no niega el inventario guardado:
# «no hay gráficos de las variables categóricas porque no formaban parte de la exploración».
OTHER_VARIABLES = re.compile(
    r"categor|otras variables|resto de (?:las )?variables|no (?:se )?(?:incluid|analizad|seleccionad|represent)|"
    r"fuera (?:de la|del) (?:exploracion|analisis)"
)


def charted_labels(context):
    return {
        normalized(str(chart.get(field, "")))
        for result in context.get("analysis_results", [])
        for component in result.get("components", [])
        for chart in component.get("charts", [])
        for field in ("title", "x", "y")
    } | {
        normalized(str(variable))
        for result in context.get("analysis_results", [])
        for component in result.get("components", [])
        for variable in component.get("variables", [])
    }


def validate_chart_inventory(literal, context):
    """El texto no puede negar un gráfico que el inventario guardado sí lista."""
    kinds = {
        normalized(str(chart.get("kind", "")))
        for result in context.get("analysis_results", [])
        for component in result.get("components", [])
        for chart in component.get("charts", [])
        if "missing" not in chart
    }
    if not kinds:
        return
    labels = charted_labels(context)
    for match in CHART_DENIAL.finditer(literal):
        named = CHART_KINDS.get(match[1] or "")
        if "histograma" in match[0]:
            named = "histograma"
        if named and normalized(named) not in kinds and "" not in kinds:
            continue
        clause = re.split(r"[.!?;\n]", literal[match.start() :], maxsplit=1)[0]
        cited = re.findall(r"`([^`]+)`", clause)
        if OTHER_VARIABLES.search(clause) or (
            cited and all(not any(normalized(name) in label for label in labels) for name in cited)
        ):
            continue
        raise PlanningError(
            "chart_inventory",
            "El resultado incluye gráficos guardados en charts. No afirmes que no existen; descríbelos con su descriptor shape o indica que shape_missing limita la descripción.",
        )
