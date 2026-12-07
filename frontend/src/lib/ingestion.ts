import type { Ingestion, ProjectFile } from '../types/chat'

/** Límites predeterminados de la instalación; el servidor valida y explica los reales. */
export const UPLOAD_LIMITS_TEXT =
  'Datos: CSV, XLSX o JSON · hasta 25 MB y 200 000 filas por tabla (JSON hasta 10 MB) · Instrumentos: PDF o DOCX hasta 10 MB'

export const UPLOAD_LIMITS_TITLE =
  'Adjuntar CSV, XLSX, JSON, PDF o DOCX. Datasets hasta 25 MB por archivo y 200 000 filas por tabla u hoja (JSON hasta 10 MB) e instrumentos hasta 10 MB, con la configuración predeterminada'

export function ingestionOf(file: ProjectFile): Ingestion | undefined {
  return file.file_role === 'dataset' ? file.metadata.ingestion : undefined
}

export function isProcessing(file: ProjectFile) {
  const status = ingestionOf(file)?.status
  return status === 'pendiente' || status === 'procesando'
}

export function hasFailed(file: ProjectFile) {
  return ingestionOf(file)?.status === 'fallido'
}

/** Un dataset sin estado es histórico (procesado antes de esta versión) y está listo. */
export function isReady(file: ProjectFile) {
  return !isProcessing(file) && !hasFailed(file)
}

export function percent(fraction: number) {
  return `${Math.round(Math.max(0, Math.min(1, fraction)) * 100)} %`
}

export function ingestionLabel(state: Ingestion) {
  if (state.status === 'pendiente') return 'En cola para procesar'
  if (state.status === 'procesando')
    return `Procesando · ${percent(state.progress)}${state.stage ? ` · ${state.stage}` : ''}`
  if (state.status === 'fallido') return 'No se pudo procesar'
  return 'Listo'
}
