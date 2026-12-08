import { beforeEach, expect, it, vi } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { ChatResults } from '../components/ChatResults'
import { chatResultsService } from '../services/chat-results'
import { chatService } from '../services/chat'
import type { ChatResult, ChatResultItem } from '../types/chat-results'

vi.mock('../services/chat-results', () => ({
  chatResultsService: { list: vi.fn(), get: vi.fn(), downloadZip: vi.fn() },
}))
vi.mock('../services/chat', () => ({
  chatService: { list: vi.fn(), chart: vi.fn() },
}))

const item = (
  id: string,
  type: string,
  filtros: string[] = [],
): ChatResultItem => ({
  id,
  conversation_id: 'c1',
  analysis_type: type,
  title: `Resultado ${id}`,
  created_at: '2026-12-08T10:00:00Z',
  datos: [{ tabla: 'T1', archivo: 'pesos.xlsx', hoja: 'Datos', filas: 12 }],
  filtros,
  n_usado: 10,
  n_excluido: 2,
})
const detail: ChatResult = {
  ...item('a', 'comparacion_grupos'),
  manifest: {
    tipo: 'comparacion_grupos',
    datos: [],
    variables: ['peso', 'sexo'],
    filtros: [],
    metodo: 't de Welch',
    n_usado: 10,
    n_excluido: 2,
    exclusiones: ['2 sin peso'],
    confianza: 0.95,
    tablas: [{ titulo: 'Comparación', columnas: ['Medida'], filas: [['p']] }],
    graficos: [{ titulo: 'Cajas' }],
    limitaciones: ['No demuestra causalidad.'],
  },
}
const show = () =>
  render(
    <MemoryRouter>
      <ChatResults projectId="p" />
    </MemoryRouter>,
  )

beforeEach(() => {
  vi.resetAllMocks()
  vi.mocked(chatService.list).mockResolvedValue([
    { id: 'c1', title: 'Mi tesis' },
  ] as never)
  vi.mocked(chatService.chart).mockResolvedValue(new Blob(['png']))
  vi.mocked(chatResultsService.get).mockResolvedValue(detail)
  URL.createObjectURL = vi.fn(() => 'blob:sintetico')
  URL.revokeObjectURL = vi.fn()
})

it('agrupa por tipo, carga el detalle al abrir, filtra, pagina y descarga', async () => {
  const user = userEvent.setup()
  vi.mocked(chatResultsService.list)
    .mockResolvedValueOnce({
      items: [
        item('a', 'comparacion_grupos', ['edad > 25']),
        item('b', 'descriptivo'),
        item('c', 'comparacion_grupos'),
      ],
      has_more: true,
    })
    .mockResolvedValueOnce({
      items: [item('d', 'comparacion_grupos')],
      has_more: false,
    })
    .mockResolvedValue({ items: [], has_more: false })
  show()
  const group = await screen.findByRole('region', {
    name: 'Comparación de grupos',
  })
  expect(
    screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent),
  ).toEqual(['Descriptivos', 'Comparación de grupos'])
  expect(within(group).getByText(/Filtros: edad > 25/)).toBeInTheDocument()
  expect(within(group).getAllByText(/pesos.xlsx \/ Datos/)).toHaveLength(2)
  expect(within(group).getAllByRole('link')[0]).toHaveAttribute(
    'href',
    '/proyectos/p/asistente?conversacion=c1',
  )
  // Plegado: todavía no se pidió ningún detalle.
  expect(chatResultsService.get).not.toHaveBeenCalled()

  await user.click(screen.getByRole('button', { name: /Cargar más/ }))
  expect(await within(group).findByText('Resultado d')).toBeInTheDocument()
  expect(chatResultsService.list).toHaveBeenLastCalledWith(
    'p',
    { type: '', conversation: '' },
    3,
  )
  await user.click(screen.getByText('Resultado a'))
  expect(
    await screen.findByRole('table', { name: 'Comparación' }),
  ).toBeInTheDocument()
  expect(screen.getByText('t de Welch')).toBeInTheDocument()
  expect(screen.getByText('No demuestra causalidad.')).toBeInTheDocument()
  expect(await screen.findByAltText('Gráfico: Cajas')).toBeInTheDocument()
  expect(chatService.chart).toHaveBeenCalledWith('p', 'c1', 'a', 1)
  vi.mocked(chatResultsService.downloadZip).mockRejectedValue(
    new Error('Gráfico no disponible.'),
  )
  await user.click(screen.getByRole('button', { name: /ZIP/ }))
  expect(await screen.findByRole('alert')).toHaveTextContent('no disponible')

  await user.selectOptions(
    screen.getByLabelText('Tipo de análisis'),
    'Fiabilidad',
  )
  expect(
    await screen.findByText('No hay resultados con estos filtros'),
  ).toBeInTheDocument()
  await user.selectOptions(screen.getByLabelText('Conversación'), 'Mi tesis')
  expect(chatResultsService.list).toHaveBeenLastCalledWith('p', {
    type: 'fiabilidad',
    conversation: 'c1',
  })
})

it('informa el error, permite reintentar y explica el estado vacío', async () => {
  vi.mocked(chatResultsService.list)
    .mockRejectedValueOnce(new Error('Falta aplicar la migración.'))
    .mockResolvedValue({ items: [], has_more: false })
  show()
  expect(await screen.findByRole('alert')).toHaveTextContent('migración')
  await userEvent.click(screen.getByRole('button', { name: 'Reintentar' }))
  expect(await screen.findByText('Aún no hay resultados')).toBeInTheDocument()
})
