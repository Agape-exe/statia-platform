import { useEffect, useId, useState } from 'react'
import { Download } from 'lucide-react'
import { isWorkbook } from '../lib/formats'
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
import { FileRow } from './FileRow'
import { Alert, Loading, Notice, RetryButton } from './ui'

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
  const { data_sheets, total_sheets, rows, columns } = summary
  if (rows !== null && columns !== null)
    return `${count(rows, 'fila', 'filas')} y ${count(columns, 'columna', 'columnas')}`
  if (data_sheets === 0) return 'Sin hojas de datos'
  if (data_sheets !== null) return count(data_sheets, 'hoja', 'hojas')
  return total_sheets ? `${count(total_sheets, 'hoja', 'hojas')} en total` : ''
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
  // Statia no pudo interpretarlo como tabla: se guarda igual y el chat lo analiza desde el original.
  const onlyOriginal = Boolean(file.metadata.original_only)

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
    if (!ready || !requested || onlyOriginal) return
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
  }, [ready, requested, onlyOriginal, projectId, file.id, sheet, attempt])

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
  const excel = isWorkbook(file)
  const size = ready ? sizeSummary(file) : ''
  const originalOnly = file.metadata.original_only
  const wideNotice =
    ready && originalOnly?.code === 'too_wide' ? originalOnly.reason : null
  return (
    <article className="project-file" hidden={hidden}>
      <FileRow
        file={file}
        details={
          <>
            {details}
            {size && <> · {size}</>}
            {!ready && ingestion && <> · {ingestionLabel(ingestion)}</>}
          </>
        }
        open={open}
        controls={contentId}
        onToggle={() => {
          setOpen(!open)
          setRequested(true)
        }}
      >
        {!onlyOriginal && (
          <button
            className="btn secondary small"
            disabled={!ready}
            aria-expanded={open && showRows}
            onClick={() => {
              setShowRows(!(open && showRows))
              setOpen(true)
              setRequested(true)
            }}
          >
            {open && showRows ? 'Ocultar datos' : 'Ver datos'}
          </button>
        )}
        <button
          className="btn ghost small"
          disabled={busy}
          onClick={() =>
            void perform(
              () => chatService.download(projectId, file),
              'No se pudo descargar el original.',
            )
          }
        >
          <Download size={16} aria-hidden="true" />
          Descargar original
        </button>
      </FileRow>
      {wideNotice && (
        <Notice role="note" tone="info">
          {wideNotice}
        </Notice>
      )}
      {processing && ingestion && (
        <progress
          max={1}
          value={ingestion.progress}
          aria-label={`Progreso de ${file.original_name}`}
        >
          {percent(ingestion.progress)}
        </progress>
      )}
      {actionError && <Alert>{actionError}</Alert>}
      <div id={contentId} className="file-content" hidden={!open}>
        {requested && (
          <>
            {failed && ingestion && (
              <Alert
                action={
                  ingestion.retryable && (
                    <RetryButton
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
                    </RetryButton>
                  )
                }
              >
                {ingestion.error || ingestionLabel(ingestion)}
              </Alert>
            )}
            {ready && onlyOriginal && !wideNotice ? (
              <Notice role="note" tone="info">
                No hay vista previa; Statia lo analiza desde el original.
                {originalOnly?.reason && ` Motivo: ${originalOnly.reason}`}
              </Notice>
            ) : (
              !wideNotice &&
              ingestion?.warning && <p className="muted">{ingestion.warning}</p>
            )}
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
            {/* En Excel se espera a conocer la hoja visible para no pedir otra. */}
            {showRows && ready && !(excel && loading && !visible) && (
              <DatasetRows
                key={`registros:${visible ?? ''}`}
                projectId={projectId}
                file={file}
                sheet={excel ? visible : undefined}
              />
            )}
            {ready &&
              !onlyOriginal &&
              (loading ? (
                <Loading />
              ) : error ? (
                <Alert
                  action={
                    <RetryButton onClick={() => reload()}>
                      Reintentar exploración
                    </RetryButton>
                  }
                >
                  {error}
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
