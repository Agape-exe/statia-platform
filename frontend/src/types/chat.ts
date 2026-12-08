import type { ExecutionPreparation } from './analysis'

export type AssistantProviderId = 'gemini' | 'openai'
/** Predeterminado para conversaciones nuevas; las existentes conservan su proveedor. */
export const DEFAULT_PROVIDER: AssistantProviderId = 'openai'
export interface AssistantProvider {
  id: AssistantProviderId
  name: string
  model: string
  enabled: boolean
  configured: boolean
}
export interface AssistantProviderCatalog {
  default: AssistantProviderId
  providers: AssistantProvider[]
}
export interface Generation {
  provider?: AssistantProviderId
  model?: string | null
  source?: string
}

export type Stage =
  | 'reuse'
  | 'instrument'
  | 'upload_instrument'
  | 'upload_dataset'
  | 'understanding'
  | 'clarification'
  | 'goal'
  | 'proposal'
  | 'ready'
export interface Conversation {
  id: string
  assistant_provider: AssistantProviderId
  active_request_id?: string | null
  project_id: string
  title: string
  primary_goal: string | null
  current_stage: Stage
  updated_at: string
  stage_data: {
    context_summary?: string
    confirmed_variable_types?: {
      variable: Variable
      statistical_type: 'continuous' | 'discrete'
    }[]
    execution_preparation?: {
      proposal_id: string
      result: ExecutionPreparation
      paused?: boolean
    } | null
    execution_preparations?: Record<
      string,
      { proposal_id: string; result: ExecutionPreparation; paused?: boolean }
    >
    awaiting_reuse_update?: boolean
    adding_reuse_context?: boolean
    /** Firmas `id:hoja` de los archivos de la última comprensión. */
    understood_files?: string[]
    reuse_file_ids?: string[]
    goal_change?: {
      goal: string | null
      reason: string
      title: string | null
    } | null
    /** Evidencia agregada calculada por Python para cada libro (por id de archivo). */
    workbook_structure?: Record<string, WorkbookStructure>
    /** Correcciones del usuario sobre la estructura; prevalecen sobre la inferencia. */
    workbook_corrections?: Record<string, WorkbookCorrection[]>
  }
}
export type SheetRole = 'datos' | 'auxiliar' | 'ilegible'
export interface SheetLayout {
  header_row: number
  legacy: boolean
  override?: boolean
  skipped_rows_above?: number
  renamed_headers?: {
    column: number
    original: string | null
    name: string
    reason: 'empty' | 'duplicate' | 'too_long'
  }[]
  total_rows?: number[]
  note_rows?: number[]
  merged_cells?: { count: number; in_table: number; examples: string[] }
}
export interface WorkbookKey {
  left: string
  right: string
}
export type RelationConfidence = 'fuerte' | 'media' | 'debil'
export interface WorkbookRelation {
  id: string
  kind: 'joined' | 'paired'
  left: string
  right: string
  keys: WorkbookKey[]
  key_match: 'exact' | 'normalized'
  cardinality: 'one_to_one' | 'one_to_many' | 'many_to_one' | 'many_to_many'
  confidence: RelationConfidence
  coverage_pct: number
  left_rows: number
  right_rows: number
  joined_rows?: number
  reasons?: string[]
  declared_by_user?: boolean
}
export interface WorkbookStructure {
  status: 'available' | 'pending' | 'failed'
  reason?: string
  pattern?:
    'single' | 'independent' | 'stackable' | 'related' | 'paired' | 'mixed'
  summary?: string
  data_sheets?: string[]
  relations?: WorkbookRelation[]
  stack_groups?: {
    sheets: string[]
    stackable: boolean
    confidence?: RelationConfidence
    type_conflicts?: string[]
  }[]
  sheets_omitted?: string[]
  pairs_omitted?: number
}
export interface WorkbookCorrection {
  sheets: string[]
  decision: 'independent' | 'join' | 'stack' | 'reset'
  keys?: WorkbookKey[]
  source?: 'panel' | 'chat'
}
export interface DataSource {
  kind: 'stacked' | 'joined' | 'paired'
  file_id: string
  view: string
  sheets: string[]
  keys: WorkbookKey[]
  join_type?: 'inner' | 'left' | null
  cardinality?: 'one_to_one' | 'one_to_many' | 'many_to_one' | null
  key_match?: 'exact' | 'normalized'
  origin_column?: string | null
  evidence?: {
    confidence: RelationConfidence | 'usuario'
    coverage_pct?: number | null
    left_rows?: number | null
    right_rows?: number | null
    joined_rows?: number | null
    declared_by_user?: boolean
  } | null
}
/** Análisis del chat: las tablas salen del manifiesto guardado, nunca del texto del modelo. */
export interface ChatAnalysis {
  id: string
  title: string
  manifest: {
    tipo: string
    datos: {
      tabla: string
      archivo: string
      hoja: string | null
      filas: number
    }[]
    variables: string[]
    filtros: string[]
    metodo: string
    n_usado: number
    n_excluido: number
    exclusiones: string[]
    confianza: number | null
    tablas: ChatTable[]
    graficos: { titulo: string }[]
    limitaciones: string[]
  }
}
export interface ChatTable {
  titulo: string
  columnas: string[]
  filas: (string | number | boolean | null)[][]
}
export interface TurnStatus {
  status: 'processing' | 'completed' | 'failed'
  stage: string | null
  error: string | null
}
export interface Message {
  id: string
  position: number
  role: 'user' | 'assistant' | 'system'
  content: string
  message_type: string
  metadata: {
    technical_details?: boolean
    reuse_question?: boolean
    review_proposal_ids?: string[]
    selected_provider?: AssistantProviderId
    generation?: Generation | null
    source?: string
    event?: string
    questions?: string[]
    warnings?: string[]
    clarification_required?: boolean
    interaction_mode?: 'understanding' | 'document' | 'methodology' | 'planning'
    request_id?: string
    reply_to_request_id?: string
    analysis_run_id?: string
    execution_preparation?: import('./analysis').ExecutionPreparation | null
    file_ids?: string[]
    status?: 'accepted' | 'rejected'
    proposal_id?: string
    execution_request_id?: string
    execution_status?: string
    narration?: import('./analysis').ResultNarration
    workbook_correction?: WorkbookCorrection & { file_id: string }
    /** El texto lleva marcadores con el lugar de cada tabla y gráfico. */
    inline_results?: boolean
    /** Solo en respuestas guardadas sin marcadores. */
    recommendations?: string[]
    failures?: string[]
  }
  /** Análisis ejecutados en esta respuesta. */
  analyses?: ChatAnalysis[]
  generation?: Generation | null
}
export interface Column {
  name: string
  physical_type: string
  source_representation?: string
  inferred_type?: string
  statistical_type: string
  semantic_hint: string
  missing: number
  missing_confirmed?: number
  missing_inferred?: number
  ambiguous_missing?: Record<string, number>
  missing_markers?: Record<string, number>
  levels?: { value: string; count: number }[]
  possible_identifier?: boolean
  unique: number
  min?: number | string
  max?: number | string
}
export type IngestionStatus = 'pendiente' | 'procesando' | 'listo' | 'fallido'
export interface Ingestion {
  status: IngestionStatus
  progress: number
  stage?: string | null
  error?: string | null
  retryable?: boolean
  warning?: string | null
  attempts?: number
  updated_at?: string | null
}
export interface IngestionView extends Ingestion {
  file_id: string
}
export interface ProjectFile {
  id: string
  original_name: string
  file_type: string
  file_role: 'dataset' | 'instrument'
  file_size: number
  /** Solo en el listado: filas y columnas únicamente si hay una sola tabla de datos. */
  summary?: {
    /** Nulo en CSV/JSON y en libros históricos cuyas hojas no tienen rol guardado. */
    data_sheets: number | null
    total_sheets: number | null
    rows: number | null
    columns: number | null
  }
  metadata: {
    sheets: string[]
    selected_sheet?: string | null
    workbook_profile_version?: number
    sheet_profiles?: {
      sheet: string
      status: 'available' | 'unavailable'
      warnings: string[]
      profile?: NonNullable<ProjectFile['metadata']['profile']>
      layout?: SheetLayout
      role?: SheetRole
      aux_kind?: string | null
      role_reason?: string
    }[]
    layout?: SheetLayout
    header_overrides?: Record<string, number>
    needs_sheet_selection?: boolean
    ingestion?: Ingestion
    extraction_status?: 'extracted' | 'partial' | 'no_text'
    extracted_chars?: number
    instrument_extraction_version?: number
    text_excerpt?: string
    pages?: number
    warnings?: string[]
    profile?: {
      profile_version?: number
      row_count: number
      column_count: number
      duplicate_rows: number
      missing_count: number
      ambiguous_missing_count?: number
      columns: Column[]
    }
  }
}
export interface Variable {
  file_id: string
  sheet: string
  column: string
  role: string
}
export interface Plan {
  schema_version: 1
  title: string
  objective: string
  procedure: string
  method: string
  variables: Variable[]
  justification: string
  requirements: string[]
  limitations: string[]
  expected_outputs: string[]
  joins: { left: Variable; right: Variable; justification: string }[]
  /** Fuente derivada declarada (hojas apiladas, unidas o pareadas); ausente en planes de una tabla. */
  data_source?: DataSource | null
  components?: { procedure: string; method: string; variables: Variable[] }[]
  filters?: { variable: Variable; values: string[] }[]
  type_confirmations?: {
    variable: Variable
    statistical_type: 'continuous' | 'discrete'
  }[]
  comparison?: {
    design: 'independent' | 'paired' | 'unknown'
    groups: string[]
    filters: { variable: Variable; values: string[] }[]
    strata: { variable: Variable; values: string[] } | null
    independence: string
    valid_observations: string
    missing_data: string
    outliers: string
    normality: string
    variance_assumption: string
    effect_size: {
      name: string
      standardizer: string
      definition: string
      correction: string
      confidence_interval: string
    }
    purpose: string
    multiplicity: string
    multiplicity_reason: string
  } | null
}
export interface Proposal {
  id: string
  title: string
  objective: string
  status: 'proposed' | 'accepted' | 'rejected'
  analysis_plan: Plan
  source_message_id?: string | null
}
export type TurnAction =
  | 'message'
  | 'reuse'
  | 'new_files'
  | 'instrument_yes'
  | 'instrument_no'
  | 'instruments_done'
  | 'files_ready'
  | 'keep_goal'
  | 'prepare_execution'
  | 'clarify_execution'
  | 'review_execution'
  | 'request_descriptive'
  | 'cancel_execution'
  | 'workbook_structure'
export interface Turn {
  request_id: string
  action: TurnAction
  content: string
  file_ids: string[]
  share_samples: boolean
  share_instrument_text: boolean
  execute_when_ready?: boolean
  proposal_id?: string
  question_id?: string
  answer?: string
  correction?: WorkbookCorrection & { file_id: string }
}
export interface ConversationDetail {
  latest_analysis_run?: {
    id: string
    proposal_id: string
    status: 'running' | 'partial' | 'completed' | 'failed'
  } | null
  preparation_run?: { id: string; request_id: string; status: string } | null
  conversation: Conversation
  messages: Message[]
  files: ProjectFile[]
  proposals: Proposal[]
  retry_turn?: Turn | null
  has_more_messages?: boolean
}
export const stageLabel: Record<Stage, string> = {
  reuse: 'Selección de archivos',
  instrument: 'Instrumentos',
  upload_instrument: 'Carga de instrumentos',
  upload_dataset: 'Carga de datasets',
  understanding: 'Conversación',
  clarification: 'Conversación',
  goal: 'Conversación',
  proposal: 'Conversación',
  ready: 'Conversación',
}

export interface DataPage {
  columns: string[]
  rows: (string | null)[][]
  offset: number
  limit: number
  total_rows: number
  has_more: boolean
  sheet: string | null
  omitted_columns?: number
  /** Posiciones [fila, columna] de la página con una fórmula sin valor guardado. */
  unsaved_formulas?: [number, number][]
}
