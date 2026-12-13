import { useEffect, useId, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowUpRight, ChevronDown, ChevronRight, Download } from 'lucide-react'
import { chatResultsService } from '../services/chat-results'
import { chatService } from '../services/chat'
import { visibleChatText } from '../lib/chat-text'
import {
  analysisTypes,
  type ChatResult,
  type ChatResultItem,
} from '../types/chat-results'
import type { Conversation } from '../types/chat'
import { ResultChart, ResultTable } from './ChatAnswer'
import { Alert, EmptyState, Loading, RetryButton } from './ui'

const number = (value: number) => value.toLocaleString('es-PE')
const failure = (caught: unknown) =>
  caught instanceof Error
    ? caught.message
    : 'No se pudieron cargar los resultados.'
const sources = (item: ChatResultItem) =>
  [
    ...new Set(
      item.datos.map(
        ({ archivo, hoja }) => archivo + (hoja ? ` / ${hoja}` : ''),
      ),
    ),
  ].join('; ')

/** Método, tablas, gráficos y limitaciones que guardó el servidor. */
export function SavedResult({
  projectId,
  conversationId,
  id,
  manifest,
}: {
  projectId: string
  conversationId: string
  id: string
  manifest: ChatResult['manifest']
}) {
  return (
    <>
      <dl className="chat-result-facts">
        <dt>Método</dt>
        <dd>{manifest.metodo}</dd>
        {manifest.variables.length > 0 && (
          <>
            <dt>Variables</dt>
            <dd>{manifest.variables.join(', ')}</dd>
          </>
        )}
        {manifest.exclusiones.length > 0 && (
          <>
            <dt>Casos excluidos</dt>
            <dd>{manifest.exclusiones.join('; ')}</dd>
          </>
        )}
      </dl>
      {manifest.tablas.map((table, index) => (
        <ResultTable key={index} table={table} />
      ))}
      {manifest.graficos.map((chart, index) => (
        <ResultChart
          key={index}
          title={chart.titulo}
          load={() =>
            chatService.chart(projectId, conversationId, id, index + 1)
          }
        />
      ))}
      {manifest.limitaciones.length > 0 && (
        <>
          <h3>Limitaciones</h3>
          <ul>
            {manifest.limitaciones.map((text) => (
              <li key={text}>{text}</li>
            ))}
          </ul>
        </>
      )}
    </>
  )
}

function ResultDetail({
  projectId,
  item,
}: {
  projectId: string
  item: ChatResultItem
}) {
  const [result, setResult] = useState<ChatResult | null>(null)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [zip, setZip] = useState({ busy: false, error: '' })
  useEffect(() => {
    let active = true
    chatResultsService
      .get(projectId, item.id)
      .then((found) => {
        if (!active) return
        setResult(found)
        setError('')
      })
      .catch((caught) => {
        if (active) setError(failure(caught))
      })
    return () => {
      active = false
    }
  }, [projectId, item.id, attempt])

  async function download() {
    setZip({ busy: true, error: '' })
    try {
      await chatResultsService.downloadZip(projectId, item.id, item.title)
      setZip({ busy: false, error: '' })
    } catch (caught) {
      setZip({ busy: false, error: failure(caught) })
    }
  }

  if (error)
    return (
      <Alert action={<RetryButton onClick={() => setAttempt((n) => n + 1)} />}>
        {error}
      </Alert>
    )
  if (!result) return <p role="status">Cargando resultado…</p>
  return (
    <>
      <SavedResult
        projectId={projectId}
        conversationId={item.conversation_id}
        id={item.id}
        manifest={result.manifest}
      />
      {zip.error && <Alert>{zip.error}</Alert>}
      <button
        className="btn secondary"
        disabled={zip.busy}
        onClick={() => void download()}
      >
        <Download size={16} aria-hidden="true" />{' '}
        {zip.busy ? 'Preparando ZIP…' : 'Descargar todo (ZIP)'}
      </button>
    </>
  )
}

function ResultItem({
  projectId,
  item,
  conversation,
}: {
  projectId: string
  item: ChatResultItem
  conversation: string
}) {
  const contentId = useId()
  const [open, setOpen] = useState(false)
  // Una vez abierto se conserva: volver a desplegarlo no repite las descargas.
  const [opened, setOpened] = useState(false)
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
          <strong>{item.title}</strong>
          <small>
            {new Date(item.created_at).toLocaleString('es-PE', {
              dateStyle: 'medium',
              timeStyle: 'short',
            })}{' '}
            · {sources(item)}
          </small>
          <small>
            Filtros: {item.filtros.join('; ') || 'ninguno'} · Casos:{' '}
            {number(item.n_usado)} usados y {number(item.n_excluido)} excluidos
          </small>
        </span>
      </button>
      <div className="chat-result-body">
        <Link
          className="text-button"
          to={`/proyectos/${projectId}/asistente?conversacion=${item.conversation_id}`}
          aria-label={`Abrir la conversación «${conversation}»`}
        >
          <span>Conversación: {conversation}</span>
          <ArrowUpRight size={13} aria-hidden="true" />
        </Link>
        <div id={contentId} hidden={!open}>
          {opened && <ResultDetail projectId={projectId} item={item} />}
        </div>
      </div>
    </article>
  )
}

/** Análisis que ejecutó el chat, agrupados por tipo. El código no llega al navegador. */
export function ChatResults({ projectId }: { projectId: string }) {
  const [filters, setFilters] = useState({ type: '', conversation: '' })
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [items, setItems] = useState<ChatResultItem[]>([])
  const [more, setMore] = useState(false)
  const [loading, setLoading] = useState(true)
  const [paging, setPaging] = useState(false)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let active = true
    Promise.all([
      chatResultsService.list(projectId, filters),
      chatService.list(projectId),
    ])
      .then(([page, chats]) => {
        if (!active) return
        setItems(page.items)
        setMore(page.has_more)
        setConversations(chats)
        setError('')
      })
      .catch((caught) => {
        if (active) setError(failure(caught))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [projectId, filters, attempt])

  const reload = () => {
    setLoading(true)
    setError('')
    setItems([])
    setMore(false)
  }
  const filter = (change: Partial<typeof filters>) => {
    reload()
    setFilters({ ...filters, ...change })
  }

  async function next() {
    setPaging(true)
    setError('')
    try {
      const page = await chatResultsService.list(
        projectId,
        filters,
        items.length,
      )
      setItems((current) => [
        ...current,
        ...page.items.filter((item) => !current.some((c) => c.id === item.id)),
      ])
      setMore(page.has_more)
    } catch (caught) {
      setError(failure(caught))
    } finally {
      setPaging(false)
    }
  }

  const known = new Set(analysisTypes.map(([type]) => type))
  const filtered = !!(filters.type || filters.conversation)
  const title = (id: string) =>
    visibleChatText(conversations.find((c) => c.id === id)?.title || '', []) ||
    'Conversación'
  return (
    <section className="results-module" aria-label="Resultados del chat">
      <div className="chat-results-filters">
        <label>
          Tipo de análisis
          <select
            value={filters.type}
            disabled={paging}
            onChange={(event) => filter({ type: event.target.value })}
          >
            <option value="">Todos</option>
            {analysisTypes.map(([type, name]) => (
              <option key={type} value={type}>
                {name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Conversación
          <select
            value={filters.conversation}
            disabled={paging}
            onChange={(event) => filter({ conversation: event.target.value })}
          >
            <option value="">Todas</option>
            {conversations.map(({ id }) => (
              <option key={id} value={id}>
                {title(id)}
              </option>
            ))}
          </select>
        </label>
      </div>
      {loading && <Loading />}
      {error && (
        <Alert
          action={
            <RetryButton
              onClick={() => {
                reload()
                setAttempt((n) => n + 1)
              }}
            />
          }
        >
          {error}
        </Alert>
      )}
      {!loading && !error && !items.length && (
        <EmptyState
          title={
            filtered
              ? 'No hay resultados con estos filtros'
              : 'Aún no hay resultados'
          }
        >
          {!filtered && (
            <>
              <p className="muted">
                Pide un análisis en el asistente y aparecerá aquí.
              </p>
              <Link
                className="btn primary"
                to={`/proyectos/${projectId}/asistente`}
              >
                Abrir asistente
              </Link>
            </>
          )}
        </EmptyState>
      )}
      {analysisTypes.map(([type, name]) => {
        const group = items.filter(
          ({ analysis_type }) =>
            (known.has(analysis_type) ? analysis_type : 'otro') === type,
        )
        return (
          group.length > 0 && (
            <section key={type} aria-label={name}>
              <h2>{name}</h2>
              {group.map((item) => (
                <ResultItem
                  key={item.id}
                  projectId={projectId}
                  item={item}
                  conversation={title(item.conversation_id)}
                />
              ))}
            </section>
          )
        )
      })}
      {more && (
        <button
          className="btn secondary load-more"
          disabled={paging}
          onClick={() => void next()}
        >
          {paging ? 'Cargando…' : 'Cargar más resultados'}
        </button>
      )}
    </section>
  )
}
