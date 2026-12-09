import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { IngestionStatusCard } from '../components/IngestionStatus'
import { DatasetCard } from '../components/DatasetCard'
import { ProjectData } from '../components/ProjectData'
import { chatService } from '../services/chat'
import { uploadWithProgress } from '../lib/api'
import { UPLOAD_LIMITS_TEXT } from '../lib/ingestion'
import type { ProjectFile } from '../types/chat'

vi.mock('../services/chat', () => ({
  chatService: {
    ingestion: vi.fn(),
    files: vi.fn(),
    profile: vi.fn(),
    rows: vi.fn(),
    download: vi.fn(),
  },
}))
const auth = vi.hoisted(() => ({
  getSession: vi.fn(),
  refreshSession: vi.fn(),
  signOut: vi.fn(),
}))
vi.mock('../lib/supabase', () => ({ getSupabase: () => ({ auth }) }))

const file = (ingestion?: ProjectFile['metadata']['ingestion']) =>
  ({
    id: 'grande',
    original_name: 'grande.csv',
    file_type: 'csv',
    file_role: 'dataset',
    file_size: 40 * 1024 * 1024,
    metadata: { sheets: [], ...(ingestion ? { ingestion } : {}) },
  }) as ProjectFile

beforeEach(() => {
  vi.resetAllMocks()
  auth.getSession.mockResolvedValue({
    data: { session: { access_token: 'token-inicial' } },
    error: null,
  })
})
afterEach(() => vi.unstubAllGlobals())

describe('procesamiento de datasets grandes', () => {
  it('muestra el progreso, consulta el estado y avisa al terminar', async () => {
    vi.mocked(chatService.ingestion)
      .mockResolvedValueOnce({
        file_id: 'grande',
        status: 'procesando',
        progress: 0.4,
        stage: 'Perfilando columnas',
      })
      .mockResolvedValueOnce({
        file_id: 'grande',
        status: 'listo',
        progress: 1,
      })
    const settled = vi.fn()
    render(
      <IngestionStatusCard
        projectId="p"
        files={[file({ status: 'pendiente', progress: 0 })]}
        busy={false}
        onSettled={settled}
        onRetry={vi.fn()}
      />,
    )
    expect(screen.getByText(/En cola para procesar/)).toBeInTheDocument()
    expect(
      await screen.findByText(
        /Procesando · 40 % · Perfilando columnas/,
        {},
        { timeout: 3000 },
      ),
    ).toBeInTheDocument()
    await waitFor(() => expect(settled).toHaveBeenCalledOnce(), {
      timeout: 4000,
    })
    expect(chatService.ingestion).toHaveBeenCalledWith('p', 'grande')
  })

  it('ofrece reintentar solo los fallos recuperables y explica el resto', async () => {
    const retry = vi.fn()
    const { rerender } = render(
      <IngestionStatusCard
        projectId="p"
        files={[
          file({
            status: 'fallido',
            progress: 0.3,
            error: 'El procesamiento se interrumpió. Pulsa Reintentar.',
            retryable: true,
          }),
        ]}
        busy={false}
        onSettled={vi.fn()}
        onRetry={retry}
      />,
    )
    expect(screen.getByRole('alert')).toHaveTextContent(
      'El procesamiento se interrumpió',
    )
    await userEvent.click(
      screen.getByRole('button', { name: 'Reintentar procesamiento' }),
    )
    expect(retry).toHaveBeenCalledOnce()
    rerender(
      <IngestionStatusCard
        projectId="p"
        files={[
          file({
            status: 'fallido',
            progress: 0.1,
            error: 'Hay filas con un número de celdas diferente al encabezado.',
            retryable: false,
          }),
        ]}
        busy={false}
        onSettled={vi.fn()}
        onRetry={retry}
      />,
    )
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
    expect(
      screen.getByText(/Corrige el archivo y súbelo de nuevo/),
    ).toBeInTheDocument()
    expect(chatService.ingestion).not.toHaveBeenCalled()
  })

  it('las tarjetas y la vista Datos no ofrecen registros mientras se procesa', async () => {
    const processing = file({ status: 'procesando', progress: 0.55 })
    render(<DatasetCard file={processing} busy={false} onDownload={vi.fn()} />)
    expect(screen.getByText(/Procesando · 55 %/)).toBeInTheDocument()
    vi.mocked(chatService.files).mockResolvedValue([processing])
    render(<ProjectData projectId="p" />)
    expect(await screen.findByText(/40.0 MB/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'grande.csv' }))
    expect(screen.getByRole('button', { name: 'Ver datos' })).toBeDisabled()
  })

  it('el texto de límites de la carga no menciona el tope anterior de 10 MB para datos', () => {
    expect(UPLOAD_LIMITS_TEXT).toContain(
      'hasta 25 MB y 200 000 filas por tabla',
    )
    expect(UPLOAD_LIMITS_TEXT).toContain(
      'Instrumentos: PDF, DOCX o Excel hasta 10 MB',
    )
  })
})

class FakeRequest {
  static sent: FakeRequest[] = []
  status = 0
  responseText = ''
  timeout = 0
  headers: Record<string, string> = {}
  upload: { onprogress?: (event: ProgressEvent) => void } = {}
  onload?: () => void
  onerror?: () => void
  ontimeout?: () => void
  reply: { status: number; body: string }
  constructor(reply: { status: number; body: string }) {
    this.reply = reply
  }
  open() {}
  setRequestHeader(name: string, value: string) {
    this.headers[name] = value
  }
  send() {
    FakeRequest.sent.push(this)
    this.upload.onprogress?.({
      lengthComputable: true,
      loaded: 25,
      total: 100,
    } as ProgressEvent)
    this.status = this.reply.status
    this.responseText = this.reply.body
    queueMicrotask(() => this.onload?.())
  }
}

describe('subida con progreso', () => {
  it('informa el progreso, renueva la sesión ante 401 y conserva el mensaje del servidor', async () => {
    FakeRequest.sent = []
    const replies = [
      { status: 401, body: '{}' },
      {
        status: 413,
        body: '{"detail":"El archivo es demasiado grande: el máximo es de 25 MB por archivo."}',
      },
    ]
    vi.stubGlobal(
      'XMLHttpRequest',
      vi.fn(function () {
        return new FakeRequest(replies.shift()!)
      }),
    )
    auth.refreshSession.mockResolvedValue({
      data: { session: { access_token: 'token-renovado' } },
      error: null,
    })
    const progress = vi.fn()
    await expect(
      uploadWithProgress('/files', new FormData(), progress),
    ).rejects.toMatchObject({
      status: 413,
      message: expect.stringContaining('el máximo es de 25 MB'),
    })
    expect(progress).toHaveBeenCalledWith(0.25)
    expect(FakeRequest.sent.map((r) => r.headers.Authorization)).toEqual([
      'Bearer token-inicial',
      'Bearer token-renovado',
    ])
  })
})
