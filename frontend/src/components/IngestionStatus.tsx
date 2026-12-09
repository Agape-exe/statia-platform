import { useEffect, useRef, useState } from 'react'
import { FileSpreadsheet } from 'lucide-react'
import { chatService } from '../services/chat'
import type { IngestionView, ProjectFile } from '../types/chat'
import {
  hasFailed,
  ingestionLabel,
  isProcessing,
  percent,
} from '../lib/ingestion'
import { Alert, RetryButton } from './ui'

/** Estado de los datasets en procesamiento o fallidos, con sondeo mientras haya alguno activo. */
export function IngestionStatusCard({
  projectId,
  files,
  busy,
  onSettled,
  onRetry,
}: {
  projectId: string
  files: ProjectFile[]
  busy: boolean
  onSettled: () => void
  onRetry: (file: ProjectFile) => void
}) {
  const [live, setLive] = useState<Record<string, IngestionView>>({})
  const [pollError, setPollError] = useState('')
  const settled = useRef(onSettled)
  useEffect(() => {
    settled.current = onSettled
  }, [onSettled])
  const processing = files.filter(isProcessing)
  const failed = files.filter(hasFailed)
  const key = processing.map((file) => file.id).join(',')
  useEffect(() => {
    if (!key) return
    let active = true
    let timer: ReturnType<typeof setTimeout> | undefined
    const ids = key.split(',')
    const poll = async () => {
      try {
        const states = await Promise.all(
          ids.map((id) => chatService.ingestion(projectId, id)),
        )
        if (!active) return
        setPollError('')
        setLive((current) => ({
          ...current,
          ...Object.fromEntries(states.map((state) => [state.file_id, state])),
        }))
        if (
          states.some(
            (state) => !['pendiente', 'procesando'].includes(state.status),
          )
        ) {
          settled.current()
          return
        }
      } catch (caught) {
        if (!active) return
        setPollError(
          caught instanceof Error
            ? caught.message
            : 'No se pudo consultar el procesamiento.',
        )
      }
      timer = setTimeout(() => void poll(), 2000)
    }
    timer = setTimeout(() => void poll(), 1000)
    return () => {
      active = false
      clearTimeout(timer)
    }
  }, [key, projectId])
  if (!processing.length && !failed.length) return null
  return (
    <section
      className="ingestion-status"
      aria-label="Procesamiento de datasets"
    >
      {processing.map((file) => {
        const state = live[file.id] ?? file.metadata.ingestion!
        return (
          <div key={file.id} className="ingestion-row" role="status">
            <p>
              <FileSpreadsheet size={16} aria-hidden="true" />
              <strong>{file.original_name}</strong>
              <span className="muted">· {ingestionLabel(state)}</span>
            </p>
            <progress
              max={1}
              value={state.progress}
              aria-label={`Progreso de ${file.original_name}`}
            >
              {percent(state.progress)}
            </progress>
          </div>
        )
      })}
      {processing.length > 0 && (
        <p className="muted">
          Se deriva una copia columnar privada y se perfila cada columna. Los
          análisis esperan a que termine; el original no se modifica.
        </p>
      )}
      {failed.map((file) => {
        const state = file.metadata.ingestion!
        return (
          <Alert key={file.id}>
            <strong>{file.original_name}</strong> · {ingestionLabel(state)}
            {state.error && <p>{state.error}</p>}
            {state.retryable ? (
              <RetryButton disabled={busy} onClick={() => onRetry(file)}>
                Reintentar procesamiento
              </RetryButton>
            ) : (
              <p className="muted">
                Corrige el archivo y súbelo de nuevo. No participa en los
                análisis.
              </p>
            )}
          </Alert>
        )
      })}
      {pollError && <p className="muted">{pollError}</p>}
    </section>
  )
}
