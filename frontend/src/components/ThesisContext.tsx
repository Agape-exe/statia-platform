import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import {
  CircleCheck,
  Download,
  Info,
  Plus,
  Trash2,
  TriangleAlert,
  Upload,
} from 'lucide-react'
import { researchContextService } from '../services/research-context'
import {
  contextFields,
  emptyContext,
  parseResearchContext,
  contextFingerprint,
  extraFields,
  extraRows,
  MAX_EXTRA_FIELDS,
  newExtraRow,
} from '../lib/research-context'
import { errorMessage } from '../lib/errors'
import type {
  ResearchContextDocument,
  SavedResearchContext,
} from '../types/research-context'
import { Alert, Loading, Notice, RetryButton } from './ui'
import { Modal } from './Modal'

const contextError = (error: unknown) =>
  error instanceof Error ? error.message : errorMessage(error)

const missing = <span className="muted">Sin información proporcionada</span>

export function ThesisContext({ projectId }: { projectId: string }) {
  const [saved, setSaved] = useState<SavedResearchContext | null>(null)
  const [draft, setDraft] = useState(emptyContext)
  const [extras, setExtras] = useState(() => extraRows({}))
  const [importText, setImportText] = useState('')
  const [review, setReview] = useState<ResearchContextDocument | null>(null)
  const [loading, setLoading] = useState(true)
  const [loaded, setLoaded] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [importNotice, setImportNotice] = useState('')
  const [notice, setNotice] = useState('')
  const [imported, setImported] = useState(false)
  const addButton = useRef<HTMLButtonElement>(null)
  const [retry, setRetry] = useState(0)

  function currentDocument() {
    const cleaned = { ...draft }
    for (const field of contextFields) {
      if (field.list)
        cleaned[field.key] = draft[field.key]
          .map((item) => item.trim())
          .filter(Boolean)
      else cleaned[field.key] = draft[field.key]?.trim() || null
    }
    return parseResearchContext(
      JSON.stringify({
        ...cleaned,
        additional_fields: extraFields(extras),
      }),
    )
  }
  let changed = true
  try {
    changed =
      contextFingerprint(currentDocument()) !==
      contextFingerprint(saved?.document ?? emptyContext())
  } catch {
    /* Un borrador inválido sigue siendo un cambio que requiere revisión. */
  }

  useEffect(() => {
    let active = true
    researchContextService
      .get(projectId)
      .then(({ context }) => {
        if (!active) return
        setSaved(context)
        setLoaded(true)
        setDraft(context?.document ?? emptyContext())
        setExtras(extraRows(context?.document.additional_fields ?? {}))
        setError(null)
        setNotice('')
        setImported(false)
      })
      .catch((err) => {
        if (active) setError(contextError(err))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [projectId, retry])

  function importDraft(text = importText) {
    try {
      const document = parseResearchContext(text)
      setDraft(document)
      setExtras(extraRows(document.additional_fields))
      setReview(null)
      setError(null)
      setImportNotice(
        'Contexto importado correctamente. Revisa los campos antes de guardar.',
      )
      setNotice('')
      setImported(true)
    } catch (err) {
      setError(contextError(err))
    }
  }

  function prepareReview(event: FormEvent) {
    event.preventDefault()
    try {
      const document = currentDocument()
      if (!changed) return
      setReview(document)
      setError(null)
    } catch (err) {
      setError(contextError(err))
    }
  }

  function edited() {
    setNotice('')
    setImported(false)
  }
  function editExtra(index: number, change: Partial<(typeof extras)[number]>) {
    setExtras((rows) =>
      rows.map((row, i) => (i === index ? { ...row, ...change } : row)),
    )
    edited()
  }

  async function save() {
    if (!review || busy) return
    setBusy(true)
    setError(null)
    try {
      const { context } = await researchContextService.save(
        projectId,
        review,
        saved?.revision ?? 0,
      )
      setSaved(context)
      setImportNotice('')
      setDraft(context.document)
      setExtras(extraRows(context.document.additional_fields))
      setReview(null)
      setImported(false)
      setNotice(
        'Contexto guardado. Las próximas consultas del asistente usarán esta revisión; los resultados históricos se conservan.',
      )
    } catch (err) {
      setReview(null)
      setError(contextError(err))
    } finally {
      setBusy(false)
    }
  }

  if (loading) return <Loading />
  return (
    <section className="thesis-context">
      {error && (
        <Alert
          action={
            <RetryButton
              disabled={busy}
              onClick={() => {
                if (
                  window.confirm(
                    'Recargar reemplazará tu borrador con la versión guardada. ¿Continuar?',
                  )
                ) {
                  setLoading(true)
                  setRetry((value) => value + 1)
                }
              }}
            >
              Recargar versión guardada
            </RetryButton>
          }
        >
          {error} El borrador se conserva.
        </Alert>
      )}
      {notice && <Notice tone="success">{notice}</Notice>}
      <p className={saved ? 'context-version saved' : 'context-version'}>
        {saved ? (
          <CircleCheck size={17} aria-hidden="true" />
        ) : (
          <Info size={17} aria-hidden="true" />
        )}
        <strong>
          {saved
            ? `Contexto confirmado · Revisión ${saved.revision}`
            : 'Todavía no hay contexto guardado.'}
        </strong>
        {saved && (
          <span className="muted">
            Actualizado el{' '}
            {new Date(saved.updated_at).toLocaleDateString('es-PE', {
              dateStyle: 'medium',
            })}
          </span>
        )}
      </p>
      <details className="context-guidance">
        <summary>Campos opcionales y uso del contexto</summary>
        <p className="muted">
          Todos los campos son opcionales. Deja vacía la información
          desconocida; no necesitas formular hipótesis si tu estudio no las
          tiene.
        </p>
        <p className="muted">
          El contexto confirmado se comparte con el asistente para orientar
          recomendaciones. Revisa su contenido y evita incluir datos personales,
          contraseñas o información confidencial.
        </p>
      </details>
      <details className="context-import">
        <summary>Importar contexto desde JSON</summary>
        <p className="muted">
          Usa el prompt maestro con tu información metodológica. Importar
          reemplaza el borrador completo para revisarlo; no guarda
          automáticamente.
        </p>
        <a className="text-button" href="/contexto-tesis-prompt.md" download>
          <Download size={13} aria-hidden="true" />
          Descargar prompt maestro
        </a>
        <label>
          Archivo JSON (hasta 100 KB)
          <input
            type="file"
            accept=".json,application/json"
            disabled={busy}
            onChange={(event) => {
              const file = event.target.files?.[0]
              event.target.value = ''
              if (!file) return
              if (file.size > 100000) {
                setError('El archivo supera los 100 KB permitidos.')
                return
              }
              void file
                .text()
                .then((text) => importDraft(text))
                .catch(() => setError('No se pudo leer el archivo JSON.'))
            }}
          />
        </label>
        <label>
          O pega aquí la respuesta que obtuviste
          <textarea
            rows={6}
            value={importText}
            maxLength={100000}
            disabled={busy}
            onChange={(event) => setImportText(event.target.value)}
            placeholder="Pega el texto completo"
          />
        </label>
        <button
          className="btn secondary"
          type="button"
          disabled={busy || !importText.trim()}
          onClick={() => importDraft()}
        >
          <Upload size={16} aria-hidden="true" />
          Cargar importación para revisar
        </button>
        {importNotice && <Notice tone="success">{importNotice}</Notice>}
      </details>
      <form className="context-form" onSubmit={prepareReview}>
        <fieldset disabled={busy || !loaded}>
          {contextFields.map((field) => (
            <label key={field.key}>
              {field.label}
              {field.list && (
                <small className="muted">
                  Un elemento por línea; hasta 20 elementos de 500 caracteres.
                </small>
              )}
              <textarea
                className={
                  field.key === 'research_title' ? 'one-line' : undefined
                }
                rows={field.key === 'research_title' ? 1 : 2}
                maxLength={field.list ? 10020 : 2000}
                value={
                  field.list
                    ? draft[field.key].join('\n')
                    : (draft[field.key] ?? '')
                }
                onChange={(event) => {
                  const value = event.target.value
                  setDraft((current) => ({
                    ...current,
                    [field.key]: field.list ? value.split('\n') : value || null,
                  }))
                  edited()
                }}
              />
            </label>
          ))}
          <fieldset className="extra-fields">
            <legend>Campos adicionales de tu disciplina</legend>
            {extras.map((row, index) => (
              <div className="extra-field" key={row.id}>
                <input
                  aria-label="Nombre del campo"
                  placeholder="Nombre del campo"
                  // Solo las filas añadidas en pantalla empiezan sin nombre guardado.
                  autoFocus={row.edited && !row.name && !row.value}
                  maxLength={80}
                  value={row.name}
                  onChange={(event) =>
                    editExtra(index, { name: event.target.value, edited: true })
                  }
                />
                <textarea
                  aria-label="Valor del campo"
                  placeholder="Valor del campo"
                  className="one-line"
                  rows={1}
                  maxLength={2000}
                  value={row.value ?? ''}
                  onChange={(event) =>
                    editExtra(index, { value: event.target.value })
                  }
                />
                <button
                  type="button"
                  className="icon-btn"
                  aria-label={
                    row.name ? `Quitar campo ${row.name}` : 'Quitar campo'
                  }
                  title="Quitar campo"
                  onClick={() => {
                    setExtras((rows) => rows.filter((_, i) => i !== index))
                    edited()
                    addButton.current?.focus()
                  }}
                >
                  <Trash2 size={16} aria-hidden="true" />
                </button>
              </div>
            ))}
            <button
              type="button"
              className="text-button"
              ref={addButton}
              aria-disabled={extras.length >= MAX_EXTRA_FIELDS}
              onClick={() => {
                if (extras.length < MAX_EXTRA_FIELDS)
                  setExtras((rows) => [...rows, newExtraRow()])
              }}
            >
              <Plus size={13} aria-hidden="true" />
              {extras.length >= MAX_EXTRA_FIELDS
                ? `Máximo ${MAX_EXTRA_FIELDS} campos`
                : 'Añadir campo'}
            </button>
          </fieldset>
        </fieldset>
        <div className="context-actions">
          <p role="status" className={changed ? 'draft-changed' : 'muted'}>
            {changed && <TriangleAlert size={16} aria-hidden="true" />}
            {changed
              ? imported
                ? 'Borrador importado; todavía no se ha guardado.'
                : 'Borrador modificado; los cambios aún no están guardados.'
              : saved
                ? 'Sin cambios pendientes.'
                : 'Completa o importa el contexto para revisarlo.'}
          </p>
          <button
            className="btn primary"
            disabled={busy || !loaded || !changed}
            type="submit"
          >
            Revisar antes de guardar
          </button>
        </div>
      </form>
      {review && (
        <Modal
          title="Revisar contexto de tesis"
          className="context-modal"
          busy={busy}
          onClose={() => {
            if (!busy) setReview(null)
          }}
        >
          <p className="muted">
            Confirma que estos datos describen tu estudio. Guardar reemplazará
            el contexto vigente del proyecto, sin cambiar resultados ni planes
            históricos.
          </p>
          <dl className="context-review">
            {contextFields.map((field) => (
              <div key={field.key}>
                <dt>{field.label}</dt>
                <dd>
                  {(field.list
                    ? review[field.key].join('\n')
                    : review[field.key]) || missing}
                </dd>
              </div>
            ))}
            {Object.entries(review.additional_fields).map(([key, value]) => (
              <div key={key}>
                <dt>{key}</dt>
                <dd>{value || missing}</dd>
              </div>
            ))}
          </dl>
          <div className="form-actions">
            <button
              className="btn secondary"
              disabled={busy}
              onClick={() => setReview(null)}
            >
              Volver a editar
            </button>
            <button
              className="btn primary"
              disabled={busy}
              onClick={() => void save()}
            >
              {busy ? 'Guardando…' : 'Confirmar y guardar contexto'}
            </button>
          </div>
        </Modal>
      )}
    </section>
  )
}
