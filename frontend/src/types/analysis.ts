import type { Variable } from './chat'

export type Method =
  | 'descriptive'
  | 'pearson'
  | 'spearman'
  | 'student_t'
  | 'welch_t'
  | 'anova'
  | 'welch_anova'
  | 'paired_t'
  | 'mann_whitney'
  | 'wilcoxon'
  | 'kruskal'
  | 'chi_square'
  | 'fisher_exact'
export type StatisticalType =
  | 'continuous'
  | 'discrete'
  | 'ordinal'
  | 'nominal'
  | 'binary'
  | 'temporal'
  | 'identifier'
export interface DataDecision {
  variable: Variable
  statistical_type: StatisticalType
  missing_markers: string[]
  retained_markers: string[]
  ordinal_order: string[]
  unit: string
}
export interface ExecutionComponent {
  source_index: number
  method: Method
  design: 'independent' | 'paired' | 'not_applicable' | 'exploratory'
  equal_variances_confirmed: boolean
  group_values: string[]
  posthoc: 'none' | 'welch_holm'
  descriptive_intervals?: boolean
}
export interface ExecutionSpec {
  schema_version: 1
  components: ExecutionComponent[]
  decisions: DataDecision[]
  filters: { variable: Variable; values: string[] }[]
  confidence_level: number
  alternative: 'two-sided'
  missing_policy: 'available_cases_per_procedure'
  multiplicity: 'none' | 'holm'
  decisions_confirmed: boolean
  partial_execution?: boolean
}
export interface ExecuteRequest {
  request_id: string
  specification: ExecutionSpec
  preparation_fingerprint?: string
}
export interface PreparationQuestion {
  subject?: string
  id: string
  prompt: string
  explanation: string
  choices: { value: string; label: string }[]
  limitation?: string
}
export interface PreparationClarification extends PreparationQuestion {
  status: 'pending' | 'answered' | 'unknown'
  answer: string | null
}
export interface ExecutionPreparation {
  matches_accepted_scope?: boolean
  request_id: string
  status:
    | 'READY'
    | 'PARTIALLY_READY'
    | 'COMPLETED'
    | 'NEEDS_CLARIFICATION'
    | 'BLOCKED_UNCERTAINTY'
    | 'UNSUPPORTED'
  components?: ComponentPreparation[]
  specification: ExecutionSpec | null
  methods: string[]
  reasons: string[]
  evidence: {
    subject: string
    origin: 'verified' | 'inferred' | 'user'
    detail: string
  }[]
  warnings: string[]
  blockers: string[]
  questions: PreparationQuestion[]
  clarifications?: PreparationClarification[]
  files: {
    id: string
    name: string
    sheet: string
    sha256: string
    rows: number
    view?: ViewTrace
  }[]
  fingerprint: string
}
export interface ComponentPreparation {
  assumptions?: PreparationClarification[]
  id: string
  source_index: number
  method: string
  variables: Variable[]
  status:
    | 'READY'
    | 'NEEDS_CLARIFICATION'
    | 'BLOCKED_UNCERTAINTY'
    | 'UNSUPPORTED'
    | 'RUNNING'
    | 'COMPLETED'
    | 'FAILED'
  fingerprint: string
  question_ids: string[]
  blockers: string[]
  warnings: string[]
  completed_run_id: string | null
  depends_on: number[]
}
export const componentStatus = {
  READY: 'Listo',
  NEEDS_CLARIFICATION: 'Aclaración pendiente',
  BLOCKED_UNCERTAINTY: 'Detenido por incertidumbre',
  UNSUPPORTED: 'Necesita revisión',
  RUNNING: 'Calculando',
  COMPLETED: 'Completado',
  FAILED: 'Error',
}
export interface ProcedureInfo {
  code: Method
  name: string
  families: string[]
  variable_types: string
  design: string
  groups: string
  assumptions: string[]
  parameters: string[]
  statistics: string[]
  effects: string[]
  limitations: string[]
}
export type JsonValue =
  null | boolean | string | number | JsonValue[] | { [key: string]: JsonValue }
export interface ResultTable {
  title: string
  columns: string[]
  rows: Record<string, JsonValue>[]
}
export interface ComponentResult {
  source_index: number
  method: Method
  title: string
  status: 'completed' | 'partial' | 'failed'
  error: string | null
  variables: Variable[]
  scope: Record<string, string>
  sample: Record<string, JsonValue>
  statistics: Record<string, JsonValue>
  assumptions: {
    name: string
    origin?: 'user' | 'verified' | 'pending' | null
    status: 'evaluated' | 'pending' | 'violated' | 'not_applicable'
    detail: string
  }[]
  warnings: string[]
  tables: ResultTable[]
  charts: string[]
  interpretation: string
}
export interface AnalysisResult {
  schema_version: 1
  run_id: string
  project_id: string
  conversation_id: string
  proposal_id: string
  created_at: string
  title: string
  specification: ExecutionSpec
  plan_snapshot: Record<string, JsonValue>
  files: {
    id: string
    name: string
    sheet: string
    sha256: string
    bytes: number
    initial_rows: number
    /** Procedencia de una vista derivada (hojas apiladas, unidas o pareadas). */
    view?: ViewTrace
  }[]
  dependencies: Record<string, string>
  components: ComponentResult[]
  status: 'completed' | 'partial' | 'failed'
  summary: string
  component_states?: ComponentPreparation[]
}
export interface AnalysisArtifact {
  id: string
  run_id: string
  project_id: string
  name: string
  mime_type: string
  size_bytes: number
  sha256: string
}
export interface AnalysisRun {
  id: string
  project_id: string
  conversation_id: string
  proposal_id: string
  request_id: string
  title: string
  status: 'running' | 'completed' | 'partial' | 'failed'
  created_at: string
  finished_at: string | null
  error: string | null
  result: AnalysisResult | null
  artifact_count: number
  methods: string[]
  artifacts: AnalysisArtifact[]
}
export const runStatus = {
  running: 'Procesando',
  completed: 'Completado',
  partial: 'Parcial',
  failed: 'Fallido',
}
/** Marcador {{tabla:N}} o {{grafico:N}} resuelto contra el resultado guardado. */
export interface NarrationMarker {
  kind: 'table' | 'chart'
  component: number
  index: number | null
  name: string | null
  caption: string
  alt: string
}
export interface NarrationPart {
  index: number
  components: number[]
  text: string
  provider: 'gemini' | 'openai'
  model: string
  generated_at: string
  attempts: number
  validation: string[][]
  repaired: ('markers' | 'failure_note' | 'closing' | 'source_note')[]
}
/** Explicación redactada por el proveedor; las cifras pertenecen al resultado guardado. */
export interface ResultNarration {
  version: 1
  status: 'in_progress' | 'complete'
  plan: number[][]
  parts_total: number
  parts_done: number
  markers: Record<string, NarrationMarker>
  parts: NarrationPart[]
  created_at: string
  completed_at: string | null
}
export interface NarrationView {
  message_id: string
  run_id: string
  status: ResultNarration['status']
  parts_done: number
  parts_total: number
  narration: ResultNarration
}

export interface ViewTrace {
  kind: 'stacked' | 'joined' | 'paired'
  view: string
  sheets: string[]
  rows_by_sheet: Record<string, number>
  keys?: { left: string; right: string }[]
  join_type?: 'inner' | 'left'
  key_match?: 'exact' | 'normalized'
  cardinality?: string | null
  matched_rows?: Record<string, number>
  unmatched_rows?: Record<string, number>
  excluded_rows?: Record<string, number>
  output_rows: number
  coverage_pct?: number
  origin_column?: string
}
