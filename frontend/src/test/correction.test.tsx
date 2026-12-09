import { beforeEach, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { DatasetCorrection } from '../components/DatasetCorrection'
import { ApiError } from '../lib/api'
import { changesCsv, correctionService } from '../services/correction'
import type { Correction, CorrectionJob } from '../types/correction'

vi.mock('../services/correction', async (original) => ({
  ...(await original<typeof import('../services/correction')>()),
  correctionService: {
    overview: vi.fn(),
    start: vi.fn(),
    job: vi.fn(),
    retry: vi.fn(),
    correct: vi.fn(),
    discard: vi.fn(),
    downloadFile: vi.fn(),
    downloadChanges: vi.fn(),
  },
}))

const option = (id: string, title: string, deletes = false): Correction => ({
  id,
  title,
  reason: 'Motivo.',
  count: 2,
  unit: deletes ? 'filas' : 'celdas',
  columns: deletes
    ? []
    : [{ name: 'sede', count: 2, examples: [['LIMA', 'Lima']] }],
  recommended: true,
  deletes,
})
const base: CorrectionJob = {
  id: 'job',
  file_name: 'encuesta.xlsx',
  file_type: 'xlsx',
  status: 'revisando',
  error: null,
  retryable: false,
  expires_in: 1200,
  diagnosis: null,
  result: null,
}
const ready: CorrectionJob = {
  ...base,
  status: 'listo',
  diagnosis: {
    ok: false,
    summary: 'Hay sedes escritas de varias formas.',
    sheets: [
      {
        index: 0,
        sheet: 'Datos',
        tabular: true,
        rows: 10,
        columns: 3,
        corrections: [
          option('h0.categorias', 'Unificar categorías'),
          option('h0.espacios', 'Quitar espacios'),
          option('h0.filas_vacias', 'Eliminar filas vacías', true),
        ],
        notes: [
          {
            kind: 'valores_raros',
            text: 'Valores muy alejados del resto; podrían ser reales',
            column: 'edad',
            count: 1,
            examples: ['999'],
          },
        ],
        missing: [],
      },
    ],
  },
}
const corrected: CorrectionJob = {
  ...ready,
  status: 'corregido',
  result: {
    changes: [
      {
        sheet: 'Datos',
        column: 'sede',
        action: 'Unificar categorías',
        count: 2,
        unit: 'celdas',
      },
    ],
    unchanged: [
      {
        sheet: 'Datos',
        column: 'sede',
        text: 'Quitar espacios',
        count: 2,
        unit: 'celdas',
        review: false,
      },
      {
        sheet: 'Datos',
        column: 'edad',
        text: 'Valores muy alejados del resto',
        count: 1,
        unit: 'celdas',
        review: true,
      },
    ],
    note: 'Se dejó edad como estaba.',
    note_ok: true,
    recoded: false,
  },
}
const show = (job: CorrectionJob | null, message: string | null = null) => {
  vi.mocked(correctionService.overview).mockResolvedValue({
    available: !message,
    message,
    job,
  })
  return render(<DatasetCorrection projectId="p" />)
}

beforeEach(() => {
  vi.resetAllMocks()
})

it('avisa del envío, sube, deja elegir y entrega el resultado', async () => {
  const user = userEvent.setup()
  vi.mocked(correctionService.start).mockResolvedValue(base)
  vi.mocked(correctionService.job).mockResolvedValue(ready)
  vi.mocked(correctionService.correct).mockResolvedValue(corrected)
  vi.mocked(correctionService.downloadFile).mockResolvedValue(undefined)
  show(null)
  expect(
    await screen.findByText(/tu archivo se envía a OpenAI/),
  ).toBeInTheDocument()
  await user.upload(
    screen.getByLabelText(/Elige un archivo/),
    new File(['x'], 'encuesta.xlsx'),
  )
  expect(await screen.findByText(/Revisando tu dataset/)).toBeInTheDocument()
  expect(
    await screen.findByText('Conviene arreglar esto', {}, { timeout: 4000 }),
  ).toBeInTheDocument()
  expect(screen.getByText(/p. ej. 999/)).toBeInTheDocument()
  expect(screen.getAllByText('En tus datos: «LIMA» → «Lima»')).toHaveLength(2)
  // Nada empieza marcado y el atajo nunca marca lo que elimina.
  const boxes = screen.getAllByRole<HTMLInputElement>('checkbox')
  expect(boxes.map((box) => box.checked)).toEqual([false, false, false])
  expect(screen.getByRole('button', { name: 'Corregir' })).toBeDisabled()
  await user.click(screen.getByRole('button', { name: /Marcar las recomend/ }))
  expect(boxes.map((box) => box.checked)).toEqual([true, true, false])
  await user.click(boxes[1])
  await user.type(
    screen.getByLabelText(/Indicación adicional/),
    'deja vacíos los de edad',
  )
  await user.click(screen.getByRole('button', { name: 'Corregir' }))
  expect(correctionService.correct).toHaveBeenCalledWith(
    'p',
    'job',
    ['h0.categorias'],
    'deja vacíos los de edad',
  )
  expect(
    await screen.findByText('Se dejó edad como estaba.'),
  ).toBeInTheDocument()
  expect(screen.getByText(/no conserva fórmulas/)).toBeInTheDocument()
  expect(
    screen.getByRole('table', { name: 'Lista de cambios' }),
  ).toHaveTextContent('2 celdas')
  const unchanged = screen.getByRole('table', { name: /quedó sin cambiar/ })
  expect(unchanged).toHaveTextContent('No se aplicó: Quitar espacios')
  expect(unchanged).toHaveTextContent('Para revisar: Valores muy alejados')
  await user.click(screen.getByRole('button', { name: /archivo corregido/ }))
  expect(correctionService.downloadFile).toHaveBeenCalled()
  await user.click(screen.getByRole('button', { name: /otras correcciones/ }))
  expect(screen.getAllByRole('checkbox')[0]).toBeChecked()
}, 15000)

it('permite reintentar un error y distingue la revisión caducada', async () => {
  vi.mocked(correctionService.retry).mockRejectedValue(new ApiError('x', 404))
  show({ ...base, status: 'error', error: 'Se interrumpió.', retryable: true })
  expect(await screen.findByText(/Se interrumpió/)).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Reintentar' }))
  expect(await screen.findByText(/La revisión caducó/)).toBeInTheDocument()
  expect(screen.getByLabelText(/Elige un archivo/)).toBeEnabled()
})

it('dice que un SAV se entrega corregido en XLSX con sus etiquetas', async () => {
  show({ ...ready, file_name: 'encuesta.sav', converted_from: 'sav' })
  expect(
    await screen.findByText(/no puede escribir en SAV.*se entrega en XLSX/),
  ).toHaveTextContent('hoja «Etiquetas»')
})

it('explica que falta Terra sin simular una revisión', async () => {
  show(null, 'Terra está deshabilitada en el servidor.')
  expect(await screen.findByText(/deshabilitada/)).toBeInTheDocument()
  expect(screen.getByLabelText(/Elige un archivo/)).toBeDisabled()
})

it('la lista de cambios en CSV no deja fórmulas activas', () => {
  const change = { sheet: 'Datos', column: '=1+1', count: 1, unit: 'celdas' }
  expect(changesCsv([{ ...change, action: 'a "b"' }])).toContain(
    `"Datos";"'=1+1";"a ""b""";"1";"celdas"`,
  )
  expect(changesCsv([], corrected.result!.unchanged)).toContain(
    '"Datos";"sede";"No se aplicó: Quitar espacios";"2";"celdas"',
  )
})
