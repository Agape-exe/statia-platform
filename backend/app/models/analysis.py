"""Contratos de ejecución independientes de Plan v1 y de la prosa del proveedor."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, JsonValue

from app.models.chat import Selection, StrictModel, Variable

Method = Literal[
    "descriptive",
    "pearson",
    "spearman",
    "student_t",
    "welch_t",
    "anova",
    "welch_anova",
    "paired_t",
    "mann_whitney",
    "wilcoxon",
    "kruskal",
    "chi_square",
    "fisher_exact",
]
StatisticalType = Literal["continuous", "discrete", "ordinal", "nominal", "binary", "temporal", "identifier"]


class DataDecision(StrictModel):
    variable: Variable
    statistical_type: StatisticalType
    missing_markers: list[str] = Field(default_factory=list, max_length=30)
    retained_markers: list[str] = Field(default_factory=list, max_length=30)
    ordinal_order: list[str] = Field(default_factory=list, max_length=100)
    unit: str = Field(default="", max_length=60)


class ExecutionComponent(StrictModel):
    source_index: int = Field(ge=0, le=3)
    method: Method
    design: Literal["independent", "paired", "not_applicable", "exploratory"] = "not_applicable"
    equal_variances_confirmed: bool = False
    group_values: list[str] = Field(default_factory=list, max_length=20)
    posthoc: Literal["none", "welch_holm"] = "none"
    descriptive_intervals: bool = True


class ExecutionSpec(StrictModel):
    schema_version: Literal[1] = 1
    components: list[ExecutionComponent] = Field(min_length=1, max_length=4)
    decisions: list[DataDecision] = Field(min_length=1, max_length=40)
    filters: list[Selection] = Field(default_factory=list, max_length=6)
    confidence_level: float = Field(default=0.95, ge=0.8, le=0.99, allow_inf_nan=False)
    alternative: Literal["two-sided"] = "two-sided"
    missing_policy: Literal["available_cases_per_procedure"] = "available_cases_per_procedure"
    multiplicity: Literal["none", "holm"] = "none"
    decisions_confirmed: bool
    partial_execution: bool = False


class ExecuteRequest(StrictModel):
    request_id: UUID
    specification: ExecutionSpec
    preparation_fingerprint: str | None = Field(default=None, min_length=64, max_length=64)


class PreparationChoice(StrictModel):
    value: str
    label: str


class PreparationQuestion(StrictModel):
    id: str
    prompt: str
    explanation: str
    choices: list[PreparationChoice]
    variable: Variable | None = None
    subject: str = ""
    scope_fingerprint: str = ""
    limitation: str = ""


class PreparationClarification(PreparationQuestion):
    status: Literal["pending", "answered", "unknown"]
    answer: str | None = None


class PreparationEvidence(StrictModel):
    subject: str
    origin: Literal["verified", "inferred", "user"]
    detail: str


class ComponentPreparation(StrictModel):
    id: str
    source_index: int
    method: str
    variables: list[Variable]
    status: Literal[
        "READY", "NEEDS_CLARIFICATION", "BLOCKED_UNCERTAINTY", "UNSUPPORTED", "RUNNING", "COMPLETED", "FAILED"
    ]
    fingerprint: str = ""
    question_ids: list[str] = Field(default_factory=list)
    blockers: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    completed_run_id: str | None = None
    depends_on: list[int] = Field(default_factory=list)
    decisions: list[DataDecision] = Field(default_factory=list)
    filters: list[Selection] = Field(default_factory=list)
    evidence: list[PreparationEvidence] = Field(default_factory=list)
    assumptions: list[PreparationClarification] = Field(default_factory=list)


class ExecutionPreparation(StrictModel):
    matches_accepted_scope: bool = False
    schema_version: Literal[1] = 1
    request_id: UUID
    status: Literal[
        "READY", "PARTIALLY_READY", "COMPLETED", "NEEDS_CLARIFICATION", "BLOCKED_UNCERTAINTY", "UNSUPPORTED"
    ]
    components: list[ComponentPreparation] = Field(default_factory=list)
    specification: ExecutionSpec | None = None
    methods: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    evidence: list[PreparationEvidence] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    questions: list[PreparationQuestion] = Field(default_factory=list)
    clarifications: list[PreparationClarification] = Field(default_factory=list)
    blockers: list[str] = Field(default_factory=list)
    files: list[dict[str, JsonValue]] = Field(default_factory=list)
    fingerprint: str


class ResultTable(StrictModel):
    title: str
    columns: list[str]
    rows: list[dict[str, JsonValue]]


class Assumption(StrictModel):
    origin: Literal["user", "verified", "pending"] | None = None
    name: str
    status: Literal["evaluated", "pending", "violated", "not_applicable"]
    detail: str


class ComponentResult(StrictModel):
    source_index: int
    method: Method
    title: str
    status: Literal["completed", "partial", "failed"]
    error: str | None = None
    variables: list[Variable]
    scope: dict[str, str] = Field(default_factory=dict)
    sample: dict[str, JsonValue] = Field(default_factory=dict)
    statistics: dict[str, JsonValue] = Field(default_factory=dict)
    assumptions: list[Assumption] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    tables: list[ResultTable] = Field(default_factory=list)
    charts: list[str] = Field(default_factory=list)
    chart_details: dict[str, dict[str, JsonValue]] = Field(default_factory=dict)
    interpretation: str = ""


class AnalysisResult(StrictModel):
    schema_version: Literal[1] = 1
    run_id: UUID
    project_id: UUID
    conversation_id: UUID
    proposal_id: UUID
    created_at: datetime
    title: str
    specification: ExecutionSpec
    plan_snapshot: dict[str, JsonValue]
    files: list[dict[str, JsonValue]]
    dependencies: dict[str, str]
    components: list[ComponentResult]
    status: Literal["completed", "partial", "failed"]
    summary: str
    component_states: list[ComponentPreparation] = Field(default_factory=list)


class Artifact(StrictModel):
    id: UUID
    run_id: UUID
    project_id: UUID
    name: str
    mime_type: str
    size_bytes: int
    sha256: str


class RunView(StrictModel):
    id: UUID
    project_id: UUID
    conversation_id: UUID
    proposal_id: UUID
    request_id: UUID
    title: str
    status: Literal["running", "completed", "partial", "failed"]
    created_at: datetime
    finished_at: datetime | None = None
    error: str | None = None
    result: AnalysisResult | None = None
    artifact_count: int = 0
    methods: list[str] = Field(default_factory=list)
    artifacts: list[Artifact] = Field(default_factory=list)


class NarrationMarker(StrictModel):
    """Referencia determinista de un marcador {{tabla:N}} o {{grafico:N}} a un recurso guardado."""

    kind: Literal["table", "chart"]
    component: int = Field(ge=0)
    index: int | None = Field(default=None, ge=0)
    name: str | None = Field(default=None, max_length=300)
    caption: str = Field(max_length=300)
    alt: str = Field(default="", max_length=600)


class NarrationPart(StrictModel):
    index: int = Field(ge=0, le=7)
    components: list[int] = Field(max_length=4)
    text: str = Field(min_length=1, max_length=14000)
    provider: Literal["gemini", "openai"]
    model: str = Field(max_length=120)
    generated_at: datetime
    attempts: int = Field(ge=1, le=2)
    validation: list[list[str]] = Field(default_factory=list, max_length=2)
    repaired: list[Literal["markers", "failure_note", "closing", "source_note"]] = Field(default_factory=list)


class ResultNarration(StrictModel):
    """Explicación redactada por el proveedor; las cifras siguen perteneciendo al resultado guardado."""

    version: Literal[1] = 1
    status: Literal["in_progress", "complete"]
    plan: list[list[int]] = Field(min_length=1, max_length=8)
    parts_total: int = Field(ge=1, le=8)
    parts_done: int = Field(ge=0, le=8)
    markers: dict[str, NarrationMarker]
    parts: list[NarrationPart] = Field(max_length=8)
    created_at: datetime
    completed_at: datetime | None = None


class NarrationView(StrictModel):
    message_id: UUID
    run_id: UUID
    status: Literal["in_progress", "complete"]
    parts_done: int
    parts_total: int
    narration: ResultNarration


class ProcedureInfo(StrictModel):
    code: Method
    name: str
    families: list[str]
    variable_types: str
    design: str
    groups: str
    assumptions: list[str]
    parameters: list[str]
    statistics: list[str]
    effects: list[str]
    limitations: list[str]
    output_products: list[str] = Field(default_factory=list)
