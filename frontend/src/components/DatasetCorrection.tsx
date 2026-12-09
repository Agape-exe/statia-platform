import { useEffect, useState } from 'react'
import {
  Check,
  CircleCheck,
  Download,
  FileSpreadsheet,
  Info,
  LoaderCircle,
  Upload,
} from 'lucide-react'
import { CONVERTIBLE, DATASET_ACCEPT } from '../lib/formats'
import { ApiError } from '../lib/api'
import { percent } from '../lib/ingestion'
import { correctionService, pendingLabel } from '../services/correction'
import type {
  Correction,
  CorrectionJob,
  CorrectionSheet,
} from '../types/correction'
import { DataTable } from './DataTable'
import { Alert, Loading, Notice, RetryButton } from './ui'

const LISTED = 15
const number = (value: number) => value.toLocaleString('es-PE')
const message = (error: unknown) =>
  error instanceof Error ? error.message : 'No se pudo completar la solicitud.'
const isBusy = (job: CorrectionJob | null) =>
  job?.status === 'revisando' || job?.status === 'corrigiendo'
const shown = (value: string) => (value.trim() ? `«${value}»` : 'vacío')
const units: Record<Correction['unit'], string> = {
  celdas: 'celda',
  filas: 'fila',
  columnas: 'columna',
  encabezados: 'nombre',
}
const amount = (count: number, unit: Correction['unit']) =>
  `${number(count)} ${units[unit]}${count === 1 ? '' : 's'}`

function CorrectionOption({
  item,
  checked,
  onChange,
}: {
  item: Correction
  checked: boolean
  onChange: () => void
}) {
  const example = item.unit === 'celdas' && item.columns[0]?.examples[0]
  return (
    <li>
      <label className="correction-option">
        <input type="checkbox" checked={checked} onChange={onChange} />
        <span>
          <strong>{item.title}</strong>{' '}
          <span className="muted">· {amount(item.count, item.unit)}</span>{' '}
          {item.recommended && <em className="pill">Recomendada</em>}
          <small className="reason">{item.reason}</small>
          {example && (
            <small>
              {`En tus datos: ${shown(example[0])} → ${shown(example[1])}`}
            </small>
          )}
        </span>
      </label>
      {item.columns.length > 0 && (
        <details className="correction-columns">
          <summary>Ver columnas</summary>
          <ul>
            {item.columns.slice(0, LISTED).map((column) => (
              <li key={column.name}>
                <strong>{column.name}</strong>
                {item.unit === 'celdas' &&
                  ` · ${amount(column.count, 'celdas')}`}
                {column.examples.length > 0 &&
                  `: ${column.examples
                    .map(([from, to]) => `${shown(from)} → ${shown(to)}`)
                    .join(', ')}`}
              </li>
            ))}
            {item.columns.length > LISTED && (
              <li>y {number(item.columns.length - LISTED)} más</li>
            )}
          </ul>
        </details>
      )}
    </li>
  )
}

function SheetNotes({ sheet }: { sheet: CorrectionSheet }) {
  if (!sheet.notes.length && !sheet.missing.length) return null
  return (
    <details
      className="correction-notes"
      open={sheet.notes.length > 0 && sheet.notes.length <= 5}
    >
      <summary>Para revisar tú (no se cambia)</summary>
      <ul>
        {sheet.notes.slice(0, LISTED).map((note) => (
          <li key={`${note.kind}-${note.column}`}>
            <strong>{note.column}</strong>:{' '}
            {`${note.text} (${amount(note.count, 'celdas')}${
              note.examples.length ? `, p. ej. ${note.examples.join(', ')}` : ''
            })`}
          </li>
        ))}
        {sheet.notes.length > LISTED && (
          <li>y {number(sheet.notes.length - LISTED)} avisos más</li>
        )}
        {sheet.missing.length > 0 && (
          <li>
            Datos ausentes:{' '}
            {sheet.missing
              .slice(0, LISTED)
              .map((item) => `${item.column} (${number(item.count)})`)
              .join(', ')}
            {sheet.missing.length > LISTED &&
              ` y ${number(sheet.missing.length - LISTED)} columnas más`}
          </li>
        )}
      </ul>
    </details>
  )
}

function CorrectionResult({
  job,
  result,
  onDownload,
  onBack,
}: {
  job: CorrectionJob
  result: NonNullable<CorrectionJob['result']>
  onDownload: () => void
  onBack: () => void
}) {
  return (
    <section className="correction-result" aria-label="Resultado">
      <h2 className="correction-done">
        <CircleCheck size={22} aria-hidden="true" />
        Tu dataset corregido está listo
      </h2>
      {result.note && (
        <p className={result.note_ok ? undefined : 'danger-text'}>
          {result.note}
        </p>
      )}
      <div className="chat-actions">
        <button className="btn primary" onClick={onDownload}>
          <Download size={16} aria-hidden="true" />
          Descargar archivo corregido
        </button>
        <button
          className="btn secondary"
          onClick={() => correctionService.downloadChanges(job)}
        >
          <Download size={16} aria-hidden="true" />
          Descargar lista de cambios
        </button>
        <button className="btn ghost" onClick={onBack}>
          Elegir otras correcciones
        </button>
      </div>
      {job.file_type === 'xlsx' && (
        <p className="muted small-text">
          El Excel nuevo guarda solo valores: no conserva fórmulas, formato,
          gráficos ni celdas con error.
        </p>
      )}
      {result.recoded && (
        <p className="muted small-text">
          El {job.file_type.toUpperCase()} nuevo se guardó en UTF-8 para que se
          lean bien las tildes.
        </p>
      )}
      {result.changes.length ? (
        <DataTable
          title="Lista de cambios"
          columns={['Hoja', 'Columna', 'Acción', 'Cantidad']}
          right={['Cantidad']}
          rows={result.changes.map((change) => [
            change.sheet,
            change.column ?? '—',
            change.action,
            `${number(change.count)} ${change.unit}`,
          ])}
          format={(value) => value}
        />
      ) : (
        <p>No hubo cambios.</p>
      )}
      {result.unchanged.length > 0 && (
        <DataTable
          title="Lo que quedó sin cambiar o por revisar"
          columns={['Hoja', 'Columna', 'Qué queda', 'Cantidad']}
          right={['Cantidad']}
          rows={result.unchanged.map((item) => [
            item.sheet,
            item.column ?? '—',
            pendingLabel(item),
            amount(item.count, item.unit),
          ])}
          format={(value) => value}
        />
      )}
    </section>
  )
}

export function DatasetCorrection({ projectId }: { projectId: string }) {
  const [loading, setLoading] = useState(true)
  const [unavailable, setUnavailable] = useState('')
  const [job, setJob] = useState<CorrectionJob | null>(null)
  const [upload, setUpload] = useState<number | null>(null)
  const [error, setError] = useState('')
  const [expired, setExpired] = useState(false)
  const [choosing, setChoosing] = useState(false)
  const [sending, setSending] = useState(false)
  const [selected, setSelected] = useState<string[]>([])
  const [instruction, setInstruction] = useState('')
  const [reload, setReload] = useState(0)

  // La API responde 404 cuando la revisión caducó o se borró.
  function fail(caught: unknown) {
    if (caught instanceof ApiError && caught.status === 404) {
      setJob(null)
      setExpired(true)
      setError('')
    } else setError(message(caught))
  }

  useEffect(() => {
    let active = true
    correctionService
      .overview(projectId)
      .then((state) => {
        if (!active) return
        setUnavailable(state.available ? '' : (state.message ?? ''))
        setJob(state.job)
        setError('')
      })
      .catch((caught: unknown) => {
        if (active) setError(message(caught))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [projectId, reload])

  // Cada respuesta cambia `job` y programa la siguiente consulta: pronto si trabaja, o al caducar.
  useEffect(() => {
    if (!job) return
    let active = true
    let timer: ReturnType<typeof setTimeout>
    const check = () => {
      correctionService
        .job(projectId, job.id)
        .then((next) => {
          if (!active) return
          setError('')
          setJob(next)
        })
        .catch((caught: unknown) => {
          if (!active) return
          fail(caught)
          timer = setTimeout(check, 4000)
        })
    }
    timer = setTimeout(check, isBusy(job) ? 2000 : (job.expires_in + 2) * 1000)
    return () => {
      active = false
      clearTimeout(timer)
    }
  }, [job, projectId])

  async function send(action: () => Promise<CorrectionJob>) {
    setSending(true)
    setError('')
    try {
      setJob(await action())
      setChoosing(false)
    } catch (caught) {
      fail(caught)
    } finally {
      setSending(false)
    }
  }
  async function start(file: File) {
    setExpired(false)
    setSelected([])
    setInstruction('')
    setUpload(0)
    await send(() => correctionService.start(projectId, file, setUpload))
    setUpload(null)
  }
  function discard(id: string) {
    correctionService.discard(projectId, id).catch(() => undefined) // Si falla, caduca sola.
    setJob(null)
    setError('')
  }

  if (loading) return <Loading />
  const sheets = job?.diagnosis?.sheets.filter((sheet) => sheet.tabular) ?? []
  const safe = sheets
    .flatMap((sheet) => sheet.corrections)
    .filter((item) => item.recommended && !item.deletes)
  const result = job?.status === 'corregido' && !choosing ? job.result : null
  const toggle = (id: string) =>
    setSelected((ids) =>
      ids.includes(id) ? ids.filter((other) => other !== id) : [...ids, id],
    )

  return (
    <section aria-label="Corregir dataset" className="dataset-correction">
      {unavailable && <Alert>{unavailable}</Alert>}
      {error && (
        <Alert
          action={
            !job && <RetryButton onClick={() => setReload((n) => n + 1)} />
          }
        >
          {error}
        </Alert>
      )}
      {expired && (
        <Notice tone="warning">
          La revisión caducó y sus archivos temporales se borraron. Sube el
          archivo de nuevo.
        </Notice>
      )}
      {!job && upload === null && (
        <>
          <p className="correction-info">
            <Info size={17} aria-hidden="true" />
            Para revisarlo, tu archivo se envía a OpenAI. Statia no lo guarda y
            tu original no cambia.
          </p>
          <label className="file-drop">
            <Upload size={30} strokeWidth={1.8} aria-hidden="true" />
            Elige un archivo CSV, TSV, Excel, JSON, SPSS (SAV) o Stata (DTA),
            hasta 25 MB y 200 000 filas por tabla
            <input
              type="file"
              accept={`${DATASET_ACCEPT},${CONVERTIBLE}`}
              disabled={!!unavailable || sending}
              onChange={(event) => {
                const file = event.target.files?.[0]
                event.target.value = ''
                if (file) void start(file)
              }}
            />
          </label>
        </>
      )}
      {upload !== null && (
        <div className="upload-progress" role="status">
          <p>Subiendo el archivo · {percent(upload)}</p>
          <progress max={1} value={upload} aria-label="Progreso de la subida" />
        </div>
      )}
      {job && upload === null && (
        <>
          <div className="correction-file">
            <FileSpreadsheet size={18} aria-hidden="true" />
            <strong>{job.file_name}</strong>
            <button
              className="btn secondary small"
              onClick={() => discard(job.id)}
            >
              {isBusy(job) ? 'Cancelar' : 'Revisar otro archivo'}
            </button>
          </div>
          {job.converted_from && (
            <p className="muted small-text">
              Statia no puede escribir en {job.converted_from.toUpperCase()}: el
              archivo corregido se entrega en XLSX.
              {['sav', 'dta'].includes(job.converted_from) &&
                ' Conserva los códigos y añade la hoja «Etiquetas» con las etiquetas y los valores perdidos declarados.'}
            </p>
          )}
          {isBusy(job) && (
            <div className="correction-wait" role="status">
              <LoaderCircle className="spin" size={34} aria-hidden="true" />
              <strong>
                {job.status === 'revisando'
                  ? 'Revisando tu dataset…'
                  : 'Corrigiendo y comprobando el archivo…'}
              </strong>
              <p className="muted">
                Suele tardar menos de un minuto; con archivos grandes, varios.
              </p>
            </div>
          )}
          {job.status === 'error' && (
            <Alert
              action={
                !job.diagnosis &&
                job.retryable && (
                  <RetryButton
                    disabled={sending}
                    onClick={() =>
                      void send(() =>
                        correctionService.retry(projectId, job.id),
                      )
                    }
                  />
                )
              }
            >
              {job.error}
            </Alert>
          )}
          {result && (
            <CorrectionResult
              job={job}
              result={result}
              onBack={() => setChoosing(true)}
              onDownload={() => {
                setError('')
                correctionService.downloadFile(projectId, job).catch(fail)
              }}
            />
          )}
          {job.diagnosis && !isBusy(job) && !result && (
            <form
              className="correction-form"
              onSubmit={(event) => {
                event.preventDefault()
                void send(() =>
                  correctionService.correct(
                    projectId,
                    job.id,
                    selected,
                    instruction.trim(),
                  ),
                )
              }}
            >
              <h2>
                {job.diagnosis.ok
                  ? 'Tu dataset está bien'
                  : 'Conviene arreglar esto'}
              </h2>
              {job.diagnosis.summary && <p>{job.diagnosis.summary}</p>}
              {safe.length > 1 && (
                <button
                  type="button"
                  className="btn secondary small"
                  onClick={() =>
                    setSelected((ids) => [
                      ...new Set([...ids, ...safe.map((item) => item.id)]),
                    ])
                  }
                >
                  <Check size={16} aria-hidden="true" />
                  Marcar las recomendadas que no eliminan nada
                </button>
              )}
              {sheets.map((sheet) => (
                <fieldset key={sheet.index} className="correction-sheet">
                  <legend>
                    {job.file_type === 'xlsx' && `${sheet.sheet} · `}
                    {`${number(sheet.rows)} filas y ${number(sheet.columns)} columnas`}
                  </legend>
                  {sheet.corrections.length ? (
                    <ul>
                      {sheet.corrections.map((item) => (
                        <CorrectionOption
                          key={item.id}
                          item={item}
                          checked={selected.includes(item.id)}
                          onChange={() => toggle(item.id)}
                        />
                      ))}
                    </ul>
                  ) : (
                    <p className="muted">No hay nada que corregir.</p>
                  )}
                  <SheetNotes sheet={sheet} />
                </fieldset>
              ))}
              <label>
                Indicación adicional (opcional)
                <textarea
                  rows={2}
                  maxLength={600}
                  value={instruction}
                  placeholder="Por ejemplo: deja vacíos los de edad"
                  onChange={(event) => setInstruction(event.target.value)}
                />
              </label>
              <div className="correction-submit">
                <p className="muted small-text">
                  Solo se aplica lo que marques o escribas. Los vacíos no se
                  rellenan salvo que lo pidas e indiques el método.
                </p>
                <button
                  className="btn primary large"
                  disabled={
                    sending || (!selected.length && !instruction.trim())
                  }
                >
                  Corregir
                </button>
              </div>
            </form>
          )}
        </>
      )}
    </section>
  )
}
