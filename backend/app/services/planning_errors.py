"""Códigos internos permitidos; mensajes/datos del proveedor nunca se registran."""
import logging
from dataclasses import dataclass

CATEGORIES = frozenset({
    'output_scope', 'output_capability', 'requested_scope',
    'column_reference', 'objective_variables', 'component_variables', 'variable_type',
    'measurement_scale', 'comparison_design', 'comparison_scope', 'effect_definition', 'independence',
    'essential_clarification', 'recommendation_coverage', 'cross_table_relation',
    'response_content', 'document_evidence', 'semantic_validation', 'internal_contract',
    'proposal_missing', 'proposal_limit', 'numeric_claim', 'chart_inventory',
    'narration_marker', 'narration_coverage', 'narration_content', 'narration_closing', 'narration_duplicate',
    'narration_inline',
})

FAILURE_DETAILS = {
    'proposal_missing': 'El proveedor no devolvió una propuesta estructurada para revisar.',
    'proposal_limit': 'El proveedor excedió la cantidad solicitada de propuestas.',
    'column_reference': 'La propuesta cita un dataset, una hoja o una columna que no se puede usar.',
    'objective_variables': 'Las variables del objetivo y del procedimiento no coinciden con la selección.',
    'component_variables': 'La selección de variables del plan y de sus procedimientos no coincide.',
    'essential_clarification': 'Quedó una decisión metodológica imprescindible sin resolver.',
    'output_scope': 'La propuesta incluye entregables cuyo alcance no se puede verificar.',
    'output_capability': 'El procedimiento no puede producir todos los entregables propuestos.',
    'measurement_scale': 'El tipo estadístico de la variable necesita confirmación.',
    'requested_scope': 'El plan no cumple el alcance estadístico solicitado.',
    'internal_contract': 'La respuesta no incluyó todos los campos obligatorios en el formato esperado.',
    'response_content': 'La respuesta incluyó una afirmación que Statia no pudo verificar.',
    'numeric_claim': 'La respuesta citó una cifra que no coincide con los datos guardados.',
}

# Motivos comprensibles de una consulta sin propuestas (explicación, orientación o documento).
# Solo describen la categoría: nunca incluyen cifras, valores ni texto del proveedor.
RESPONSE_FAILURES = {
    'numeric_claim': 'la respuesta citaba una cifra que no coincide con los resultados o el resumen guardados',
    'chart_inventory': 'la respuesta negaba un gráfico que sí está guardado',
    'independence': 'la respuesta daba por confirmada la independencia de las observaciones sin evidencia',
    'document_evidence': 'la respuesta atribuía al documento contenido que no aparece en los fragmentos consultados',
    'proposal_missing': 'la respuesta anunciaba una propuesta que no está disponible',
    'internal_contract': 'la respuesta no tenía el formato esperado',
    'response_content': 'la respuesta incluía una afirmación que no se pudo verificar con los datos guardados',
    'narration_marker': 'la explicación citaba tablas o gráficos que no existen en el resultado',
    'narration_coverage': 'la explicación omitía gráficos, tablas o componentes del resultado',
    'narration_content': 'la explicación copiaba tablas o imágenes o no explicaba los resultados',
    'narration_closing': 'la explicación no terminaba con una invitación a profundizar',
    'narration_duplicate': 'la explicación repetía tablas o gráficos',
    'narration_inline': 'la explicación insertaba tablas o gráficos dentro de las frases',
}


def response_failure_detail(issues):
    reasons = list(dict.fromkeys(RESPONSE_FAILURES.get(issue.category, RESPONSE_FAILURES['response_content'])
                                 for issue in issues))
    return ('El proveedor no pudo responder con evidencia suficiente: ' + '; '.join(reasons)
            + '. No se guardó la respuesta; puedes reintentar o reformular la pregunta.')


class PlanningError(ValueError):
    def __init__(self, category, message):
        self.category = category if category in CATEGORIES else 'semantic_validation'
        super().__init__(message)


@dataclass(frozen=True)
class PlanningIssue:
    category: str
    message: str
    plan_index: int | None = None
    # Regla incumplida (ruta del campo y tipo), sin valores del usuario ni del proveedor.
    rule: str | None = None

    @classmethod
    def from_error(cls, error, plan_index=None):
        category = error.category if isinstance(error, PlanningError) else 'semantic_validation'
        return cls(category, str(error), plan_index)

    def safe_metadata(self):
        return {'category': self.category, 'plan_index': self.plan_index}


def log_issues(issues, attempt):
    for issue in issues:
        logging.getLogger(__name__).warning('Planning validation attempt=%d plan_index=%s category=%s rule=%s',
                                            attempt, issue.plan_index, issue.category, issue.rule or '-')
