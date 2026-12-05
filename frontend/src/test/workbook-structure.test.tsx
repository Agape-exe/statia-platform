import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { DatasetCard } from '../components/DatasetCard'
import { ProposalCard } from '../components/ProposalCard'
import {
  describeDataSource,
  viewTraceText,
  workbookSummary,
} from '../lib/workbook'
import type { DataSource, ProjectFile, Proposal } from '../types/chat'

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
describe('Tarjeta del archivo en el chat', () => {
  it('solo muestra nombre, tipo, tamaño y descarga', () => {
    render(
      <DatasetCard file={file} busy={false} compact onDownload={vi.fn()} />,
    )
    expect(screen.getByText('pacientes.xlsx')).toBeInTheDocument()
    expect(screen.getByText('XLSX · 0.9 KB')).toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: 'Descargar original' }),
    ).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    expect(screen.queryByText(/Tipos tentativos/)).not.toBeInTheDocument()
    expect(
      screen.queryByText(/se examinan por separado/),
    ).not.toBeInTheDocument()
    expect(screen.queryByRole('combobox')).not.toBeInTheDocument()
  })

  it('resume el libro por sus hojas de datos, sin destacar una hoja', () => {
    // Dos hojas de datos y un diccionario: el diccionario no cuenta y no se nombra ninguna hoja.
    expect(workbookSummary(file)).toBe('2 hojas')
    render(<DatasetCard file={file} busy={false} onDownload={vi.fn()} />)
    expect(screen.getAllByText(/2 hojas/).length).toBeGreaterThan(0)
    expect(screen.queryByText(/Hoja: Mediciones/)).not.toBeInTheDocument()
    const single: ProjectFile = {
      ...file,
      metadata: {
        ...file.metadata,
        sheet_profiles: file.metadata.sheet_profiles!.slice(1),
      },
    }
    expect(workbookSummary(single)).toBe('1 hoja · 120 filas · 3 columnas')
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
