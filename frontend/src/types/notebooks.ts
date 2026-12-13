import type { ChatResult } from './chat-results'

/** Conversación con análisis. Los del motor anterior no guardaron código. */
export interface NotebookItem {
  conversation_id: string
  title: string
  types: string[]
  count: number
  legacy_count: number
  last_analysis: string | null
}
export interface NotebookAnalysis extends ChatResult {
  code: string | null
  number: number
  /** Si al repetirlo se espera lo mismo, puede variar o no se puede repetir. */
  status: 'comprobable' | 'reservas' | 'no'
  notes: string[]
  /** Número del análisis que lleva el código, si una ejecución registró varios. */
  same_code_as: number | null
}
export interface Notebook {
  conversation_id: string
  title: string
  items: NotebookAnalysis[]
  legacy: { id: string; title: string; created_at: string }[]
  files: string[]
  downloadable: boolean
}
