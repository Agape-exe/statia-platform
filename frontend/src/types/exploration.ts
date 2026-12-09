import type { SheetRole } from './chat'

export interface HistogramBin {
  from: number | string
  to: number | string
  count: number
}
export interface ExploredColumn {
  name: string
  /** Etiqueta de la variable en SPSS o Stata. */
  label?: string
  type: string
  present: number
  missing: number
  possible_missing: number
  /** Códigos que SPSS o Stata declaran como perdidos; ya cuentan como nulos. */
  declared_missing?: { value: string; count: number }[]
  distinct: number
  numeric?: {
    min: number
    max: number
    mean: number
    median: number
    q1: number
    q3: number
    std: number | null
    outliers: number
  }
  range?: { first: string; last: string }
  categories?: { value: string; count: number }[]
  histogram?: HistogramBin[]
}
export interface ExploredTable {
  rows: number
  columns: number
  cells: number
  omitted_columns?: number
  missing: number
  duplicate_rows: number
  constant_columns: string[]
  possible_identifiers: string[]
  variables: ExploredColumn[]
}
export interface ExploredSheet {
  sheet: string
  role: SheetRole
  reason?: string | null
  available: boolean
}
/** Exploración general calculada por el servidor sobre todos los registros, sin IA. */
export interface Exploration {
  sheet: string | null
  sheets: ExploredSheet[]
  table: ExploredTable | null
}
