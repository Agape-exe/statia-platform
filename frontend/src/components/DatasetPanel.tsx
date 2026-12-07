import { useEffect, useId, useState } from 'react'
import { chatService } from '../services/chat'
import type { Ingestion, ProjectFile } from '../types/chat'
import type { Exploration, ExploredSheet } from '../types/exploration'
import { formatNumber } from '../lib/exploration-format'
import {
  hasFailed,
  ingestionLabel,
  isProcessing,
  percent,
} from '../lib/ingestion'
import { DatasetRows } from './DatasetRows'
import { ExplorationView } from './ExplorationView'
import { Alert, Loading } from './ui'

const message = (error: unknown, fallback: string) =>
  error instanceof Error ? error.message : fallback

// El servidor calcula una tabla cada vez: pedirlas en orden evita que las últimas agoten su espera.
let queue: Promise<unknown> = Promise.resolve()
function inTurn(task: () => Promise<void>) {
  queue = queue.then(task, task)
}

const groups: [ExploredSheet['role'], string][] = [
  ['datos', 'Hojas de datos'],
  ['auxiliar', 'Hojas auxiliares'],
  ['ilegible', 'Hojas ilegibles'],
]

const count = (value: number, one: string, many: string) =>
  `${formatNumber(value)} ${value === 1 ? one : many}`

function sizeSummary({ summary }: ProjectFile) {
  if (!summary) return ''
  const { sheets, sheet, rows, columns } = summary
  const size =
    rows === null || columns === null
      ? ''
      : `${count(rows, 'fila', 'filas')} y ${count(columns, 'columna', 'columnas')}`
  if (!sheets) return size
  const book = count(sheets, 'hoja', 'hojas')
  if (!size) return book
  // Con varias hojas, el tamaño es el de la principal: no se suman tablas distintas.
  return `${book} · ${sheets > 1 && sheet ? `«${sheet}»: ` : ''}${size}`
}

/** Dataset plegable de la vista Datos: estado, exploración general, registros y descarga. */
export function DatasetPanel({
  projectId,
  file,
  details,
  hidden,
  onReady,
}: {
  projectId: string
  file: ProjectFile
  details: string
  hidden: boolean
  onReady: () => void
}) {
  const contentId = useId()
  const [open, setOpen] = useState(false)
  // La exploración se pide al abrir por primera vez y se conserva al cerrar.
  const [requested, setRequested] = useState(false)
  const [ingestion, setIngestion] = useState<Ingestion | undefined>(
    file.metadata.ingestion,
  )
  const [sheet, setSheet] = useState<string>()
  const [result, setResult] = useState<Exploration | null>(null)
  const [sheets, setSheets] = useState<ExploredSheet[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [showRows, setShowRows] = useState(false)
  const [busy, setBusy] = useState(false)
  const current = { ...file, metadata: { ...file.metadata, ingestion } }
  const processing = isProcessing(current)
  const failed = hasFailed(current)
  const ready = !processing && !failed

  useEffect(() => {
    if (!processing) return
    let active = true
    let timer: ReturnType<typeof setTimeout>
    const poll = async () => {
      try {
        const state = await chatService.ingestion(projectId, file.id)
        if (!active) return
        setActionError('')
        setIngestion(state)
        if (state.status === 'listo') onReady()
      } catch (caught) {
        if (!active) return
        setActionError(
          message(caught, 'No se pudo consultar el procesamiento.'),
        )
      }
      timer = setTimeout(() => void poll(), 2000)
    }
    timer = setTimeout(() => void poll(), 2000)
    return () => {
      active = false
      clearTimeout(timer)
    }
  }, [processing, projectId, file.id, onReady])

  useEffect(() => {
    if (!ready || !requested) return
    let active = true
    const load = async () => {
      if (!active) return
      try {
        const loaded = await chatService.exploration(projectId, file.id, sheet)
        if (!active) return
        setResult(loaded)
        setSheets(loaded.sheets)
      } catch (caught) {
        if (active)
          setError(message(caught, 'No se pudo calcular la exploración.'))
      } finally {
        if (active) setLoading(false)
      }
    }
    if (sheet === undefined) inTurn(load)
    else void load()
    return () => {
      active = false
    }
  }, [ready, requested, projectId, file.id, sheet, attempt])

  function reload(next = sheet) {
    setLoading(true)
    setError('')
    setResult(null)
    setSheet(next)
    setAttempt((n) => n + 1)
  }
  async function perform(task: () => Promise<void>, fallback: string) {
    setBusy(true)
    setActionError('')
    try {
      await task()
    } catch (caught) {
      setActionError(message(caught, fallback))
    } finally {
      setBusy(false)
    }
  }
  const visible = sheet ?? result?.sheet ?? undefined
  const excel = file.file_type === 'xlsx'
  const size = ready ? sizeSummary(file) : ''
  return (
    <article className="flow-card" hidden={hidden}>
      <div className="dataset-header">
        <h2>
          <button
            type="button"
            aria-expanded={open}
            aria-controls={contentId}
            onClick={() => {
              setOpen(!open)
              setRequested(true)
            }}
          >
            {file.original_name}
          </button>
        </h2>
        <p>
          {details}
          {size && <> · {size}</>}
          {!ready && ingestion && <> · {ingestionLabel(ingestion)}</>}
        </p>
      </div>
      {processing && ingestion && (
        <progress
          max={1}
          value={ingestion.progress}
          aria-label={`Progreso de ${file.original_name}`}
        >
          {percent(ingestion.progress)}
        </progress>
      )}
      <div id={contentId} hidden={!open}>
        {requested && (
          <>
            {failed && ingestion?.error && <Alert>{ingestion.error}</Alert>}
            {actionError && <Alert>{actionError}</Alert>}
            {ingestion?.warning && <p className="muted">{ingestion.warning}</p>}
            <div className="chat-actions">
              {failed && ingestion?.retryable && (
                <button
                  className="btn secondary"
                  disabled={busy}
                  onClick={() =>
                    void perform(async () => {
                      const updated = await chatService.retryIngestion(
                        projectId,
                        file.id,
                      )
                      setIngestion(updated.metadata.ingestion)
                    }, 'No se pudo reintentar el procesamiento.')
                  }
                >
                  Reintentar procesamiento
                </button>
              )}
              <button
                className="btn secondary"
                disabled={!ready || (excel && loading && !visible)}
                aria-expanded={showRows}
                onClick={() => setShowRows((value) => !value)}
              >
                {showRows ? 'Ocultar datos' : 'Ver datos'}
              </button>
              <button
                className="btn secondary"
                disabled={busy}
                onClick={() =>
                  void perform(
                    () => chatService.download(projectId, file),
                    'No se pudo descargar el original.',
                  )
                }
              >
                Descargar original
              </button>
            </div>
            {sheets.length > 0 && (
              <label className="exploration-sheet">
                Hoja visible de {file.original_name}
                <select
                  value={visible ?? ''}
                  onChange={(event) => reload(event.target.value)}
                >
                  {!visible && <option value="">Sin hojas legibles</option>}
                  {groups.map(([role, label]) => {
                    const items = sheets.filter((item) => item.role === role)
                    return items.length ? (
                      <optgroup key={role} label={label}>
                        {items.map((item) => (
                          <option key={item.sheet}>{item.sheet}</option>
                        ))}
                      </optgroup>
                    ) : null
                  })}
                </select>
              </label>
            )}
            {showRows && ready && (
              <DatasetRows
                key={`registros:${visible ?? ''}`}
                projectId={projectId}
                file={file}
                sheet={excel ? visible : undefined}
              />
            )}
            {ready &&
              (loading ? (
                <Loading />
              ) : error ? (
                <Alert>
                  {error}{' '}
                  <button onClick={() => reload()}>
                    Reintentar exploración
                  </button>
                </Alert>
              ) : result?.table?.rows ? (
                <ExplorationView
                  key={`exploracion:${visible ?? ''}`}
                  table={result.table}
                  label={
                    excel && visible
                      ? `${file.original_name}, hoja ${visible}`
                      : file.original_name
                  }
                />
              ) : (
                <p>Sin datos para explorar.</p>
              ))}
          </>
        )}
      </div>
    </article>
  )
}
