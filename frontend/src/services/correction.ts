import { api, uploadWithProgress } from '../lib/api'
import type {
  CorrectionChange,
  CorrectionJob,
  CorrectionOverview,
  CorrectionPending,
} from '../types/correction'

const base = (projectId: string) => `/projects/${projectId}/dataset-correction`

function save(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = name
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

const stem = (name: string) => name.replace(/\.[^.]+$/, '')

/** Un texto que empieza como fórmula no debe ejecutarse al abrir la lista en Excel. */
const cell = (value: string | number) => {
  const text = String(value)
  const safe = /^[=+\-@\t\r]/.test(text) ? `'${text}` : text
  return `"${safe.replaceAll('"', '""')}"`
}

export const pendingLabel = (item: CorrectionPending) =>
  `${item.review ? 'Para revisar' : 'No se aplicó'}: ${item.text}`

export function changesCsv(
  changes: CorrectionChange[],
  unchanged: CorrectionPending[] = [],
) {
  const rows = changes.map((change) => [
    change.sheet,
    change.column ?? '',
    change.action,
    change.count,
    change.unit,
  ])
  for (const item of unchanged)
    rows.push([
      item.sheet,
      item.column ?? '',
      pendingLabel(item),
      item.count,
      item.unit,
    ])
  return [['Hoja', 'Columna', 'Acción', 'Cantidad', 'Unidad'], ...rows]
    .map((row) => row.map(cell).join(';'))
    .join('\r\n')
}

export const correctionService = {
  overview: (projectId: string) => api<CorrectionOverview>(base(projectId)),
  start: (
    projectId: string,
    file: File,
    onProgress: (fraction: number) => void,
  ) => {
    const body = new FormData()
    body.append('file', file)
    return uploadWithProgress<CorrectionJob>(base(projectId), body, onProgress)
  },
  job: (projectId: string, id: string) =>
    api<CorrectionJob>(`${base(projectId)}/${id}`),
  retry: (projectId: string, id: string) =>
    api<CorrectionJob>(`${base(projectId)}/${id}/retry`, { method: 'POST' }),
  correct: (
    projectId: string,
    id: string,
    selected: string[],
    instruction: string,
  ) =>
    api<CorrectionJob>(`${base(projectId)}/${id}/corrections`, {
      method: 'POST',
      body: JSON.stringify({ selected, instruction }),
    }),
  discard: (projectId: string, id: string) =>
    api<void>(`${base(projectId)}/${id}`, { method: 'DELETE' }),
  downloadFile: async (projectId: string, job: CorrectionJob) =>
    save(
      await api<Blob>(`${base(projectId)}/${job.id}/file`, {}, true),
      `${stem(job.file_name)}-corregido.${job.file_type}`,
    ),
  downloadChanges: (job: CorrectionJob) =>
    save(
      new Blob(
        ['﻿', changesCsv(job.result?.changes ?? [], job.result?.unchanged)],
        {
          type: 'text/csv',
        },
      ),
      `${stem(job.file_name)}-cambios.csv`,
    ),
}
