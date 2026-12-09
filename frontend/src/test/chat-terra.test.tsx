import { beforeEach, expect, it, vi } from 'vitest'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { StatisticalChat } from '../components/StatisticalChat'
import { csvText, shortTable } from '../lib/chat-analysis'
import { chatService } from '../services/chat'
import type {
  ChatAnalysis,
  ConversationDetail,
  ProjectFile,
  Proposal,
} from '../types/chat'
import type { Project } from '../types/project'

vi.mock('../services/chat', () => ({
  chatService: {
    list: vi.fn(),
    files: vi.fn(),
    get: vi.fn(),
    create: vi.fn(),
    turn: vi.fn(),
    turnStatus: vi.fn(),
    upload: vi.fn(),
    chart: vi.fn(),
  },
}))

const analysis: ChatAnalysis = {
  id: 'a1',
  title: 'peso según sexo',
  manifest: {
    tipo: 'comparacion_grupos',
    datos: [{ tabla: 'T1', archivo: 'pesos.csv', hoja: null, filas: 12 }],
    variables: ['peso', 'sexo'],
    filtros: ['edad > 25'],
    metodo: 't de Welch',
    n_usado: 10,
    n_excluido: 2,
    exclusiones: ['2 sin peso'],
    confianza: 0.95,
    tablas: [
      {
        titulo: 'Comparación',
        columnas: ['Medida', 'Valor'],
        filas: [
          ['Diferencia', -9.75],
          ['p', 0.0002],
        ],
      },
    ],
    graficos: [{ titulo: 'Cajas' }],
    limitaciones: ['No demuestra causalidad.'],
  },
}
const dataset = {
  id: 'f1',
  original_name: 'pesos.csv',
  file_type: 'csv',
  file_role: 'dataset',
  file_size: 10,
  metadata: { sheets: [], profile: { columns: [] } },
} as unknown as ProjectFile
let detail: ConversationDetail

beforeEach(() => {
  vi.resetAllMocks()
  detail = {
    conversation: {
      id: 'c1',
      assistant_provider: 'openai',
      project_id: 'p1',
      title: 'Pesos',
      primary_goal: null,
      current_stage: 'ready',
      updated_at: '',
      stage_data: {},
    },
    messages: [],
    files: [],
    proposals: [],
  }
  vi.mocked(window.matchMedia).mockReturnValue({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  } as unknown as MediaQueryList)
  vi.mocked(chatService.list).mockImplementation(async () => [
    detail.conversation,
  ])
  vi.mocked(chatService.files).mockImplementation(async () => detail.files)
  vi.mocked(chatService.get).mockImplementation(async () =>
    structuredClone(detail),
  )
  vi.mocked(chatService.turn).mockResolvedValue({ status: 'processing' })
  vi.mocked(chatService.turnStatus).mockResolvedValue({
    status: 'completed',
    stage: null,
    error: null,
  })
  vi.mocked(chatService.chart).mockResolvedValue(new Blob(['png']))
  URL.createObjectURL = vi.fn(() => 'blob:sintetico')
  URL.revokeObjectURL = vi.fn()
})

const chat = () =>
  render(
    <MemoryRouter>
      <StatisticalChat project={{ id: 'p1' } as Project} />
    </MemoryRouter>,
  )
it('abre la conversación enlazada desde Resultados', async () => {
  const other = { ...detail.conversation, id: 'c0' }
  vi.mocked(chatService.list).mockResolvedValue([other, detail.conversation])
  render(
    <MemoryRouter initialEntries={['/?conversacion=c1']}>
      <StatisticalChat project={{ id: 'p1' } as Project} />
    </MemoryRouter>,
  )
  await input()
  expect(chatService.get).toHaveBeenCalledWith('p1', 'c1')
  expect(chatService.get).not.toHaveBeenCalledWith('p1', 'c0')
})
const input = () =>
  screen.findByRole('textbox', { name: 'Mensaje para Statia' })

it('espera la respuesta en segundo plano y muestra los resultados dentro del mensaje', async () => {
  vi.mocked(chatService.turnStatus)
    .mockResolvedValueOnce({
      status: 'processing',
      stage: 'Calculando con Python…',
      error: null,
    })
    .mockImplementationOnce(async () => {
      detail.messages.push({
        id: 'm2',
        position: 2,
        role: 'assistant',
        content:
          'Hay diferencia.\n\n{{tabla:1.1}}\n\nAsí se ve.\n\n{{grafico:1.1}}',
        message_type: 'text',
        metadata: { inline_results: true },
        analyses: [analysis],
      })
      return { status: 'completed', stage: null, error: null }
    })
  chat()
  await userEvent.type(await input(), 'Compara los grupos{Enter}')
  expect(await screen.findByText('Calculando con Python…')).toBeInTheDocument()
  const answer = (
    await screen.findByText('Hay diferencia.', {}, { timeout: 4000 })
  ).closest('article')!
  expect(answer).toHaveTextContent(/Hay diferencia\..*-9\.75.*Así se ve\./)
  expect(await within(answer).findByRole('img')).toBeInTheDocument()
  expect(chatService.chart).toHaveBeenCalledWith('p1', 'c1', 'a1', 1)
  expect(
    within(answer).getByRole('button', { name: 'Descargar PNG de Cajas' }),
  ).toBeInTheDocument()
  expect(
    within(answer).getByRole('button', {
      name: 'Descargar CSV de Comparación',
    }),
  ).toBeInTheDocument()
  expect(answer).not.toHaveTextContent(/\{\{|Método|Casos|ejecutado/i)
  expect(await input()).toBeEnabled()
})

it('integra las respuestas guardadas y oculta la solicitud automática', async () => {
  detail.messages = [
    {
      id: 'm1',
      position: 1,
      role: 'user',
      content: 'Comprender los archivos adjuntos',
      message_type: 'text',
      metadata: {},
    },
    {
      id: 'm2',
      position: 2,
      role: 'assistant',
      content: 'Revisé tus datos.',
      message_type: 'text',
      metadata: {
        recommendations: ['Revisar la edad'],
        failures: ['La hoja B no tiene pesos'],
      },
      analyses: [analysis, { ...analysis, id: 'a2' }],
    },
  ]
  chat()
  const answer = (await screen.findByText('Revisé tus datos.')).closest(
    'article',
  )!
  expect(
    screen.queryByText('Comprender los archivos adjuntos'),
  ).not.toBeInTheDocument()
  expect(within(answer).getByText('Revisar la edad').tagName).toBe('LI')
  expect(answer).toHaveTextContent('La hoja B no tiene pesos')
  expect(
    within(answer).getByText('Ver más tablas y gráficos').closest('details'),
  ).not.toHaveAttribute('open')
  expect(answer).not.toHaveTextContent(/Recomendado, sin ejecutar|Python/)
})

it('resume los descriptivos a las columnas esenciales', () => {
  const columnas =
    'Variable,n,Ausentes,Media,Desviación estándar,IC 95 % inferior,IC 95 % superior,Mínimo,Q1,Mediana,Q3,Máximo'.split(
      ',',
    )
  const fila = ['peso', 10, 0, 5, 1, 4, 6, 2, 3, 5, 7, 9]
  expect(shortTable({ titulo: 'x', columnas, filas: [fila] })).toMatchObject({
    columnas:
      'Variable,n,Media,Desviación estándar,Mínimo,Mediana,Máximo'.split(','),
    filas: [['peso', 10, 5, 1, 2, 5, 9]],
  })
})

it('informa el fallo y reintenta la misma solicitud', async () => {
  vi.mocked(chatService.turnStatus).mockResolvedValueOnce({
    status: 'failed',
    stage: null,
    error: 'El análisis tardó demasiado.',
  })
  chat()
  await userEvent.type(await input(), 'Compara{Enter}')
  expect(
    await screen.findByText('El análisis tardó demasiado.'),
  ).toBeInTheDocument()
  await userEvent.click(
    screen.getByRole('button', { name: 'Reintentar solicitud' }),
  )
  await waitFor(() => expect(chatService.turn).toHaveBeenCalledTimes(2))
  const [first, second] = vi.mocked(chatService.turn).mock.calls
  expect(second[2]).toEqual(first[2])
})

it('al abrir una conversación retoma la respuesta en curso sin reenviarla', async () => {
  detail.conversation.active_request_id = 'r1'
  detail.retry_turn = {
    request_id: 'r1',
    action: 'message',
    content: 'Compara',
    file_ids: [],
    share_samples: false,
    share_instrument_text: false,
  }
  vi.mocked(chatService.turnStatus).mockImplementation(async () => {
    detail.conversation.active_request_id = null
    detail.retry_turn = null
    return { status: 'completed', stage: null, error: null }
  })
  chat()
  await waitFor(() =>
    expect(chatService.turnStatus).toHaveBeenCalledWith('p1', 'c1', 'r1'),
  )
  await waitFor(async () => expect(await input()).toBeEnabled())
  expect(chatService.turn).not.toHaveBeenCalled()
})

it('explora una sola vez al reutilizar archivos y al adjuntar un dataset', async () => {
  detail.conversation.current_stage = 'reuse'
  detail.conversation.stage_data = { reuse_file_ids: ['f1'] }
  detail.files = [dataset]
  vi.mocked(chatService.turn).mockImplementation(async (_p, _c, turn) => {
    detail.conversation.current_stage = 'ready'
    return { status: turn.action === 'reuse' ? 'completed' : 'processing' }
  })
  chat()
  await userEvent.click(
    await screen.findByRole('button', { name: 'Reutilizar archivos' }),
  )
  const actions = () =>
    vi.mocked(chatService.turn).mock.calls.map(([, , turn]) => turn.action)
  await waitFor(() => expect(actions()).toEqual(['reuse', 'files_ready']))
  await waitFor(async () => expect(await input()).toBeEnabled())
  await userEvent.upload(
    screen.getByLabelText('Archivos para adjuntar'),
    new File(['a'], 'otro.csv'),
  )
  await waitFor(() =>
    expect(actions()).toEqual(['reuse', 'files_ready', 'files_ready']),
  )
})

it('conserva los planes anteriores en solo lectura y avisa de lo que recibe OpenAI', async () => {
  detail.proposals = [
    {
      id: 'pr1',
      title: 'Describir notas',
      objective: 'Conocer las notas',
      status: 'proposed',
      analysis_plan: {
        variables: [],
        method: 'Descriptivos',
        justification: 'Hay datos',
        requirements: [],
        limitations: [],
        expected_outputs: [],
        joins: [],
      },
    } as unknown as Proposal,
  ]
  chat()
  expect(
    await screen.findByText('Propuesta anterior: Describir notas'),
  ).toBeInTheDocument()
  expect(
    screen.queryByRole('button', { name: /Aceptar plan|Ejecutar|Preparar/ }),
  ).not.toBeInTheDocument()
  expect(screen.queryByText(/Gemini/)).not.toBeInTheDocument()
  expect(
    screen.getByText(/cada\s+archivo original de esta conversación/),
  ).toBeInTheDocument()
})

it('el CSV conserva los decimales y neutraliza fórmulas', () => {
  expect(
    csvText({
      titulo: 'x',
      columnas: ['a', 'b,c'],
      filas: [
        ['=1+1', -0.123456789],
        ['di "hola"', null],
      ],
    }),
  ).toBe('﻿a,"b,c"\r\n\'=1+1,-0.123456789\r\n"di ""hola""",')
})
