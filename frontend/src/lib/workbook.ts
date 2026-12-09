import type { ViewTrace } from '../types/analysis'
import type { DataSource, ProjectFile } from '../types/chat'

const percent = (value?: number | null) =>
  typeof value === 'number'
    ? `${value.toLocaleString('es-PE', { maximumFractionDigits: 1 })} %`
    : null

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

/** Hojas de datos legibles de un libro (las auxiliares e ilegibles no cuentan). */
export function dataSheets(file: ProjectFile) {
  const entries = file.metadata.sheet_profiles ?? []
  return entries.filter(
    (entry) =>
      entry.status === 'available' &&
      entry.profile &&
      (entry.role ?? 'datos') === 'datos',
  )
}

/**
 * Resumen del libro sin destacar ninguna hoja: «Notas.xlsx · 4 hojas». Con una sola hoja de
 * datos se añaden sus dimensiones.
 */
export function workbookSummary(file: ProjectFile) {
  const data = dataSheets(file)
  const count = data.length || file.metadata.sheets.length
  const sheets = `${count} ${count === 1 ? 'hoja' : 'hojas'}`
  const only = data.length === 1 ? data[0].profile : undefined
  const profile = only ?? (data.length ? undefined : file.metadata.profile)
  return profile
    ? `${sheets} · ${profile.row_count} filas · ${profile.column_count} columnas`
    : sheets
}
