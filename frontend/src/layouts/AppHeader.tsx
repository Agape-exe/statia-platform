import { LogOut } from 'lucide-react'
import { useAuth } from '../hooks/auth-context'
import { useLogout } from '../hooks/use-logout'
import { Alert, Brand } from '../components/ui'

export function Avatar({ email }: { email?: string }) {
  return (
    <span className="avatar" aria-hidden="true">
      {email?.[0]?.toUpperCase() || 'U'}
    </span>
  )
}

export function AppHeader() {
  const { session } = useAuth()
  const { busy, error, logout } = useLogout()
  const email = session?.user.email
  return (
    <>
      <header className="app-header">
        <Brand />
        <div className="user-menu">
          <Avatar email={email} />
          <span className="user-email">{email}</span>
          <button
            className="btn ghost small"
            title="Cerrar sesión"
            onClick={logout}
            disabled={busy}
          >
            <LogOut size={16} aria-hidden="true" />
            <span>{busy ? 'Saliendo…' : 'Cerrar sesión'}</span>
          </button>
        </div>
      </header>
      {error && (
        <div className="header-alert">
          <Alert>{error}</Alert>
        </div>
      )}
    </>
  )
}
