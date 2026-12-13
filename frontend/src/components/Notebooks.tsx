import { useEffect, useId, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowUpRight,
  ChevronDown,
  ChevronRight,
  CircleAlert,
  CircleCheck,
  CircleX,
  Download,
} from 'lucide-react'
import { notebooksService } from '../services/notebooks'
import { visibleChatText } from '../lib/chat-text'
import { analysisTypes } from '../types/chat-results'
import type {
  Notebook,
  NotebookAnalysis,
  NotebookItem,
} from '../types/notebooks'
import { SavedResult } from './ChatResults'
import { Alert, EmptyState, Loading, Notice, RetryButton } from './ui'

const COLAB = 'https://colab.research.google.com/'
const failure = (caught: unknown) =>
  caught instanceof Error
    ? caught.message
    : 'No se pudieron cargar los notebooks.'
const known = new Map(analysisTypes)
const typeOf = (type: string) => (known.has(type) ? type : 'otro')
const day = (value: string) =>
  new Date(value).toLocaleDateString('es-PE', { dateStyle: 'medium' })
const plural = (count: number, one: string, many: string) =>
  `${count} ${count === 1 ? one : many}`

const states = {
  comprobable: {
    text: 'Se puede comprobar',
    style: 'completed',
    icon: CircleCheck,
  },
  reservas: {
    text: 'Puede no coincidir',
    style: 'partial',
    icon: CircleAlert,
  },
  no: { text: 'No reproducible', style: 'failed', icon: CircleX },
}

/** Sección plegada que no monta su contenido (ni pide sus gráficos) hasta que se abre. */
function Fold({ title, children }: { title: string; children: ReactNode }) {
  const [opened, setOpened] = useState(false)
  return (
    <details
      onToggle={(event) => {
        if (event.currentTarget.open) setOpened(true)
      }}
    >
      <summary>{title}</summary>
      {opened && children}
    </details>
  )
}

function Analysis({
  projectId,
  item,
}: {
  projectId: string
  item: NotebookAnalysis
}) {
  const state = states[item.status]
  return (
    <article className="notebook-analysis">
      <h4>
        {item.number}. {item.title}
      </h4>
      <span className={`run-status ${state.style}`}>
        <state.icon size={14} aria-hidden="true" /> {state.text}
      </span>
      {item.notes.map((note) => (
        <p key={note} className="muted">
          {note}
        </p>
      ))}
      {item.same_code_as ? (
        <p className="muted">
          Lo calculó el mismo código que el análisis {item.same_code_as}.
        </p>
      ) : (
        item.code && (
          <Fold title="Ver código Python">
            <pre
              className="notebook-code"
              tabIndex={0}
              role="region"
              aria-label={`Código de ${item.title}`}
            >
              <code>{item.code}</code>
            </pre>
          </Fold>
        )
      )}
      <Fold title="Ver resultados guardados">
        <SavedResult
          projectId={projectId}
          conversationId={item.conversation_id}
          id={item.id}
          manifest={item.manifest}
        />
      </Fold>
    </article>
  )
}

function NotebookDetail({
  projectId,
  conversationId,
  title,
}: {
  projectId: string
  conversationId: string
  title: string
}) {
  const [notebook, setNotebook] = useState<Notebook | null>(null)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [file, setFile] = useState({ busy: false, error: '' })
  useEffect(() => {
    let active = true
    notebooksService
      .get(projectId, conversationId)
      .then((found) => {
        if (!active) return
        setNotebook(found)
        setError('')
      })
      .catch((caught) => {
        if (active) setError(failure(caught))
      })
    return () => {
      active = false
    }
  }, [projectId, conversationId, attempt])

  async function download() {
    setFile({ busy: true, error: '' })
    try {
      await notebooksService.download(projectId, conversationId, title)
      setFile({ busy: false, error: '' })
    } catch (caught) {
      setFile({ busy: false, error: failure(caught) })
    }
  }

  if (error)
    return (
      <Alert action={<RetryButton onClick={() => setAttempt((n) => n + 1)} />}>
        {error}
      </Alert>
    )
  if (!notebook) return <p role="status">Cargando notebook…</p>
  return (
    <>
      {notebook.downloadable ? (
        <>
          <p>
            Para ejecutarlo necesitarás:{' '}
            {notebook.files.map((name) => `«${name}»`).join(', ')}.
          </p>
          {file.error && <Alert>{file.error}</Alert>}
          <button
            className="btn primary"
            disabled={file.busy}
            onClick={() => void download()}
          >
            <Download size={16} aria-hidden="true" />{' '}
            {file.busy ? 'Preparando notebook…' : 'Descargar notebook (.ipynb)'}
          </button>
        </>
      ) : (
        <Notice role="note" tone="warning">
          Ningún análisis de esta conversación se puede repetir, así que no hay
          notebook para descargar.
        </Notice>
      )}
      {analysisTypes.map(([type, name]) => {
        const group = notebook.items.filter(
          (item) => typeOf(item.analysis_type) === type,
        )
        return (
          group.length > 0 && (
            <section key={type} aria-label={name}>
              <h3>{name}</h3>
              {group.map((item) => (
                <Analysis key={item.id} projectId={projectId} item={item} />
              ))}
            </section>
          )
        )
      })}
      {notebook.legacy.length > 0 && (
        <section aria-label="Análisis del motor anterior">
          <h3>Análisis del motor anterior</h3>
          <Notice role="note" tone="warning">
            Se hicieron antes de que el chat ejecutara código Python. No hay
            código guardado y no se pueden reproducir aquí. Sus resultados
            siguen en «Resultados».
          </Notice>
          <ul>
            {notebook.legacy.map((item) => (
              <li key={item.id}>
                {item.title} ({day(item.created_at)})
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  )
}

function NotebookRow({
  projectId,
  item,
}: {
  projectId: string
  item: NotebookItem
}) {
  const contentId = useId()
  const [open, setOpen] = useState(false)
  // Una vez abierto se conserva: volver a desplegarlo no repite la consulta.
  const [opened, setOpened] = useState(false)
  const title = visibleChatText(item.title, []) || 'Conversación'
  const types = analysisTypes.filter(([type]) =>
    item.types.some((own) => typeOf(own) === type),
  )
  return (
    <article className="chat-result-item">
      <button
        type="button"
        aria-expanded={open}
        aria-controls={contentId}
        onClick={() => {
          setOpen(!open)
          setOpened(true)
        }}
      >
        {open ? (
          <ChevronDown size={16} aria-hidden="true" />
        ) : (
          <ChevronRight size={16} aria-hidden="true" />
        )}
        <span>
          <strong>{title}</strong>
          <small>
            {item.count > 0
              ? `${plural(item.count, 'análisis', 'análisis')} · ${types.map(([, name]) => name).join(', ')}`
              : 'Sin código: solo análisis del motor anterior'}
          </small>
          {item.last_analysis && (
            <small>Último análisis: {day(item.last_analysis)}</small>
          )}
        </span>
      </button>
      <div className="chat-result-body">
        <Link
          className="text-button"
          to={`/proyectos/${projectId}/asistente?conversacion=${item.conversation_id}`}
          aria-label={`Abrir la conversación «${title}»`}
        >
          <span>Abrir conversación</span>
          <ArrowUpRight size={13} aria-hidden="true" />
        </Link>
        <div id={contentId} hidden={!open}>
          {opened && (
            <NotebookDetail
              projectId={projectId}
              conversationId={item.conversation_id}
              title={title}
            />
          )}
        </div>
      </div>
    </article>
  )
}

/** Código que ejecutó cada chat, para leerlo aquí y repetirlo en Google Colab. Aquí no se ejecuta nada. */
export function Notebooks({ projectId }: { projectId: string }) {
  const [items, setItems] = useState<NotebookItem[] | null>(null)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    let active = true
    notebooksService
      .list(projectId)
      .then((found) => {
        if (!active) return
        setItems(found)
        setError('')
      })
      .catch((caught) => {
        if (active) setError(failure(caught))
      })
    return () => {
      active = false
    }
  }, [projectId, attempt])

  if (error)
    return (
      <Alert
        action={
          <RetryButton
            onClick={() => {
              setError('')
              setAttempt((n) => n + 1)
            }}
          />
        }
      >
        {error}
      </Alert>
    )
  if (!items) return <Loading />
  if (!items.length)
    return (
      <EmptyState title="Aún no hay notebooks">
        <p className="muted">
          Pide un análisis en el asistente y su código aparecerá aquí.
        </p>
        <Link className="btn primary" to={`/proyectos/${projectId}/asistente`}>
          Abrir asistente
        </Link>
      </EmptyState>
    )
  return (
    <section className="results-module" aria-label="Notebooks por conversación">
      <div className="notebook-help">
        <details>
          <summary>Cómo ejecutarlo en Google Colab</summary>
          <ol>
            <li>Abre una conversación y descarga su notebook.</li>
            <li>
              Entra en{' '}
              <a href={COLAB} target="_blank" rel="noreferrer">
                Google Colab
              </a>{' '}
              y elige Archivo → Subir cuaderno.
            </li>
            <li>Elige Entorno de ejecución → Ejecutar todo.</li>
            <li>Sube los archivos originales cuando los pida.</li>
            <li>
              Cada análisis dirá «coincide» o «no coincide», y al final se
              descarga un ZIP con lo recalculado.
            </li>
          </ol>
        </details>
        <details>
          <summary>Qué demuestra y qué no</summary>
          <ul>
            <li>
              Demuestra que las tablas y los gráficos salieron de código Python
              aplicado a tus datos, y que al repetirlo se obtiene lo mismo.
            </li>
            <li>
              No demuestra que el método elegido, sus supuestos o la
              interpretación sean correctos.
            </li>
          </ul>
        </details>
      </div>
      <section aria-label="Conversaciones">
        <h2>Conversaciones</h2>
        {items.map((item) => (
          <NotebookRow
            key={item.conversation_id}
            projectId={projectId}
            item={item}
          />
        ))}
      </section>
    </section>
  )
}
