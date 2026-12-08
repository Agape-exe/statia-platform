import { Navigate, Outlet } from 'react-router-dom'
import { useAuth } from '../hooks/auth-context'
import { Alert, Loading, RetryButton } from './ui'
export function PrivateRoute() {
  const { session, loading, error } = useAuth()
  if (loading) return <Loading />
  if (error)
    return (
      <main className="dashboard">
        <Alert
          action={<RetryButton onClick={() => window.location.reload()} />}
        >
          {error}
        </Alert>
      </main>
    )
  return session ? (
    <Outlet key={session.user.id} />
  ) : (
    <Navigate to="/login" replace />
  )
}
export function PublicRoute() {
  const { session, loading, error } = useAuth()
  if (loading) return <Loading />
  return session ? (
    <Navigate to="/dashboard" replace />
  ) : (
    <>
      {error && <Alert>{error}</Alert>}
      <Outlet />
    </>
  )
}
