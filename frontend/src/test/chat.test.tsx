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
    await screen.findByText(`Archivo: ${dataset.original_name}`),
  ).toBeVisible()
  expect(screen.queryByText('Estado del plan')).not.toBeInTheDocument()
  expect(
    screen.queryByLabelText('Archivos relacionados'),
  ).not.toBeInTheDocument()
  expect(screen.queryByText(/Hoja: tabla/)).not.toBeInTheDocument()
})

it('no deja el aviso de asociación cuando el archivo ya no existe', async () => {
  detail.conversation.current_stage = 'goal'
  detail.files = []
  detail.messages.push({
    id: 'attachment',
    role: 'system',
    position: 2,
    content: 'Archivo asociado a la conversación.',
    message_type: 'event',
    metadata: { file_ids: ['rechazado'] },
  })
  chat()
  expect(
    await screen.findByText('Hola, puedo ayudarte a entender tus datos.'),
  ).toBeVisible()
  expect(
    screen.queryByText('Archivo asociado a la conversación.'),
  ).not.toBeInTheDocument()
})

describe('chat persistente y acciones', () => {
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
    await user.click(
      await screen.findByRole('button', { name: 'Renombrar conversación' }),
    )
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
    await user.click(
      screen.getByRole('button', { name: 'Eliminar conversación' }),
    )
    expect(chatService.remove).not.toHaveBeenCalled()
    await user.click(
      screen.getByRole('button', { name: 'Confirmar eliminación' }),
    )
    await waitFor(() =>
      expect(chatService.remove).toHaveBeenCalledWith('p1', 'c1'),
    )
  })

  it('muestra en el diálogo el fallo al eliminar y permite reintentar', async () => {
    vi.mocked(chatService.remove)
      .mockRejectedValueOnce(new Error('La conversación se conserva.'))
      .mockResolvedValueOnce(undefined)
    chat()
    const user = userEvent.setup()
    await user.click(
      await screen.findByRole('button', { name: 'Eliminar conversación' }),
    )
    const dialog = screen.getByRole('dialog')
    const confirm = within(dialog).getByRole('button', {
      name: 'Confirmar eliminación',
    })
    await user.click(confirm)
    expect(
      await within(dialog).findByText('La conversación se conserva.'),
    ).toBeInTheDocument()

    await user.click(confirm)
    await waitFor(() =>
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument(),
    )
    expect(chatService.remove).toHaveBeenCalledTimes(2)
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
    // Sin desplegable de hoja: el sistema la elige y la tarjeta solo ofrece la descarga.
    await screen.findByText('libro.xlsx')
    expect(
      screen.queryByLabelText('Hoja de libro.xlsx'),
    ).not.toBeInTheDocument()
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

  it('un Excel es instrumento o dataset según dónde se adjunta', async () => {
    const roles = () =>
      vi.mocked(chatService.upload).mock.calls.map((call) => call[3])
    const form = new File(['x'], 'Encuesta.XLS')
    detail.conversation.current_stage = 'upload_instrument'
    const { unmount } = chat()
    const user = userEvent.setup()
    const clip = await screen.findByLabelText('Archivos para adjuntar')
    const accepted = clip.getAttribute('accept')?.split(',')
    expect(accepted).toEqual(expect.arrayContaining(['.xls', '.xlsx']))
    await user.upload(clip, form)
    await waitFor(() => expect(roles()).toEqual(['instrument']))
    await waitFor(() =>
      expect(
        screen.getByRole('button', { name: 'Adjuntar archivos' }),
      ).toBeEnabled(),
    )
    await user.upload(
      screen.getByLabelText('Archivos para adjuntar'),
      new File(['x'], 'cuestionario.xlsx'),
    )
    await waitFor(() => expect(roles()).toEqual(['instrument', 'instrument']))
    unmount()
    detail.conversation.current_stage = 'ready'
    chat()
    // Fuera del paso de instrumentos, el clip es la única vía: un Excel es dataset.
    await screen.findByRole('button', { name: 'Adjuntar archivos' })
    expect(
      screen.queryByRole('button', { name: /Excel como instrumento/ }),
    ).not.toBeInTheDocument()
    await user.upload(screen.getByLabelText('Archivos para adjuntar'), [
      form,
      new File(['x'], 'datos.sav'),
    ])
    await waitFor(() =>
      expect(roles().slice(2)).toEqual(['dataset', 'dataset']),
    )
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
    let finish!: (value: { status: 'completed' }) => void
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
    expect(screen.getByRole('status')).toHaveTextContent('Statia está pensando')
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
    await user.click(
      screen.getByRole('button', { name: 'Ocultar conversaciones' }),
    )
    expect(
      screen.getByRole('button', { name: 'Mostrar conversaciones' }),
    ).toHaveAttribute('aria-expanded', 'false')
    expect(
      screen.queryByRole('navigation', { name: 'Conversaciones' }),
    ).not.toBeInTheDocument()
    expect(input).toHaveValue('Un borrador')
    await user.click(
      screen.getByRole('button', { name: 'Mostrar conversaciones' }),
    )
    expect(
      screen.getByRole('button', { name: 'Ocultar conversaciones' }),
    ).toHaveAttribute('aria-expanded', 'true')
    expect(chatService.get).toHaveBeenCalledTimes(1)
    vi.mocked(chatService.turn).mockRejectedValueOnce(
      new ApiError('Error recuperable', 503),
    )
    await user.keyboard('{Tab}')
    await user.click(screen.getByRole('button', { name: 'Enviar' }))
    await screen.findByText('Error recuperable')
    await user.click(
      screen.getByRole('button', { name: 'Ocultar conversaciones' }),
    )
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
    await user.click(screen.getByRole('button', { name: 'Abrir menú' }))
    expect(
      screen.getByRole('dialog', { name: 'Menú del proyecto' }),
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
  'un libro pendiente de versiones anteriores no pide elegir hoja en %s',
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
    // El servidor elige la hoja principal en el turno; el chat no muestra selector ni aviso.
    await waitFor(() => expect(chatService.turn).toHaveBeenCalledOnce())
    expect(chatService.turn).toHaveBeenCalledWith(
      'p1',
      'c1',
      expect.objectContaining({ action: 'files_ready' }),
    )
    expect(
      screen.queryByRole('combobox', { name: 'Hoja de Notas.xlsx' }),
    ).not.toBeInTheDocument()
    expect(screen.queryByText(/Selecciona la hoja principal/)).toBeNull()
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
})
