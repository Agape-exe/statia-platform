import type { ViewTrace } from '../types/analysis'
import type {
  DataSource,
  ProjectFile,
  RelationConfidence,
  SheetLayout,
  SheetRole,
  WorkbookCorrection,
  WorkbookRelation,
} from '../types/chat'

export const roleLabel: Record<SheetRole, string> = {
  datos: 'Datos',
  auxiliar: 'Auxiliar (contexto, no se analiza)',
  ilegible: 'No legible',
}

export const confidenceLabel: Record<RelationConfidence | 'usuario', string> = {
  fuerte: 'Evidencia fuerte',
  media: 'Evidencia media',
  debil: 'Evidencia débil',
  usuario: 'Indicada por ti',
}

export const cardinalityLabel: Record<WorkbookRelation['cardinality'], string> =
  {
    one_to_one: '1:1',
    one_to_many: '1:N (varias filas por unidad)',
    many_to_one: 'N:1 (varias filas por unidad)',
    many_to_many: 'N:M (no se unirá)',
  }

/** Texto de Python con `nombres` en comillas españolas, sin Markdown. */
export const plainSummary = (text: string) => text.replace(/`([^`]+)`/g, '«$1»')

const percent = (value?: number | null) =>
  typeof value === 'number'
    ? `${value.toLocaleString('es', { maximumFractionDigits: 1 })} %`
    : null

/** Notas de lectura de la región detectada, en el mismo orden que el backend. */
export function readingNotes(layout?: SheetLayout) {
  if (!layout || layout.legacy) return []
  const notes: string[] = []
  if (layout.header_row > 1)
    notes.push(
      `Encabezado en la fila ${layout.header_row}${layout.override ? ' (indicado por ti)' : ''}.`,
    )
  const renamed = layout.renamed_headers?.length ?? 0
  if (renamed)
    notes.push(
      `${renamed} ${renamed === 1 ? 'encabezado renombrado' : 'encabezados renombrados'} (vacío o repetido).`,
    )
  if (layout.total_rows?.length)
    notes.push(
      `Posibles filas de totales conservadas: ${layout.total_rows.join(', ')}.`,
    )
  if (layout.note_rows?.length)
    notes.push(
      `Posibles notas al pie conservadas: ${layout.note_rows.join(', ')}.`,
    )
  if (layout.merged_cells?.count)
    notes.push(
      `${layout.merged_cells.count} rango(s) de celdas combinadas, sin rellenar.`,
    )
  return notes
}

export function relationText(relation: WorkbookRelation) {
  const key = relation.keys[0]
  const keyText =
    key.left === key.right ? `«${key.left}»` : `«${key.left}» / «${key.right}»`
  const coverage = percent(relation.coverage_pct)
  return [
    `«${relation.left}» y «${relation.right}» por ${keyText}`,
    relation.kind === 'paired'
      ? 'mediciones pareadas'
      : cardinalityLabel[relation.cardinality],
    coverage && `${coverage} de coincidencia`,
    relation.key_match === 'normalized' &&
      'clave comparada sin mayúsculas, espacios ni ceros a la izquierda',
  ]
    .filter(Boolean)
    .join(' · ')
}

/** Última decisión del usuario sobre un par (o grupo) de hojas. */
export function decisionFor(
  corrections: WorkbookCorrection[],
  sheets: string[],
) {
  const wanted = new Set(sheets)
  return [...corrections]
    .reverse()
    .find(
      (c) =>
        c.sheets.length === wanted.size &&
        c.sheets.every((sheet) => wanted.has(sheet)),
    )
}

export function sheetEntries(file: ProjectFile) {
  return file.metadata.sheet_profiles ?? []
}

export function dataSheets(file: ProjectFile) {
  return sheetEntries(file).filter(
    (entry) => entry.status === 'available' && entry.role !== 'auxiliar',
  )
}

/** El panel solo aparece cuando aporta algo: varias hojas o una lectura no trivial. */
export function showsStructure(file: ProjectFile) {
  if (file.file_type !== 'xlsx' || file.file_role !== 'dataset') return false
  const entries = sheetEntries(file)
  return (
    entries.length > 1 ||
    entries.some((entry) => entry.layout && !entry.layout.legacy)
  )
}

/** Frase en lenguaje claro de la fuente de datos de un plan. */
export function describeDataSource(source?: DataSource | null) {
  if (!source) return null
  const sheets = source.sheets.map((sheet) => `«${sheet}»`)
  if (source.kind === 'stacked')
    return `Apilaré las hojas ${sheets.join(', ')} en una sola tabla con la columna «${source.origin_column || 'hoja_origen'}» que indica la hoja de origen.`
  const key = source.keys[0]?.left
  const coverage = percent(source.evidence?.coverage_pct)
  const match = coverage ? `, ${coverage} de coincidencia` : ''
  if (source.kind === 'paired')
    return `Emparejaré ${sheets[0]} y ${sheets[1]} por «${key}»${match}: cada fila es un par antes/después.`
  const repeated =
    source.cardinality === 'one_to_many' || source.cardinality === 'many_to_one'
      ? ' (varias filas por unidad: medidas repetidas)'
      : ''
  return `Uniré ${sheets[0]} y ${sheets[1]} por «${key}»${match}${repeated}.`
}

/** Procedencia de una vista en el detalle técnico (mismo contenido que el informe exportado). */
export function viewTraceText(trace: ViewTrace) {
  const sheets = trace.sheets.map((sheet) => `«${sheet}»`).join(', ')
  const rows = trace.rows_by_sheet ?? {}
  if (trace.kind === 'stacked')
    return `Tabla derivada por apilado de ${sheets}: ${trace.output_rows} filas (${trace.sheets
      .map((sheet) => `${rows[sheet] ?? 0} de «${sheet}»`)
      .join(
        ' + ',
      )}); la columna «${trace.origin_column || 'hoja_origen'}» indica la hoja de origen.`
  const keys = (trace.keys ?? [])
    .map((key) =>
      key.left === key.right ? `«${key.left}»` : `«${key.left}»/«${key.right}»`,
    )
    .join(', ')
  const join =
    trace.join_type === 'left'
      ? 'conservando todas las filas de la primera hoja'
      : 'solo filas con pareja'
  const parts = trace.sheets
    .map(
      (sheet) =>
        `«${sheet}»: ${rows[sheet] ?? 0} filas, ${trace.matched_rows?.[sheet] ?? 0} con pareja, ${trace.excluded_rows?.[sheet] ?? 0} fuera del análisis`,
    )
    .join('; ')
  const kind =
    trace.kind === 'paired'
      ? 'emparejamiento por identificador'
      : 'unión por clave'
  return `Tabla derivada por ${kind} de ${sheets} con la clave ${keys} (${join}): ${trace.output_rows} filas resultantes, ${percent(trace.coverage_pct) ?? '—'} de coincidencia. ${parts}.`
}
