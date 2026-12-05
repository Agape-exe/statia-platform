import { describe, expect, it, vi } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { WorkbookStructurePanel } from '../components/WorkbookStructurePanel'
import { ProposalCard } from '../components/ProposalCard'
import {
  describeDataSource,
  showsStructure,
  viewTraceText,
} from '../lib/workbook'
import type {
  DataSource,
  ProjectFile,
  Proposal,
  WorkbookStructure,
} from '../types/chat'

const column = (name: string) => ({
  name,
  physical_type: 'numeric',
  statistical_type: 'continuous',
  semantic_hint: 'Tentativo',
  unique: 10,
  missing: 0,
})
const profile = (names: string[], rows: number) => ({
  profile_version: 2,
  row_count: rows,
  column_count: names.length,
  missing_count: 0,
  duplicate_rows: 0,
  columns: names.map(column),
})
const file: ProjectFile = {
  id: 'libro',
  original_name: 'pacientes.xlsx',
  file_type: 'xlsx',
  file_role: 'dataset',
  file_size: 900,
  metadata: {
    sheets: ['Pacientes', 'Mediciones', 'Diccionario'],
    selected_sheet: 'Mediciones',
    profile: profile(['id_paciente', 'visita', 'presion_sistolica'], 120),
    sheet_profiles: [
      {
        sheet: 'Pacientes',
        status: 'available',
        warnings: [],
        role: 'datos',
        role_reason: 'Tabla de 40 registros y 3 columnas.',
        profile: profile(['id_paciente', 'sexo', 'edad'], 40),
        layout: { header_row: 1, legacy: true },
      },
      {
        sheet: 'Mediciones',
        status: 'available',
        warnings: [],
        role: 'datos',
        role_reason: 'Tabla de 120 registros y 3 columnas.',
        profile: profile(['id_paciente', 'visita', 'presion_sistolica'], 120),
        layout: {
          header_row: 3,
          legacy: false,
          total_rows: [125],
          renamed_headers: [
            { column: 3, original: null, name: 'columna_3', reason: 'empty' },
          ],
        },
      },
      {
        sheet: 'Diccionario',
        status: 'available',
        warnings: [],
        role: 'auxiliar',
        aux_kind: 'diccionario',
        role_reason: 'Describe columnas de otras hojas.',
        profile: profile(['variable', 'descripcion'], 4),
      },
    ],
  },
}
const structure: WorkbookStructure = {
  status: 'available',
  pattern: 'related',
  summary:
    '`Pacientes` y `Mediciones` se relacionan por `id_paciente` (100 % de las filas con pareja).',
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
}

function panel(props: Partial<Parameters<typeof WorkbookStructurePanel>[0]>) {
  const onCorrect = vi.fn()
  const onHeaderRow = vi.fn()
  render(
    <WorkbookStructurePanel
      file={file}
      structure={structure}
      corrections={[]}
      busy={false}
      onCorrect={onCorrect}
      onHeaderRow={onHeaderRow}
      {...props}
    />,
  )
  return { onCorrect, onHeaderRow }
}

describe('Estructura del libro', () => {
  it('muestra roles, notas de lectura y relaciones con su confianza', () => {
    panel({})
    const table = screen.getByRole('table', { name: /Hojas y papel/ })
    expect(within(table).getByText(/Auxiliar \(contexto/)).toBeTruthy()
    expect(within(table).getByText(/Encabezado en la fila 3/)).toBeTruthy()
    expect(within(table).getByText(/totales conservadas: 125/)).toBeTruthy()
    expect(
      screen.getByText(/«Pacientes» y «Mediciones» se relacionan/),
    ).toBeTruthy()
    expect(screen.getByText('Evidencia fuerte')).toBeTruthy()
    expect(screen.getByText(/1:N \(varias filas por unidad\)/)).toBeTruthy()
    expect(screen.getByText(/nunca filas ni el texto/)).toBeTruthy()
  })

  it('envía la corrección de independencia y la unión por columna', async () => {
    const user = userEvent.setup()
    const { onCorrect } = panel({})
    await user.click(
      screen.getByRole('button', { name: 'Estas hojas no se relacionan' }),
    )
    expect(onCorrect).toHaveBeenCalledWith({
      sheets: ['Pacientes', 'Mediciones'],
      decision: 'independent',
    })
    const join = screen.getByRole('group', { name: 'Indicar una relación' })
    const joinButton = within(join).getByRole('button', {
      name: 'Unir por esta columna',
    })
    expect((joinButton as HTMLButtonElement).disabled).toBe(true)
    await user.selectOptions(
      within(join).getByLabelText('Columna clave en la primera hoja'),
      'id_paciente',
    )
    await user.selectOptions(
      within(join).getByLabelText('Segunda hoja'),
      'Mediciones',
    )
    await user.selectOptions(
      within(join).getByLabelText('Columna clave en la segunda hoja'),
      'id_paciente',
    )
    await user.click(joinButton)
    expect(onCorrect).toHaveBeenLastCalledWith({
      sheets: ['Pacientes', 'Mediciones'],
      decision: 'join',
      keys: [{ left: 'id_paciente', right: 'id_paciente' }],
    })
  })

  it('refleja una corrección previa y permite restablecerla', async () => {
    const user = userEvent.setup()
    const { onCorrect } = panel({
      corrections: [
        { sheets: ['Mediciones', 'Pacientes'], decision: 'independent' },
      ],
    })
    expect(screen.getByText(/Indicaste que no se relacionan/)).toBeTruthy()
    expect(
      screen.queryByRole('button', { name: 'Estas hojas no se relacionan' }),
    ).toBeNull()
    await user.click(
      screen.getByRole('button', { name: 'Restablecer lo detectado' }),
    )
    expect(onCorrect).toHaveBeenCalledWith({
      sheets: ['Pacientes', 'Mediciones'],
      decision: 'reset',
    })
  })

  it('corrige la fila de encabezado de una hoja', async () => {
    const user = userEvent.setup()
    const { onHeaderRow } = panel({})
    const form = screen.getByRole('group', {
      name: 'Corregir la fila de encabezado',
    })
    await user.selectOptions(within(form).getByLabelText('Hoja'), 'Mediciones')
    const input = within(form).getByLabelText('Fila de encabezado')
    expect((input as HTMLInputElement).value).toBe('3')
    await user.clear(input)
    await user.type(input, '1')
    await user.click(
      within(form).getByRole('button', { name: 'Leer desde esta fila' }),
    )
    expect(onHeaderRow).toHaveBeenCalledWith('Mediciones', 1)
  })

  it('informa estados de carga y fallo sin inventar relaciones', () => {
    const { unmount } = render(
      <WorkbookStructurePanel
        file={file}
        structure={{ status: 'pending' }}
        corrections={[]}
        busy={false}
        onCorrect={vi.fn()}
        onHeaderRow={vi.fn()}
      />,
    )
    expect(screen.getByRole('status').textContent).toMatch(
      /Calculando la estructura/,
    )
    unmount()
    panel({ structure: { status: 'failed' } })
    expect(screen.getByRole('alert').textContent).toMatch(/No se pudo calcular/)
    expect(screen.queryByText('Evidencia fuerte')).toBeNull()
  })

  it('solo aparece en libros con varias hojas o lectura no trivial', () => {
    const single: ProjectFile = {
      ...file,
      metadata: {
        ...file.metadata,
        sheet_profiles: [
          { ...file.metadata.sheet_profiles![0]!, layout: undefined },
        ],
      },
    }
    expect(showsStructure(file)).toBe(true)
    expect(showsStructure(single)).toBe(false)
    expect(showsStructure({ ...file, file_type: 'csv' })).toBe(false)
  })
})

const source: DataSource = {
  kind: 'joined',
  file_id: 'libro',
  view: '[vista] unión: Pacientes + Mediciones',
  sheets: ['Pacientes', 'Mediciones'],
  keys: [{ left: 'id_paciente', right: 'id_paciente' }],
  join_type: 'inner',
  cardinality: 'one_to_many',
  key_match: 'exact',
  evidence: { confidence: 'fuerte', coverage_pct: 100 },
}

describe('Fuente de datos y trazabilidad', () => {
  it('la propuesta declara la fuente en lenguaje claro', () => {
    const proposal: Proposal = {
      id: 'p1',
      title: 'Presión por sexo',
      objective: 'Describir la presión',
      status: 'proposed',
      analysis_plan: {
        schema_version: 1,
        title: 'Presión por sexo',
        objective: 'Describir la presión',
        procedure: 'descriptive',
        method: 'descriptive',
        variables: [
          {
            file_id: 'libro',
            sheet: source.view,
            column: 'presion_sistolica',
            role: 'outcome',
          },
        ],
        justification: 'j',
        requirements: [],
        limitations: [],
        expected_outputs: [],
        joins: [],
        data_source: source,
      },
    }
    render(
      <ProposalCard
        proposal={proposal}
        files={[file]}
        busy={false}
        onDecide={vi.fn()}
      />,
    )
    expect(
      screen.getByText(
        /Uniré «Pacientes» y «Mediciones» por «id_paciente», 100 % de coincidencia \(varias filas por unidad/,
      ),
    ).toBeTruthy()
    expect(screen.getByText(/Nada se combina hasta que aceptes/)).toBeTruthy()
  })

  it('describe apilados, pareados y la traza con filas perdidas', () => {
    expect(
      describeDataSource({
        ...source,
        kind: 'stacked',
        keys: [],
        sheets: ['2021', '2022'],
        origin_column: 'hoja_origen',
      }),
    ).toMatch(/Apilaré las hojas «2021», «2022»/)
    expect(
      describeDataSource({
        ...source,
        kind: 'paired',
        cardinality: 'one_to_one',
      }),
    ).toMatch(/Emparejaré/)
    expect(describeDataSource(null)).toBeNull()
    const text = viewTraceText({
      kind: 'joined',
      view: source.view,
      sheets: ['Pacientes', 'Mediciones'],
      rows_by_sheet: { Pacientes: 40, Mediciones: 125 },
      keys: source.keys,
      join_type: 'inner',
      matched_rows: { Pacientes: 40, Mediciones: 120 },
      excluded_rows: { Pacientes: 0, Mediciones: 5 },
      output_rows: 120,
      coverage_pct: 96,
    })
    expect(text).toMatch(/120 filas resultantes, 96 % de coincidencia/)
    expect(text).toMatch(/«Mediciones»: 125 filas, 120 con pareja, 5 fuera/)
  })
})
