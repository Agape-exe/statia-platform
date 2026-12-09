import { Fragment, useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  ChartNoAxesCombined,
  FileSpreadsheet,
  FileText,
  Pencil,
  Plus,
  Trash2,
} from 'lucide-react'
import { chatService } from '../services/chat'
import { ApiError } from '../lib/api'
import { isWorkbook, roleFor } from '../lib/formats'
import { workbookSummary } from '../lib/workbook'
import {
  distinctQuestions,
  proposalWarnings,
  visibleChatText,
} from '../lib/chat-text'
import { messageProvenance } from '../lib/assistant-provider'
import type { Project } from '../types/project'
import {
  type Conversation,
  type ConversationDetail,
  type Message,
  type ProjectFile,
  type Proposal,
  type Turn,
  type TurnAction,
} from '../types/chat'
import { ProjectShell, type SidebarState } from '../layouts/ProjectShell'
import { useCompact } from '../hooks/use-compact'
import { Alert, Loading, RetryButton } from './ui'
import { Modal } from './Modal'
import { DatasetCard } from './DatasetCard'
import { ComponentStates } from './ComponentStates'
import { ProposalCard } from './ProposalCard'
import { AnalysisResultCard } from './AnalysisResultCard'
import { NarratedResult } from './NarratedResult'
import { ChatAnswer } from './ChatAnswer'
import { ChatComposer } from './ChatComposer'
import { IngestionStatusCard } from './IngestionStatus'
import { isProcessing, percent, UPLOAD_LIMITS_TEXT } from '../lib/ingestion'
import { useChatScroll } from '../hooks/use-chat-scroll'

const POLL_MS = 1500
/** Solicitud automática al adjuntar archivos: no la escribió el usuario y no se muestra. */
const FILES_READY = 'Comprender los archivos adjuntos'
// Consultas fallidas seguidas antes de rendirse: un corte breve no pierde la respuesta.
const MAX_POLL_FAILURES = 20

const fileIcon = (file: ProjectFile) =>
  file.file_role === 'instrument' ? (
    <FileText size={16} aria-hidden="true" />
  ) : (
    <FileSpreadsheet size={16} aria-hidden="true" />
  )

export function StatisticalChat({
  project,
  sidebar,
}: {
  project: Project
  sidebar?: SidebarState
}) {
  // Resultados enlaza a la conversación de origen; sin enlace se abre la más reciente.
  const linked = useSearchParams()[0].get('conversacion')
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [projectFiles, setProjectFiles] = useState<ProjectFile[]>([])
  const [detail, setDetail] = useState<ConversationDetail | null>(null)
  const [selected, setSelected] = useState('')
  const [loading, setLoading] = useState(true)
  const [opening, setOpening] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<Error | null>(null)
  const [text, setText] = useState('')
  const instrumentInput = useRef<HTMLInputElement>(null)
  const [pending, setPending] = useState<Turn | null>(null)
  const [rename, setRename] = useState<string | null>(null)
  const [removing, setRemoving] = useState(false)
  const [reuseIds, setReuseIds] = useState<string[]>([])
  const compact = useCompact()
  const [busyLabel, setBusyLabel] = useState('Procesando la solicitud…')
  const { transcript, onScroll, capturePrepend, end, unread, requestFollow } =
    useChatScroll(
      opening ? undefined : detail?.conversation.id,
      detail?.messages[0]?.id,
      detail?.messages.at(-1)?.id,
    )
  const generation = useRef(0)
  const selectedRef = useRef('')
  const mutation = useRef(false)
  const alive = useRef(true)
  useEffect(() => {
    alive.current = true
    return () => {
      alive.current = false
    }
  }, [])

  const showError = (caught: unknown) =>
    setError(
      caught instanceof Error
        ? caught
        : new Error('No se pudo completar la operación.'),
    )

  async function refresh(id = selectedRef.current) {
    const version = ++generation.current
    const [list, files, current] = await Promise.all([
      chatService.list(project.id),
      chatService.files(project.id),
      id ? chatService.get(project.id, id) : Promise.resolve(null),
    ])
    if (version !== generation.current) return
    setConversations(list)
    setProjectFiles(files)
    setDetail(current)
    setSelected(id)
    selectedRef.current = id
    if (current?.retry_turn) setPending(current.retry_turn)
    return current
  }

  useEffect(() => {
    let active = true
    Promise.all([chatService.list(project.id), chatService.files(project.id)])
      .then(async ([list, files]) => {
        if (!active) return
        setConversations(list)
        setProjectFiles(files)
        const id = (list.find((item) => item.id === linked) ?? list[0])?.id
        if (id) {
          const current = await chatService.get(project.id, id)
          if (!active) return
          setDetail(current)
          setSelected(id)
          selectedRef.current = id
          setPending(current.retry_turn || null)
          void resume(current)
        }
      })
      .catch((caught) => {
        if (active) showError(caught)
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
    // Solo se carga al cambiar de proyecto; `resume` no forma parte de esa decisión.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [project.id])

  async function perform(work: () => Promise<unknown>) {
    if (mutation.current) return
    mutation.current = true
    setBusy(true)
    setBusyLabel('Procesando la solicitud…')
    setError(null)
    try {
      await work()
    } catch (caught) {
      showError(caught)
    } finally {
      mutation.current = false
      setBusy(false)
    }
  }

  async function open(id: string) {
    if (busy || opening) return
    setOpening(true)
    setError(null)
    setPending(null)
    setText('')
    setReuseIds([])
    try {
      const current = await refresh(id)
      void resume(current)
    } catch (caught) {
      showError(caught)
    } finally {
      setOpening(false)
    }
  }

  const create = () =>
    perform(async () => {
      const conversation = await chatService.create(project.id)
      setPending(null)
      setText('')
      setReuseIds([])
      await refresh(conversation.id)
    })

  const newTurn = (action: TurnAction, content = '', ids: string[] = []) => ({
    request_id: crypto.randomUUID(),
    action,
    content,
    file_ids: ids,
    share_samples: false,
    share_instrument_text: false,
  })

  async function send(
    action: TurnAction = 'message',
    ids: string[] = [],
    retry?: Turn,
  ) {
    const turn =
      retry || newTurn(action, action === 'message' ? text.trim() : '', ids)
    if (!selectedRef.current || (turn.action === 'message' && !turn.content))
      return
    await perform(() => submitTurn(selectedRef.current, turn))
  }

  /** Espera la respuesta que el servidor prepara en segundo plano; falso si se abandonó la vista. */
  async function follow(id: string, requestId: string) {
    let failures = 0
    while (alive.current) {
      try {
        const state = await chatService.turnStatus(project.id, id, requestId)
        failures = 0
        if (state.status === 'completed') return true
        if (state.status === 'failed')
          throw new Error(state.error || 'No se pudo completar la respuesta.')
        if (state.stage) setBusyLabel(state.stage)
      } catch (caught) {
        const transient =
          caught instanceof ApiError &&
          (caught.status === 0 || caught.status >= 500)
        if (!transient || ++failures >= MAX_POLL_FAILURES) throw caught
      }
      await new Promise((resolve) => setTimeout(resolve, POLL_MS))
    }
    return false
  }

  async function submitTurn(id: string, turn: Turn) {
    const reusing = detail?.conversation.current_stage === 'reuse'
    requestFollow()
    setBusyLabel('Statia está pensando…')
    setPending(turn)
    try {
      const started = await chatService.turn(project.id, id, turn)
      if (turn.action === 'message') setText('')
      if (started.status === 'processing') {
        // El mensaje ya está guardado: se muestra mientras llega la respuesta.
        await refresh(id).catch(() => null)
        if (!(await follow(id, turn.request_id))) return
      }
    } catch (caught) {
      await refresh(id).catch(() => null)
      setPending(turn)
      throw caught
    }
    setPending(null)
    setReuseIds([])
    const current = await refresh(id)
    if (
      turn.action === 'reuse' ||
      (reusing &&
        turn.action === 'message' &&
        current?.conversation.current_stage === 'ready')
    )
      await explore(current)
  }

  /** Statia describe los datos en cuanto están listos, sin ejecutar análisis. */
  async function explore(current: ConversationDetail | null | undefined) {
    if (
      !current ||
      current.files.some(isProcessing) ||
      !current.files.some(
        (file) =>
          file.file_role === 'dataset' &&
          (file.metadata.profile || file.metadata.sheet_profiles),
      )
    )
      return
    await submitTurn(current.conversation.id, newTurn('files_ready'))
  }

  /** Una respuesta que sigue en marcha al abrir la conversación se retoma sin reenviarla. */
  async function resume(current: ConversationDetail | null | undefined) {
    const id = current?.conversation.id
    const active = current?.conversation.active_request_id
    if (!id || !active || current.retry_turn?.request_id !== active) return
    await perform(async () => {
      setBusyLabel('Statia sigue preparando la respuesta…')
      if (!(await follow(id, active))) return
      setPending(null)
      await refresh(id)
    })
  }

  const upload = (files: File[], askingInstrument: boolean) =>
    perform(async () => {
      const failures: string[] = []
      for (const file of files) {
        try {
          setBusyLabel(`Subiendo ${file.name}…`)
          await chatService.upload(
            project.id,
            selectedRef.current,
            file,
            roleFor(file.name, askingInstrument),
            (fraction) =>
              setBusyLabel(
                fraction < 1
                  ? `Subiendo ${file.name}… ${percent(fraction)}`
                  : `Procesando ${file.name}: derivando y perfilando sus columnas…`,
              ),
          )
        } catch (caught) {
          failures.push(
            `${file.name}: ${caught instanceof Error ? caught.message : 'No se pudo subir.'}`,
          )
        }
      }
      const current = await refresh()
      if (failures.length) throw new Error(failures.join('\n'))
      if (
        files.some((file) => roleFor(file.name, askingInstrument) === 'dataset')
      )
        await explore(current)
    })

  const conversation = detail?.conversation
  const visible = (value: string, technical = false) =>
    visibleChatText(
      value,
      detail?.files || projectFiles,
      [
        ...(detail?.messages.flatMap((message) =>
          message.metadata.analysis_run_id
            ? [message.metadata.analysis_run_id]
            : [],
        ) || []),
        ...(detail?.latest_analysis_run ? [detail.latest_analysis_run.id] : []),
      ],
      technical,
    )
  const disabled = busy || opening
  const reviewMessages = new Map<string, string>()
  for (const message of detail?.messages ?? []) {
    for (const id of message.metadata.review_proposal_ids ?? [])
      reviewMessages.set(id, message.id)
    const { proposal_id, status } = message.metadata
    if (status === 'accepted' && proposal_id)
      reviewMessages.set(proposal_id, message.id)
  }
  const unpositionedProposals = detail?.proposals.filter(
    (proposal) =>
      !proposal.source_message_id && !reviewMessages.has(proposal.id),
  )
  const candidates = projectFiles.filter((file) =>
    conversation?.stage_data.reuse_file_ids?.includes(file.id),
  )
  const unlinked = projectFiles.filter(
    (file) => !detail?.files.some((linked) => linked.id === file.id),
  )
  const attached = (message: Message) =>
    (message.metadata.file_ids ?? []).flatMap(
      (id) => detail?.files.find((file) => file.id === id) ?? [],
    )
  // «Archivo asociado a la conversación.» de un archivo que ya no existe: no queda nada que mostrar.
  const orphan = (message: Message) =>
    message.role === 'system' && !!message.metadata.file_ids?.length

  // Los planes, preparaciones y resultados del motor anterior se consultan, no se ejecutan.
  function renderRunEvent(message: Message) {
    const runId = message.metadata.analysis_run_id
    if (!runId) return null
    const narration = message.metadata.narration
    return narration?.status === 'complete' ? (
      <NarratedResult
        projectId={project.id}
        runId={runId}
        narration={narration}
        visible={(value) => visible(value)}
      />
    ) : (
      <AnalysisResultCard projectId={project.id} runId={runId} />
    )
  }

  function renderProposal(proposal: Proposal) {
    const label = {
      accepted: 'Plan aceptado',
      rejected: 'Propuesta rechazada',
      proposed: 'Propuesta anterior',
    }[proposal.status]
    return (
      <details className="historical-card" key={proposal.id}>
        <summary>
          {label}: {visible(proposal.title)}
        </summary>
        <ProposalCard proposal={proposal} files={detail?.files ?? []} busy />
      </details>
    )
  }

  // Los formatos y límites acompañan al mensaje que pide los archivos.
  const uploadMessage = conversation?.current_stage.startsWith('upload_')
    ? detail?.messages.findLast((message) => message.role === 'assistant')?.id
    : undefined
  // En pantallas angostas la barra superior ya tiene el título principal.
  const EmptyHeading = compact ? 'h2' : 'h1'

  return (
    <ProjectShell
      project={project}
      sidebar={sidebar}
      title={conversation && visible(conversation.title)}
      actions={
        conversation && (
          <>
            <button
              className="icon-btn"
              aria-label="Renombrar conversación"
              title="Renombrar conversación"
              disabled={disabled}
              onClick={() => setRename(visible(conversation.title))}
            >
              <Pencil size={16} aria-hidden="true" />
            </button>
            <button
              className="icon-btn"
              aria-label="Eliminar conversación"
              title="Eliminar conversación"
              disabled={disabled}
              onClick={() => setRemoving(true)}
            >
              <Trash2 size={16} aria-hidden="true" />
            </button>
          </>
        )
      }
      chat={{
        conversations,
        selected,
        loading,
        busy: disabled || loading,
        titleFor: visible,
        onSelect: (id) => void open(id),
        onCreate: () => void create(),
      }}
    >
      <section className="chat-panel" aria-label="Chat estadístico">
        {error && (
          <Alert
            action={
              <RetryButton
                disabled={disabled}
                onClick={() =>
                  perform(async () => {
                    await refresh()
                    setLoading(false)
                  })
                }
              >
                Recargar
              </RetryButton>
            }
          >
            {error.message}
            {error instanceof ApiError && error.status === 401 && (
              <>
                {' '}
                <Link to="/login">Recuperar acceso</Link>
              </>
            )}
          </Alert>
        )}
        {loading || opening ? (
          <Loading />
        ) : !detail || !conversation ? (
          <div className="chat-empty">
            <span className="brand-icon">
              <ChartNoAxesCombined size={28} aria-hidden="true" />
            </span>
            <EmptyHeading>Comienza con una pregunta</EmptyHeading>
            <p className="muted">
              Adjunta tus datos y pide lo que necesites: Statia te cuenta qué
              contienen, ejecuta los análisis y te explica los resultados.
            </p>
            <button
              className="btn primary large"
              disabled={disabled}
              onClick={create}
            >
              <Plus size={16} aria-hidden="true" />
              Crear conversación
            </button>
          </div>
        ) : (
          <>
            <div
              className="transcript"
              ref={transcript}
              onScroll={onScroll}
              tabIndex={0}
              aria-label="Mensajes y archivos"
            >
              <div className="transcript-inner">
                {detail.has_more_messages && (
                  <button
                    className="btn secondary"
                    disabled={disabled}
                    onClick={() =>
                      perform(async () => {
                        const page = await chatService.earlier(
                          project.id,
                          selected,
                          detail.messages[0].position,
                        )
                        if (page.messages.length) capturePrepend()
                        setDetail((current) =>
                          current
                            ? {
                                ...current,
                                messages: [
                                  ...page.messages,
                                  ...current.messages,
                                ],
                                has_more_messages: page.has_more_messages,
                              }
                            : current,
                        )
                      })
                    }
                  >
                    Cargar mensajes anteriores
                  </button>
                )}
                {detail.messages.map((message) => (
                  <Fragment key={message.id}>
                    {message.metadata.analysis_run_id ? (
                      <div
                        id={`analysis-result-${message.metadata.analysis_run_id}`}
                        tabIndex={-1}
                        className="result-anchor"
                      >
                        {renderRunEvent(message)}
                      </div>
                    ) : (message.role === 'user' &&
                        message.content === FILES_READY) ||
                      attached(message).length ||
                      orphan(message) ? null : (
                      <article
                        className={`chat-message ${message.role} ${proposalWarnings(message.message_type, message.metadata.warnings).length ? 'has-warning' : ''}`}
                        aria-label={
                          message.role === 'user'
                            ? 'Tu mensaje'
                            : 'Mensaje de Statia'
                        }
                      >
                        {message.role !== 'user' && (
                          <strong className="message-author">
                            <span className="brand-icon">
                              <ChartNoAxesCombined
                                size={14}
                                aria-hidden="true"
                              />
                            </span>
                            {message.metadata.proposal_id &&
                            message.metadata.status
                              ? 'Estado del plan'
                              : 'Statia'}
                          </strong>
                        )}
                        {message.role === 'assistant' &&
                          message.metadata.interaction_mode ===
                            'methodology' && (
                            <small className="message-provenance">
                              Orientación metodológica
                            </small>
                          )}
                        {message.role === 'assistant' &&
                          message.metadata.interaction_mode === 'planning' &&
                          message.metadata.clarification_required && (
                            <small className="message-provenance">
                              Aclaración para preparar el plan
                            </small>
                          )}
                        {messageProvenance(message) === 'Gemini' && (
                          <small
                            className="message-provenance"
                            title={
                              message.metadata.generation?.model ||
                              message.generation?.model ||
                              undefined
                            }
                          >
                            Gemini
                          </small>
                        )}
                        {message.role === 'assistant' ? (
                          <ChatAnswer
                            projectId={project.id}
                            conversationId={conversation.id}
                            message={message}
                            text={visible(
                              message.content,
                              message.metadata.technical_details,
                            )}
                          />
                        ) : (
                          <p>
                            {visible(
                              message.content,
                              message.metadata.technical_details,
                            )}
                          </p>
                        )}
                        {!!distinctQuestions(
                          message.content,
                          message.metadata.questions ?? [],
                        ).length && (
                          <ul>
                            {distinctQuestions(
                              message.content,
                              message.metadata.questions ?? [],
                            ).map((question, i) => (
                              <li key={i}>{visible(question)}</li>
                            ))}
                          </ul>
                        )}
                        {!!proposalWarnings(
                          message.message_type,
                          message.metadata.warnings,
                        ).length && (
                          <ul className="muted">
                            {proposalWarnings(
                              message.message_type,
                              message.metadata.warnings,
                            ).map((warning, i) => (
                              <li key={i}>{visible(warning)}</li>
                            ))}
                          </ul>
                        )}
                        {message.id === uploadMessage && (
                          <p className="upload-limits">{UPLOAD_LIMITS_TEXT}</p>
                        )}
                      </article>
                    )}
                    {detail.proposals
                      .filter(
                        (p) =>
                          (reviewMessages.get(p.id) ?? p.source_message_id) ===
                          message.id,
                      )
                      .map(renderProposal)}
                    {message.metadata.execution_preparation && (
                      <details className="historical-card">
                        <summary>Preparación anterior · ver estado</summary>
                        <p>
                          {
                            {
                              READY: 'Listo para ejecutar',
                              PARTIALLY_READY: 'Componentes disponibles',
                              COMPLETED: 'Completado',
                              NEEDS_CLARIFICATION: 'Aclaración pendiente',
                              BLOCKED_UNCERTAINTY: 'Detenido por incertidumbre',
                              UNSUPPORTED: 'Necesita revisión',
                            }[message.metadata.execution_preparation.status]
                          }
                        </p>
                        <ComponentStates
                          components={
                            message.metadata.execution_preparation.components ||
                            []
                          }
                          projectId={project.id}
                        />
                      </details>
                    )}
                    {attached(message).map((file) => (
                      <p key={file.id} className="file-chip">
                        {fileIcon(file)}
                        <span>Archivo: {file.original_name}</span>
                      </p>
                    ))}
                  </Fragment>
                ))}
                {conversation.current_stage === 'reuse' && (
                  <div className="reuse-card">
                    <h2>Archivos de tu conversación anterior</h2>
                    <ul>
                      {candidates.map((file) => (
                        <li key={file.id}>
                          {fileIcon(file)}
                          {file.original_name}
                        </li>
                      ))}
                    </ul>
                    <div className="chat-actions">
                      <button
                        className="btn primary"
                        disabled={disabled || !!pending || !candidates.length}
                        onClick={() => send('reuse')}
                      >
                        Reutilizar archivos
                      </button>
                      <button
                        className="btn secondary"
                        disabled={disabled || !!pending}
                        onClick={() => send('new_files')}
                      >
                        Cargar archivos nuevos
                      </button>
                    </div>
                  </div>
                )}
                {conversation.current_stage === 'instrument' && (
                  <div className="chat-actions">
                    <button
                      className="btn primary"
                      disabled={disabled || !!pending}
                      onClick={() => send('instrument_yes')}
                    >
                      Sí, utilicé un instrumento
                    </button>
                    <button
                      className="btn secondary"
                      disabled={disabled || !!pending}
                      onClick={() => send('instrument_no')}
                    >
                      No tengo instrumento
                    </button>
                  </div>
                )}
                {detail.files
                  .filter((file) => isWorkbook(file) && file.metadata.profile)
                  .map((file) => (
                    <p className="muted" key={`xlsx-profile-${file.id}`}>
                      {file.original_name} · {workbookSummary(file)}
                    </p>
                  ))}
                <IngestionStatusCard
                  projectId={project.id}
                  files={detail.files}
                  busy={disabled || !!pending}
                  onSettled={() =>
                    void perform(async () => explore(await refresh()))
                  }
                  onRetry={(file) =>
                    perform(async () => {
                      setBusyLabel(
                        `Reintentando el procesamiento de ${file.original_name}…`,
                      )
                      await chatService.retryIngestion(project.id, file.id)
                      await explore(await refresh())
                    })
                  }
                />
                {detail.files
                  .filter((file) => file.metadata.needs_sheet_selection)
                  .map((file) => (
                    <DatasetCard
                      key={file.id}
                      file={file}
                      busy={disabled}
                      compact
                      onDownload={() =>
                        perform(async () => {
                          await chatService.download(project.id, file)
                        })
                      }
                    />
                  ))}
                {conversation.current_stage !== 'instrument' &&
                  conversation.current_stage !== 'reuse' &&
                  unlinked.length > 0 && (
                    <details className="reuse-files">
                      <summary>Reutilizar otros archivos del proyecto</summary>
                      {unlinked.map((file) => (
                        <label className="checkbox-label" key={file.id}>
                          <input
                            type="checkbox"
                            checked={reuseIds.includes(file.id)}
                            disabled={disabled || !!pending}
                            onChange={(e) =>
                              setReuseIds(
                                e.target.checked
                                  ? [...reuseIds, file.id]
                                  : reuseIds.filter((id) => id !== file.id),
                              )
                            }
                          />
                          {file.original_name}
                        </label>
                      ))}
                      <button
                        className="btn secondary"
                        disabled={disabled || !!pending || !reuseIds.length}
                        onClick={() => send('reuse', reuseIds)}
                      >
                        Asociar archivos seleccionados
                      </button>
                    </details>
                  )}
                {!['reuse', 'instrument', 'upload_instrument'].includes(
                  conversation.current_stage,
                ) && (
                  <div className="chat-actions">
                    <input
                      ref={instrumentInput}
                      type="file"
                      hidden
                      aria-label="Excel del instrumento"
                      accept=".xlsx,.xls"
                      onChange={(event) => {
                        const files = Array.from(event.target.files || [])
                        event.target.value = ''
                        if (files.length) void upload(files, true)
                      }}
                    />
                    <button
                      className="btn ghost small"
                      disabled={disabled || !!pending}
                      onClick={() => instrumentInput.current?.click()}
                    >
                      Adjuntar un Excel como instrumento
                    </button>
                  </div>
                )}
                {conversation.current_stage === 'upload_instrument' && (
                  <button
                    className="btn secondary"
                    disabled={disabled || !!pending}
                    onClick={() => send('instruments_done')}
                  >
                    Continuar con los datasets
                  </button>
                )}
                {!!unpositionedProposals?.length && (
                  <details className="historical-card">
                    <summary>
                      Propuestas anteriores sin posición registrada
                    </summary>
                    <p className="muted">
                      Este historial antiguo no registra el mensaje de origen.
                    </p>
                    {unpositionedProposals.map(renderProposal)}
                  </details>
                )}
              </div>
            </div>
            {unread && (
              <button className="new-messages" onClick={end}>
                Ver mensajes nuevos ↓
              </button>
            )}
            <ChatComposer
              key={conversation.id}
              text={text}
              disabled={disabled}
              busy={busy}
              busyLabel={busyLabel}
              pending={pending}
              onText={setText}
              onSend={() => {
                void send()
              }}
              onFiles={(files) => {
                void upload(
                  files,
                  conversation.current_stage === 'upload_instrument',
                )
              }}
              onRetry={() => {
                if (pending)
                  void send(pending.action, pending.file_ids, pending)
              }}
              onDiscard={() => setPending(null)}
            />
          </>
        )}
      </section>
      {rename !== null && (
        <Modal
          title="Renombrar conversación"
          busy={busy}
          onClose={() => setRename(null)}
        >
          <form
            onSubmit={(e) => {
              e.preventDefault()
              void perform(async () => {
                await chatService.rename(project.id, selected, rename.trim())
                setRename(null)
                await refresh()
              })
            }}
          >
            <label>
              Título de la conversación
              <input
                autoFocus
                value={rename}
                maxLength={120}
                onChange={(e) => setRename(e.target.value)}
                required
              />
            </label>
            <div className="form-actions">
              <button className="btn primary" disabled={busy || !rename.trim()}>
                Guardar título
              </button>
            </div>
          </form>
        </Modal>
      )}
      {removing && (
        <Modal
          title="Eliminar conversación"
          busy={busy}
          onClose={() => setRemoving(false)}
        >
          <p>
            Se eliminarán «{visible(conversation?.title || '')}», sus mensajes y
            resultados. Los archivos seguirán disponibles en el proyecto.
          </p>
          <div className="form-actions">
            <button
              className="btn danger"
              disabled={busy}
              onClick={() =>
                perform(async () => {
                  await chatService.remove(project.id, selected)
                  setRemoving(false)
                  setPending(null)
                  await refresh('')
                })
              }
            >
              <Trash2 size={16} aria-hidden="true" />
              Confirmar eliminación
            </button>
          </div>
        </Modal>
      )}
    </ProjectShell>
  )
}
