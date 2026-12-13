import { beforeEach, expect, it, vi } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { Notebooks } from '../components/Notebooks'
import { notebooksService } from '../services/notebooks'
import { chatService } from '../services/chat'
import type { Notebook, NotebookAnalysis } from '../types/notebooks'

vi.mock('../services/notebooks', () => ({
  notebooksService: { list: vi.fn(), get: vi.fn(), download: vi.fn() },
}))
vi.mock('../services/chat', () => ({ chatService: { chart: vi.fn() } }))

const analysis = (
  number: number,
  change: Partial<NotebookAnalysis> = {},
): NotebookAnalysis => ({
  id: `a${number}`,
  conversation_id: 'c1',
  analysis_type: 'comparacion_grupos',
  title: `Análisis ${number}`,
  created_at: '2026-12-13T10:00:00Z',
  code: 'statia.comparar_grupos("T1")',
  number,
  status: 'repetible',
  notes: [],
  same_code_as: null,
  manifest: {
    tipo: 'comparacion_grupos',
    datos: [],
    variables: ['peso'],
    filtros: [],
    metodo: 't de Welch',
    n_usado: 10,
    n_excluido: 2,
    exclusiones: [],
    confianza: 0.95,
    tablas: [{ titulo: 'Comparación', columnas: ['Medida'], filas: [['p']] }],
    graficos: [{ titulo: 'Cajas' }],
    limitaciones: [],
  },
  ...change,
})
const notebook: Notebook = {
  conversation_id: 'c1',
  title: 'Mi tesis',
  items: [
    analysis(1),
    analysis(2, { same_code_as: 1 }),
    analysis(3, {
      analysis_type: 'descriptivo',
      status: 'no',
      code: null,
      notes: ['Statia no guardó el código Python de este análisis.'],
    }),
  ],
  legacy: [{ id: 'r', title: 'Plan antiguo', created_at: '2026-11-01' }],
  files: ['pesos.csv'],
  downloadable: true,
}
const row = {
  conversation_id: 'c1',
  title: 'Mi tesis',
  types: ['comparacion_grupos', 'descriptivo'],
  count: 3,
  legacy_count: 1,
  last_analysis: '2026-12-13T10:00:00Z',
}
const show = () =>
  render(
    <MemoryRouter>
      <Notebooks projectId="p" />
    </MemoryRouter>,
  )

beforeEach(() => {
  vi.resetAllMocks()
  vi.mocked(notebooksService.list).mockResolvedValue([row])
  vi.mocked(notebooksService.get).mockResolvedValue(notebook)
  vi.mocked(chatService.chart).mockResolvedValue(new Blob(['png']))
  URL.createObjectURL = vi.fn(() => 'blob:sintetico')
  URL.revokeObjectURL = vi.fn()
})

it('muestra el código y los resultados guardados por tipo, y descarga el notebook', async () => {
  const user = userEvent.setup()
  show()
  const chat = await screen.findByRole('button', { name: /Mi tesis/ })
  expect(chat).toHaveTextContent(
    '3 análisis · Descriptivos, Comparación de grupos',
  )
  expect(notebooksService.get).not.toHaveBeenCalled()
  await user.click(chat)
  const group = await screen.findByRole('region', {
    name: 'Comparación de grupos',
  })
  expect(screen.getByText(/necesitarás: «pesos.csv»/)).toBeInTheDocument()
  expect(within(group).getAllByText('Se puede ejecutar')).toHaveLength(2)
  // El código y los gráficos no se montan hasta abrirlos.
  expect(screen.queryByText(/statia.comparar_grupos/)).toBeNull()
  expect(chatService.chart).not.toHaveBeenCalled()
  await user.click(within(group).getByText('Ver código Python'))
  expect(await screen.findByText(/statia.comparar_grupos/)).toBeInTheDocument()
  expect(
    within(group).getByText(/mismo código que el análisis 1/),
  ).toBeInTheDocument()
  await user.click(within(group).getAllByText('Ver resultados guardados')[0])
  expect(
    await screen.findByRole('table', { name: 'Comparación' }),
  ).toBeInTheDocument()
  expect(chatService.chart).toHaveBeenCalledWith('p', 'c1', 'a1', 1)

  const other = screen.getByRole('region', { name: 'Descriptivos' })
  expect(within(other).getByText('No se puede repetir')).toBeInTheDocument()
  expect(within(other).getByText(/no guardó el código/)).toBeInTheDocument()
  expect(within(other).queryByText('Ver código Python')).toBeNull()
  const old = screen.getByRole('region', {
    name: 'Análisis del motor anterior',
  })
  expect(old).toHaveTextContent('No hay código guardado')
  expect(old).toHaveTextContent('Plan antiguo')

  vi.mocked(notebooksService.download).mockRejectedValueOnce(
    new Error('Gráfico no disponible.'),
  )
  const button = screen.getByRole('button', { name: /Descargar notebook/ })
  await user.click(button)
  expect(await screen.findByRole('alert')).toHaveTextContent('no disponible')
  await user.click(button)
  expect(notebooksService.download).toHaveBeenLastCalledWith(
    'p',
    'c1',
    'Mi tesis',
  )
  expect(screen.queryByRole('alert')).toBeNull()
})

it('explica cómo ejecutarlo y no ofrece descargar lo que no se puede repetir', async () => {
  vi.mocked(notebooksService.list).mockResolvedValue([
    { ...row, count: 0, types: [], last_analysis: null },
  ])
  vi.mocked(notebooksService.get).mockResolvedValue({
    ...notebook,
    items: [],
    downloadable: false,
  })
  show()
  expect(await screen.findByText(/No acepta otros/)).toBeInTheDocument()
  expect(screen.queryByText(/demuestra|coincide/i)).toBeNull()
  await userEvent.click(screen.getByRole('button', { name: /Sin código/ }))
  expect(
    await screen.findByText(/no hay notebook para descargar/),
  ).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: /Descargar/ })).toBeNull()
})

it('informa el error, permite reintentar y explica el estado vacío', async () => {
  vi.mocked(notebooksService.list)
    .mockRejectedValueOnce(new Error('No se pudo conectar.'))
    .mockResolvedValue([])
  show()
  expect(await screen.findByRole('alert')).toHaveTextContent('conectar')
  await userEvent.click(screen.getByRole('button', { name: 'Reintentar' }))
  expect(await screen.findByText('Aún no hay notebooks')).toBeInTheDocument()
})
