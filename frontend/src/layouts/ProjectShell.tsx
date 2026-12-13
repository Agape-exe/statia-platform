import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Link, NavLink, useLocation } from 'react-router-dom'
import {
  ArrowLeft,
  BookOpen,
  ChartNoAxesCombined,
  Database,
  FileChartColumn,
  LogOut,
  Menu,
  MessageSquare,
  NotebookText,
  PanelLeftClose,
  PanelLeftOpen,
  SquarePen,
  WandSparkles,
  X,
} from 'lucide-react'
import { ConversationHistory } from '../components/ConversationHistory'
import { Dialog } from '../components/Modal'
import { Alert, Brand, Notice } from '../components/ui'
import { useAuth } from '../hooks/auth-context'
import { useCompact } from '../hooks/use-compact'
import { useLogout } from '../hooks/use-logout'
import type { Conversation } from '../types/chat'
import { typeLabel, type Project } from '../types/project'
import { Avatar } from './AppHeader'

const modules = [
  { path: 'asistente', title: 'Asistente', icon: MessageSquare },
  { path: 'contexto', title: 'Contexto', icon: BookOpen },
  { path: 'datos', title: 'Datos', icon: Database },
  { path: 'corregir-dataset', title: 'Corregir dataset', icon: WandSparkles },
  { path: 'resultados', title: 'Resultados', icon: FileChartColumn },
  { path: 'notebooks', title: 'Notebooks', icon: NotebookText },
]

export type SidebarState = [collapsed: boolean, set: (value: boolean) => void]

/**
 * Marco de un proyecto: menú lateral único con módulos y conversaciones. Se puede plegar en
 * escritorio y en pantallas angostas es un desplegable.
 */
export function ProjectShell({
  project,
  title,
  text,
  actions,
  chat,
  sidebar,
  children,
}: {
  project: Project
  title?: string
  text?: string
  actions?: ReactNode
  /** Solo en el asistente: la lista de conversaciones y la creación de una nueva. */
  chat?: {
    conversations: Conversation[]
    selected: string
    loading: boolean
    busy: boolean
    titleFor: (text: string) => string
    onSelect: (id: string) => void
    onCreate: () => void
  }
  /** Conserva el menú plegado al cambiar de módulo. */
  sidebar?: SidebarState
  children: ReactNode
}) {
  const { session } = useAuth()
  const email = session?.user.email
  const logout = useLogout()
  const location = useLocation()
  const compact = useCompact()
  const ownState = useState(false)
  const [collapsed, setCollapsed] = sidebar ?? ownState
  const [drawer, setDrawer] = useState(false)
  const toggle = useRef<HTMLButtonElement>(null)
  const toggled = useRef(false)
  // El botón cambia de lugar al plegar, desplegar o cerrar el menú: el foco lo acompaña.
  useEffect(() => {
    if (toggled.current) toggle.current?.focus({ preventScroll: true })
    toggled.current = false
  }, [collapsed, drawer])

  function collapse(value: boolean) {
    toggled.current = true
    setCollapsed(value)
  }
  function closeDrawer() {
    toggled.current = true
    setDrawer(false)
  }

  const visible = modules.filter(
    (item) => item.path !== 'contexto' || project.project_type === 'thesis',
  )
  const links = (iconsOnly = false) => (
    <nav className="module-nav" aria-label="Módulos del proyecto">
      {visible.map((item) => (
        <NavLink
          key={item.path}
          to={`/proyectos/${project.id}/${item.path}`}
          aria-label={iconsOnly ? item.title : undefined}
          title={iconsOnly ? item.title : undefined}
          onClick={() => setDrawer(false)}
        >
          <item.icon size={iconsOnly ? 18 : 17} aria-hidden="true" />
          {!iconsOnly && item.title}
        </NavLink>
      ))}
    </nav>
  )
  const logoutButton = (
    <button
      className="icon-btn"
      aria-label="Cerrar sesión"
      title="Cerrar sesión"
      disabled={logout.busy}
      onClick={logout.logout}
    >
      <LogOut size={17} aria-hidden="true" />
    </button>
  )
  const area = chat ? 'conversaciones' : 'menú'
  const menu = (
    <>
      <div className="sidebar-top">
        <Brand />
        {compact ? (
          <button
            className="icon-btn"
            aria-label="Cerrar menú"
            title="Cerrar menú"
            onClick={closeDrawer}
          >
            <X size={20} aria-hidden="true" />
          </button>
        ) : (
          <button
            className="icon-btn"
            ref={toggle}
            aria-label={`Ocultar ${area}`}
            title={`Ocultar ${area}`}
            aria-expanded="true"
            onClick={() => collapse(true)}
          >
            <PanelLeftClose size={18} aria-hidden="true" />
          </button>
        )}
      </div>
      <div className="sidebar-project">
        <Link to="/dashboard">
          <ArrowLeft size={14} aria-hidden="true" />
          Todos los proyectos
        </Link>
        <strong>{project.name}</strong>
        <small>{typeLabel(project.project_type)}</small>
      </div>
      {links()}
      {chat ? (
        <div className="sidebar-chats">
          <button
            className="btn outline"
            disabled={chat.busy}
            onClick={() => {
              if (drawer) closeDrawer()
              chat.onCreate()
            }}
          >
            <SquarePen size={16} aria-hidden="true" />
            Nueva conversación
          </button>
          {!chat.loading && (
            <ConversationHistory
              conversations={chat.conversations}
              selected={chat.selected}
              busy={chat.busy}
              titleFor={chat.titleFor}
              onSelect={(id) => {
                if (drawer) closeDrawer()
                chat.onSelect(id)
              }}
            />
          )}
        </div>
      ) : (
        <div className="sidebar-space" />
      )}
      <div className="sidebar-user">
        <Avatar email={email} />
        <span>{email}</span>
        {logoutButton}
      </div>
    </>
  )

  return (
    <div className={chat ? 'project-shell chat-shell' : 'project-shell'}>
      {compact ? (
        drawer && (
          <Dialog
            className="drawer"
            aria-label="Menú del proyecto"
            dismissable
            onClose={closeDrawer}
          >
            <div className="sidebar">{menu}</div>
          </Dialog>
        )
      ) : collapsed ? (
        <aside className="sidebar rail" aria-label="Proyecto">
          <Link
            to="/"
            className="brand-icon"
            aria-label="Statia Platform, inicio"
          >
            <ChartNoAxesCombined size={18} aria-hidden="true" />
          </Link>
          <button
            className="icon-btn"
            ref={toggle}
            aria-label={`Mostrar ${area}`}
            title={`Mostrar ${area}`}
            aria-expanded="false"
            onClick={() => collapse(false)}
          >
            <PanelLeftOpen size={18} aria-hidden="true" />
          </button>
          {chat && (
            <button
              className="icon-btn accent"
              aria-label="Nueva conversación"
              title="Nueva conversación"
              disabled={chat.busy}
              onClick={chat.onCreate}
            >
              <SquarePen size={18} aria-hidden="true" />
            </button>
          )}
          {links(true)}
          <div className="sidebar-space" />
          <Link
            className="icon-btn"
            to="/dashboard"
            aria-label="Todos los proyectos"
            title="Todos los proyectos"
          >
            <ArrowLeft size={17} aria-hidden="true" />
          </Link>
          {logoutButton}
        </aside>
      ) : (
        <aside className="sidebar" aria-label="Proyecto y conversaciones">
          {menu}
        </aside>
      )}
      <div className="project-content">
        {compact ? (
          <header className="mobile-bar">
            <button
              className="icon-btn"
              ref={toggle}
              aria-label="Abrir menú"
              aria-expanded={drawer}
              onClick={() => setDrawer(true)}
            >
              <Menu size={22} aria-hidden="true" />
            </button>
            <h1>
              <span>{title ?? 'Asistente'}</span>
              <small>{project.name}</small>
            </h1>
            {actions}
          </header>
        ) : (
          chat &&
          (title || collapsed) && (
            <header className="chat-header">
              {title && <h1>{title}</h1>}
              {actions}
              {collapsed && <span>{project.name}</span>}
            </header>
          )
        )}
        <main className={chat ? 'chat-main' : 'module-main'}>
          {logout.error && <Alert>{logout.error}</Alert>}
          {location.state?.created && (
            <Notice tone="success">Proyecto creado correctamente.</Notice>
          )}
          {!chat && (!compact || text) && (
            <div className="module-heading">
              {!compact && <h1>{title}</h1>}
              {text && <p className="muted">{text}</p>}
            </div>
          )}
          {children}
        </main>
      </div>
    </div>
  )
}
