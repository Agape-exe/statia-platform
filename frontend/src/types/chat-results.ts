import type { ChatAnalysis } from './chat'

interface SavedAnalysis {
  id: string
  conversation_id: string
  analysis_type: string
  title: string
  created_at: string
}
/** Fila del listado: sin tablas, que se piden al abrir el resultado. */
export interface ChatResultItem
  extends
    SavedAnalysis,
    Pick<
      ChatAnalysis['manifest'],
      'datos' | 'filtros' | 'n_usado' | 'n_excluido'
    > {}
export interface ChatResult extends SavedAnalysis {
  manifest: ChatAnalysis['manifest']
}
export interface ChatResultPage {
  items: ChatResultItem[]
  has_more: boolean
}
/** Grupos de Resultados, en el orden en que se muestran. */
export const analysisTypes: [string, string][] = [
  ['exploracion', 'Exploración'],
  ['descriptivo', 'Descriptivos'],
  ['comparacion_grupos', 'Comparación de grupos'],
  ['comparacion_pareada', 'Antes y después'],
  ['fiabilidad', 'Fiabilidad'],
  ['correlacion', 'Correlación'],
  ['asociacion', 'Asociación'],
  ['regresion', 'Regresión'],
  ['factorial', 'Análisis factorial'],
  ['otro', 'Otros análisis'],
]
