import { beforeEach, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { AuthContext } from '../hooks/auth-context'
import { minimumPasswordLength } from '../lib/validation'
import { AuthPage } from '../pages/AuthPage'

const auth = vi.hoisted(() => ({ signUp: vi.fn() }))
vi.mock('../lib/supabase', () => ({ getSupabase: () => ({ auth }) }))

beforeEach(() => {
  auth.signUp.mockReset()
  auth.signUp.mockResolvedValue({ data: { session: null }, error: null })
})

async function register(password: string, confirmation: string) {
  render(
    <AuthContext.Provider
      value={{ session: null, loading: false, error: null }}
    >
      <MemoryRouter>
        <AuthPage register />
      </MemoryRouter>
    </AuthContext.Provider>,
  )
  const user = userEvent.setup()
  await user.type(
    screen.getByLabelText('Correo electrónico'),
    'persona@example.org',
  )
  await user.type(
    screen.getByLabelText('Contraseña', { exact: true }),
    password,
  )
  await user.type(screen.getByLabelText('Confirmar contraseña'), confirmation)
  await user.click(screen.getByRole('button', { name: 'Crear cuenta' }))
}

it('rechaza una contraseña de un carácter menos que el mínimo', async () => {
  const short = 'a'.repeat(minimumPasswordLength - 1)
  await register(short, short)
  expect(auth.signUp).not.toHaveBeenCalled()
})

it('rechaza una confirmación diferente', async () => {
  const exact = 'a'.repeat(minimumPasswordLength)
  await register(exact, `${exact}b`)
  expect(await screen.findByRole('alert')).toHaveTextContent('no coinciden')
  expect(auth.signUp).not.toHaveBeenCalled()
})

it('envía una sola alta con la longitud mínima exacta', async () => {
  const exact = 'a'.repeat(minimumPasswordLength)
  await register(exact, exact)
  expect(await screen.findByRole('status')).toHaveTextContent(
    'Revisa tu correo',
  )
  expect(auth.signUp).toHaveBeenCalledOnce()
})
