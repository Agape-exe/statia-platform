import { useLayoutEffect, useRef, type ReactNode } from 'react'
import { X } from 'lucide-react'

/** Diálogo nativo: atrapa el foco, se cierra con Escape y devuelve el foco al cerrar. */
export function Dialog({
  className,
  children,
  onClose,
  busy = false,
  dismissable = false,
  ...labels
}: {
  className: string
  children: ReactNode
  onClose: () => void
  busy?: boolean
  /** También se cierra al pulsar fuera. */
  dismissable?: boolean
  'aria-label'?: string
  'aria-labelledby'?: string
}) {
  const ref = useRef<HTMLDialogElement>(null)
  // De disposición: al desmontar, el diálogo se cierra aún en la página y el foco vuelve.
  useLayoutEffect(() => {
    const dialog = ref.current!
    dialog.showModal()
    return () => dialog.close()
  }, [])
  return (
    <dialog
      ref={ref}
      className={className}
      {...labels}
      onCancel={(e) => {
        e.preventDefault()
        if (!busy) onClose()
      }}
      onClick={(e) => {
        if (dismissable && !busy && e.target === e.currentTarget) onClose()
      }}
    >
      {children}
    </dialog>
  )
}

export function Modal({
  title,
  children,
  onClose,
  busy = false,
  className = '',
}: {
  title: string
  children: ReactNode
  onClose: () => void
  busy?: boolean
  className?: string
}) {
  return (
    <Dialog
      className={`modal ${className}`}
      aria-labelledby="modal-title"
      busy={busy}
      onClose={onClose}
    >
      <header>
        <h2 id="modal-title">{title}</h2>
        <button
          className="icon-btn"
          aria-label="Cerrar"
          disabled={busy}
          onClick={onClose}
        >
          <X size={18} aria-hidden="true" />
        </button>
      </header>
      <div className="modal-body">{children}</div>
    </Dialog>
  )
}
