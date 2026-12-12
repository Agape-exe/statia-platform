import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import type { Session } from '@supabase/supabase-js'
import { AuthContext } from '../hooks/auth-context'
import { Dashboard } from '../pages/Dashboard'
import type { Project } from '../types/project'

const db = vi.hoisted(() => ({ list: vi.fn(), remove: vi.fn() }))
vi.mock('../lib/supabase', () => ({
  getSupabase: () => ({
    auth: {
      getSession: async () => ({
        data: { session: { access_token: 'token' } },
        error: null,
      }),
    },
    from: () => ({
      select: () => ({ eq: () => ({ order: db.list }) }),
      delete: () => ({
        eq: () => ({ eq: () => ({ select: () => ({ single: db.remove }) }) }),
      }),
    }),
  }),
}))

const session = { user: { id: 'user-a', email: 'ana@example.org' } } as Session
const project: Project = {
  id: 'project-a',
  user_id: 'user-a',
  name: 'Mi investigación',
  description: null,
  project_type: 'general',
  created_at: '2026-11-15T12:00:00Z',
  updated_at: '2026-11-15T12:00:00Z',
}
const fetcher = vi.fn()

beforeEach(() => {
  vi.resetAllMocks()
  db.list.mockResolvedValue({ data: [project], error: null })
  db.remove.mockResolvedValue({ data: { id: project.id }, error: null })
  vi.stubGlobal('fetch', fetcher)
})
afterEach(() => vi.unstubAllGlobals())

async function confirmDeletion() {
  render(
    <AuthContext.Provider value={{ session, loading: false, error: null }}>
      <MemoryRouter>
        <Dashboard />
      </MemoryRouter>
    </AuthContext.Provider>,
  )
  const user = userEvent.setup()
  await user.click(
    await screen.findByRole('button', { name: `Eliminar ${project.name}` }),
  )
  await user.click(screen.getByRole('button', { name: 'Eliminar proyecto' }))
  return user
}

describe('eliminar un proyecto', () => {
  it('borra los archivos antes que la fila', async () => {
    fetcher.mockResolvedValue(new Response(null, { status: 204 }))
    await confirmDeletion()
    expect(
      await screen.findByText('Proyecto eliminado correctamente.'),
    ).toBeInTheDocument()
    const [url, init] = fetcher.mock.calls[0]
    expect(url).toMatch(/\/projects\/project-a\/files$/)
    expect(init.method).toBe('DELETE')
    expect(fetcher.mock.invocationCallOrder[0]).toBeLessThan(
      db.remove.mock.invocationCallOrder[0],
    )
  })

  it('conserva el proyecto si quedan archivos y permite reintentar', async () => {
    fetcher
      .mockResolvedValueOnce(
        new Response('{"detail":"El proyecto se conserva."}', { status: 502 }),
      )
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
    const user = await confirmDeletion()
    expect(
      await screen.findByText('El proyecto se conserva.'),
    ).toBeInTheDocument()
    expect(db.remove).not.toHaveBeenCalled()
    expect(
      screen.getByRole('heading', { name: project.name }),
    ).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Eliminar proyecto' }))
    expect(
      await screen.findByText('Proyecto eliminado correctamente.'),
    ).toBeInTheDocument()
    expect(db.remove).toHaveBeenCalledOnce()
  })
})
