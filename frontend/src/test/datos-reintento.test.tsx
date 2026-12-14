import { expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { ProjectData } from '../components/ProjectData'
import { chatService } from '../services/chat'

vi.mock('../services/chat', () => ({ chatService: { files: vi.fn() } }))

it('informa el fallo del listado y lo recupera al reintentar', async () => {
  vi.mocked(chatService.files)
    .mockRejectedValueOnce(new Error('No se pudieron cargar los archivos.'))
    .mockResolvedValue([])
  render(
    <MemoryRouter>
      <ProjectData projectId="proyecto-sintetico" />
    </MemoryRouter>,
  )
  expect(await screen.findByRole('alert')).toHaveTextContent(
    'No se pudieron cargar los archivos.',
  )
  await userEvent
    .setup()
    .click(screen.getByRole('button', { name: 'Reintentar' }))
  expect(await screen.findByText(/Aún no hay archivos/)).toBeInTheDocument()
  expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  expect(chatService.files).toHaveBeenCalledTimes(2)
})
