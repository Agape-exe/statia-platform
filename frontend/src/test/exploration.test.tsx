import { beforeEach, expect, it, vi } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ProjectData } from '../components/ProjectData'
import { formatNumber, formatPercent } from '../lib/exploration-format'
import { chatService } from '../services/chat'
import type { ProjectFile } from '../types/chat'
import type { Exploration } from '../types/exploration'

vi.mock('../services/chat', () => ({
  chatService: {
    files: vi.fn(),
    exploration: vi.fn(),
    retryIngestion: vi.fn(),
    ingestion: vi.fn(),
    download: vi.fn(),
  },
}))

const file: ProjectFile = {
  id: 'csv',
  original_name: 'datos.csv',
  file_type: 'csv',
  file_role: 'dataset',
  file_size: 500,
  metadata: { sheets: [] },
}
const base = { missing: 0, possible_missing: 0, present: 40, distinct: 40 }
const exploration: Exploration = {
  sheet: 'tabla',
  sheets: [],
  table: {
    rows: 40,
    columns: 32,
    cells: 1280,
    omitted_columns: 1,
    missing: 4,
    duplicate_rows: 3,
    constant_columns: ['fijo'],
    possible_identifiers: ['id'],
    variables: [
      {
        ...base,
        name: 'edad',
        type: 'numérica',
        present: 36,
        missing: 4,
        numeric: {
          min: 18,
          max: 70,
          mean: 33.456,
          median: 31,
          q1: 25,
          q3: 40,
          std: 9.5,
          outliers: 2,
        },
        histogram: [
          { from: 18, to: 44, count: 30 },
          { from: 44, to: 70, count: 6 },
        ],
      },
      {
        ...base,
        name: 'sede',
        label: 'Sede de atención',
        declared_missing: [{ value: 'No responde (9)', count: 3 }],
        type: 'categórica',
        distinct: 2,
        categories: [
          { value: 'Norte', count: 30 },
          { value: 'Sur', count: 10 },
        ],
      },
      ...Array.from({ length: 30 }, (_, i) => ({
        ...base,
        name: `item_${i}`,
        type: 'texto',
      })),
    ],
  },
}

beforeEach(() => {
  vi.resetAllMocks()
  vi.mocked(chatService.files).mockResolvedValue([file])
  vi.mocked(chatService.exploration).mockResolvedValue(exploration)
})

const open = async (name = 'datos.csv') =>
  userEvent.click(await screen.findByRole('button', { name }))

it('cada dataset empieza cerrado, se abre con teclado y se busca por nombre', async () => {
  const user = userEvent.setup()
  vi.mocked(chatService.files).mockResolvedValue([
    {
      ...file,
      summary: { data_sheets: null, total_sheets: null, rows: 40, columns: 32 },
    },
    {
      ...file,
      id: 'libro',
      original_name: 'Medición.xlsx',
      file_type: 'xlsx',
      summary: { data_sheets: 4, total_sheets: 5, rows: null, columns: null },
    },
  ])
  render(<ProjectData projectId="p" />)
  const toggle = await screen.findByRole('button', { name: 'datos.csv' })
  expect(toggle).toHaveAttribute('aria-expanded', 'false')
  expect(
    screen.getByText(/CSV · 0.5 KB · 40 filas y 32 columnas/),
  ).toBeVisible()
  expect(screen.getByText(/XLSX · 0.5 KB · 4 hojas$/)).toBeVisible()
  expect(chatService.exploration).not.toHaveBeenCalled()
  toggle.focus()
  await user.keyboard('{Enter}')
  const view = await screen.findByRole('region', { name: /Exploración de/ })
  expect(view).toBeVisible()
  await user.keyboard(' ')
  expect(toggle).toHaveAttribute('aria-expanded', 'false')
  expect(view).not.toBeVisible()
  await user.keyboard(' ')
  expect(view).toBeVisible()
  expect(chatService.exploration).toHaveBeenCalledTimes(1)
  const search = screen.getByRole('searchbox', { name: /Buscar archivo/ })
  await user.type(search, 'medicion')
  expect(screen.getAllByRole('article')).toHaveLength(1)
  expect(screen.getByRole('button', { name: 'Medición.xlsx' })).toBeVisible()
  await user.type(search, 'zzz')
  expect(screen.getByText('Ningún archivo coincide.')).toBeVisible()
})

it('al abrir un dataset muestra la exploración y permite filtrar columnas', async () => {
  const user = userEvent.setup()
  render(<ProjectData projectId="p" />)
  await open()
  const view = await screen.findByRole('region', {
    name: 'Exploración de datos.csv',
  })
  expect(within(view).getByText('4 (0.3 %)')).toBeInTheDocument()
  expect(
    within(view).getByText('Se omitió 1 columna vacía sin título.'),
  ).toBeInTheDocument()
  const age = within(view).getByRole('heading', { name: 'edad' }).closest('li')!
  expect(within(age).getByText('4 (10 %)')).toBeInTheDocument()
  expect(within(age).getByText('33.46')).toBeInTheDocument()
  expect(
    within(age).getByRole('img', { name: /18 a 44, 30; 44 a 70, 6/ }),
  ).toBeInTheDocument()
  expect(within(view).getByText(/30 · 75 %/)).toBeInTheDocument()
  expect(within(view).getAllByRole('heading')).toHaveLength(24)
  await user.click(screen.getByRole('button', { name: 'Mostrar más columnas' }))
  expect(within(view).getAllByRole('heading')).toHaveLength(32)
  const columns = screen.getByRole('searchbox', { name: 'Buscar columna' })
  await user.type(columns, 'SED')
  expect(within(view).getAllByRole('heading')).toHaveLength(1)
  expect(within(view).getByText('Sede de atención')).toBeInTheDocument()
  expect(within(view).getByText('No responde (9): 3')).toBeInTheDocument()
  await user.clear(columns)
  await user.selectOptions(screen.getByRole('combobox'), 'numérica')
  expect(screen.getByText('1 de 32 columnas')).toBeInTheDocument()
})

it('informa el fallo, permite reintentar y distingue una tabla vacía', async () => {
  vi.mocked(chatService.exploration)
    .mockRejectedValueOnce(new Error('Sin memoria'))
    .mockResolvedValueOnce({ sheet: null, sheets: [], table: null })
  render(<ProjectData projectId="p" />)
  await open()
  expect(await screen.findByRole('alert')).toHaveTextContent('Sin memoria')
  await userEvent.click(
    screen.getByRole('button', { name: 'Reintentar exploración' }),
  )
  expect(await screen.findByText('Sin datos para explorar.')).toBeVisible()
})

it('un procesamiento fallido se reintenta y después se explora', async () => {
  vi.mocked(chatService.files).mockResolvedValue([
    {
      ...file,
      metadata: {
        sheets: [],
        ingestion: {
          status: 'fallido',
          progress: 0,
          error: 'Se interrumpió',
          retryable: true,
        },
      },
    },
  ])
  vi.mocked(chatService.retryIngestion).mockResolvedValue(file)
  render(<ProjectData projectId="p" />)
  await open()
  expect(await screen.findByRole('alert')).toHaveTextContent('Se interrumpió')
  expect(chatService.exploration).not.toHaveBeenCalled()
  await userEvent.click(
    screen.getByRole('button', { name: 'Reintentar procesamiento' }),
  )
  expect(
    await screen.findByRole('region', { name: 'Exploración de datos.csv' }),
  ).toBeInTheDocument()
})

it('conserva cifras pequeñas sin mostrarlas como cero', () => {
  expect(formatNumber(0.000123)).toBe('0.000123')
  expect(formatPercent(1, 100000)).toBe('<0.1 %')
  expect(formatPercent(0, 0)).toBe('0 %')
})
