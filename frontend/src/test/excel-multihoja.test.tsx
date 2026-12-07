import { beforeEach, expect, it, vi } from 'vitest'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ProjectData } from '../components/ProjectData'
import { chatService } from '../services/chat'
import type { ProjectFile } from '../types/chat'
import type {
  ExploredColumn,
  ExploredSheet,
  ExploredTable,
} from '../types/exploration'

vi.mock('../services/chat', () => ({
  chatService: {
    files: vi.fn(),
    exploration: vi.fn(),
    rows: vi.fn(),
    download: vi.fn(),
  },
}))

const column = (name: string, rows: number): ExploredColumn => ({
  name,
  type: 'numérica',
  present: rows,
  missing: 0,
  possible_missing: 0,
  distinct: rows,
})
const table = (rows: number, names: string[]): ExploredTable => ({
  rows,
  columns: names.length,
  cells: rows * names.length,
  missing: 0,
  duplicate_rows: 0,
  constant_columns: [],
  possible_identifiers: [],
  variables: names.map((name) => column(name, rows)),
})
const sheets: ExploredSheet[] = [
  { sheet: 'Medición física', role: 'datos', available: true },
  { sheet: 'Economía 日本', role: 'datos', available: true },
  { sheet: 'Diccionario', role: 'auxiliar', available: true },
  { sheet: 'Vacía', role: 'ilegible', available: false },
]
const file: ProjectFile = {
  id: 'excel',
  original_name: 'libro.xlsx',
  file_type: 'xlsx',
  file_role: 'dataset',
  file_size: 500,
  metadata: { sheets: [] },
}

const viewData = async () => {
  await userEvent.click(
    await screen.findByRole('button', { name: 'libro.xlsx' }),
  )
  const button = await screen.findByRole('button', { name: 'Ver datos' })
  await waitFor(() => expect(button).toBeEnabled())
  return button
}
const sheetSelector = () =>
  screen.findByRole('combobox', { name: /Hoja visible de libro.xlsx/ })

beforeEach(() => {
  vi.resetAllMocks()
  vi.mocked(chatService.files).mockResolvedValue([file])
  vi.mocked(chatService.exploration).mockImplementation(
    async (_project, _file, sheet = 'Medición física') => {
      if (sheet === 'Vacía') throw new Error('No se puede explorar esta hoja.')
      return {
        sheet,
        sheets,
        table:
          sheet === 'Economía 日本'
            ? table(2, ['categoría', 'valor'])
            : table(123, ['presión kPa']),
      }
    },
  )
  vi.mocked(chatService.rows).mockImplementation(
    async (_project, _file, offset = 0, sheet) => {
      if (sheet === 'Vacía') throw new Error('La tabla no contiene registros.')
      const other = sheet === 'Economía 日本'
      return {
        sheet: sheet || 'Medición física',
        unsaved_formulas: [[0, 0]],
        offset,
        limit: 50,
        columns: other ? ['categoría', 'valor'] : ['presión kPa'],
        rows: other
          ? [
              ['NA', null],
              ['Sur', '12'],
            ]
          : Array.from({ length: Math.min(50, 123 - offset) }, (_, i) => [
              `${offset + i}`,
            ]),
        total_rows: other ? 2 : 123,
        has_more: !other && offset < 100,
      }
    },
  )
})

it('cambia solo la hoja visual, reinicia paginación y consulta su perfil sin modificar la selección histórica', async () => {
  const user = userEvent.setup()
  render(<ProjectData projectId="privado" />)
  await user.click(await viewData())
  await screen.findByText(/Filas 1–50 de 123/)
  expect(screen.getAllByText('Fórmula sin valor guardado')).toHaveLength(1)
  const selector = screen.getByRole('combobox', {
    name: /Hoja visible de libro.xlsx/,
  })
  expect(selector).toHaveValue('Medición física')
  await user.click(screen.getByRole('button', { name: 'Página siguiente' }))
  await screen.findByText(/Filas 51–100 de 123/)
  await user.selectOptions(selector, 'Economía 日本')
  await screen.findByText(/Hoja: Economía 日本. Filas 1–2 de 2. 2 columnas/)
  expect(chatService.rows).toHaveBeenLastCalledWith(
    'privado',
    'excel',
    0,
    'Economía 日本',
  )
  expect(
    screen.getByRole('columnheader', { name: 'categoría' }),
  ).toBeInTheDocument()
  expect(screen.getByText('Ausente')).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Página anterior' })).toBeDisabled()
  expect(
    screen.getByRole('button', { name: 'Página siguiente' }),
  ).toBeDisabled()
  const exploration = await screen.findByRole('region', {
    name: 'Exploración de libro.xlsx, hoja Economía 日本',
  })
  expect(
    within(exploration).getByRole('heading', { name: 'categoría' }),
  ).toBeInTheDocument()
  expect(within(exploration).queryByText('presión kPa')).not.toBeInTheDocument()
  expect(
    within(screen.getByRole('group', { name: 'Hojas auxiliares' })).getByRole(
      'option',
      { name: 'Diccionario' },
    ),
  ).toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Descargar original' }))
  expect(chatService.download).toHaveBeenCalledWith('privado', file)
  await user.selectOptions(selector, 'Medición física')
  await screen.findByText(/Filas 1–50 de 123/)
  expect(chatService.rows).toHaveBeenLastCalledWith(
    'privado',
    'excel',
    0,
    'Medición física',
  )
})

it('informa hojas no examinables y permite volver a una válida', async () => {
  const user = userEvent.setup()
  render(<ProjectData projectId="privado" />)
  await user.click(await viewData())
  await screen.findByText(/Filas 1–50/)
  await user.selectOptions(await sheetSelector(), 'Vacía')
  expect(
    await screen.findByText(/La tabla no contiene registros/),
  ).toBeInTheDocument()
  expect(
    await screen.findByText(/No se puede explorar esta hoja/),
  ).toBeInTheDocument()
  expect(screen.queryByRole('table')).not.toBeInTheDocument()
  await user.selectOptions(await sheetSelector(), 'Economía 日本')
  await screen.findByRole('table')
  expect(screen.queryByRole('alert')).not.toBeInTheDocument()
})

it('ignora una respuesta tardía de otra hoja al cambiar la selección', async () => {
  let resolve:
    ((value: Awaited<ReturnType<typeof chatService.rows>>) => void) | undefined
  vi.mocked(chatService.rows).mockImplementationOnce(
    () =>
      new Promise((done) => {
        resolve = done
      }),
  )
  render(<ProjectData projectId="privado" />)
  const user = userEvent.setup()
  await user.click(await viewData())
  await user.selectOptions(await sheetSelector(), 'Economía 日本')
  await screen.findByText(/Filas 1–2 de 2/)
  resolve?.({
    sheet: 'Medición física',
    offset: 0,
    limit: 50,
    columns: ['obsoleta'],
    rows: [['vieja']],
    total_rows: 1,
    has_more: false,
  })
  await waitFor(() =>
    expect(screen.queryByText('obsoleta')).not.toBeInTheDocument(),
  )
  expect(
    screen.getByRole('columnheader', { name: 'categoría' }),
  ).toBeInTheDocument()
})
