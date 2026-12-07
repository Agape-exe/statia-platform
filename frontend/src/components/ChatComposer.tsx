import { useEffect, useLayoutEffect, useRef } from 'react'
import { LoaderCircle, Paperclip, Send } from 'lucide-react'
import type { Turn } from '../types/chat'
import { providerName } from '../lib/assistant-provider'
import type { AssistantProviderId } from '../types/chat'
import { UPLOAD_LIMITS_TEXT, UPLOAD_LIMITS_TITLE } from '../lib/ingestion'

export function ChatComposer({
  text,
  disabled,
  busy,
  busyLabel,
  pending,
  samples,
  instrumentText,
  provider,
  retryConflict,
  onText,
  onSend,
  onFiles,
  onRetry,
  onDiscard,
  onSamples,
  onInstrumentText,
}: {
  text: string
  disabled: boolean
  busy: boolean
  busyLabel: string
  pending: Turn | null
  samples: boolean
  instrumentText: boolean
  provider: AssistantProviderId
  retryConflict: boolean
  onText: (value: string) => void
  onSend: () => void
  onFiles: (files: File[]) => void
  onRetry: () => void
  onDiscard: () => void
  onSamples: (value: boolean) => void
  onInstrumentText: (value: boolean) => void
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
          {retryConflict
            ? 'El reintento está en conflicto con el estado o la configuración del proveedor. Conserva la solicitud original o elige escribir una nueva; se usará otra clave de solicitud.'
            : 'Puedes recuperar esta solicitud. Al reintentar, Statia comprobará primero si ya se guardó la respuesta.'}
          <div className="chat-actions">
            <button
              type="button"
              className="btn secondary"
              disabled={disabled}
              onClick={onRetry}
            >
              Reintentar solicitud
            </button>
            <button
              type="button"
              className="btn secondary"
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
          accept=".csv,.xlsx,.json,.pdf,.docx,.doc"
          onChange={(event) => {
            const files = Array.from(event.target.files || [])
            event.target.value = ''
            if (files.length) onFiles(files)
          }}
        />
        <button
          type="button"
          className="icon-btn attachment-button"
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
          className="btn primary send-button"
          type="submit"
          disabled={!canSend}
          aria-label="Enviar"
          title="Enviar mensaje"
        >
          <Send size={19} aria-hidden="true" />
          <span>Enviar</span>
        </button>
      </div>
      <div className="composer-footer">
        <details className="privacy-options">
          <summary>Información compartida con {providerName(provider)}</summary>
          <div className="privacy-content">
            <p>
              Se envían mensajes y resúmenes de columnas: tipo deducido con su
              evidencia (número de valores distintos y rango) y repeticiones de
              identificadores, sin sus valores. Al adjuntar un dataset se envía
              además un resumen descriptivo agregado de cada columna: rango,
              media, mediana y cuartiles, asimetría, posibles atípicos,
              ausencias, duplicados y, en columnas con pocas categorías, los
              niveles más frecuentes con sus conteos; nunca valores de columnas
              identificadoras o sensibles. En libros de Excel con varias hojas
              se envía su estructura: papel de cada hoja y, entre hojas, conteos
              y porcentajes de coincidencia de columnas clave, sin los valores
              de las claves ni el texto de las hojas auxiliares. Al terminar
              cada ejecución, para redactar la explicación de los resultados, y
              al consultarlos después, se envían las tablas agregadas (de las
              tablas con muchas categorías, solo las 10 más frecuentes que se
              repiten, el total de categorías y el porcentaje del resto), la
              muestra y las exclusiones, los supuestos y advertencias del motor
              y descriptores de la forma de los gráficos (rangos, conteos por
              tramo, tendencia y atípicos), nunca filas ni imágenes. En tablas
              muy anchas, si el resumen supera el límite de contexto se envía
              menos detalle por columna o solo parte de las columnas
              (priorizando las que nombras) y se indica la omisión; el perfil
              completo sigue en Datos. Evita información personal o secretos.
              Los archivos completos permanecen en el almacenamiento privado.
              Los mensajes anteriores siguen formando parte del historial.
            </p>
            <label className="checkbox-label">
              <input
                type="checkbox"
                checked={samples}
                disabled={disabled || !!pending}
                onChange={(event) => onSamples(event.target.checked)}
              />
              Compartir muestras pequeñas sin identificadores detectados
            </label>
            <label className="checkbox-label">
              <input
                type="checkbox"
                checked={instrumentText}
                disabled={disabled || !!pending}
                onChange={(event) => onInstrumentText(event.target.checked)}
              />
              Compartir extractos de instrumentos PDF y DOCX
            </label>
            <small>
              La detección de datos sensibles es parcial. Revisa tus archivos
              antes de habilitar estas opciones.
            </small>
          </div>
        </details>
        <span id="composer-hint">
          Enter envía · Shift + Enter añade una línea
        </span>
      </div>
      <span className="attachment-hint">{UPLOAD_LIMITS_TEXT}</span>
    </form>
  )
}
