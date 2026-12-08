import { useCallback, useEffect, useState } from 'react'
import { chatService } from '../services/chat'
import type { ProjectFile } from '../types/chat'
import { DatasetCard } from './DatasetCard'
import { DatasetPanel } from './DatasetPanel'
import { Alert, Loading } from './ui'

function fileSize(bytes: number) {
  return bytes >= 1024 * 1024
    ? `${(bytes / 1024 / 1024).toFixed(1)} MB`
    : `${(bytes / 1024).toFixed(1)} KB`
}

/** Sin tildes ni mayúsculas; también iguala nombres Unicode compuestos y descompuestos. */
const searchable = (text: string) =>
  text.normalize('NFD').replace(/\p{M}/gu, '').toLocaleLowerCase('es')

export function ProjectData({ projectId }: { projectId: string }) {
  const [files, setFiles] = useState<ProjectFile[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)
  const [search, setSearch] = useState('')
  const [busy, setBusy] = useState<string | null>(null)
  const [opened, setOpened] = useState<string | null>(null)
  const [loaded, setLoaded] = useState<Set<string>>(new Set())
  useEffect(() => {
    let active = true
    chatService
      .files(projectId)
      .then((items) => {
        if (!active) return
        setFiles([...new Map(items.map((file) => [file.id, file])).values()])
        setLoaded(new Set())
        setOpened(null)
        setError('')
      })
      .catch((err: unknown) => {
        if (active)
          setError(
            err instanceof Error
              ? err.message
              : 'No se pudieron cargar los archivos.',
          )
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [projectId, retry])

  // Un dataset recién procesado ya tiene filas y columnas que resumir.
  const refreshSummaries = useCallback(() => {
    chatService
      .files(projectId)
      .then((items) => {
        const summaries = new Map(items.map((file) => [file.id, file.summary]))
        setFiles((current) =>
          current.map((file) => ({
            ...file,
            summary: summaries.get(file.id) ?? file.summary,
          })),
        )
      })
      .catch(() => undefined) // El resumen es opcional: «Actualizar archivos» lo recupera.
  }, [projectId])

  async function inspect(file: ProjectFile) {
    if (opened === file.id) {
      setOpened(null)
      return
    }
    if (loaded.has(file.id)) {
      setOpened(file.id)
      return
    }
    setBusy(file.id)
    setError('')
    try {
      const metadata = await chatService.profile(projectId, file.id)
      setFiles((items) =>
        items.map((item) =>
          item.id === file.id ? { ...item, metadata } : item,
        ),
      )
      setLoaded((ids) => new Set([...ids, file.id]))
      setOpened(file.id)
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'No se pudo consultar el perfil.',
      )
    } finally {
      setBusy(null)
    }
  }
  async function download(file: ProjectFile) {
    setBusy(file.id)
    setError('')
    try {
      await chatService.download(projectId, file)
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'No se pudo descargar el original.',
      )
    } finally {
      setBusy(null)
    }
  }
  if (loading) return <Loading />
  const query = searchable(search.trim())
  const matches = (file: ProjectFile) =>
    searchable(file.original_name).includes(query)
  return (
    <section aria-label="Archivos del proyecto" className="project-data">
      {error && <Alert>{error}</Alert>}
      <button
        className="btn secondary"
        disabled={!!busy}
        onClick={() => {
          setLoading(true)
          setRetry((n) => n + 1)
        }}
      >
        Actualizar archivos
      </button>
      {!files.length && !error && (
        <p>
          Aún no hay archivos. Adjunta datasets o instrumentos PDF/DOCX desde el
          asistente.
        </p>
      )}
      {files.length > 0 && (
        <label className="file-search">
          Buscar archivo por nombre
          <input
            type="search"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </label>
      )}
      {files.length > 0 && !files.some(matches) && (
        <p role="status">Ningún archivo coincide.</p>
      )}
      {files.map((file) =>
        file.file_role === 'dataset' ? (
          <DatasetPanel
            key={file.id}
            projectId={projectId}
            file={file}
            details={`Dataset · ${file.file_type.toUpperCase()} · ${fileSize(file.file_size)}`}
            hidden={!matches(file)}
            onReady={refreshSummaries}
          />
        ) : (
          <article className="flow-card" key={file.id} hidden={!matches(file)}>
            <h2>{file.original_name}</h2>
            <p>
              Instrumento · {file.file_type.toUpperCase()} ·{' '}
              {fileSize(file.file_size)}
            </p>
            <div className="chat-actions">
              <button
                className="btn secondary"
                disabled={!!busy}
                aria-expanded={opened === file.id}
                onClick={() => void inspect(file)}
              >
                {busy === file.id
                  ? 'Cargando…'
                  : opened === file.id
                    ? 'Ocultar metadatos y perfil'
                    : 'Consultar metadatos y perfil'}
              </button>
              {opened !== file.id && (
                <button
                  className="btn secondary"
                  disabled={!!busy}
                  onClick={() => void download(file)}
                >
                  Descargar original
                </button>
              )}
            </div>
            {opened === file.id && (
              <DatasetCard
                file={file}
                busy={!!busy}
                expanded
                onDownload={() => void download(file)}
              />
            )}
          </article>
        ),
      )}
    </section>
  )
}
