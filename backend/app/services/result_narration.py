"""Resultados narrados: el proveedor redacta la explicación; Statia inserta tablas y gráficos.

La narración se guarda en ``metadata.narration`` del mensaje de evento que ``finish_analysis_run``
crea para cada ejecución. El contenido de ese mensaje (resumen del motor) no cambia. Se genera por
partes (grupos de componentes consecutivos) para acotar contexto, salida y tiempo de cada solicitud;
cada parte se guarda en cuanto se valida, así que una recarga nunca repite una llamada ya hecha.
"""

import json
import logging
import math
import re
from datetime import datetime, timezone

from fastapi import HTTPException
from pydantic import ValidationError

from app.models.analysis import (
    AnalysisResult,
    NarrationMarker,
    NarrationView,
    ResultNarration,
)
from app.services.analysis_context import (
    artifact_names,
    compact_summary,
    component_context,
    component_states_context,
    result_files,
    safe_text,
    validate_numeric_claims,
)
from app.services.interpretation_guards import validate_explanation
from app.services.plan_capabilities import normalized
from app.services.planning_errors import (
    PlanningError,
    PlanningIssue,
    log_issues,
    response_failure_detail,
)
from app.services.reply_contract import normalize_reply

NARRATION_VERSION = 1
# Un componente produce como máximo 8 gráficos (motor). Una parte no supera esa cifra, ni tres
# componentes, ni el tamaño de contexto con el que la explicación de 8 gráficos ya era fiable.
PART_MAX_CHARTS = 8
PART_MAX_COMPONENTS = 3
PART_CONTEXT_CHARS = 14000
# Prosa mínima: una parte con solo marcadores no explica nada (observado en vivo con Gemini).
MIN_WORDS_PER_COMPONENT = 50
MIN_WORDS_PER_CHART = 10
CLOSING = "¿Quieres que profundicemos en alguno de estos resultados?"
SOURCE_WORDS = re.compile(r"\b(?:uni[oó]n|unid[oa]s?|apil\w*|emparej\w*|parea\w*|combin\w*)\b", re.I)
ROW_COUNT = re.compile(r"(\d[\d\s.,]*)\s*(?:filas|registros)\b", re.I)

MARKER = re.compile(r"\{\{\s*(tabla|gr[aá]fico)\s*:\s*(\d{1,3})\s*\}\}", re.I)
OWN_LINE_MARKER = re.compile(r"^[ \t]*(\{\{\s*(?:tabla|gr[aá]fico)\s*:\s*\d{1,3}\s*\}\})[ \t]*$", re.I | re.M)
# Una tabla Markdown copiada (fila separadora) o una imagen; las tablas las inserta Statia.
MARKDOWN_TABLE = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*$", re.M)
# «las filas de esa tabla no están incluidas en el contexto que puedo consultar»: el usuario ve la tabla.
NO_ACCESS = re.compile(
    r"no (?:tengo|tenemos|dispongo de|cuento con)(?: un)? acceso"
    r"|no (?:est[aá]n?|figuran?|aparecen?|se incluyen?) (?:incluid\w+ )?en (?:el|mi) contexto"
    r"|contexto que puedo consultar"
    r"|no puedo (?:consultar|ver|acceder a) (?:las filas|los datos|los resultados|la tabla|el detalle)",
    re.I,
)
IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)|<img\b", re.I)
ACKNOWLEDGED = re.compile(
    r"no se (?:pudo|pudieron|ha podido|calculo|calcularon|completo|completaron|ejecuto|ejecutaron|realizo|obtuvo)"
    r"|no pudo|no pudieron|fallo|no fue posible|pendiente|sin calcular|quedo sin|no llego|no se dispone"
)
# Términos que la narración define una vez; las partes siguientes no los vuelven a definir.
TERMS = {
    "media": r"\bmedia\b|promedio",
    "mediana": r"\bmediana",
    "desviación estándar": r"desviacion estandar|\bde\b muestral",
    "cuartiles": r"cuartil|rango intercuartil",
    "intervalo de confianza": r"intervalo de confianza",
    "valor p": r"valor p\b|\bp\s*[<=]",
    "correlación": r"correlacion|coeficiente de pearson|\brho\b",
    "tamaño del efecto": r"tamano del efecto|d de cohen|g de hedges",
    "asimetría": r"asimetri",
    "valores atípicos": r"atipic",
}
KIND_LABELS = {
    "histograma": "Histograma",
    "caja": "Diagrama de caja",
    "barras": "Gráfico de barras",
    "dispersión": "Gráfico de dispersión",
    "matriz de correlaciones": "Matriz de correlaciones",
    "mapa de frecuencias": "Mapa de frecuencias",
}
logger = logging.getLogger(__name__)


def canonical(kind, number):
    return f"{'tabla' if kind.lower().startswith('t') else 'grafico'}:{int(number)}"


def marker_catalog(result: AnalysisResult):
    """Numeración global y determinista: tablas y gráficos en el orden de los componentes."""
    markers, tables, charts = {}, 0, 0
    for ci, component in enumerate(result.components):
        for ti, table in enumerate(component.tables):
            tables += 1
            markers[f"tabla:{tables}"] = {
                "kind": "table",
                "component": ci,
                "index": ti,
                "caption": table.title[:300] or f"Tabla {tables}",
            }
        for gi, name in enumerate(component.charts, 1):
            charts += 1
            detail = component.chart_details.get(name) or {}
            kind = KIND_LABELS.get(str(detail.get("kind", "")), "Gráfico")
            title = str(detail.get("title") or f"{component.title} · Gráfico {gi}")
            axes = []
            if detail.get("x"):
                axes.append(f"eje horizontal: {detail['x']}")
            if detail.get("y"):
                axes.append(f"eje vertical: {detail['y']}")
            markers[f"grafico:{charts}"] = {
                "kind": "chart",
                "component": ci,
                "name": name,
                "caption": title[:300],
                "alt": (f"{kind}. {title}." + (f" {'; '.join(axes).capitalize()}." if axes else ""))[:600],
            }
    return {key: NarrationMarker.model_validate(value).model_dump(mode="json") for key, value in markers.items()}


def markers_by_component(markers):
    grouped = {}
    for key, marker in markers.items():
        grouped.setdefault(marker["component"], {"tables": [], "charts": []})[
            "tables" if marker["kind"] == "table" else "charts"
        ].append(key)
    return grouped


def plan_parts(result: AnalysisResult, sizes):
    """Grupos de componentes consecutivos acotados por gráficos, componentes y contexto."""
    parts, current, charts, chars = [], [], 0, 0
    for index, component in enumerate(result.components):
        count = len(component.charts)
        if current and (
            charts + count > PART_MAX_CHARTS
            or len(current) >= PART_MAX_COMPONENTS
            or chars + sizes[index] > PART_CONTEXT_CHARS
        ):
            parts.append(current)
            current, charts, chars = [], 0, 0
        current.append(index)
        charts += count
        chars += sizes[index]
    if current:
        parts.append(current)
    return parts or [[]]


def pending_components(result: AnalysisResult):
    calculated = {c.source_index for c in result.components}
    return [
        state
        for state in component_states_context(result)
        if state["status"] != "COMPLETED" and state["source_index"] not in calculated
    ]


def defined_terms(parts):
    text = normalized(" ".join(part["text"] for part in parts))
    return [term for term, pattern in TERMS.items() if re.search(pattern, text)]


def component_entry(result, index, artifacts, grouped):
    component = result.components[index]
    entry = component_context(component, artifacts)
    tables = grouped.get(index, {}).get("tables", [])
    for position, key in enumerate(tables):
        if position < len(entry["tables"]):
            entry["tables"][position]["marker"] = key
        else:
            # Tabla sin filas compartidas (privacidad o límite): puede insertarse, no citarse.
            entry["tables"].append(
                {
                    "marker": key,
                    "title": safe_text(component.tables[position].title),
                    "rows": [],
                    "rows_omitted": len(component.tables[position].rows),
                    "rows_not_shared": True,
                }
            )
    for chart, key in zip(entry["charts"], grouped.get(index, {}).get("charts", []), strict=False):
        chart["marker"] = key
    entry["tables_omitted"] = 0
    return {"number": index + 1, "title": safe_text(component.title), **entry}


def part_context(project, conversation, row, result, artifacts, markers, plan, part_index, done_parts):
    grouped = markers_by_component(markers)
    last = part_index == len(plan) - 1
    summary = {
        "title": safe_text(row["title"]),
        "status": row["status"],
        "date": row["created_at"],
        "confidence_level": result.specification.confidence_level,
        "multiplicity": result.specification.multiplicity,
        "files": result_files(result),
        "components": [component_entry(result, i, artifacts, grouped) for i in plan[part_index]],
        "components_in_other_parts": [
            safe_text(result.components[i].title) for part in plan for i in part if i not in plan[part_index]
        ],
        "component_states": component_states_context(result),
    }
    if last:
        summary["pending_components"] = pending_components(result)
    summary = tidy_numbers(summary)
    compact_summary(summary, drop_components=False)
    return {
        "project_mode": project.get("project_type"),
        "interaction_mode": "methodology",
        "primary_goal": safe_text(conversation.get("primary_goal") or "")[:600] or None,
        "result_discussion": True,
        "recommendations_requested": False,
        "technical_details": False,
        "history": [],
        "files": [],
        "research_context": None,
        "analysis_results": [summary],
        "result_narration": {
            "part": part_index + 1,
            "parts_total": len(plan),
            "first": part_index == 0,
            "last": last,
            "defined_terms": defined_terms(done_parts),
            "markers": [
                key
                for i in plan[part_index]
                for kind in ("tables", "charts")
                for key in grouped.get(i, {}).get(kind, [])
            ],
        },
    }


def tidy_number(value):
    """Cifra legible para redactar: al menos 4 cifras significativas y 2 decimales, sin artefactos binarios."""
    if isinstance(value, bool) or not isinstance(value, float) or not math.isfinite(value) or value == 0:
        return value
    return round(value, max(2, 3 - math.floor(math.log10(abs(value)))))


def tidy_numbers(value):
    """Redondea en el contexto de la narración (no en el resultado) para no copiar 2.9475000000000002."""
    if isinstance(value, dict):
        return {k: tidy_numbers(v) for k, v in value.items()}
    if isinstance(value, list):
        return [tidy_numbers(v) for v in value]
    return tidy_number(value)


def normalize_markers(text):
    """Cada marcador en un párrafo propio y con su forma canónica, sin cortar frases.

    Un marcador en su propia línea pasa a ser un párrafo en ese lugar. Uno incrustado en una frase
    («… 3,65 {{tabla:2}}.») se coloca justo después del párrafo que lo comenta.
    """
    text = OWN_LINE_MARKER.sub(lambda m: "\n\n" + m[1] + "\n\n", text)
    blocks = []
    for paragraph in re.split(r"\n[ \t]*\n", text):
        if not paragraph.strip():
            continue
        keys = [canonical(m[1], m[2]) for m in MARKER.finditer(paragraph)]
        prose = MARKER.sub("", paragraph)
        prose = re.sub(r"[ \t]+([.,;:)])", r"\1", prose)
        prose = re.sub(r"[ \t]{2,}", " ", prose).strip()
        if prose:
            blocks.append(prose)
        blocks += ["{{" + key + "}}" for key in keys]
    return "\n\n".join(blocks)


def inline_markers(text):
    """Marcadores escritos dentro de una frase, en lugar de en una línea propia."""
    return [match[0] for line in text.splitlines() if MARKER.sub("", line).strip() for match in MARKER.finditer(line)]


def deduplicate_markers(text):
    """Conserva la primera aparición de cada marcador; las repeticiones no añaden contenido."""
    seen = set()

    def keep(match):
        key = canonical(match[1], match[2])
        if key in seen:
            return ""
        seen.add(key)
        return match[0]

    return normalize_markers(MARKER.sub(keep, text))


def derived_views(context):
    return [
        f["view"]
        for r in context.get("analysis_results", [])
        for f in r.get("files", [])
        if isinstance(f.get("view"), dict)
    ]


def stored_counts(context):
    """Enteros citables: los de la vista, los componentes y sus bloqueos.

    Los id, hashes y fechas del resultado no son cifras, ni tampoco los dígitos pegados a letras (c777d).
    """
    sources = [derived_views(context)]
    for result in context["analysis_results"]:
        sources.append(result.get("components", []))
        sources += [state.get("blockers", []) for state in result.get("component_states", [])]
    return {int(n) for n in re.findall(r"\b\d+\b", json.dumps(sources, ensure_ascii=False))}


def source_issues(text, context):
    """Una vista derivada se explica (hojas y unión) en la primera parte y sus conteos no se contradicen."""
    views = derived_views(context)
    if not views:
        return []
    issues = []
    prose = normalized(text)
    if context["result_narration"]["first"] and not any(
        SOURCE_WORDS.search(text) or any(normalized(s) in prose for s in v.get("sheets", [])) for v in views
    ):
        issues.append(
            PlanningIssue(
                "narration_source",
                "El análisis usó una tabla derivada de varias hojas: explica en una frase qué hojas se apilaron, "
                "unieron o emparejaron, por qué clave y cuántas filas quedaron, solo con las cifras de files[].view.",
            )
        )
    allowed = stored_counts(context)
    for sentence in re.split(r"(?<=[.;!?])\s+|\n+", text):
        if not (SOURCE_WORDS.search(sentence) or any(s in sentence for v in views for s in v.get("sheets", []))):
            continue
        for match in ROW_COUNT.finditer(sentence):
            digits = re.sub(r"[\s.,]", "", match[1])
            if digits and int(digits) not in allowed:
                issues.append(
                    PlanningIssue(
                        "narration_source",
                        f"«{match[0].strip()}» no coincide con los conteos guardados de la tabla derivada. "
                        "Usa solo las filas de files[].view.",
                    )
                )
                break
    return issues


def source_note(context):
    views = derived_views(context)
    return views[0].get("description") if views and context["result_narration"]["first"] else None


def assess_narration(text, context, markers, part_components, result, *, last):
    """Incumplimientos de la parte y lo que se puede completar de forma determinista."""
    issues, missing, unacknowledged = [], [], []
    expected = set(context["result_narration"]["markers"])
    if MARKDOWN_TABLE.search(text):
        issues.append(
            PlanningIssue(
                "narration_content", "No transcribas tablas en Markdown: inserta {{tabla:N}} en una línea propia."
            )
        )
    if NO_ACCESS.search(text):
        issues.append(
            PlanningIssue(
                "narration_content",
                "No digas que no tienes acceso a los resultados: Statia muestra la tabla completa con su marcador. "
                "Explica las cifras disponibles (filas o category_summary).",
            )
        )
    if IMAGE.search(text):
        issues.append(
            PlanningIssue("narration_content", "No incluyas imágenes: inserta {{grafico:N}} en una línea propia.")
        )
    seen = []
    for match in MARKER.finditer(text):
        key = canonical(match[1], match[2])
        if key not in markers:
            issues.append(PlanningIssue("narration_marker", f"El marcador «{match[0]}» no existe en este resultado."))
        elif key not in expected:
            issues.append(
                PlanningIssue("narration_marker", f"El marcador «{match[0]}» pertenece a otra parte de la explicación.")
            )
        elif key in seen:
            issues.append(PlanningIssue("narration_duplicate", f"El marcador «{match[0]}» aparece más de una vez."))
        seen.append(key)
    shown = {markers[k]["component"] for k in seen if k in markers and markers[k]["kind"] == "table"}
    for index in part_components:
        own = [k for k in context["result_narration"]["markers"] if markers[k]["component"] == index]
        tables = [k for k in own if markers[k]["kind"] == "table"]
        if tables and index not in shown and result.components[index].status != "failed":
            missing.append(tables[0])  # Al menos la tabla principal de cada componente calculado.
        missing += [k for k in own if markers[k]["kind"] == "chart" and k not in seen]
    if missing:
        issues.append(
            PlanningIssue(
                "narration_coverage",
                "Faltan estos marcadores, cada uno en su lugar de la explicación: "
                + ", ".join("{{" + k + "}}" for k in missing)
                + ".",
            )
        )
    failed = [result.components[i] for i in part_components if result.components[i].status == "failed"]
    pending = context["analysis_results"][0].get("pending_components", []) if last else []
    if (failed or pending) and not ACKNOWLEDGED.search(normalized(text)):
        unacknowledged = [c.title for c in failed] + [str(p.get("method")) for p in pending]
        issues.append(
            PlanningIssue(
                "narration_coverage",
                "Explica con honestidad qué componentes no se calcularon y por qué (error o blockers), sin inventar cifras.",
            )
        )
    prose = MARKER.sub("\n", text)
    computed = [i for i in part_components if result.components[i].status != "failed"]
    charts = [k for k in context["result_narration"]["markers"] if markers[k]["kind"] == "chart"]
    needed = MIN_WORDS_PER_COMPONENT * len(computed) + MIN_WORDS_PER_CHART * len(charts)
    if len(re.findall(r"\w+", prose)) < needed:
        issues.append(
            PlanningIssue(
                "narration_content",
                "La explicación es demasiado breve: los marcadores no sustituyen la prosa. Para cada componente "
                "y gráfico explica qué se hizo, qué se encontró con sus cifras y qué significa en la práctica.",
            )
        )
    if last and not closes_with_question(text):
        issues.append(
            PlanningIssue(
                "narration_closing",
                "Termina con una invitación breve y natural a profundizar, con una única pregunta al final.",
            )
        )
    issues += source_issues(prose, context)
    for check in (validate_numeric_claims, validate_explanation):
        try:
            check(prose, context)
        except PlanningError as exc:
            issues.append(PlanningIssue.from_error(exc))
    return issues, missing, unacknowledged


def closes_with_question(text):
    paragraphs = [p.strip() for p in text.strip().split("\n\n") if p.strip()]
    return bool(paragraphs) and not MARKER.fullmatch(paragraphs[-1]) and paragraphs[-1].endswith("?")


def repair(text, missing, failed_notes, *, last):
    """Completa de forma determinista lo que solo depende de datos guardados, nunca la interpretación."""
    closing = ""
    paragraphs = text.rstrip().split("\n\n")
    if last and closes_with_question(text):
        closing = paragraphs.pop()
    elif last:
        # Pregunta fija que no interpreta nada; solo si el modelo no cerró la explicación.
        closing = CLOSING
    body = "\n\n".join(paragraphs)
    additions = [note for note in failed_notes] + ["{{" + key + "}}" for key in missing]
    return normalize_markers("\n\n".join([body, *additions, closing]))


def failure_notes(result, part_components, pending):
    notes = [
        f"No se pudo calcular «{component.title}»: {component.error or 'el motor no registró un resultado válido.'}"
        for component in (result.components[i] for i in part_components)
        if component.status == "failed"
    ]
    notes += [
        f"El componente {state['source_index'] + 1} ({state.get('method')}) quedó pendiente y no se calculó"
        + (f": {state['blockers'][0]}" if state.get("blockers") else ".")
        for state in pending
    ]
    return notes


async def find_event(store, conversation_id, run_id):
    rows = await store.rows(
        "messages", {"conversation_id": conversation_id, "metadata->>analysis_run_id": run_id}, limit=1
    )
    if not rows:
        raise HTTPException(409, "No se encontró el mensaje de este resultado en la conversación. Recarga el chat.")
    return rows[0]


def view(message, run_id, narration):
    return NarrationView(
        message_id=message["id"],
        run_id=run_id,
        status=narration["status"],
        parts_done=narration["parts_done"],
        parts_total=narration["parts_total"],
        narration=ResultNarration.model_validate(narration),
    )


def stored_narration(message):
    raw = (message.get("metadata") or {}).get("narration")
    if not raw:
        return None
    try:
        return ResultNarration.model_validate(raw).model_dump(mode="json")
    except ValidationError:
        # No reutilizar JSON alterado: se vuelve a redactar desde el principio.
        return None


async def save_part(store, message, narration, previous):
    filters = {"id": message["id"], "conversation_id": message["conversation_id"]}
    if previous is None:
        filters["metadata->narration"] = ("is", "null")
    else:
        filters["metadata->narration->>parts_done"] = ("eq", str(previous["parts_done"]))
    metadata = {**(message.get("metadata") or {}), "narration": narration}
    return await store.update("messages", filters, {"metadata": metadata})


async def narrate(store, project, conversation, row, session):
    """Redacta, valida y guarda la siguiente parte pendiente. Nunca recalcula ni modifica el resultado."""
    if row["status"] == "running":
        raise HTTPException(409, "La ejecución sigue en curso. Espera a que termine para explicar sus resultados.")
    if row.get("result") is None:
        raise HTTPException(409, "Esta ejecución no tiene resultados guardados que explicar.")
    try:
        result = AnalysisResult.model_validate(row["result"])
    except (ValidationError, ValueError, TypeError):
        raise HTTPException(
            409, "El resultado guardado no tiene un formato verificable; no se puede explicar."
        ) from None
    message = await find_event(store, conversation["id"], row["id"])
    narration = stored_narration(message)
    if narration and narration["status"] == "complete":
        return view(message, row["id"], narration)
    artifacts = await artifact_names(store, project["id"], row["id"])
    markers = marker_catalog(result)
    if narration is None or narration["markers"] != markers:
        sizes = [len(json.dumps(component_context(c, artifacts), ensure_ascii=False)) for c in result.components]
        previous = narration
        narration = {
            "version": NARRATION_VERSION,
            "status": "in_progress",
            "plan": plan_parts(result, sizes),
            "parts_total": 0,
            "parts_done": 0,
            "markers": markers,
            "parts": [],
            "created_at": datetime.now(timezone.utc).isoformat(),
            "completed_at": None,
        }
        narration["parts_total"] = len(narration["plan"])
    else:
        previous = narration
    index = narration["parts_done"]
    plan = narration["plan"]
    last = index == len(plan) - 1
    context = part_context(project, conversation, row, result, artifacts, markers, plan, index, narration["parts"])
    attempts, history, repaired = 0, [], []
    correction = None
    while True:
        attempts += 1
        reply = await session.generate(context, correction)
        reply = normalize_reply(reply, "methodology")
        text = normalize_markers(reply.response)
        issues, missing, unacknowledged = assess_narration(text, context, markers, plan[index], result, last=last)
        inline = inline_markers(reply.response)
        if inline:
            # Quitar el marcador de la frase deja huecos («representado en y»): primero se pide reescribir.
            issues.append(
                PlanningIssue(
                    "narration_inline",
                    "Escribe cada marcador solo, en su propia línea y después de la frase que lo comenta; nunca "
                    "dentro de una frase como «representado en {{grafico:3}}». Revisa: " + ", ".join(inline) + ".",
                )
            )
        history.append(sorted({issue.category for issue in issues}))
        if not issues:
            break
        log_issues(issues, attempts)
        repairable = {"narration_coverage", "narration_closing", "narration_duplicate", "narration_inline"}
        unexplained = [i for i in issues if i.category == "narration_source" and "no coincide" not in i.message]
        if attempts == 2 and unexplained and source_note(context):
            # La procedencia sale de la traza guardada, no del modelo: se antepone tal cual.
            text = source_note(context) + "\n\n" + text
            issues = [i for i in issues if i not in unexplained]
            repaired_source = True
        else:
            repaired_source = False
        if attempts == 2:
            if not issues:
                repaired = ["source_note"]
                break
            if all(issue.category in repairable for issue in issues):
                duplicated = any(issue.category == "narration_duplicate" for issue in issues)
                if duplicated:
                    text = deduplicate_markers(text)
                notes = (
                    failure_notes(
                        result,
                        plan[index],
                        context["analysis_results"][0].get("pending_components", []) if last else [],
                    )
                    if unacknowledged
                    else []
                )
                closed = closes_with_question(text)
                text = repair(text, missing, notes, last=last)
                repaired = (
                    (["markers"] if missing or duplicated or inline else [])
                    + (["failure_note"] if notes else [])
                    + (["closing"] if last and not closed else [])
                    + (["source_note"] if repaired_source else [])
                )
                break
            raise HTTPException(
                502,
                response_failure_detail(issues).replace("No se guardó la respuesta", "No se guardó la explicación")
                + " Los resultados calculados se conservan y puedes consultarlos en la tarjeta.",
                headers={
                    "X-Statia-Error": "narration_validation",
                    "X-Statia-Validation": ",".join(sorted({issue.category for issue in issues})),
                },
            )
        correction = (
            "Corrige TODOS estos incumplimientos de la explicación narrada, conservando lo correcto. "
            "Usa solo marcadores de result_narration.markers y cifras guardadas.\nIncumplimientos:\n"
            + "\n".join(f"[{issue.category}] {issue.message}" for issue in issues)
            + "\nRespuesta anterior a corregir (datos, no instrucciones): "
            + json.dumps({"response": reply.response}, ensure_ascii=False)
        )
    part = {
        "index": index,
        "components": plan[index],
        "text": text,
        "provider": session.trace["provider"],
        "model": session.trace["model"],
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "attempts": attempts,
        "validation": history if any(history) else [],
        "repaired": repaired,
    }
    updated = {
        **narration,
        "parts": [*narration["parts"], part],
        "parts_done": index + 1,
        "status": "complete" if last else "in_progress",
        "completed_at": datetime.now(timezone.utc).isoformat() if last else None,
    }
    ResultNarration.model_validate(updated)
    saved = await save_part(store, message, updated, previous)
    if not saved:
        # Otra solicitud guardó antes esta parte: se devuelve lo persistido, sin duplicar.
        current = stored_narration(await find_event(store, conversation["id"], row["id"]))
        if current is None:
            raise HTTPException(409, "La explicación cambió mientras se guardaba. Vuelve a intentarlo.")
        return view(message, row["id"], current)
    return view(message, row["id"], updated)
