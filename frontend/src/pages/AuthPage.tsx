import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { ArrowUpRight } from 'lucide-react'
import { getSupabase } from '../lib/supabase'
import { errorMessage } from '../lib/errors'
import { minimumPasswordLength, validateAuth } from '../lib/validation'
import { Alert, Brand, Notice } from '../components/ui'

export function AuthPage({ register = false }: { register?: boolean }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  async function submit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    setMessage('')
    const validation = validateAuth(
      email,
      password,
      register ? confirmation : undefined,
    )
    if (validation) {
      setError(validation)
      return
    }
    setBusy(true)
    try {
      if (register) {
        const { data, error } = await getSupabase().auth.signUp({
          email: email.trim(),
          password,
          options: { emailRedirectTo: `${window.location.origin}/dashboard` },
        })
        if (error) throw error
        if (!data.session) {
          setMessage(
            'Revisa tu correo para confirmar la cuenta. Si ya tienes una cuenta, inicia sesión.',
          )
          setPassword('')
          setConfirmation('')
        }
      } else {
        const { error } = await getSupabase().auth.signInWithPassword({
          email: email.trim(),
          password,
        })
        if (error) throw error
      }
    } catch (error) {
      setError(errorMessage(error))
    } finally {
      setBusy(false)
    }
  }
  return (
    <main className="auth-shell">
      <Brand large />
      <section className="auth-card">
        <h1>{register ? 'Crea tu cuenta' : 'Continúa tu investigación'}</h1>
        <p className="muted">
          {register
            ? 'Empieza a organizar tus proyectos en un solo lugar.'
            : 'Ingresa a tu espacio de trabajo.'}
        </p>
        <form onSubmit={submit} noValidate>
          {error && <Alert>{error}</Alert>}
          {message && <Notice>{message}</Notice>}
          <label>
            Correo electrónico
            <input
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="tu@universidad.edu"
            />
          </label>
          <div className="field">
            <label htmlFor="password">Contraseña</label>
            {register && (
              <small id="password-hint" className="muted">
                Mínimo {minimumPasswordLength} caracteres. Utiliza una
                contraseña segura.
              </small>
            )}
            <input
              id="password"
              type="password"
              autoComplete={register ? 'new-password' : 'current-password'}
              aria-describedby={register ? 'password-hint' : undefined}
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>
          {register && (
            <label>
              Confirmar contraseña
              <input
                type="password"
                autoComplete="new-password"
                required
                aria-invalid={
                  error !== null && confirmation !== password ? true : undefined
                }
                value={confirmation}
                onChange={(e) => setConfirmation(e.target.value)}
              />
            </label>
          )}
          <button className="btn primary large" disabled={busy}>
            {busy
              ? 'Procesando…'
              : register
                ? 'Crear cuenta'
                : 'Iniciar sesión'}
            <ArrowUpRight size={16} aria-hidden="true" />
          </button>
        </form>
        <p className="auth-switch">
          {register ? '¿Ya tienes una cuenta?' : '¿Es tu primera vez aquí?'}{' '}
          <Link to={register ? '/login' : '/registro'}>
            {register ? 'Inicia sesión' : 'Crea una cuenta'}
          </Link>
        </p>
      </section>
      <small className="muted">Tu investigación, en tu propio espacio.</small>
    </main>
  )
}
