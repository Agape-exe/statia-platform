import { DatasetCard } from '../components/DatasetCard'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { StatisticalChat } from '../components/StatisticalChat'
import { chatService } from '../services/chat'
import { ApiError } from '../lib/api'
import type { ConversationDetail, ProjectFile, Proposal } from '../types/chat'
import type { Project } from '../types/project'
import { analysisService } from '../services/analysis'
import type { AnalysisRun, ResultNarration } from '../types/analysis'

vi.mock('../services/analysis', () => ({
  analysisService: {
    get: vi.fn(),
    list: vi.fn(),
    catalog: vi.fn(),
    execute: vi.fn(),
    artifact: vi.fn(),
    downloadZip: vi.fn(),
    downloadArtifact: vi.fn(),
    narrate: vi.fn(),
  },
}))

vi.mock('../services/chat', () => ({
  chatService: {
    providers: vi.fn(),
    changeProvider: vi.fn(),
    list: vi.fn(),
    files: vi.fn(),
    create: vi.fn(),
    get: vi.fn(),
    earlier: vi.fn(),
    rename: vi.fn(),
    remove: vi.fn(),
    turn: vi.fn(),
    upload: vi.fn(),
    sheet: vi.fn(),
    decide: vi.fn(),
    download: vi.fn(),
  },
}))
const project = { id: 'p1', project_type: 'general' } as Project
let detail: ConversationDetail
const dataset: ProjectFile = {
  id: 'f1',
  original_name: 'mediciones.csv',
  file_type: 'csv',
  file_role: 'dataset',
  file_size: 50,
  metadata: {
    sheets: ['tabla'],
    selected_sheet: 'tabla',
    profile: {
      row_count: 3,
      column_count: 1,
      missing_count: 1,
      duplicate_rows: 1,
      columns: [
        {
          name: 'nota',
          physical_type: 'numeric',
          statistical_type: 'categorical_or_ordinal',
          semantic_hint: '',
          missing: 1,
          unique: 2,
          min: 10,
          max: 15,
        },
      ],
    },
  },
}
const proposal: Proposal = {
  id: 'pr1',
  title: 'Describir notas',
  objective: 'Conocer las mediciones',
  status: 'proposed',
  analysis_plan: {
    schema_version: 1,
    title: 'Describir notas',
    objective: 'Conocer las mediciones',
    procedure: 'descriptive',
    method: 'Descriptivos',
    variables: [
      { file_id: 'f1', sheet: 'tabla', column: 'nota', role: 'outcome' },
    ],
    justification: 'Medición disponible',
    requirements: ['Confirmar escala'],
    limitations: ['Sin causalidad'],
    expected_outputs: ['Tabla descriptiva'],
    joins: [],
  },
}

beforeEach(() => {
  vi.resetAllMocks()
  detail = {
    conversation: {
      id: 'c1',
      assistant_provider: 'gemini',
      project_id: 'p1',
      title: 'Nueva conversación',
      primary_goal: null,
      current_stage: 'instrument',
      updated_at: '',
      stage_data: {},
    },
    messages: [
      {
        id: 'm1',
        position: 1,
        role: 'assistant',
        content: 'Hola, puedo ayudarte a entender tus datos.',
        message_type: 'text',
        metadata: {},
      },
    ],
    files: [],
    proposals: [],
  }
  vi.mocked(chatService.list).mockImplementation(async () => [
    detail.conversation,
  ])
  vi.mocked(chatService.files).mockResolvedValue([])
  vi.mocked(chatService.providers).mockResolvedValue({
    default: 'gemini',
    providers: [
      {
        id: 'gemini',
        name: 'Gemini',
        model: 'gemini-test',
        enabled: true,
        configured: true,
      },
    ],
  })
  vi.mocked(chatService.get).mockImplementation(async () =>
    structuredClone(detail),
  )
  vi.mocked(chatService.turn).mockResolvedValue({ status: 'completed' })
})

function readyPreparation(): NonNullable<
  ConversationDetail['conversation']['stage_data']['execution_preparation']
> {
  return {
    proposal_id: 'pr1',
    result: {
      request_id: 'calculo-sintetico',
      status: 'READY',
      matches_accepted_scope: true,
      fingerprint: 'huella-sintetica',
      methods: ['Descriptivos'],
      reasons: [],
      evidence: [],
      warnings: [],
      blockers: [],
      questions: [],
      files: [],
      specification: {
        schema_version: 1,
        decisions: [],
        filters: [],
        confidence_level: 0.95,
        alternative: 'two-sided',
        missing_policy: 'available_cases_per_procedure',
        multiplicity: 'none',
        decisions_confirmed: false,
        components: [
          {
            source_index: 0,
            method: 'descriptive',
            design: 'not_applicable',
            equal_variances_confirmed: false,
            group_values: [],
            posthoc: 'none',
            descriptive_intervals: false,
          },
        ],
      },
    },
  }
}

function chat() {
  return render(
    <MemoryRouter>
      <StatisticalChat project={project} />
    </MemoryRouter>,
  )
}

it('identifica la asociación de un CSV sin etiquetarla como evento de un plan o de Excel', async () => {
  detail.conversation.current_stage = 'goal'
  detail.files = [dataset]
  detail.messages.push({
    id: 'attachment',
    role: 'system',
    position: 2,
    content: 'Archivo asociado a la conversación.',
    message_type: 'event',
    metadata: { file_ids: [dataset.id] },
  })
  chat()
  expect(
    await screen.findByText('Archivos asociados', { selector: 'strong' }),
  ).toBeVisible()
  expect(screen.queryByText('Estado del plan')).not.toBeInTheDocument()
  expect(
    screen.queryByLabelText('Archivos relacionados'),
  ).not.toBeInTheDocument()
  expect(screen.queryByText(/Hoja: tabla/)).not.toBeInTheDocument()
})

const instrument: ProjectFile = {
  id: 'document',
  original_name: 'escala.docx',
  file_type: 'docx',
  file_role: 'instrument',
  file_size: 500,
  metadata: { sheets: [], extraction_status: 'partial', warnings: [] },
}

it('solicita consentimiento contextual, lo aplica inmediatamente y permite revocarlo sin reenviar mensajes', async () => {
  detail.files = [instrument]
  detail.conversation.current_stage = 'goal'
  chat()
  const user = userEvent.setup()
  const allow = await screen.findByRole('button', {
    name: 'Permitir consultar fragmentos',
  })
  expect(chatService.turn).not.toHaveBeenCalled()
  await user.click(allow)
  await user.type(
    screen.getByRole('textbox', { name: 'Mensaje para Statia' }),
    'Busca EDU030',
  )
  await user.click(screen.getByRole('button', { name: /^Enviar$/ }))
  await waitFor(() => expect(chatService.turn).toHaveBeenCalledTimes(1))
  expect(
    vi.mocked(chatService.turn).mock.calls[0][2].share_instrument_text,
  ).toBe(true)
  await waitFor(() =>
    expect(
      screen.getByRole('button', { name: 'Cambiar autorización' }),
    ).toBeEnabled(),
  )
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Cambiar autorización' }))
  await user.click(
    screen.getByRole('button', { name: 'Continuar sin compartir' }),
  )
  await user.type(
    screen.getByRole('textbox', { name: 'Mensaje para Statia' }),
    'Busca EDU050',
  )
  await user.click(screen.getByRole('button', { name: /^Enviar$/ }))
  await waitFor(() => expect(chatService.turn).toHaveBeenCalledTimes(2))
  expect(
    vi.mocked(chatService.turn).mock.calls[1][2].share_instrument_text,
  ).toBe(false)
  expect(screen.getByLabelText('Acceso a instrumentos')).toHaveTextContent(
    'Contenido no compartido',
  )
})

it('una carga mixta espera la elección documental y distingue instrumentos de datos', async () => {
  detail.conversation.current_stage = 'upload_dataset'
  vi.mocked(chatService.upload).mockImplementation(
    async (_project, _chat, file, role) => {
      const record = {
        ...(role === 'instrument' ? instrument : dataset),
        original_name: file.name,
      }
      detail.files.push(record)
      return record
    },
  )
  chat()
  await screen.findByRole('textbox')
  await userEvent.upload(screen.getByLabelText('Archivos para adjuntar'), [
    new File(['text'], 'instrumento.docx'),
    new File(['nota\n1'], 'datos.csv'),
  ])
  await screen.findByRole('button', { name: 'Permitir consultar fragmentos' })
  expect(chatService.turn).not.toHaveBeenCalled()
  expect(
    vi.mocked(chatService.upload).mock.calls.map((call) => call[3]),
  ).toEqual(['instrument', 'dataset'])
  await userEvent.click(
    screen.getByRole('button', { name: 'Continuar sin compartir' }),
  )
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
})

describe('chat persistente y acciones', () => {
  it('consulta pendientes desde el resultado sin enviar un turno y mantiene el estado parcial al recargar', async () => {
    detail.conversation.current_stage = 'ready'
    detail.latest_analysis_run = {
      id: 'run',
      proposal_id: 'pr1',
      status: 'partial',
    }
    detail.messages.push({
      id: 'result-event',
      position: 2,
      role: 'assistant',
      content: 'Resultado parcial',
      message_type: 'event',
      metadata: { analysis_run_id: 'run', proposal_id: 'pr1' },
    })
    vi.mocked(analysisService.get).mockResolvedValue({
      id: 'run',
      project_id: 'p1',
      proposal_id: 'pr1',
      status: 'partial',
      title: 'Análisis parcial',
      created_at: '2026-11-16',
      artifact_count: 0,
      result: {
        summary: 'Descriptivos calculados.',
        files: [],
        dependencies: {},
        components: [],
        component_states: [],
        specification: { components: [] },
      },
      artifacts: [],
    } as unknown as AnalysisRun)
    const view = chat()
    await userEvent.click(
      await screen.findByRole('button', {
        name: 'Revisar componentes pendientes',
      }),
    )
    expect(
      screen.getByRole('region', {
        name: 'Revisión de componentes pendientes',
      }),
    ).toBeInTheDocument()
    expect(chatService.turn).not.toHaveBeenCalled()
    expect(analysisService.execute).not.toHaveBeenCalled()
    expect(
      screen.getByText('Análisis parcialmente completado'),
    ).toBeInTheDocument()
    view.unmount()
    chat()
    await screen.findByText('Análisis parcialmente completado')
    await userEvent.click(
      await screen.findByRole('button', {
        name: 'Revisar componentes pendientes',
      }),
    )
    expect(chatService.turn).not.toHaveBeenCalled()
  })
  it('sitúa la propuesta junto al mensaje persistido y conserva propuestas antiguas sin inventar su posición', async () => {
    detail.conversation.current_stage = 'proposal'
    detail.proposals = [
      { ...structuredClone(proposal), source_message_id: 'm1' },
      {
        ...structuredClone(proposal),
        id: 'legacy',
        title: 'Propuesta anterior',
      },
    ]
    detail.messages.push({
      id: 'm2',
      position: 2,
      role: 'user',
      content: 'Respuesta posterior',
      message_type: 'text',
      metadata: {},
    })
    chat()
    const card = await screen.findByRole('article', {
      name: 'Propuesta: Describir notas',
    })
    const before = screen.getByText(
      'Hola, puedo ayudarte a entender tus datos.',
    )
    const after = screen.getByText('Respuesta posterior')
    expect(
      before.compareDocumentPosition(card) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy()
    expect(
      card.compareDocumentPosition(after) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy()
    expect(
      screen.getByText('Propuestas anteriores sin posición registrada'),
    ).toBeInTheDocument()
    expect(document.querySelectorAll('.proposal-card li:empty')).toHaveLength(0)
  })
  it('distingue la orientación y las aclaraciones de las propuestas persistidas', async () => {
    detail.files = [structuredClone(dataset)]
    detail.messages.push(
      {
        id: 'metodo',
        position: 2,
        role: 'assistant',
        content: 'Las frecuencias describen categorías.',
        message_type: 'dataset_summary',
        metadata: { interaction_mode: 'methodology' },
      },
      {
        id: 'aclaracion',
        position: 3,
        role: 'assistant',
        content: 'Confirma qué representa la escala.',
        message_type: 'question',
        metadata: {
          interaction_mode: 'planning',
          clarification_required: true,
        },
      },
      {
        id: 'planes',
        position: 4,
        role: 'assistant',
        content: 'Hay 2 propuestas listas para revisar.',
        message_type: 'proposal',
        metadata: { interaction_mode: 'planning' },
      },
    )
    detail.proposals = [
      { ...structuredClone(proposal), source_message_id: 'planes' },
      {
        ...structuredClone(proposal),
        id: 'pr2',
        title: 'Distribución de notas',
        source_message_id: 'planes',
      },
    ]
    const view = chat()
    expect(await screen.findByText('Orientación metodológica')).toBeVisible()
    expect(screen.getByText('Aclaración para preparar el plan')).toBeVisible()
    expect(
      screen.getAllByRole('article', { name: /^Propuesta:/ }),
    ).toHaveLength(2)
    const card = screen.getByRole('article', {
      name: 'Propuesta: Describir notas',
    })
    await userEvent.click(
      within(card).getByText('Revisar dataset y variables (1)'),
    )
    expect(within(card).getByText(/Categórica u ordinal/)).toBeVisible()
    expect(
      screen.queryByRole('button', { name: 'Ejecutar análisis' }),
    ).not.toBeInTheDocument()
    view.unmount()
    chat()
    expect(
      await screen.findAllByRole('article', { name: /^Propuesta:/ }),
    ).toHaveLength(2)
    expect(analysisService.execute).not.toHaveBeenCalled()
  })
  it('no muestra avisos genéricos ni repite la pregunta de una respuesta conversacional', async () => {
    detail.files = [structuredClone(dataset)]
    detail.messages.push(
      {
        id: 'descripcion',
        position: 2,
        role: 'assistant',
        content:
          'Parece un conjunto de datos de estudiantes. ¿Qué análisis tienes en mente? Si prefieres, te propongo algunos.',
        message_type: 'question',
        metadata: {
          interaction_mode: 'understanding',
          // Historial anterior a la corrección: el proveedor rellenaba ambos campos.
          questions: ['¿Qué análisis tienes en mente?'],
          warnings: [
            'Las definiciones y unidades de las variables no están confirmadas.',
          ],
        },
      },
      {
        id: 'parcial',
        position: 3,
        role: 'assistant',
        content: 'Se validó una alternativa.',
        message_type: 'proposal',
        metadata: {
          interaction_mode: 'planning',
          warnings: [
            'Respuesta parcial: se muestran únicamente las alternativas validadas disponibles.',
          ],
        },
      },
    )
    detail.proposals = [
      { ...structuredClone(proposal), source_message_id: 'parcial' },
    ]
    chat()
    expect(
      await screen.findByText(/Parece un conjunto de datos de estudiantes/),
    ).toBeVisible()
    expect(
      screen.queryByText(/definiciones y unidades/),
    ).not.toBeInTheDocument()
    expect(screen.getAllByText(/Qué análisis tienes en mente/)).toHaveLength(1)
    // Los avisos operativos de una propuesta parcial se conservan.
    expect(screen.getByText(/Respuesta parcial/)).toBeVisible()
    expect(document.querySelectorAll('.chat-message.has-warning')).toHaveLength(
      1,
    )
  })
  it('prepara la propuesta aceptada en el mismo chat sin abrir el formulario técnico', async () => {
    detail.conversation.current_stage = 'ready'
    detail.proposals = [{ ...structuredClone(proposal), status: 'accepted' }]
    detail.files = [dataset]
    chat()
    await userEvent.click(
      await screen.findByRole('button', { name: 'Ejecutar análisis' }),
    )
    await waitFor(() => expect(chatService.turn).toHaveBeenCalledOnce())
    expect(vi.mocked(chatService.turn).mock.calls[0][2]).toMatchObject({
      action: 'prepare_execution',
      proposal_id: 'pr1',
    })
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.getByRole('textbox', { name: /Mensaje/ })).toBeInTheDocument()
  })
  it('muestra la tabla solicitada como propuesta solo después de la petición de plan', async () => {
    detail.conversation.current_stage = 'goal'
    detail.files = [dataset]
    detail.messages.push({
      id: 'comprension',
      position: 2,
      role: 'assistant',
      content: 'El CSV contiene tres registros.',
      message_type: 'dataset_summary',
      metadata: { interaction_mode: 'understanding' },
    })
    vi.mocked(chatService.turn).mockImplementationOnce(async () => {
      const frequencies = structuredClone(proposal)
      frequencies.analysis_plan.expected_outputs = ['Frecuencias categóricas']
      detail.conversation.current_stage = 'proposal'
      detail.messages.push({
        id: 'plan-frecuencias',
        position: 4,
        role: 'assistant',
        content: 'Hay una propuesta lista para revisar.',
        message_type: 'proposal',
        metadata: { interaction_mode: 'planning' },
      })
      detail.proposals = [
        { ...frequencies, source_message_id: 'plan-frecuencias' },
      ]
      return { status: 'completed' }
    })
    chat()
    expect(
      await screen.findByText('El CSV contiene tres registros.'),
    ).toBeVisible()
    expect(
      screen.queryByRole('button', { name: 'Aceptar plan' }),
    ).not.toBeInTheDocument()
    const user = userEvent.setup()
    await user.click(screen.getByRole('textbox', { name: /Mensaje/ }))
    await user.paste(
      'Ahora sí, prepara una única propuesta estadística descriptiva para la variable sun_reaction del archivo nhanes_dermatology.csv.\n\nUtiliza el Contexto de tesis confirmado y las definiciones verificables del instrumento DEQ_J.pdf.\n\nAlcance: describir todos los registros disponibles, sin filtros, comparaciones ni agrupaciones.\n\nProcedimiento: distribución de frecuencias categóricas.\n\nProducto solicitado: exclusivamente una tabla de frecuencias absolutas y porcentajes por categoría, indicando el denominador utilizado y los valores ausentes.\n\nNo incluir resúmenes globales adicionales, gráficos, otras variables ni pruebas inferenciales.\n\nPresenta la propuesta para revisarla y aceptarla. No ejecutes cálculos todavía y no modifiques el Contexto de tesis.',
    )
    await user.click(screen.getByRole('button', { name: 'Enviar' }))
    const card = await screen.findByRole('article', {
      name: 'Propuesta: Describir notas',
    })
    await user.click(within(card).getByText('Productos esperados'))
    expect(within(card).getByText('Frecuencias categóricas')).toBeVisible()
    expect(
      within(card).queryByText('Resúmenes globales'),
    ).not.toBeInTheDocument()
    expect(
      within(card).getByRole('button', { name: 'Aceptar plan' }),
    ).toBeEnabled()
    expect(analysisService.execute).not.toHaveBeenCalled()
  })
  it('bloquea el selector mientras prepara un análisis y lo recupera al terminar', async () => {
    detail.conversation.current_stage = 'ready'
    detail.proposals = [{ ...structuredClone(proposal), status: 'accepted' }]
    let finish!: (value: unknown) => void
    vi.mocked(chatService.turn).mockImplementation(
      () =>
        new Promise((resolve) => {
          finish = resolve
        }),
    )
    chat()
    await userEvent.click(
      await screen.findByRole('button', { name: 'Ejecutar análisis' }),
    )
    expect(
      screen.getByRole('combobox', { name: 'Proveedor del asistente' }),
    ).toBeDisabled()
    expect(vi.mocked(chatService.turn).mock.calls[0][2].action).toBe(
      'prepare_execution',
    )
    await act(async () => finish({ status: 'completed' }))
    await waitFor(() => expect(screen.getByRole('combobox')).toBeEnabled())
  })
  it('bloquea el selector durante el cálculo Python y conserva la preparación tras un error', async () => {
    detail.conversation.current_stage = 'ready'
    detail.proposals = [{ ...structuredClone(proposal), status: 'accepted' }]
    detail.conversation.stage_data.execution_preparation = readyPreparation()
    let fail!: (error: Error) => void
    vi.mocked(analysisService.execute).mockImplementation(
      () =>
        new Promise((_resolve, reject) => {
          fail = reject
        }),
    )
    chat()
    const preparation = await screen.findByRole('article', {
      name: 'Preparación del análisis',
    })
    await userEvent.click(
      within(preparation).getByRole('button', { name: 'Ejecutar análisis' }),
    )
    expect(screen.getByRole('combobox')).toBeDisabled()
    expect(screen.getByText(/Python está calculando/)).toBeInTheDocument()
    await act(async () =>
      fail(new Error('Cálculo interrumpido para la prueba')),
    )
    await waitFor(() => expect(screen.getByRole('combobox')).toBeEnabled())
    expect(
      screen.getByRole('article', { name: 'Preparación del análisis' }),
    ).toHaveTextContent('Cálculo interrumpido para la prueba')
    expect(analysisService.execute).toHaveBeenCalledOnce()
  })
  it('distingue texto CSV de números inferidos y avisa sobre NA ambiguos', async () => {
    detail.files = [structuredClone(dataset)]
    const profile = detail.files[0].metadata.profile!
    profile.ambiguous_missing_count = 11
    profile.columns[0] = {
      ...profile.columns[0],
      source_representation: 'csv_text',
      inferred_type: 'numeric',
      statistical_type: 'quantitative',
      ambiguous_missing: { NA: 11 },
    }
    render(
      <DatasetCard file={detail.files[0]} busy={false} onDownload={vi.fn()} />,
    )
    const user = userEvent.setup()
    await user.click(await screen.findByText('mediciones.csv'))
    expect(screen.getByRole('table')).toHaveTextContent('Texto CSV')
    expect(screen.getByRole('table')).toHaveTextContent('Numérico')
    expect(screen.getByRole('table')).toHaveTextContent('Cuantitativa probable')
    expect(screen.getByRole('table')).toHaveTextContent('11 por confirmar')
    expect(screen.getByText(/posibles ausencias ambiguas/)).toBeInTheDocument()
  })

  it('muestra el plan recién aceptado abierto al final y conserva las demás propuestas', async () => {
    detail.conversation.current_stage = 'proposal'
    detail.files = [dataset]
    detail.proposals = [
      {
        ...structuredClone(proposal),
        id: 'pr2',
        title: 'Comparar grupos',
        source_message_id: 'm1',
      },
      { ...structuredClone(proposal), source_message_id: 'm1' },
    ]
    vi.mocked(chatService.decide).mockImplementation(
      async (_project, _chat, id, status) => {
        detail.proposals = detail.proposals.map((item) =>
          item.id === id ? { ...item, status } : item,
        )
        detail.conversation.current_stage = 'ready'
        detail.messages.push({
          id: 'decision',
          position: 2,
          role: 'system',
          content: 'Confirma la ejecución cuando esté lista.',
          message_type: 'event',
          metadata: { proposal_id: id, status },
        })
        return {}
      },
    )
    const view = chat()
    const user = userEvent.setup()
    const choice = await screen.findByRole('article', {
      name: 'Propuesta: Comparar grupos',
    })
    const transcript = screen.getByLabelText('Mensajes y archivos')
    Object.defineProperties(transcript, {
      scrollHeight: { value: 1600 },
      clientHeight: { value: 400 },
    })
    transcript.scrollTop = 200
    fireEvent.scroll(transcript)
    await user.click(
      within(choice).getByRole('button', { name: 'Aceptar plan' }),
    )
    const accepted = await screen.findByText('Plan aceptado: Comparar grupos', {
      selector: 'summary',
    })
    const acceptedCard = accepted.closest('details')!
    expect(acceptedCard).toHaveAttribute('open')
    expect(transcript.firstElementChild?.lastElementChild).toBe(acceptedCard)
    expect(transcript.scrollTop).toBe(transcript.scrollHeight)
    expect(
      within(acceptedCard).getByRole('button', { name: 'Ejecutar análisis' }),
    ).toBeEnabled()
    expect(
      screen.getAllByRole('article', { name: 'Propuesta: Comparar grupos' }),
    ).toHaveLength(1)
    expect(chatService.turn).not.toHaveBeenCalled()
    expect(analysisService.execute).not.toHaveBeenCalled()
    const alternative = screen.getByRole('article', {
      name: 'Propuesta: Describir notas',
    })
    expect(
      alternative.compareDocumentPosition(screen.getByText('Estado del plan')) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy()
    expect(
      within(alternative).getByRole('button', { name: 'Aceptar plan' }),
    ).toBeEnabled()
    expect(chatService.decide).toHaveBeenCalledExactlyOnceWith(
      'p1',
      'c1',
      'pr2',
      'accepted',
    )

    view.unmount()
    chat()
    expect(
      (
        await screen.findByText('Plan aceptado: Comparar grupos', {
          selector: 'summary',
        })
      ).closest('details'),
    ).toHaveAttribute('open')
  })

  it('conserva el plan aceptado junto a su decisión cuando hay mensajes posteriores', async () => {
    detail.conversation.current_stage = 'ready'
    detail.proposals = [{ ...proposal, status: 'accepted' }]
    detail.messages.push(
      {
        id: 'decision',
        position: 2,
        role: 'system',
        content: 'Confirma la ejecución cuando esté lista.',
        message_type: 'event',
        metadata: { proposal_id: proposal.id, status: 'accepted' },
      },
      {
        id: 'later',
        position: 3,
        role: 'user',
        content: 'Tengo otra pregunta.',
        message_type: 'text',
        metadata: {},
      },
    )
    chat()
    const accepted = await screen.findByText('Plan aceptado: Describir notas', {
      selector: 'summary',
    })
    expect(accepted.closest('details')).not.toHaveAttribute('open')
    expect(
      accepted.compareDocumentPosition(
        screen.getByText('Tengo otra pregunta.'),
      ) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy()
    expect(
      screen.queryByText('Propuestas anteriores sin posición registrada'),
    ).not.toBeInTheDocument()
  })

  it('continúa la reutilización con No y oculta UUID de texto legado', async () => {
    const uuid = '20000000-0000-0000-0000-000000000001'
    detail.files = [{ ...dataset, id: uuid }]
    detail.conversation.stage_data.awaiting_reuse_update = true
    detail.messages[0].content = `Utilizaremos ${uuid}. ¿Deseas agregar información?`
    chat()
    const user = userEvent.setup()
    expect(
      await screen.findByText(
        'Utilizaremos mediciones.csv. ¿Deseas agregar información?',
      ),
    ).toBeInTheDocument()
    expect(screen.queryByText(new RegExp(uuid))).not.toBeInTheDocument()
    expect(
      screen.queryByRole('button', { name: /Comprender archivos con/ }),
    ).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'No, continuar' }))
    expect(chatService.turn).toHaveBeenCalledWith(
      'p1',
      'c1',
      expect.objectContaining({ action: 'files_ready', share_samples: false }),
    )
    expect(chatService.create).not.toHaveBeenCalled()
  })

  it('presenta filtros, efecto definido y multiplicidad en la propuesta', async () => {
    detail.files = [dataset]
    detail.proposals = [structuredClone(proposal)]
    detail.proposals[0].analysis_plan.comparison = {
      design: 'independent',
      groups: ['male', 'female'],
      filters: [
        {
          variable: {
            file_id: 'f1',
            sheet: 'tabla',
            column: 'species',
            role: 'description',
          },
          values: ['Adelie'],
        },
      ],
      strata: null,
      independence: 'Verificar independencia',
      valid_observations: 'Informar n por grupo',
      missing_data:
        'Excluir ausencias solo del cálculo, sin borrar el original',
      outliers: 'Revisar atípicos',
      normality: 'Revisar Q-Q por grupo',
      variance_assumption: 'unequal_allowed',
      effect_size: {
        name: 'cohen_d',
        standardizer: 'pooled_sd',
        definition: 'd = diferencia de medias / SD combinada ponderada',
        correction: 'Considerar Hedges y su corrección',
        confidence_interval: 'Estimar intervalo de confianza en Sesión 03',
      },
      purpose: 'exploratory',
      multiplicity: 'none',
      multiplicity_reason: 'Un solo contraste en Adelie',
    }
    chat()
    const user = userEvent.setup()
    await user.click(
      await screen.findByText('Alcance y decisiones metodológicas'),
    )
    expect(screen.getByText(/species = Adelie/)).toBeInTheDocument()
    expect(screen.getByText(/SD combinada ponderada/)).toBeInTheDocument()
    expect(
      screen.getByText(/no se exige igualdad de varianzas/),
    ).toBeInTheDocument()
    expect(screen.getByText(/Un solo contraste en Adelie/)).toBeInTheDocument()
  })
  it('solicita una sola comprensión automática al terminar una carga múltiple', async () => {
    detail.conversation.current_stage = 'upload_dataset'
    vi.mocked(chatService.upload).mockImplementation(async () => {
      detail.files = [dataset]
      return dataset
    })
    chat()
    const user = userEvent.setup()
    await screen.findByLabelText('Mensaje para Statia')
    await user.upload(screen.getByLabelText('Archivos para adjuntar'), [
      new File(['a\n1'], 'a.csv', { type: 'text/csv' }),
      new File(['a\n2'], 'b.csv', { type: 'text/csv' }),
    ])
    await waitFor(() => expect(chatService.turn).toHaveBeenCalledOnce())
    expect(chatService.turn).toHaveBeenCalledWith(
      'p1',
      'c1',
      expect.objectContaining({ action: 'files_ready' }),
    )
  })
  it('crea una conversación, recupera historial y responde sobre instrumentos', async () => {
    vi.mocked(chatService.list).mockResolvedValueOnce([])
    vi.mocked(chatService.create).mockResolvedValue(detail.conversation)
    chat()
    const user = userEvent.setup()
    await user.click(
      await screen.findByRole('button', { name: 'Crear conversación' }),
    )
    expect(
      await screen.findByText('Hola, puedo ayudarte a entender tus datos.'),
    ).toBeInTheDocument()
    await user.click(
      screen.getByRole('button', { name: 'No tengo instrumento' }),
    )
    expect(chatService.turn).toHaveBeenCalledWith(
      'p1',
      'c1',
      expect.objectContaining({
        action: 'instrument_no',
        request_id: expect.any(String),
      }),
    )
  })

  it('conserva la clave de idempotencia al reintentar un fallo de Gemini', async () => {
    detail.conversation.current_stage = 'goal'
    vi.mocked(chatService.turn)
      .mockRejectedValueOnce(new ApiError('Falta habilitar Gemini.', 503))
      .mockResolvedValueOnce({ status: 'completed' })
    chat()
    const user = userEvent.setup()
    await user.type(
      await screen.findByLabelText('Mensaje para Statia'),
      'Quiero explorar mis datos',
    )
    await user.click(screen.getByRole('button', { name: 'Enviar' }))
    expect(
      await screen.findByText('Falta habilitar Gemini.'),
    ).toBeInTheDocument()
    await user.click(
      screen.getByRole('button', { name: 'Reintentar solicitud' }),
    )
    await waitFor(() => expect(chatService.turn).toHaveBeenCalledTimes(2))
    expect(vi.mocked(chatService.turn).mock.calls[0][2]).toEqual(
      vi.mocked(chatService.turn).mock.calls[1][2],
    )
  })

  it('renombra y exige confirmar antes de eliminar', async () => {
    chat()
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button', { name: 'Renombrar' }))
    await user.clear(screen.getByLabelText('Título de la conversación'))
    await user.type(
      screen.getByLabelText('Título de la conversación'),
      'Mi objetivo',
    )
    await user.click(screen.getByRole('button', { name: 'Guardar título' }))
    await waitFor(() =>
      expect(chatService.rename).toHaveBeenCalledWith(
        'p1',
        'c1',
        'Mi objetivo',
      ),
    )
    await user.click(screen.getByRole('button', { name: /^Eliminar$/ }))
    expect(chatService.remove).not.toHaveBeenCalled()
    await user.click(
      screen.getByRole('button', { name: 'Confirmar eliminación' }),
    )
    await waitFor(() =>
      expect(chatService.remove).toHaveBeenCalledWith('p1', 'c1'),
    )
  })

  it('adjunta múltiples archivos y presenta el perfil y la selección de hoja', async () => {
    detail.conversation.current_stage = 'upload_dataset'
    detail.files = [
      dataset,
      {
        id: 'f2',
        original_name: 'libro.xlsx',
        file_type: 'xlsx',
        file_role: 'dataset',
        file_size: 100,
        metadata: {
          sheets: ['Pretest', 'Postest'],
          needs_sheet_selection: true,
        },
      },
    ]
    chat()
    const user = userEvent.setup()
    expect(
      screen.queryByLabelText('Archivos relacionados'),
    ).not.toBeInTheDocument()
    await screen.findByLabelText('Hoja de libro.xlsx')
    await user.selectOptions(
      screen.getByLabelText('Hoja de libro.xlsx'),
      'Postest',
    )
    expect(chatService.sheet).toHaveBeenCalledWith('p1', 'f2', 'Postest')
    await waitFor(() =>
      expect(
        screen.getByRole('button', { name: 'Adjuntar archivos' }),
      ).toBeEnabled(),
    )
    await user.upload(screen.getByLabelText('Archivos para adjuntar'), [
      new File(['a\n1'], 'nuevo.csv', { type: 'text/csv' }),
      new File(['%PDF-'], 'instrumento.pdf', { type: 'application/pdf' }),
      new File(['synthetic'], 'escala.DOCX', {
        type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
      }),
    ])
    await waitFor(() => expect(chatService.upload).toHaveBeenCalledTimes(3))
    expect(
      vi.mocked(chatService.upload).mock.calls.map((call) => call[3]),
    ).toEqual(['dataset', 'instrument', 'instrument'])
  })

  it('acepta un plan estructurado y muestra sus limitaciones', async () => {
    detail.conversation.current_stage = 'proposal'
    detail.files = [dataset]
    detail.proposals = [proposal]
    chat()
    const user = userEvent.setup()
    await user.click(await screen.findByText('Limitaciones'))
    expect(screen.getByText('Sin causalidad')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Aceptar plan' }))
    expect(chatService.decide).toHaveBeenCalledWith(
      'p1',
      'c1',
      'pr1',
      'accepted',
    )
  })

  it('ofrece reutilización y no crea otra conversación sin la acción del usuario', async () => {
    detail.conversation.current_stage = 'reuse'
    detail.conversation.stage_data = {
      reuse_file_ids: ['f1'],
      goal_change: {
        goal: 'Otra investigación',
        reason: 'Es una finalidad diferente.',
        title: null,
      },
    }
    vi.mocked(chatService.files).mockResolvedValue([dataset])
    vi.mocked(chatService.create).mockResolvedValue({
      ...detail.conversation,
      id: 'c2',
    })
    chat()
    const user = userEvent.setup()
    expect(await screen.findByText('mediciones.csv')).toBeInTheDocument()
    expect(chatService.create).not.toHaveBeenCalled()
    await user.click(
      screen.getByRole('button', { name: 'Reutilizar archivos' }),
    )
    expect(chatService.turn).toHaveBeenCalledWith(
      'p1',
      'c1',
      expect.objectContaining({ action: 'reuse' }),
    )
    await waitFor(() =>
      expect(
        screen.getByRole('button', {
          name: 'Crear chat para la nueva finalidad',
        }),
      ).toBeEnabled(),
    )
    await user.click(
      screen.getByRole('button', {
        name: 'Crear chat para la nueva finalidad',
      }),
    )
    expect(chatService.create).toHaveBeenCalledTimes(1)
  })

  it('recupera un turno fallido al abrir el historial e informa sesión vencida', async () => {
    detail.retry_turn = {
      request_id: 'request-previo',
      content: 'Explorar',
      action: 'message',
      file_ids: [],
      share_samples: false,
      share_instrument_text: false,
    }
    vi.mocked(chatService.turn).mockRejectedValue(
      new ApiError('Tu sesión venció.', 401),
    )
    chat()
    const user = userEvent.setup()
    await user.click(
      await screen.findByRole('button', { name: 'Reintentar solicitud' }),
    )
    expect(
      await screen.findByRole('link', { name: 'Recuperar acceso' }),
    ).toBeInTheDocument()
    expect(chatService.turn).toHaveBeenCalledWith('p1', 'c1', detail.retry_turn)
  })
})

describe('compositor y navegación accesibles', () => {
  it('recupera la altura compacta tras cambiar el ancho sin perder el borrador ni enviar', async () => {
    let notify!: (width: number) => void
    vi.stubGlobal(
      'ResizeObserver',
      class implements ResizeObserver {
        callback: ResizeObserverCallback
        constructor(callback: ResizeObserverCallback) {
          this.callback = callback
        }
        observe(target: Element) {
          if (target instanceof HTMLTextAreaElement) {
            notify = (width) =>
              this.callback(
                [
                  {
                    target,
                    contentRect: new DOMRect(0, 0, width, 0),
                    borderBoxSize: [],
                    contentBoxSize: [],
                    devicePixelContentBoxSize: [],
                  },
                ],
                this,
              )
          }
        }
        disconnect() {}
        unobserve() {}
      },
    )
    const view = chat()
    try {
      const input = await screen.findByRole('textbox', {
        name: 'Mensaje para Statia',
      })
      await userEvent.type(input, 'Borrador conservado')
      let height = 158
      Object.defineProperty(input, 'scrollHeight', {
        configurable: true,
        get: () => height,
      })
      act(() => notify(80))
      await waitFor(() => expect(input).toHaveStyle({ height: '160px' }))
      // El panel termina de redistribuirse sin otro evento de ventana.
      height = 43
      act(() => notify(264))
      await waitFor(() => expect(input).toHaveStyle({ height: '45px' }))
      expect(input).toHaveValue('Borrador conservado')
      expect(chatService.turn).not.toHaveBeenCalled()
    } finally {
      view.unmount()
      vi.unstubAllGlobals()
    }
  })
  it('Enter envía una sola vez, conserva el foco y bloquea envíos durante la solicitud', async () => {
    let finish!: (value: { status: string }) => void
    vi.mocked(chatService.turn).mockImplementation(
      () =>
        new Promise((resolve) => {
          finish = resolve
        }),
    )
    chat()
    const user = userEvent.setup()
    const input = await screen.findByRole('textbox', {
      name: 'Mensaje para Statia',
    })
    await user.type(input, 'Quiero explorar los datos{Enter}{Enter}')
    expect(chatService.turn).toHaveBeenCalledTimes(1)
    expect(chatService.turn).toHaveBeenCalledWith(
      'p1',
      'c1',
      expect.objectContaining({
        content: 'Quiero explorar los datos',
        action: 'message',
      }),
    )
    expect(input).toBeDisabled()
    expect(screen.getByRole('status')).toHaveTextContent(
      'preparando una respuesta',
    )
    finish({ status: 'completed' })
    await waitFor(() => expect(input).toBeEnabled())
    expect(input).toHaveValue('')
    expect(input).toHaveFocus()
  })

  it('Shift + Enter inserta una línea y no envía; el clic envía el texto multilínea', async () => {
    chat()
    const user = userEvent.setup()
    const input = await screen.findByRole('textbox', {
      name: 'Mensaje para Statia',
    })
    await user.type(input, 'Primera línea{Shift>}{Enter}{/Shift}Segunda línea')
    expect(input).toHaveValue('Primera línea\nSegunda línea')
    expect(chatService.turn).not.toHaveBeenCalled()
    await user.click(screen.getByRole('button', { name: 'Enviar' }))
    expect(chatService.turn).toHaveBeenCalledWith(
      'p1',
      'c1',
      expect.objectContaining({ content: 'Primera línea\nSegunda línea' }),
    )
  })

  it('ignora Enter durante IME, native isComposing y keyCode 229', async () => {
    chat()
    const input = await screen.findByRole('textbox', {
      name: 'Mensaje para Statia',
    })
    fireEvent.change(input, { target: { value: '解析' } })
    fireEvent.compositionStart(input)
    fireEvent.keyDown(input, { key: 'Enter', code: 'Enter' })
    fireEvent.compositionEnd(input)
    fireEvent.keyDown(input, { key: 'Enter', isComposing: true })
    fireEvent.keyDown(input, { key: 'Enter', keyCode: 229 })
    expect(chatService.turn).not.toHaveBeenCalled()
    fireEvent.keyDown(input, { key: 'Enter' })
    await waitFor(() => expect(chatService.turn).toHaveBeenCalledTimes(1))
  })

  it('no envía mensajes vacíos y ofrece adjuntar con etiqueta accesible', async () => {
    chat()
    const user = userEvent.setup()
    await user.type(
      await screen.findByRole('textbox', { name: 'Mensaje para Statia' }),
      '   {Enter}',
    )
    expect(screen.getByRole('button', { name: 'Enviar' })).toBeDisabled()
    expect(chatService.turn).not.toHaveBeenCalled()
    expect(
      screen.getByRole('button', { name: 'Adjuntar archivos' }),
    ).toBeEnabled()
    expect(screen.getByText(/Enter envía/)).toBeInTheDocument()
  })

  it('oculta y recupera el historial sin recargar, perder el borrador ni el reintento', async () => {
    chat()
    const user = userEvent.setup()
    const input = await screen.findByLabelText('Mensaje para Statia')
    await user.type(input, 'Un borrador')
    await user.click(screen.getByRole('button', { name: 'Ocultar historial' }))
    expect(
      screen.getByRole('button', { name: 'Mostrar historial' }),
    ).toHaveAttribute('aria-expanded', 'false')
    expect(
      screen.queryByRole('navigation', { name: 'Conversaciones' }),
    ).not.toBeInTheDocument()
    expect(input).toHaveValue('Un borrador')
    await user.click(screen.getByRole('button', { name: 'Mostrar historial' }))
    expect(
      screen.getByRole('button', { name: 'Ocultar historial' }),
    ).toHaveAttribute('aria-expanded', 'true')
    expect(chatService.get).toHaveBeenCalledTimes(1)
    vi.mocked(chatService.turn).mockRejectedValueOnce(
      new ApiError('Error recuperable', 503),
    )
    await user.keyboard('{Tab}')
    await user.click(screen.getByRole('button', { name: 'Enviar' }))
    await screen.findByText('Error recuperable')
    await user.click(screen.getByRole('button', { name: 'Ocultar historial' }))
    expect(
      screen.getByRole('button', { name: 'Reintentar solicitud' }),
    ).toBeEnabled()
  })

  it('muestra el título completo en el nombre accesible y selecciona otra conversación', async () => {
    const longTitle =
      'Análisis exploratorio de mediciones y comparación de grupos con un título deliberadamente muy largo para el historial'
    const second = { ...detail.conversation, id: 'c2', title: longTitle }
    vi.mocked(chatService.list).mockResolvedValue([detail.conversation, second])
    vi.mocked(chatService.get).mockImplementation(async (_project, id) => ({
      ...structuredClone(detail),
      conversation: id === 'c2' ? second : detail.conversation,
    }))
    chat()
    const user = userEvent.setup()
    const item = await screen.findByRole('button', {
      name: `Abrir conversación: ${longTitle}`,
    })
    expect(item).toHaveAttribute('title', longTitle)
    await user.click(item)
    await waitFor(() =>
      expect(
        screen.getByRole('heading', { name: longTitle }),
      ).toBeInTheDocument(),
    )
    expect(item).toHaveAttribute('aria-current', 'page')
    expect(chatService.get).toHaveBeenCalledWith('p1', 'c2')
  })

  it('en móvil usa un diálogo temporal, cierra al seleccionar y conserva el chat', async () => {
    vi.mocked(window.matchMedia).mockReturnValue({
      matches: true,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    } as unknown as MediaQueryList)
    chat()
    const user = userEvent.setup()
    await screen.findByLabelText('Mensaje para Statia')
    expect(
      screen.queryByRole('navigation', { name: 'Conversaciones' }),
    ).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Mostrar historial' }))
    expect(
      screen.getByRole('dialog', { name: 'Historial de conversaciones' }),
    ).toBeInTheDocument()
    await user.click(
      screen.getByRole('button', {
        name: 'Abrir conversación: Nueva conversación',
      }),
    )
    await waitFor(() =>
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument(),
    )
    expect(
      await screen.findByLabelText('Mensaje para Statia'),
    ).toBeInTheDocument()
  })
})

it('muestra la etapa actual de aclaración en presencia de una ejecución histórica completada', async () => {
  detail.conversation.current_stage = 'clarification'
  detail.latest_analysis_run = {
    id: 'historico',
    proposal_id: 'anterior',
    status: 'completed',
  }
  chat()
  expect((await screen.findAllByText('Aclaraciones')).length).toBeGreaterThan(0)
  expect(screen.queryByText('Análisis completado')).not.toBeInTheDocument()
})

it('mantiene la aclaración visible hasta recibir el mensaje con la tarjeta persistida', async () => {
  detail.conversation.current_stage = 'clarification'
  detail.files = [dataset]
  vi.mocked(chatService.turn)
    .mockImplementationOnce(async () => {
      detail.messages.push({
        id: 'aclaracion-pendiente',
        position: 2,
        role: 'assistant',
        content: 'La propuesta para esta solicitud sigue pendiente.',
        message_type: 'question',
        metadata: {
          interaction_mode: 'methodology',
          clarification_required: true,
          questions: ['¿Las mediciones están pareadas?'],
        },
      })
      return { status: 'completed' }
    })
    .mockImplementationOnce(async () => {
      detail.conversation.current_stage = 'proposal'
      detail.messages.push({
        id: 'plan-validado',
        position: 3,
        role: 'assistant',
        content: 'Hay una propuesta lista para revisar.',
        message_type: 'proposal',
        metadata: { interaction_mode: 'planning' },
      })
      detail.proposals = [
        { ...structuredClone(proposal), source_message_id: 'plan-validado' },
      ]
      return { status: 'completed' }
    })
  const user = userEvent.setup()
  chat()
  const input = await screen.findByLabelText('Mensaje para Statia')
  await user.type(input, '¿Qué debo aclarar?{Enter}')
  expect(
    await screen.findByText('¿Las mediciones están pareadas?'),
  ).toBeVisible()
  expect(screen.queryByRole('button', { name: 'Aceptar plan' })).toBeNull()
  await user.type(input, 'Son mediciones independientes.{Enter}')
  const card = await screen.findByRole('article', {
    name: 'Propuesta: Describir notas',
  })
  expect(
    within(card).getByRole('button', { name: 'Aceptar plan' }),
  ).toBeVisible()
  expect(analysisService.execute).not.toHaveBeenCalled()
})

it('un plan recién aceptado conserva su estado aunque exista una ejecución anterior de otro plan', async () => {
  detail.conversation.current_stage = 'ready'
  detail.latest_analysis_run = {
    id: 'historico',
    proposal_id: 'anterior',
    status: 'completed',
  }
  detail.messages.push({
    id: 'decision',
    position: 2,
    role: 'system',
    content: 'Plan aceptado.',
    message_type: 'event',
    metadata: { proposal_id: 'nuevo', status: 'accepted' },
  })
  chat()
  expect((await screen.findAllByText('Plan aceptado')).length).toBeGreaterThan(
    0,
  )
  expect(screen.queryByText('Análisis completado')).not.toBeInTheDocument()
})

it.each(['general', 'thesis'] as const)(
  'continúa Excel de una hoja en %s sin seleccionar ni duplicar comprensión',
  async (mode) => {
    detail.conversation.current_stage = 'upload_dataset'
    const excel: ProjectFile = {
      ...dataset,
      id: 'excel',
      original_name: 'Notas.xlsx',
      file_type: 'xlsx',
      metadata: {
        ...dataset.metadata,
        sheets: ['Notas'],
        selected_sheet: 'Notas',
      },
    }
    vi.mocked(chatService.upload).mockImplementation(async () => {
      detail.files = [excel]
      return excel
    })
    render(
      <MemoryRouter>
        <StatisticalChat project={{ ...project, project_type: mode }} />
      </MemoryRouter>,
    )
    await userEvent.upload(
      await screen.findByLabelText('Archivos para adjuntar'),
      new File(['xlsx sintético'], 'Notas.xlsx', {
        type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
      }),
    )
    await waitFor(() => expect(chatService.turn).toHaveBeenCalledOnce())
    expect(chatService.sheet).not.toHaveBeenCalled()
    expect(
      screen.queryByLabelText('Archivos relacionados'),
    ).not.toBeInTheDocument()
    expect(chatService.turn).toHaveBeenCalledWith(
      'p1',
      'c1',
      expect.objectContaining({ action: 'files_ready' }),
    )
  },
)

it.each(['general', 'thesis'] as const)(
  'comprende el libro completo antes de seleccionar la hoja de planes en %s',
  async (mode) => {
    detail.conversation.current_stage = 'upload_dataset'
    const excel: ProjectFile = {
      ...dataset,
      id: 'excel',
      original_name: 'Notas.xlsx',
      file_type: 'xlsx',
      metadata: {
        sheets: ['Notas', 'Otra'],
        selected_sheet: undefined,
        needs_sheet_selection: true,
        workbook_profile_version: 1,
        sheet_profiles: [
          {
            sheet: 'Notas',
            status: 'available',
            profile: dataset.metadata.profile,
            warnings: [],
          },
          {
            sheet: 'Otra',
            status: 'available',
            profile: dataset.metadata.profile,
            warnings: [],
          },
        ],
      },
    }
    vi.mocked(chatService.upload).mockImplementation(async () => {
      detail.files = [excel]
      return excel
    })
    vi.mocked(chatService.sheet).mockImplementation(async (_p, _id, sheet) => {
      const selected = {
        ...excel,
        metadata: {
          ...dataset.metadata,
          sheets: ['Notas', 'Otra'],
          selected_sheet: sheet,
          needs_sheet_selection: false,
        },
      }
      detail.files = [selected]
      return selected
    })
    render(
      <MemoryRouter>
        <StatisticalChat project={{ ...project, project_type: mode }} />
      </MemoryRouter>,
    )
    const user = userEvent.setup()
    await user.upload(
      await screen.findByLabelText('Archivos para adjuntar'),
      new File(['xlsx sintético'], 'Notas.xlsx', {
        type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
      }),
    )
    const select = await screen.findByRole('combobox', {
      name: 'Hoja de Notas.xlsx',
    })
    expect(select).toBeVisible()
    expect(
      screen.getByText(/Selecciona la hoja principal de cada Excel pendiente/),
    ).toBeVisible()
    expect(
      within(select).getByRole('option', { name: 'Otra' }),
    ).toBeInTheDocument()
    await waitFor(() => expect(chatService.turn).toHaveBeenCalledOnce())
    await user.selectOptions(select, 'Notas')
    await waitFor(() => expect(chatService.turn).toHaveBeenCalledTimes(2))
    expect(chatService.sheet).toHaveBeenCalledOnce()
    expect(
      screen.queryByRole('combobox', { name: 'Hoja de Notas.xlsx' }),
    ).not.toBeInTheDocument()
  },
)

it.each([true, false])(
  'recupera la preparación guardada y respeta la intención de ejecutar (%s)',
  async (direct) => {
    detail.conversation.current_stage = 'ready'
    detail.proposals = [{ ...proposal, status: 'accepted' }]
    vi.mocked(chatService.turn).mockImplementation(
      async (_project, _chat, turn) => {
        const state = readyPreparation()
        detail.conversation.stage_data.execution_preparation = state
        detail.messages.push({
          id: 'preparada',
          position: 2,
          role: 'assistant',
          message_type: 'question',
          content: 'Preparación guardada',
          metadata: {
            reply_to_request_id: turn.request_id,
            execution_preparation: state.result,
          },
        })
        throw new ApiError('Respuesta perdida', 0)
      },
    )
    vi.mocked(analysisService.execute).mockImplementation(
      async (_project, _chat, _proposal, body) => {
        detail.preparation_run = {
          id: 'guardada',
          request_id: body.request_id,
          status: 'completed',
        }
        throw new ApiError('Resultado guardado sin respuesta', 0)
      },
    )
    const view = chat()
    await userEvent.dblClick(
      await screen.findByRole('button', {
        name: direct ? 'Ejecutar análisis' : 'Revisar antes de ejecutar',
      }),
    )
    await screen.findByText('Preparación guardada')
    expect(chatService.turn).toHaveBeenCalledOnce()
    expect(analysisService.execute).toHaveBeenCalledTimes(direct ? 1 : 0)
    if (direct)
      expect(analysisService.execute).toHaveBeenCalledWith(
        'p1',
        'c1',
        'pr1',
        expect.objectContaining({
          request_id: 'calculo-sintetico',
          preparation_fingerprint: 'huella-sintetica',
          specification: expect.objectContaining({ decisions_confirmed: true }),
        }),
      )
    expect(screen.queryByText('Reintentar solicitud')).not.toBeInTheDocument()
    view.unmount()
    chat()
    await screen.findByText('Preparación guardada')
    expect(analysisService.execute).toHaveBeenCalledTimes(direct ? 1 : 0)
  },
)

describe('resultados narrados en el chat', () => {
  const chartName = 'graficos/componente_1_1.png'
  function savedRun(): AnalysisRun {
    return {
      id: 'run',
      project_id: 'p1',
      proposal_id: 'pr1',
      status: 'completed',
      title: 'Describir notas',
      created_at: '2026-12-04',
      artifact_count: 1,
      artifacts: [
        {
          id: 'chart',
          run_id: 'run',
          project_id: 'p1',
          name: chartName,
          mime_type: 'image/png',
          size_bytes: 100,
          sha256: 'sintetico',
        },
      ],
      result: {
        summary:
          '1 de 1 componentes del plan completados con resultados calculados.',
        files: [],
        dependencies: {},
        component_states: [],
        specification: { components: [] },
        components: [
          {
            source_index: 0,
            method: 'descriptive',
            title: 'Descriptivos de nota',
            status: 'completed',
            error: null,
            variables: [],
            scope: {},
            sample: { initial: 3, used: 2 },
            statistics: {},
            assumptions: [],
            warnings: ['Se excluyó un valor ausente.'],
            charts: [chartName],
            interpretation: '',
            tables: [
              {
                title: 'Resumen de nota',
                columns: ['Medida', 'Valor'],
                rows: [{ Medida: 'Media', Valor: 12.5 }],
              },
              {
                title: 'Frecuencias de nota',
                columns: ['Valor', 'n'],
                rows: [{ Valor: 10, n: 1 }],
              },
            ],
          },
        ],
      },
    } as unknown as AnalysisRun
  }
  const narration: ResultNarration = {
    version: 1,
    status: 'complete',
    plan: [[0]],
    parts_total: 1,
    parts_done: 1,
    markers: {
      'tabla:1': {
        kind: 'table',
        component: 0,
        index: 0,
        name: null,
        caption: 'Resumen de nota',
        alt: '',
      },
      'grafico:1': {
        kind: 'chart',
        component: 0,
        index: null,
        name: chartName,
        caption: 'Histograma de nota',
        alt: 'Histograma. Distribución de nota. Eje horizontal: nota.',
      },
    },
    parts: [
      {
        index: 0,
        components: [0],
        text: 'La **media** es el promedio de los valores: en nota fue 12,5.\n\n{{tabla:1}}\n\nEl histograma muestra cómo se reparten los valores.\n\n{{grafico:1}}\n\n¿Quieres profundizar en algún resultado?',
        provider: 'gemini',
        model: 'gemini-test',
        generated_at: '2026-12-04',
        attempts: 1,
        validation: [],
        repaired: [],
      },
    ],
    created_at: '2026-12-04',
    completed_at: '2026-12-04',
  }
  function resultEvent(withNarration: boolean) {
    detail.conversation.current_stage = 'ready'
    detail.latest_analysis_run = {
      id: 'run',
      proposal_id: 'pr1',
      status: 'completed',
    }
    detail.messages.push({
      id: 'result-event',
      position: 2,
      role: 'assistant',
      content: '1 de 1 componentes del plan completados.',
      message_type: 'event',
      metadata: {
        analysis_run_id: 'run',
        proposal_id: 'pr1',
        execution_status: 'completed',
        ...(withNarration ? { narration: structuredClone(narration) } : {}),
      },
    })
  }
  beforeEach(() => {
    vi.mocked(analysisService.get).mockImplementation(async () => savedRun())
    vi.mocked(analysisService.artifact).mockResolvedValue(
      new Blob(['sintetico'], { type: 'image/png' }),
    )
    if (!URL.createObjectURL) URL.createObjectURL = () => 'blob:sintetico'
    if (!URL.revokeObjectURL) URL.revokeObjectURL = () => undefined
  })

  it('intercala la prosa, la tabla y el gráfico y pliega el detalle técnico', async () => {
    resultEvent(true)
    chat()
    const article = await screen.findByRole('article', {
      name: /Explicación de resultados/,
    })
    expect(article).toHaveTextContent('La media es el promedio')
    expect(
      within(article).getAllByRole('region', { name: 'Resumen de nota' }),
    ).toHaveLength(1)
    expect(
      await within(article).findByRole('img', {
        name: 'Histograma. Distribución de nota. Eje horizontal: nota.',
      }),
    ).toBeInTheDocument()
    expect(within(article).getByText('Histograma de nota')).toBeInTheDocument()
    expect(
      within(article).getByRole('button', { name: 'Ampliar gráfico' }),
    ).toBeInTheDocument()
    const details = within(article)
      .getByText('Detalle técnico y descargas')
      .closest('details')!
    expect(details).not.toHaveAttribute('open')
    expect(
      within(details).getByRole('region', { name: 'Frecuencias de nota' }),
    ).toBeInTheDocument()
    expect(
      within(details).getByRole('button', { name: 'Descargar ZIP' }),
    ).toBeInTheDocument()
    expect(article).not.toHaveTextContent('componentes del plan completados')
    expect(article.querySelector('.analysis-card')).toBeNull()
    expect(
      screen.queryByRole('button', { name: 'Explicar resultados' }),
    ).not.toBeInTheDocument()
    expect(analysisService.narrate).not.toHaveBeenCalled()
  })

  it('un resultado histórico conserva su tarjeta y se explica a petición', async () => {
    resultEvent(false)
    vi.mocked(analysisService.narrate).mockImplementation(async () => {
      detail.messages.at(-1)!.metadata.narration = structuredClone(narration)
      return {
        message_id: 'result-event',
        run_id: 'run',
        status: 'complete',
        parts_done: 1,
        parts_total: 1,
        narration,
      }
    })
    chat()
    const explain = await screen.findByRole('button', {
      name: 'Explicar resultados',
    })
    expect(analysisService.narrate).not.toHaveBeenCalled()
    await userEvent.click(explain)
    await screen.findByRole('article', { name: /Explicación de resultados/ })
    expect(analysisService.narrate).toHaveBeenCalledWith('p1', 'run')
    expect(chatService.turn).not.toHaveBeenCalled()
    expect(analysisService.execute).not.toHaveBeenCalled()
  })

  it('si falla la narración mantiene la tarjeta y ofrece reintentar sin simular texto', async () => {
    resultEvent(false)
    vi.mocked(analysisService.narrate).mockRejectedValue(
      new Error('Gemini no está configurado en el servidor.'),
    )
    chat()
    await userEvent.click(
      await screen.findByRole('button', { name: 'Explicar resultados' }),
    )
    expect(
      await screen.findByText(/No se pudo redactar la explicación/),
    ).toHaveTextContent('Gemini no está configurado en el servidor.')
    expect(
      screen.getByRole('button', { name: 'Explicar resultados' }),
    ).toBeEnabled()
    expect(
      screen.queryByRole('article', { name: /Explicación de resultados/ }),
    ).not.toBeInTheDocument()
    expect(
      await screen.findByRole('article', {
        name: 'Resultado: Describir notas',
      }),
    ).toBeInTheDocument()
  })

  it('redacta la explicación por partes al terminar la ejecución', async () => {
    detail.conversation.current_stage = 'ready'
    detail.proposals = [{ ...structuredClone(proposal), status: 'accepted' }]
    detail.conversation.stage_data.execution_preparation = readyPreparation()
    vi.mocked(analysisService.execute).mockResolvedValue(savedRun())
    vi.mocked(analysisService.narrate)
      .mockResolvedValueOnce({
        message_id: 'result-event',
        run_id: 'run',
        status: 'in_progress',
        parts_done: 1,
        parts_total: 2,
        narration,
      })
      .mockResolvedValueOnce({
        message_id: 'result-event',
        run_id: 'run',
        status: 'complete',
        parts_done: 2,
        parts_total: 2,
        narration,
      })
    chat()
    const preparation = await screen.findByRole('article', {
      name: 'Preparación del análisis',
    })
    await userEvent.click(
      within(preparation).getByRole('button', { name: 'Ejecutar análisis' }),
    )
    await waitFor(() =>
      expect(analysisService.narrate).toHaveBeenCalledTimes(2),
    )
    expect(analysisService.narrate).toHaveBeenCalledWith('p1', 'run')
    expect(analysisService.execute).toHaveBeenCalledOnce()
  })
})

describe('botón de comprensión de archivos', () => {
  it('se ofrece antes de comprender y desaparece después', async () => {
    detail.conversation.current_stage = 'understanding'
    detail.files = [structuredClone(dataset)]
    vi.mocked(chatService.turn).mockImplementation(async () => {
      detail.conversation.stage_data.understood_files = ['f1:tabla']
      detail.messages.push({
        id: 'descripcion',
        position: 2,
        role: 'assistant',
        content: 'El archivo contiene una medición numérica.',
        message_type: 'text',
        metadata: { interaction_mode: 'understanding' },
      })
      return { status: 'completed' }
    })
    chat()
    await userEvent.click(
      await screen.findByRole('button', {
        name: 'Comprender archivos con Gemini',
      }),
    )
    await screen.findByText('El archivo contiene una medición numérica.')
    expect(
      screen.queryByRole('button', { name: /comprender archivos con/i }),
    ).not.toBeInTheDocument()
  })

  it('vuelve a ofrecerse como acción secundaria al añadir un archivo nuevo', async () => {
    detail.conversation.current_stage = 'understanding'
    detail.conversation.stage_data.understood_files = ['f1:tabla']
    detail.files = [
      structuredClone(dataset),
      { ...structuredClone(dataset), id: 'f2', original_name: 'nuevas.csv' },
    ]
    chat()
    const again = await screen.findByRole('button', {
      name: 'Volver a comprender archivos con Gemini',
    })
    expect(again).toHaveClass('secondary')
  })

  it('no se ofrece en conversaciones antiguas que ya describieron sus archivos', async () => {
    detail.conversation.current_stage = 'understanding'
    detail.files = [structuredClone(dataset)]
    detail.messages.push({
      id: 'descripcion',
      position: 2,
      role: 'assistant',
      content: 'Descripción anterior de los archivos.',
      message_type: 'text',
      metadata: { interaction_mode: 'understanding' },
    })
    chat()
    await screen.findByText('Descripción anterior de los archivos.')
    expect(
      screen.queryByRole('button', { name: /comprender archivos con/i }),
    ).not.toBeInTheDocument()
  })
})
