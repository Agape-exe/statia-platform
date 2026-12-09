import type { Ingestion, ProjectFile } from '../types/chat'

/** Límites predeterminados de la instalación; el servidor valida y explica los reales. */
export const UPLOAD_LIMITS_TEXT =
  'Datos: CSV, TSV, Excel (XLSX o XLS), JSON, SPSS (SAV) o Stata (DTA) · hasta 25 MB y 200 000 filas por tabla (JSON hasta 10 MB) · Instrumentos: PDF, DOCX o Excel hasta 10 MB'

export const UPLOAD_LIMITS_TITLE =
  'Adjuntar CSV, TSV, Excel, JSON, SAV o DTA (datos, hasta 25 MB; JSON 10 MB) y PDF o DOCX (instrumentos, hasta 10 MB)'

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
