import { useEffect, useLayoutEffect, useRef } from 'react'
import {
  ArrowUp,
  ChevronUp,
  LoaderCircle,
  Paperclip,
  RotateCcw,
  TriangleAlert,
} from 'lucide-react'
import type { Turn } from '../types/chat'
import { CONVERTIBLE, DATASET_ACCEPT } from '../lib/formats'
import { UPLOAD_LIMITS_TITLE } from '../lib/ingestion'

export function ChatComposer({
  text,
  disabled,
  busy,
  busyLabel,
  pending,
  onText,
  onSend,
  onFiles,
  onRetry,
  onDiscard,
}: {
  text: string
  disabled: boolean
  busy: boolean
  busyLabel: string
  pending: Turn | null
  onText: (value: string) => void
  onSend: () => void
  onFiles: (files: File[]) => void
  onRetry: () => void
  onDiscard: () => void
}) {
  const textarea = useRef<HTMLTextAreaElement>(null)
  const fileInput = useRef<HTMLInputElement>(null)
  const composing = useRef(false)
  const returnFocus = useRef(false)
  const canSend = !disabled && !pending && !!text.trim()
  function resize() {
    const node = textarea.current
    if (!node) return
    node.style.height = 'auto'
    node.style.height = `${Math.min(node.scrollHeight + 2, 160)}px`
  }
  useLayoutEffect(resize, [text])
  useEffect(() => {
    window.addEventListener('resize', resize)
    // El historial puede cambiar el ancho después del evento de ventana.
    // Observar solo el ancho evita reaccionar a nuestra propia altura.
    let width = -1
    let frame = 0
    const observer =
      typeof ResizeObserver === 'undefined'
        ? null
        : new ResizeObserver(([entry]) => {
            if (entry && entry.contentRect.width !== width) {
              width = entry.contentRect.width
              cancelAnimationFrame(frame)
              frame = requestAnimationFrame(resize)
            }
          })
    if (textarea.current) observer?.observe(textarea.current)
    return () => {
      window.removeEventListener('resize', resize)
      observer?.disconnect()
      cancelAnimationFrame(frame)
    }
  }, [])
  useEffect(() => {
    if (!busy && !disabled && !pending && returnFocus.current) {
      if (
        document.activeElement === document.body ||
        document.activeElement === textarea.current
      )
        textarea.current?.focus({ preventScroll: true })
      returnFocus.current = false
    }
  }, [busy, disabled, pending])
  function submit() {
    if (!canSend || composing.current) return
    returnFocus.current = document.activeElement === textarea.current
    onSend()
  }
  return (
    <form
      className="chat-composer"
      aria-label="Compositor de mensajes"
      onSubmit={(event) => {
        event.preventDefault()
        submit()
      }}
    >
      {pending && !busy && (
        <div className="retry-turn" role="status">
          <p>
            <TriangleAlert size={16} aria-hidden="true" />
            <span>
              Tu mensaje se conservó. Al reintentar, Statia comprobará primero
              si ya se guardó la respuesta.
            </span>
          </p>
          <div className="chat-actions">
            <button
              type="button"
              className="btn secondary small"
              disabled={disabled}
              onClick={onRetry}
            >
              <RotateCcw size={15} aria-hidden="true" />
              Reintentar solicitud
            </button>
            <button
              type="button"
              className="btn secondary small"
              disabled={disabled}
              onClick={onDiscard}
            >
              Escribir otra solicitud
            </button>
          </div>
        </div>
      )}
      {busy && (
        <p className="composer-status" role="status">
          <LoaderCircle size={16} className="spin" aria-hidden="true" />
          {busyLabel}
        </p>
      )}
      <div className="composer-input-row">
        <input
          ref={fileInput}
          type="file"
          multiple
          hidden
          aria-label="Archivos para adjuntar"
          accept={`${DATASET_ACCEPT},.pdf,.docx,${CONVERTIBLE}`}
          onChange={(event) => {
            const files = Array.from(event.target.files || [])
            event.target.value = ''
            if (files.length) onFiles(files)
          }}
        />
        <button
          type="button"
          className="icon-btn round"
          aria-label="Adjuntar archivos"
          title={UPLOAD_LIMITS_TITLE}
          disabled={disabled || !!pending}
          onClick={() => fileInput.current?.click()}
        >
          <Paperclip size={20} aria-hidden="true" />
        </button>
        <label className="composer-label">
          <span className="sr-only">Mensaje para Statia</span>
          <textarea
            ref={textarea}
            value={text}
            onChange={(event) => onText(event.target.value)}
            rows={1}
            maxLength={6000}
            disabled={disabled || !!pending}
            placeholder="Pregunta sobre tus datos…"
            aria-describedby="composer-hint"
            onCompositionStart={() => {
              composing.current = true
            }}
            onCompositionEnd={() => {
              composing.current = false
            }}
            onKeyDown={(event) => {
              if (
                event.key !== 'Enter' ||
                event.shiftKey ||
                event.nativeEvent.isComposing ||
                composing.current ||
                event.keyCode === 229
              )
                return
              event.preventDefault()
              submit()
            }}
          />
        </label>
        <button
          className="icon-btn round send-button"
          type="submit"
          disabled={!canSend}
          aria-label="Enviar"
          title="Enviar (Enter). Shift + Enter añade una línea"
        >
          <ArrowUp size={19} aria-hidden="true" />
        </button>
      </div>
      <span id="composer-hint" className="sr-only">
        Enter envía · Shift + Enter añade una línea
      </span>
      <details className="privacy-options">
        <summary>
          Información compartida con OpenAI
          <ChevronUp size={13} aria-hidden="true" />
        </summary>
        <p>
          Para responder y calcular, Statia envía a OpenAI tus mensajes, cada
          archivo original de esta conversación (datasets e instrumentos) junto
          con una copia preparada de cada dataset (todas sus filas, columnas y
          hojas), el texto del instrumento, el contexto de tu tesis y los
          resultados guardados. Los cálculos se hacen en un entorno temporal de
          OpenAI que se descarta tras 20 minutos sin uso. Tus originales siguen
          en el almacenamiento privado y nunca se modifican.{' '}
          <strong>
            Quita nombres, documentos de identidad y otros datos personales
            antes de adjuntar un archivo.
          </strong>
        </p>
      </details>
    </form>
  )
}
