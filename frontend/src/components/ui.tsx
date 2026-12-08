import {
  ChartNoAxesCombined,
  CircleAlert,
  CircleCheck,
  Info,
  LoaderCircle,
  RotateCcw,
  TriangleAlert,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import type { ReactNode } from 'react'

export function Brand({ large = false }: { large?: boolean }) {
  return (
    <Link
      to="/"
      className={large ? 'brand large' : 'brand'}
      aria-label="Statia Platform, inicio"
    >
      <span className="brand-icon">
        <ChartNoAxesCombined size={large ? 22 : 18} aria-hidden="true" />
      </span>
      statia<span className="brand-sub">PLATFORM</span>
    </Link>
  )
}

export function Loading() {
  return (
    <div className="loading" role="status">
      <LoaderCircle className="spin" size={20} aria-hidden="true" /> Cargando…
    </div>
  )
}

/** Mensaje de error con su acción al lado. */
export function Alert({
  children,
  action,
}: {
  children: ReactNode
  action?: ReactNode
}) {
  return (
    <div className="alert" role="alert">
      <CircleAlert size={17} aria-hidden="true" />
      <div>{children}</div>
      {action}
    </div>
  )
}

const noticeIcon = { info: Info, success: CircleCheck, warning: TriangleAlert }

export function Notice({
  children,
  tone = 'info',
  role = 'status',
}: {
  children: ReactNode
  tone?: keyof typeof noticeIcon
  role?: 'status' | 'note'
}) {
  const Icon = noticeIcon[tone]
  return (
    <div className={`notice ${tone}`} role={role}>
      <Icon size={17} aria-hidden="true" />
      <div>{children}</div>
    </div>
  )
}

export function RetryButton({
  children = 'Reintentar',
  disabled,
  onClick,
}: {
  children?: ReactNode
  disabled?: boolean
  onClick: () => void
}) {
  return (
    <button
      type="button"
      className="btn secondary small"
      disabled={disabled}
      onClick={onClick}
    >
      <RotateCcw size={15} aria-hidden="true" />
      {children}
    </button>
  )
}

/** Caja de las pantallas que todavía no tienen contenido. */
export function EmptyState({
  icon,
  title,
  children,
}: {
  icon?: ReactNode
  title?: string
  children?: ReactNode
}) {
  return (
    <div className="empty-state">
      {icon && <span className="empty-icon">{icon}</span>}
      {title && <h2>{title}</h2>}
      {children}
    </div>
  )
}
