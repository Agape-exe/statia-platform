// Entrada exclusiva de Vite dev; no se importa desde la aplicación ni el build.
// Datos sintéticos y servicios locales: nunca representa una integración real.
import { createRoot } from 'react-dom/client'
import { MemoryRouter, Navigate, Route, Routes } from 'react-router-dom'
import type { Session } from '@supabase/supabase-js'
import { AuthContext } from '../hooks/auth-context'
import { Dashboard } from '../pages/Dashboard'
import { Workspace } from '../pages/Workspace'
import { AuthPage } from '../pages/AuthPage'
import { projectsService } from '../services/projects'
import { chatService } from '../services/chat'
import { chatResultsService } from '../services/chat-results'
import { notebooksService } from '../services/notebooks'
import { correctionService } from '../services/correction'
import { analysisService } from '../services/analysis'
import { researchContextService } from '../services/research-context'
import { emptyContext } from '../lib/research-context'
import type { Project } from '../types/project'
import type { CorrectionJob } from '../types/correction'
import type {
  ChatAnalysis,
  ConversationDetail,
  ProjectFile,
  Proposal,
  Turn,
} from '../types/chat'
import type { AnalysisRun } from '../types/analysis'
import '../index.css'
import chartUrl from './fixtures/frequencies.synthetic.png'

if (!import.meta.env.DEV)
  throw new Error('La revisión sintética requiere Vite dev.')
// Incluso un control no implementado falla localmente antes de salir a la red.
const localFetch = window.fetch.bind(window)
window.fetch = async () => {
  throw new Error('Vista sintética: acceso de red deshabilitado.')
}
const date = '2026-11-21T14:00:00Z'
const project: Project = {
  id: 'visual',
  user_id: 'synthetic',
  name: 'Participación y bienestar universitario',
  project_type: 'thesis',
  description:
    'Estudio de las experiencias de estudiantes en su comunidad académica.',
  created_at: date,
  updated_at: date,
}
const files: ProjectFile[] = [
  {
    id: 'visual-document-file',
    original_name: 'Cuestionario de participación.docx',
    file_role: 'instrument',
    file_type: 'docx',
    file_size: 18600,
    metadata: {
      sheets: [],
      extraction_status: 'partial',
      warnings: ['La numeración automática requiere contrastar el original.'],
      text_excerpt:
        'Sección 1: Participación académica\nEDU_030: ¿Con qué frecuencia participa en actividades?\nNunca; A veces; Frecuentemente.',
      instrument_extraction_version: 1,
    },
  },
  {
    id: 'data',
    original_name: 'respuestas_estudiantes.csv',
    file_role: 'dataset',
    file_type: 'csv',
    file_size: 6400,
    summary: { data_sheets: null, total_sheets: null, rows: 48, columns: 4 },
    metadata: {
      sheets: ['Datos'],
      selected_sheet: 'Datos',
      warnings: [],
      profile: {
        profile_version: 2,
        row_count: 48,
        column_count: 2,
        missing_count: 2,
        duplicate_rows: 0,
        columns: [
          {
            name: 'participacion',
            physical_type: 'text',
            semantic_hint: '',
            statistical_type: 'categorical',
            missing: 0,
            unique: 3,
          },
          {
            name: 'bienestar',
            physical_type: 'numeric',
            semantic_hint: '',
            statistical_type: 'quantitative',
            missing: 2,
            unique: 18,
            min: 1,
            max: 10,
          },
        ],
      },
    },
  },
]
const proposal: Proposal = {
  id: 'proposal',
  title: 'Describir la participación y el bienestar',
  objective:
    'Examinar la distribución de participacion y bienestar, conservando las respuestas originales.',
  status: 'proposed',
  source_message_id: 'assistant',
  analysis_plan: {
    schema_version: 1,
    title: 'Participación y bienestar',
    objective: 'Describir las variables',
    procedure: 'descriptive',
    method: 'Estadística descriptiva',
    variables: [
      {
        file_id: 'data',
        sheet: 'Datos',
        column: 'participacion',
        role: 'outcome',
      },
      { file_id: 'data', sheet: 'Datos', column: 'bienestar', role: 'outcome' },
    ],
    justification:
      'Permite revisar las categorías de participación y la distribución del puntaje antes de definir comparaciones.',
    requirements: [
      'Confirmar el significado de las categorías con el instrumento.',
    ],
    limitations: ['La descripción no permite establecer causalidad.'],
    expected_outputs: [
      'Tabla de frecuencias',
      'Resumen de la distribución',
      'Gráficos descriptivos',
    ],
    joins: [],
  },
}
const detail: ConversationDetail = {
  conversation: {
    id: 'chat',
    project_id: project.id,
    assistant_provider: 'gemini',
    title: 'Participación y bienestar',
    primary_goal:
      'Describir la participación y el bienestar de los estudiantes.',
    current_stage: 'proposal',
    updated_at: date,
    stage_data: {},
  },
  files,
  proposals: [proposal],
  has_more_messages: false,
  messages: [
    {
      id: 'system',
      role: 'assistant',
      position: 1,
      message_type: 'event',
      content: 'Archivos asociados. Los originales permanecen privados.',
      metadata: { source: 'deterministic' },
    },
    {
      id: 'user',
      role: 'user',
      position: 2,
      message_type: 'text',
      content:
        'Quiero describir la participación y el bienestar de los estudiantes. ¿Qué análisis puedo realizar?',
      metadata: {},
    },
    {
      id: 'assistant',
      role: 'assistant',
      position: 3,
      message_type: 'text',
      content:
        'Podemos comenzar con un **análisis descriptivo**.\n\n- **Participación:** frecuencias por categoría.\n- **Bienestar:** resumen de la distribución y valores ausentes.\n\nRevisa el plan antes de aceptarlo. El instrumento puede ayudar a comprobar el significado de las respuestas.',
      metadata: {
        generation: { provider: 'gemini', model: 'proveedor-simulado' },
      },
    },
  ],
}
const run: AnalysisRun = {
  id: 'run',
  project_id: project.id,
  conversation_id: 'chat',
  proposal_id: 'proposal',
  request_id: 'request',
  title: 'Distribución de la participación académica',
  status: 'completed',
  created_at: date,
  finished_at: date,
  error: null,
  artifact_count: 1,
  methods: ['descriptive'],
  artifacts: [
    {
      id: 'chart',
      run_id: 'run',
      project_id: project.id,
      name: 'graficos/componente_1_1.png',
      mime_type: 'image/png',
      size_bytes: 1024,
      sha256: 'synthetic',
    },
  ],
  result: {
    schema_version: 1,
    run_id: 'run',
    project_id: project.id,
    conversation_id: 'chat',
    proposal_id: 'proposal',
    created_at: date,
    title: 'Participación académica',
    status: 'completed',
    summary:
      'Ejemplo sintético de presentación. No representa datos de una investigación real.',
    plan_snapshot: {},
    files: [],
    dependencies: {},
    specification: {
      schema_version: 1,
      components: [],
      decisions: [],
      filters: [],
      confidence_level: 0.95,
      alternative: 'two-sided',
      missing_policy: 'available_cases_per_procedure',
      multiplicity: 'none',
      decisions_confirmed: true,
    },
    components: [
      {
        source_index: 0,
        method: 'descriptive',
        title: 'Frecuencias de participación',
        status: 'completed',
        error: null,
        variables: [],
        scope: {},
        sample: { initial: 48, used: 48, excluded_missing: 0 },
        statistics: {},
        assumptions: [],
        warnings: [
          'Las categorías se conservan tal como fueron registradas. No se interpretan como ausencias automáticamente.',
        ],
        interpretation:
          'Distribución ilustrativa de tres categorías de participación.',
        tables: [
          {
            title: 'Participación académica — datos sintéticos',
            columns: [
              'Variable / grupo',
              'Categoría',
              'Frecuencia',
              'Porcentaje',
              'N válido',
              'Ausentes',
            ],
            rows: [
              'Nunca',
              'A veces',
              'Frecuentemente en actividades de la comunidad universitaria',
            ].map((name, index) => ({
              'Variable / grupo': 'participacion',
              Categoría: name,
              Frecuencia: [12, 20, 16][index],
              Porcentaje: [25, 41.6667, 33.3333][index],
              'N válido': 48,
              Ausentes: 0,
            })),
          },
        ],
        charts: ['graficos/componente_1_1.png'],
      },
    ],
  },
}
Object.assign(projectsService, {
  list: async () => [
    project,
    {
      ...project,
      id: 'general',
      name: 'Exploración de datos de un proyecto general',
      project_type: 'general',
    },
  ],
  get: async () => project,
  create: async () => project,
  update: async () => project,
  remove: async () => ({ id: project.id }),
})
Object.assign(chatService, {
  list: async () => [
    detail.conversation,
    {
      ...detail.conversation,
      id: 'previous',
      title: 'Revisión del instrumento',
    },
  ],
  files: async () => files,
  get: async () => structuredClone(detail),
  providers: async () => ({
    default: 'gemini',
    providers: [
      {
        id: 'gemini',
        name: 'Gemini',
        model: 'proveedor-simulado',
        enabled: true,
        configured: true,
      },
      {
        id: 'openai',
        name: 'Terra',
        model: 'proveedor-simulado',
        enabled: true,
        configured: true,
      },
    ],
  }),
  profile: async (_project: string, id: string) =>
    files.find((file) => file.id === id)!.metadata,
  exploration: async (_project: string, id: string, sheet?: string) => ({
    sheet: sheet ?? 'Pacientes',
    sheets:
      id === 'libro'
        ? [
            { sheet: 'Pacientes', role: 'datos', available: true },
            { sheet: 'Mediciones', role: 'datos', available: true },
            { sheet: 'Diccionario', role: 'auxiliar', available: true },
          ]
        : [],
    table: {
      rows: 48,
      columns: 4,
      cells: 192,
      omitted_columns: 1,
      missing: 2,
      duplicate_rows: 0,
      constant_columns: [],
      possible_identifiers: ['id_estudiante'],
      variables: [
        {
          name: 'id_estudiante',
          type: 'identificador',
          present: 48,
          missing: 0,
          possible_missing: 0,
          distinct: 48,
        },
        {
          name: 'participacion',
          type: 'categórica',
          present: 48,
          missing: 0,
          possible_missing: 0,
          distinct: 3,
          categories: [
            { value: 'A veces', count: 20 },
            {
              value:
                'Frecuentemente en actividades de la comunidad universitaria',
              count: 16,
            },
            { value: 'Nunca', count: 12 },
          ],
        },
        {
          name: 'bienestar',
          type: 'numérica',
          present: 46,
          missing: 2,
          possible_missing: 0,
          distinct: 18,
          numeric: {
            min: 1,
            max: 10,
            mean: 6.1304,
            median: 6.5,
            q1: 4.5,
            q3: 8,
            std: 2.214,
            outliers: 0,
          },
          histogram: [3, 5, 7, 12, 10, 6, 3].map((count, i) => ({
            from: 1 + (i * 9) / 7,
            to: 1 + ((i + 1) * 9) / 7,
            count,
          })),
        },
        {
          name: 'fecha_respuesta',
          type: 'fecha o periodo',
          present: 48,
          missing: 0,
          possible_missing: 0,
          distinct: 3,
          range: { first: '2026-11-01', last: '2026-11-03' },
          histogram: [10, 25, 13].map((count, i) => ({
            from: `2026-11-0${i + 1}`,
            to: `2026-11-0${i + 1}`,
            count,
          })),
        },
      ],
    },
  }),
  download: async () => {
    throw new Error('Vista sintética: no hay un original real para descargar.')
  },
  turn: async (_project: string, _id: string, turn: Turn) => {
    detail.messages.push({
      id: crypto.randomUUID(),
      position: detail.messages.length + 1,
      role: 'user',
      message_type: 'text',
      metadata: {},
      content: turn.content,
    })
    return { status: 'completed' }
  },
  decide: async (
    _project: string,
    _id: string,
    _proposal: string,
    status: Proposal['status'],
  ) => {
    detail.proposals[0].status = status
  },
  rename: async (_project: string, _id: string, title: string) => {
    detail.conversation.title = title
    return detail.conversation
  },
  upload: async (
    _project: string,
    _id: string,
    file: File,
    role: ProjectFile['file_role'],
  ) => {
    const record = {
      ...files[role === 'instrument' ? 0 : 1],
      id: crypto.randomUUID(),
      original_name: file.name,
    }
    files.push(record)
    return record
  },
  changeProvider: async (
    _project: string,
    _id: string,
    provider: 'gemini' | 'openai',
  ) => {
    detail.conversation.assistant_provider = provider
    return detail.conversation
  },
})
Object.assign(analysisService, {
  list: async () => [run],
  get: async () => run,
  artifact: async () => (await localFetch(chartUrl)).blob(),
  downloadZip: async () => {
    throw new Error('Vista sintética: descarga no disponible.')
  },
})
let savedContext = {
  document: {
    ...emptyContext(),
    research_title: project.name,
    general_objective:
      'Describir la participación académica y el bienestar de estudiantes universitarios.',
    methodological_design: 'Estudio transversal descriptivo.',
    instruments: ['Cuestionario de participación'],
  },
  revision: 1,
  updated_at: date,
}
Object.assign(researchContextService, {
  get: async () => ({ context: savedContext }),
  save: async (
    _project: string,
    document: typeof savedContext.document,
    revision: number,
  ) => {
    savedContext = { document, revision: revision + 1, updated_at: date }
    return { context: savedContext }
  },
})
// ?libro: libro multihoja sintético con evidencia agregada y una propuesta sobre una vista.
if (new URLSearchParams(location.search).has('libro')) {
  const column = (name: string, statistical_type = 'continuous') => ({
    name,
    physical_type: statistical_type === 'categorical' ? 'text' : 'numeric',
    semantic_hint: '',
    statistical_type,
    missing: 0,
    unique: 12,
  })
  const sheetProfile = (
    columns: ReturnType<typeof column>[],
    rows: number,
  ) => ({
    profile_version: 2,
    row_count: rows,
    column_count: columns.length,
    missing_count: 0,
    duplicate_rows: 0,
    columns,
  })
  const pacientes = sheetProfile(
    [
      column('id_paciente', 'identifier'),
      column('sexo', 'categorical'),
      column('edad'),
    ],
    40,
  )
  const mediciones = sheetProfile(
    [
      column('id_paciente', 'identifier'),
      column('visita'),
      column('presion_sistolica'),
    ],
    120,
  )
  files.push({
    id: 'libro',
    original_name: 'pacientes_mediciones.xlsx',
    file_role: 'dataset',
    file_type: 'xlsx',
    file_size: 21000,
    summary: { data_sheets: 2, total_sheets: 3, rows: null, columns: null },
    metadata: {
      sheets: ['Pacientes', 'Mediciones', 'Diccionario'],
      selected_sheet: 'Mediciones',
      profile: mediciones,
      warnings: [],
      sheet_profiles: [
        {
          sheet: 'Pacientes',
          status: 'available',
          warnings: [],
          profile: pacientes,
          role: 'datos',
          role_reason: 'Tabla de 40 registros y 3 columnas.',
          layout: { header_row: 1, legacy: true },
        },
        {
          sheet: 'Mediciones',
          status: 'available',
          warnings: [
            'La tabla empieza en la fila 3; se omitió 1 fila superior (título o notas).',
          ],
          profile: mediciones,
          role: 'datos',
          role_reason: 'Tabla de 120 registros y 3 columnas.',
          layout: {
            header_row: 3,
            legacy: false,
            skipped_rows_above: 1,
            total_rows: [124],
          },
        },
        {
          sheet: 'Diccionario',
          status: 'available',
          warnings: [],
          profile: sheetProfile(
            [
              column('variable', 'categorical'),
              column('descripcion', 'categorical'),
            ],
            5,
          ),
          role: 'auxiliar',
          aux_kind: 'diccionario',
          role_reason:
            'Su primera columna nombra columnas de otras hojas: diccionario de variables.',
        },
      ],
    },
  })
  detail.conversation.stage_data = {
    workbook_structure: {
      libro: {
        status: 'available',
        pattern: 'related',
        summary:
          '`Pacientes` y `Mediciones` se relacionan por `id_paciente` (100 % de las filas con pareja; 1:N, una fila de la primera por varias de la segunda; evidencia fuerte).',
        relations: [
          {
            id: 'r1',
            kind: 'joined',
            left: 'Pacientes',
            right: 'Mediciones',
            keys: [{ left: 'id_paciente', right: 'id_paciente' }],
            key_match: 'exact',
            cardinality: 'one_to_many',
            confidence: 'fuerte',
            coverage_pct: 100,
            left_rows: 40,
            right_rows: 120,
          },
        ],
      },
    },
  }
  const view = '[vista] unión: Pacientes + Mediciones'
  detail.proposals.push({
    ...proposal,
    id: 'vista',
    title: 'Presión sistólica por sexo',
    objective:
      'Describir presion_sistolica según sexo en la unión de las dos hojas.',
    analysis_plan: {
      ...proposal.analysis_plan,
      title: 'Presión sistólica por sexo',
      variables: [
        {
          file_id: 'libro',
          sheet: view,
          column: 'presion_sistolica',
          role: 'outcome',
        },
        { file_id: 'libro', sheet: view, column: 'sexo', role: 'group' },
      ],
      data_source: {
        kind: 'joined',
        file_id: 'libro',
        view,
        sheets: ['Pacientes', 'Mediciones'],
        keys: [{ left: 'id_paciente', right: 'id_paciente' }],
        join_type: 'inner',
        cardinality: 'one_to_many',
        key_match: 'exact',
        evidence: { confidence: 'fuerte', coverage_pct: 100 },
      },
    },
  })
}
// ?terra: respuesta actual con resultados dentro del texto, Resultados y Corregir dataset.
// ?vacio y ?error: listas sin elementos o con fallo de carga. ?corregido: archivo ya corregido.
const options = new URLSearchParams(location.search)
const analysis: ChatAnalysis = {
  id: 'analysis',
  title: 'Bienestar según participación',
  manifest: {
    tipo: 'comparacion_grupos',
    datos: [
      {
        tabla: 't1',
        archivo: 'respuestas_estudiantes.csv',
        hoja: null,
        filas: 48,
      },
    ],
    variables: ['bienestar', 'participacion'],
    filtros: [],
    metodo: 't de Welch para dos grupos independientes (bilateral)',
    n_usado: 46,
    n_excluido: 2,
    exclusiones: ['2 filas con datos ausentes'],
    confianza: 0.95,
    tablas: [
      {
        titulo: 'Bienestar por grupo — datos sintéticos',
        columnas: ['Grupo', 'n', 'Media', 'DE', 'IC 95 % inf.', 'IC 95 % sup.'],
        filas: [
          ['Participa', 26, 70.42, 8.913, 66.82, 74.02],
          ['No participa', 20, 61.15, 9.274, 56.81, 65.49],
        ],
      },
      {
        titulo: 'Comparación',
        columnas: ['Medida', 'Valor'],
        filas: [
          ['Diferencia de medias', 9.27],
          ['t de Welch', 3.421],
          ['p', 0.0004],
        ],
      },
    ],
    graficos: [{ titulo: 'Bienestar según participación' }],
    limitaciones: ['Supone casos independientes; no demuestra causalidad.'],
  },
}
if (options.has('terra')) {
  detail.conversation.current_stage = 'goal'
  detail.conversation.assistant_provider = 'openai'
  detail.proposals = []
  detail.messages = [
    {
      id: 'attached',
      role: 'system',
      position: 1,
      message_type: 'event',
      content: 'Archivo asociado a la conversación.',
      metadata: { file_ids: ['data'] },
    },
    {
      id: 'question',
      role: 'user',
      position: 2,
      message_type: 'text',
      content: '¿El bienestar cambia según la participación?',
      metadata: {},
    },
    {
      id: 'answer',
      role: 'assistant',
      position: 3,
      message_type: 'text',
      content:
        'Quienes participan tienen un bienestar **más alto** en este ejemplo sintético.\n\n{{tabla:1.1}}\n\nLa diferencia es de 9.27 puntos.\n\n{{grafico:1.1}}\n\nTambién te recomiendo:\n\n1. Revisar los valores alejados.\n2. Describir cada grupo.',
      metadata: { inline_results: true },
      analyses: [analysis],
    },
  ]
}
if (options.has('vacio')) {
  files.length = 0
  Object.assign(projectsService, { list: async () => [] })
  Object.assign(chatService, { list: async () => [] })
  Object.assign(analysisService, { list: async () => [] })
}
if (options.has('error')) {
  const fail = async () => {
    throw new Error(
      'No se pudo conectar con Statia o la respuesta no llegó completa. Comprueba tu internet y reintenta.',
    )
  }
  Object.assign(projectsService, { list: fail })
  Object.assign(chatService, { files: fail, exploration: fail })
  Object.assign(chatResultsService, { list: fail })
  Object.assign(notebooksService, { list: fail })
  Object.assign(analysisService, { list: fail })
}
const item = {
  id: analysis.id,
  conversation_id: 'chat',
  analysis_type: analysis.manifest.tipo,
  title: analysis.title,
  created_at: date,
}
if (!options.has('error'))
  Object.assign(chatResultsService, {
    list: async () => ({
      items: options.has('vacio') ? [] : [{ ...item, ...analysis.manifest }],
      has_more: false,
    }),
    get: async () => ({ ...item, manifest: analysis.manifest }),
  })
if (!options.has('error'))
  Object.assign(notebooksService, {
    list: async () =>
      options.has('vacio')
        ? []
        : [
            {
              conversation_id: 'chat',
              title: 'Bienestar estudiantil',
              types: [item.analysis_type],
              count: 1,
              legacy_count: 0,
              last_analysis: date,
            },
          ],
    get: async () => ({
      conversation_id: 'chat',
      title: 'Bienestar estudiantil',
      items: [
        {
          ...item,
          manifest: analysis.manifest,
          code: 'statia.comparar_grupos("T1", "bienestar", "participacion")',
          number: 1,
          status: 'comprobable',
          notes: [],
          same_code_as: null,
        },
      ],
      legacy: [],
      files: ['respuestas_estudiantes.csv'],
      downloadable: true,
    }),
  })
Object.assign(chatService, {
  chart: async () => (await localFetch(chartUrl)).blob(),
  rows: async () => ({
    columns: ['id_estudiante', 'participacion', 'bienestar'],
    rows: [
      ['1', 'A veces', '6'],
      ['2', 'Nunca', null],
    ],
    total_rows: 2,
    offset: 0,
  }),
})
const job: CorrectionJob = {
  id: 'job',
  file_name: 'respuestas_estudiantes.csv',
  file_type: 'csv',
  status: options.has('corregido') ? 'corregido' : 'listo',
  error: null,
  retryable: false,
  expires_in: 3600,
  diagnosis: {
    ok: true,
    summary: 'Encontré categorías escritas de varias formas.',
    sheets: [
      {
        index: 0,
        sheet: 'respuestas_estudiantes',
        tabular: true,
        rows: 48,
        columns: 4,
        corrections: [
          {
            id: 'c1',
            title: 'Unificar categorías',
            reason: 'La misma respuesta aparece escrita de varias formas.',
            count: 7,
            unit: 'celdas',
            columns: [
              {
                name: 'participacion',
                count: 7,
                examples: [['a veces ', 'A veces']],
              },
            ],
            recommended: true,
            deletes: false,
          },
          {
            id: 'c2',
            title: 'Quitar filas repetidas',
            reason: 'Hay filas idénticas en todas sus columnas.',
            count: 2,
            unit: 'filas',
            columns: [],
            recommended: false,
            deletes: true,
          },
        ],
        notes: [
          {
            kind: 'range',
            text: 'Valores fuera de lo habitual',
            column: 'bienestar',
            count: 1,
            examples: ['99'],
          },
        ],
        missing: [{ column: 'bienestar', type: 'numérica', count: 2 }],
      },
    ],
  },
  result: options.has('corregido')
    ? {
        changes: [
          {
            sheet: 'respuestas_estudiantes',
            column: 'participacion',
            action: 'Unificar categorías',
            count: 7,
            unit: 'celdas',
          },
        ],
        unchanged: [
          {
            sheet: 'respuestas_estudiantes',
            column: null,
            text: 'Quitar filas repetidas',
            count: 2,
            unit: 'filas',
            review: false,
          },
        ],
        note: null,
        note_ok: true,
        recoded: false,
      }
    : null,
}
Object.assign(correctionService, {
  overview: async () => ({
    available: true,
    message: null,
    job: options.has('vacio') ? null : job,
  }),
  job: async () => job,
})
const screen = options.get('screen') || 'dashboard'
const route =
  screen === 'dashboard'
    ? '/dashboard'
    : screen === 'login' || screen === 'registro'
      ? `/${screen}`
      : `/proyectos/visual/${screen}`
createRoot(document.getElementById('root')!).render(
  <AuthContext.Provider
    value={{
      session: {
        user: { id: 'synthetic', email: 'revision@example.test' },
      } as Session,
      loading: false,
      error: null,
    }}
  >
    <MemoryRouter initialEntries={[route]}>
      <Routes>
        <Route path="/" element={<Navigate to="/dashboard" />} />
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/login" element={<AuthPage />} />
        <Route path="/registro" element={<AuthPage register />} />
        <Route path="/proyectos/:projectId/:module" element={<Workspace />} />
      </Routes>
    </MemoryRouter>
    <aside
      style={{
        position: 'fixed',
        bottom: 0,
        right: 0,
        padding: '2px 8px',
        background: '#f4e5ee',
        color: '#5c1f4a',
        fontSize: 10,
        pointerEvents: 'none',
        zIndex: 20,
      }}
    >
      Revisión sintética · Sin servicios remotos
    </aside>
  </AuthContext.Provider>,
)
