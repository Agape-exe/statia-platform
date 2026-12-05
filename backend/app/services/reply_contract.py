"""Contrato de respuesta según intención y normalizaciones estrictamente equivalentes."""

import json
import re

from pydantic import ValidationError

from app.models.chat import AssistantReply, Plan
from app.services.conversation_text import normalize
from app.services.plan_capabilities import LABELS

NON_PLANNING = {"understanding", "methodology", "document"}
MAX_PROPOSALS = 4


class ContractViolation(ValueError):
    """La respuesta no cumple el contrato. `rules` solo nombra campos y reglas, nunca valores."""

    def __init__(self, rules):
        self.rules = tuple(rules) or ("respuesta: formato no válido",)
        super().__init__("; ".join(self.rules))


def contract_rules(error, limit=6):
    """Reglas incumplidas de un ValidationError: ruta del campo y regla, sin el valor recibido."""
    rules = []
    for item in error.errors():
        path = ".".join(str(part) for part in item.get("loc", ()) if not isinstance(part, int)) or "respuesta"
        ctx = item.get("ctx") or {}
        kind = item.get("type", "")
        if kind == "too_long":
            detail = f"máximo {ctx.get('max_length')} elementos"
        elif kind == "too_short":
            detail = f"mínimo {ctx.get('min_length')} elementos"
        elif kind.startswith("string_too_short"):
            detail = "texto vacío o demasiado corto"
        elif kind.startswith("string_too_long"):
            detail = "texto demasiado largo"
        elif kind == "missing":
            detail = "campo obligatorio ausente"
        elif kind in ("literal_error", "enum"):
            detail = "valor no permitido"
        elif kind == "extra_forbidden":
            detail = "campo no admitido"
        else:
            detail = "formato no válido"
        rules.append(f"{path}: {detail}")
    return list(dict.fromkeys(rules))[:limit]


def plan_violation(rules):
    if any(rule.startswith("components: máximo") for rule in rules):
        return (
            "Un plan admite como máximo cuatro componentes. Para repetir el análisis en varias secciones, hojas "
            "o vistas, devuelve una propuesta por sección o vista (hasta cuatro por turno)."
        )
    return "Incluye todos los campos obligatorios de la propuesta con el formato esperado: " + "; ".join(rules) + "."


def contract_correction(rules, previous=None):
    """Corrección para el proveedor tras una respuesta que no pasó el contrato (solo reglas)."""
    text = (
        "La respuesta anterior no cumplió el formato de Statia y no se pudo leer. Reglas incumplidas: "
        + "; ".join(rules)
        + ". Recuerda: como máximo cuatro propuestas por turno y cuatro componentes por plan; cada plan usa una "
        "sola vista de candidate_views; para repetir un análisis en varias secciones, hojas o pares de hojas, "
        "devuelve una propuesta por sección o vista. Textos obligatorios no vacíos."
    )
    return previous + "\n" + text if previous else text


def contract_failure_detail(rules, interaction_mode=None):
    """Mensaje al usuario, sin términos técnicos, cuando la corrección tampoco cumplió el contrato."""
    if interaction_mode in NON_PLANNING:
        return (
            "No pude completar la respuesta: el asistente devolvió dos veces un formato incompleto. "
            "No se guardó nada; puedes reintentar o reformular la pregunta."
        )
    if any(rule.startswith("proposals.components: máximo") for rule in rules):
        reason = "reunía en una sola propuesta más análisis de los que admite (hasta cuatro)"
    elif any(rule.startswith("proposals: máximo") for rule in rules):
        reason = "ofrecía más de cuatro propuestas a la vez"
    else:
        reason = "dejaba incompleta la propuesta"
    return (
        f"No pude plantear el análisis que pediste: el asistente {reason}, también al corregirlo. "
        "No se guardó ninguna propuesta. Puedes reintentar o pedirlo por partes, por ejemplo una sección u hoja "
        "cada vez."
    )


def parse_assistant_reply(text, interaction_mode=None, *, validate_plans_separately=False):
    try:
        return _parse(text, interaction_mode, validate_plans_separately=validate_plans_separately)
    except ValidationError as exc:
        raise ContractViolation(contract_rules(exc)) from None


def _parse(text, interaction_mode=None, *, validate_plans_separately=False):
    data = json.loads(text)
    if isinstance(data, dict):
        # Los avisos operativos pertenecen al servidor; el proveedor ya no los genera.
        data.pop("warnings", None)
    if isinstance(data, dict) and isinstance(data.get("proposals"), list):
        for plan in data["proposals"]:
            if isinstance(plan, dict):
                plan.pop("catalog_exploration", None)
            if not isinstance(plan, dict) or not isinstance(plan.get("expected_outputs"), list):
                continue
            for i, item in enumerate(plan["expected_outputs"]):
                if isinstance(item, dict) and set(item) == {"product", "component"}:
                    product, component = item["product"], item["component"]
                    if isinstance(product, str) and product in LABELS and component in ("plan", "1", "2", "3", "4"):
                        prefix = "" if component == "plan" else f"Componente {component}: "
                        plan["expected_outputs"][i] = prefix + LABELS[product]
    if interaction_mode in NON_PLANNING and isinstance(data, dict):
        # Los planes no solicitados jamás se validan, muestran ni persisten.
        # Conserva la contradicción de un anuncio estructurado sin objetos para
        # que la evaluación compartida pueda pedir una corrección.
        if data.get("proposals") or data.get("goal_change"):
            data["confirmation_required"] = False
            if data.get("suggested_stage") == "proposal":
                data["suggested_stage"] = "understanding"
        data.update(proposals=[], selected_variables=[], goal_change=False)
    elif validate_plans_separately and isinstance(data, dict):
        raw_plans = data.get("proposals")
        if isinstance(raw_plans, list) and raw_plans:
            # Un plan con un campo fuera de contrato no invalida a los demás: se señala su posición
            # y la regla incumplida para que la corrección sea concreta. Lo que excede el límite de
            # propuestas por turno se descarta con su propio motivo.
            plans, invalid, reasons = [], [], {}
            for index, raw in enumerate(raw_plans):
                if index >= MAX_PROPOSALS:
                    invalid.append(index)
                    reasons[index] = (
                        "Se admiten como máximo cuatro propuestas por turno.",
                        "proposals: máximo 4 elementos",
                    )
                    continue
                try:
                    plans.append(Plan.model_validate(raw))
                except ValidationError as exc:
                    invalid.append(index)
                    rules = contract_rules(exc)
                    reasons[index] = (plan_violation(rules), rules[0] if rules else None)
            result = AssistantReply.model_validate({**data, "proposals": plans})
            result._invalid_plan_positions = tuple(invalid)
            result._invalid_plan_reasons = reasons
            return result
    return AssistantReply.model_validate(data)


def normalize_reply(reply, interaction_mode):
    if interaction_mode in NON_PLANNING:
        return parse_assistant_reply(reply.model_dump_json(), interaction_mode)
    plans = []
    for plan in reply.proposals:
        if len(plan.components) == 1:
            step = plan.components[0]
            same_variables = step.variables == plan.variables
            if (
                not same_variables
                and step.procedure == "group_comparison"
                and len(step.variables) == len(plan.variables) == 2
                and {v.role for v in step.variables} == {"outcome", "group"}
            ):
                # Los roles identifican cada entrada; el orden del contraste
                # se conserva en comparison.groups, no en estas dos referencias.
                same_variables = step.variables == plan.variables[::-1]
            if (
                same_variables
                and not step.depends_on
                and step.method == plan.method
                and (step.procedure == plan.procedure or plan.procedure == "integral")
            ):
                # Un único paso redundante: mismas referencias, roles, método y decisiones.
                plan = plan.model_copy(update={"procedure": step.procedure, "components": []})
        plans.append(plan)
    return reply.model_copy(update={"proposals": plans})


def _words(text):
    return set(re.findall(r"\w+", normalize(text)))


def repeats_response(question, response):
    """Una pregunta ya formulada en la prosa no se vuelve a mostrar como viñeta."""
    literal = normalize(question)
    if not literal or literal in normalize(response):
        return True
    words = _words(question)
    for sentence in re.findall(r"[^.!?¿\n]*\?", response):
        other = _words(sentence)
        if words and other and len(words & other) / len(words | other) >= 0.7:
            return True
    return False


def tidy_questions(reply, interaction_mode):
    """Sin duplicados; en consultas sin propuestas, una sola pregunta de cierre dentro de la prosa."""
    questions = [q for q in reply.questions if not repeats_response(q, reply.response)]
    update = {"questions": questions}
    if interaction_mode in NON_PLANNING:
        response = reply.response
        if questions and "?" not in response and interaction_mode != "document":
            response = response.rstrip() + "\n\n" + questions[0]
        update.update(response=response, questions=[], clarification_required=False)
    return reply.model_copy(update=update)
