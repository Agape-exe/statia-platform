export interface Correction {
  id: string
  title: string
  reason: string
  count: number
  unit: 'celdas' | 'filas' | 'columnas' | 'encabezados'
  columns: { name: string; count: number; examples: [string, string][] }[]
  recommended: boolean
  deletes: boolean
}
export interface CorrectionSheet {
  index: number
  sheet: string
  tabular: boolean
  rows: number
  columns: number
  corrections: Correction[]
  notes: {
    kind: string
    text: string
    column: string
    count: number
    examples: string[]
  }[]
  missing: { column: string; type: string; count: number }[]
}
export interface CorrectionChange {
  sheet: string
  column: string | null
  action: string
  count: number
  unit: string
}
/** Lo que sigue igual en el archivo corregido: sin aplicar o aviso para revisar. */
export interface CorrectionPending {
  sheet: string
  column: string | null
  text: string
  count: number
  unit: Correction['unit']
  review: boolean
}
export interface CorrectionJob {
  id: string
  file_name: string
  /** Formato en que se entrega el archivo corregido. */
  file_type: 'csv' | 'tsv' | 'xlsx'
  /** Formato original cuando Statia no puede escribirlo y entrega XLSX. */
  converted_from?: 'xls' | 'json' | 'sav' | 'dta' | null
  status: 'revisando' | 'listo' | 'corrigiendo' | 'corregido' | 'error'
  error: string | null
  retryable: boolean
  expires_in: number
  diagnosis: {
    ok: boolean
    summary: string | null
    sheets: CorrectionSheet[]
  } | null
  result: {
    changes: CorrectionChange[]
    unchanged: CorrectionPending[]
    note: string | null
    note_ok: boolean
    recoded: boolean
  } | null
}
export interface CorrectionOverview {
  available: boolean
  message: string | null
  job: CorrectionJob | null
}
