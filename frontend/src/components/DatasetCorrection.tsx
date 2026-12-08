import { useEffect, useState } from 'react'
import { LoaderCircle } from 'lucide-react'
import { ApiError } from '../lib/api'
import { percent } from '../lib/ingestion'
import { correctionService, pendingLabel } from '../services/correction'
import type {
  Correction,
  CorrectionJob,
  CorrectionSheet,
} from '../types/correction'
import { Alert, Loading } from './ui'

const LISTED = 15
const number = (value: number) => value.toLocaleString('es')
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
          {item.title} · {amount(item.count, item.unit)}
          {item.recommended && <em> · Recomendada</em>}
          <small>{item.reason}</small>
          {example && (
            <small>
              {`En tus datos: ${shown(example[0])} → ${shown(example[1])}`}
            </small>
          )}
        </span>
      </label>
      {item.columns.length > 0 && (
        <details>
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
    <details open={sheet.notes.length > 0 && sheet.notes.length <= 5}>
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
    <section className="flow-card" aria-label="Resultado">
      <h2>Tu dataset corregido está listo</h2>
      {result.note && (
        <p className={result.note_ok ? undefined : 'danger-text'}>
          {result.note}
        </p>
      )}
      <div className="chat-actions">
        <button className="btn primary" onClick={onDownload}>
          Descargar archivo corregido
        </button>
        <button
          className="btn secondary"
          onClick={() => correctionService.downloadChanges(job)}
        >
          Descargar lista de cambios
        </button>
        <button className="btn secondary" onClick={onBack}>
          Elegir otras correcciones
        </button>
      </div>
      {job.file_type === 'xlsx' && (
        <p className="muted">
          El Excel nuevo guarda solo valores: no conserva fórmulas, formato,
          gráficos ni celdas con error.
        </p>
      )}
      {result.recoded && (
        <p className="muted">
          El CSV nuevo se guardó en UTF-8 para que se lean bien las tildes.
        </p>
      )}
      {result.changes.length ? (
        <div className="table-scroll correction-changes">
          <table>
            <caption>Lista de cambios</caption>
            <thead>
              <tr>
                <th>Hoja</th>
                <th>Columna</th>
                <th>Acción</th>
                <th>Cantidad</th>
              </tr>
            </thead>
            <tbody>
              {result.changes.map((change, index) => (
                <tr key={index}>
                  <td>{change.sheet}</td>
                  <td>{change.column ?? '—'}</td>
                  <td>{change.action}</td>
                  <td>{`${number(change.count)} ${change.unit}`}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p>No hubo cambios.</p>
      )}
      {result.unchanged.length > 0 && (
        <div className="table-scroll correction-changes">
          <table>
            <caption>Lo que quedó sin cambiar o por revisar</caption>
            <thead>
              <tr>
                <th>Hoja</th>
                <th>Columna</th>
                <th>Qué queda</th>
                <th>Cantidad</th>
              </tr>
            </thead>
            <tbody>
              {result.unchanged.map((item, index) => (
                <tr key={index}>
                  <td>{item.sheet}</td>
                  <td>{item.column ?? '—'}</td>
                  <td>{pendingLabel(item)}</td>
                  <td>{amount(item.count, item.unit)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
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
        <Alert>
          {error}{' '}
          {!job && (
            <button onClick={() => setReload((n) => n + 1)}>Reintentar</button>
          )}
        </Alert>
      )}
      {expired && (
        <div className="notice" role="status">
          La revisión caducó y sus archivos temporales se borraron. Sube el
          archivo de nuevo.
        </div>
      )}
      {!job && upload === null && (
        <div className="flow-card">
          <p className="notice">
            Para revisarlo, tu archivo se envía a OpenAI. Statia no lo guarda y
            tu original no cambia.
          </p>
          <label>
            Elige un archivo CSV o XLSX (hasta 25 MB y 200 000 filas por tabla)
            <input
              type="file"
              accept=".csv,.xlsx"
              disabled={!!unavailable || sending}
              onChange={(event) => {
                const file = event.target.files?.[0]
                event.target.value = ''
                if (file) void start(file)
              }}
            />
          </label>
        </div>
      )}
      {upload !== null && (
        <div className="flow-card" role="status">
          <p>Subiendo el archivo · {percent(upload)}</p>
          <progress max={1} value={upload} aria-label="Progreso de la subida" />
        </div>
      )}
      {job && upload === null && (
        <>
          <div className="correction-file">
            <strong>{job.file_name}</strong>
            <button className="btn secondary" onClick={() => discard(job.id)}>
              {isBusy(job) ? 'Cancelar' : 'Revisar otro archivo'}
            </button>
          </div>
          {isBusy(job) && (
            <div className="flow-card" role="status">
              <p>
                <LoaderCircle className="spin" size={18} />{' '}
                {job.status === 'revisando'
                  ? 'Revisando tu dataset…'
                  : 'Corrigiendo y comprobando el archivo…'}
              </p>
              <p className="muted">
                Suele tardar menos de un minuto; con archivos grandes, varios.
              </p>
            </div>
          )}
          {job.status === 'error' && (
            <Alert>
              {job.error}{' '}
              {!job.diagnosis && job.retryable && (
                <button
                  disabled={sending}
                  onClick={() =>
                    void send(() => correctionService.retry(projectId, job.id))
                  }
                >
                  Reintentar
                </button>
              )}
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
              className="flow-card"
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
                  className="btn secondary"
                  onClick={() =>
                    setSelected((ids) => [
                      ...new Set([...ids, ...safe.map((item) => item.id)]),
                    ])
                  }
                >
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
              <p className="muted">
                Solo se aplica lo que marques o escribas. Los vacíos no se
                rellenan salvo que lo pidas e indiques el método.
              </p>
              <button
                className="btn primary"
                disabled={sending || (!selected.length && !instruction.trim())}
              >
                Corregir
              </button>
            </form>
          )}
        </>
      )}
    </section>
  )
}
