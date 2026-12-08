from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr

Stage = Literal['reuse', 'instrument', 'upload_instrument', 'upload_dataset', 'understanding', 'clarification', 'goal', 'proposal', 'ready']
ProviderId = Literal['gemini', 'openai']


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ConversationCreate(StrictModel):
    source_conversation_id: UUID | None = None
    # None: Terra por defecto o, para una nueva finalidad, el proveedor de la conversación de origen.
    provider: ProviderId | None = None


class ProviderChange(StrictModel):
    provider: ProviderId
    expected_provider: ProviderId


class Rename(StrictModel):
    title: str = Field(min_length=1, max_length=120)


class Turn(StrictModel):
    request_id: UUID
    content: str = Field(default="", max_length=6000)
    action: Literal['message', 'reuse', 'new_files', 'instrument_yes', 'instrument_no', 'instruments_done', 'files_ready', 'keep_goal', 'prepare_execution', 'clarify_execution', 'review_execution', 'request_descriptive', 'cancel_execution', 'workbook_structure'] = 'message'
    file_ids: list[UUID] = Field(default_factory=list, max_length=30)
    share_samples: bool = False
    share_instrument_text: bool = False
    execute_when_ready: bool | None = None
    proposal_id: UUID | None = None
    question_id: str | None = Field(default=None, max_length=64)
    answer: str | None = Field(default=None, max_length=240)
    # Corrección explícita de la estructura de un libro (acción workbook_structure).
    correction: 'WorkbookCorrection | None' = None


class HeaderRow(StrictModel):
    # None restablece la detección automática.
    header_row: int | None = Field(default=None, ge=1, le=100)


class Decision(StrictModel):
    status: Literal['accepted', 'rejected']


class FileRows(StrictModel):
    columns: list[str]
    rows: list[list[str | None]]
    offset: int = Field(ge=0)
    limit: int = Field(ge=1, le=100)
    total_rows: int = Field(ge=0)
    has_more: bool
    sheet: str | None
    # Columnas sin título ni valores que la vista no muestra.
    omitted_columns: int = Field(default=0, ge=0)
    # Posiciones (fila, columna) de la página con una fórmula sin valor guardado.
    unsaved_formulas: list[tuple[int, int]] = []


IngestionStatus = Literal['pendiente', 'procesando', 'listo', 'fallido']


class IngestionView(StrictModel):
    """Estado del procesamiento en segundo plano de un dataset (sin datos del archivo)."""
    file_id: str
    status: IngestionStatus
    progress: float = Field(ge=0, le=1)
    stage: str | None = None
    error: str | None = None
    retryable: bool = False
    warning: str | None = None
    updated_at: str | None = None

    @classmethod
    def from_state(cls, file_id, state):
        return cls(file_id=file_id, status=state.get('status', 'listo'), progress=float(state.get('progress') or 0),
                   stage=state.get('stage'), error=state.get('error'), retryable=bool(state.get('retryable')),
                   warning=state.get('warning'), updated_at=state.get('updated_at'))


class Variable(StrictModel):
    file_id: str = Field(min_length=1, max_length=36)
    sheet: str = Field(min_length=1, max_length=120)
    column: str = Field(min_length=1, max_length=240)
    role: Literal['outcome', 'predictor', 'group', 'time', 'pair_id', 'description', 'filter']


class Join(StrictModel):
    left: Variable
    right: Variable
    justification: str = Field(min_length=1, max_length=1000)
    confirmed_by_user: bool = False


class ViewKey(StrictModel):
    left: str = Field(min_length=1, max_length=240)
    right: str = Field(min_length=1, max_length=240)


class WorkbookCorrection(StrictModel):
    file_id: UUID
    sheets: list[str] = Field(min_length=2, max_length=30)
    decision: Literal['independent', 'join', 'stack', 'reset']
    keys: list[ViewKey] = Field(default_factory=list, max_length=1)


class SheetRowCount(StrictModel):
    sheet: str = Field(min_length=1, max_length=240)
    rows: int = Field(ge=0)


class DataSourceEvidence(StrictModel):
    """Resumen agregado de la evidencia calculada por Python (o de la decisión del usuario)."""
    confidence: Literal['fuerte', 'media', 'debil', 'usuario']
    coverage_pct: float | None = Field(default=None, ge=0, le=100)
    left_rows: int | None = Field(default=None, ge=0)
    right_rows: int | None = Field(default=None, ge=0)
    joined_rows: int | None = Field(default=None, ge=0)
    left_distinct: int | None = Field(default=None, ge=0)
    right_distinct: int | None = Field(default=None, ge=0)
    # Lista y no diccionario: el esquema de respuesta de Gemini no admite additionalProperties.
    sheet_rows: list[SheetRowCount] = Field(default_factory=list, max_length=30)
    content_sha256: str | None = Field(default=None, min_length=64, max_length=64)
    declared_by_user: bool = False


class DataSource(StrictModel):
    """Fuente derivada declarada: hojas apiladas, unidas por clave o pareadas (Sesión excel multihoja)."""
    kind: Literal['stacked', 'joined', 'paired']
    file_id: str = Field(min_length=1, max_length=36)
    view: str = Field(min_length=9, max_length=120, pattern=r'^\[vista\] ')
    sheets: list[str] = Field(min_length=2, max_length=30)
    keys: list[ViewKey] = Field(default_factory=list, max_length=3)
    join_type: Literal['inner', 'left'] | None = None
    cardinality: Literal['one_to_one', 'one_to_many', 'many_to_one'] | None = None
    key_match: Literal['exact', 'normalized'] = 'exact'
    origin_column: str | None = Field(default=None, min_length=1, max_length=240)
    evidence: DataSourceEvidence | None = None


Procedure = Literal['descriptive', 'exploratory', 'group_comparison', 'correlation', 'paired_comparison', 'inferential', 'integral']


class Selection(StrictModel):
    variable: Variable
    values: list[str] = Field(min_length=1, max_length=20)


class EffectSize(StrictModel):
    name: Literal['cohen_d', 'hedges_g', 'glass_delta', 'mean_difference']
    standardizer: Literal['pooled_sd', 'average_variance_sd', 'reference_group_sd', 'none']
    definition: str = Field(min_length=12, max_length=1500)
    correction: str = Field(min_length=1, max_length=1000)
    confidence_interval: str = Field(min_length=1, max_length=1000)


class Comparison(StrictModel):
    design: Literal['independent', 'paired', 'unknown']
    groups: list[str] = Field(min_length=2, max_length=2)
    filters: list[Selection] = Field(default_factory=list, max_length=6)
    strata: Selection | None = None
    independence: str = Field(min_length=1, max_length=1200)
    valid_observations: str = Field(min_length=1, max_length=1200)
    missing_data: str = Field(min_length=1, max_length=1200)
    outliers: str = Field(min_length=1, max_length=1200)
    normality: str = Field(min_length=1, max_length=1200)
    variance_assumption: Literal['unequal_allowed', 'equal_required', 'unassessed']
    effect_size: EffectSize
    purpose: Literal['exploratory', 'confirmatory']
    multiplicity: Literal['holm', 'none', 'pending']
    multiplicity_reason: str = Field(min_length=1, max_length=1200)


class AnalysisComponent(StrictModel):
    procedure: Procedure
    method: str = Field(min_length=1, max_length=1500)
    variables: list[Variable] = Field(min_length=1, max_length=40)
    depends_on: list[int] = Field(default_factory=list, max_length=4)


class TypeConfirmation(StrictModel):
    variable: Variable
    statistical_type: Literal['continuous', 'discrete']
    research_revision: int | None = Field(default=None, ge=1, exclude_if=lambda value: value is None)


class Plan(StrictModel):
    # Versión interna exacta; no forma parte del contrato enviado al proveedor.
    schema_version: int = Field(default=1, ge=1, le=1, strict=True)
    title: str = Field(min_length=1, max_length=160)
    objective: str = Field(min_length=1, max_length=2000)
    variables: list[Variable] = Field(min_length=1, max_length=40)
    procedure: Procedure
    method: str = Field(min_length=1, max_length=1500)
    justification: str = Field(min_length=1, max_length=1500)
    requirements: list[str] = Field(min_length=1, max_length=12)
    limitations: list[str] = Field(min_length=1, max_length=12)
    expected_outputs: list[str] = Field(min_length=1, max_length=12)
    joins: list[Join] = Field(default_factory=list, max_length=5)
    methodology_confirmed: bool = False
    # Solo el servidor puede proponer una exploración con supuestos explícitos.
    # Omitir el valor por defecto conserva las huellas de planes históricos.
    catalog_exploration: bool = Field(default=False, exclude_if=lambda value: not value)
    # Campos aditivos en JSONB: los planes previos mantienen su representación.
    comparison: Comparison | None = None
    components: list[AnalysisComponent] = Field(default_factory=list, max_length=4)
    filters: list[Selection] = Field(default_factory=list, max_length=6)
    # Decisiones explícitas del usuario, añadidas por el servidor; sin alterar perfiles.
    type_confirmations: list[TypeConfirmation] = Field(default_factory=list, max_length=40)
    # Fuente derivada opcional; se omite si es None para conservar las huellas históricas.
    data_source: DataSource | None = Field(default=None, exclude_if=lambda value: value is None)

    @property
    def thesis_reviewable(self):
        return self.methodology_confirmed or (
            self.catalog_exploration and not self.joins and not self.components and not self.filters
            and not self.data_source
            and self.procedure in {'descriptive', 'correlation', 'group_comparison', 'inferential'}
            and (not self.comparison or self.comparison.purpose == 'exploratory')
        )


class AssistantReply(StrictModel):
    _invalid_plan_positions: tuple[int, ...] = PrivateAttr(default=())
    # Motivo por posición (regla incumplida, sin valores del proveedor) para la corrección.
    _invalid_plan_reasons: dict[int, tuple[str, str | None]] = PrivateAttr(default_factory=dict)

    response: str = Field(min_length=1, max_length=12000)
    suggested_stage: Literal['understanding', 'clarification', 'goal', 'proposal']
    detected_goal: str | None = Field(default=None, max_length=2000)
    suggested_title: str | None = Field(default=None, min_length=1, max_length=120)
    questions: list[str] = Field(default_factory=list, max_length=8)
    clarification_required: bool = False
    involved_file_ids: list[str] = Field(default_factory=list, max_length=30)
    selected_variables: list[Variable] = Field(default_factory=list, max_length=60)
    proposals: list[Plan] = Field(default_factory=list, max_length=4)
    warnings: list[str] = Field(default_factory=list, max_length=12)
    confirmation_required: bool = False
    goal_change: bool = False
    goal_change_reason: str | None = Field(default=None, max_length=1200)
    context_summary: str | None = Field(default=None, max_length=6000)


Turn.model_rebuild()
