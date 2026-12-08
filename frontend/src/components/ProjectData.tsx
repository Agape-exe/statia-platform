import { useCallback, useEffect, useState } from 'react'
import { Database, Download, RotateCcw, Search } from 'lucide-react'
import { chatService } from '../services/chat'
import type { ProjectFile } from '../types/chat'
import { DatasetCard } from './DatasetCard'
import { DatasetPanel } from './DatasetPanel'
import { FileRow } from './FileRow'
import { Alert, EmptyState, Loading, RetryButton } from './ui'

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
  const [listError, setListError] = useState('')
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
        setListError('')
        setError('')
      })
      .catch((err: unknown) => {
        if (active)
          setListError(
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

  function reload() {
    setLoading(true)
    setRetry((n) => n + 1)
  }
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
    <section aria-label="Archivos del proyecto">
      <div className="data-toolbar">
        {files.length > 0 && (
          <label className="search-field">
            <span className="sr-only">Buscar archivo por nombre</span>
            <Search size={16} aria-hidden="true" />
            <input
              type="search"
              placeholder="Buscar archivo por nombre"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </label>
        )}
        {!listError && (
          <button className="btn ghost" disabled={!!busy} onClick={reload}>
            <RotateCcw size={16} aria-hidden="true" />
            Actualizar archivos
          </button>
        )}
      </div>
      {listError && (
        <Alert action={<RetryButton disabled={!!busy} onClick={reload} />}>
          {listError}
        </Alert>
      )}
      {error && <Alert>{error}</Alert>}
      {!files.length && !listError && (
        <EmptyState icon={<Database size={28} aria-hidden="true" />}>
          <p className="muted">
            Aún no hay archivos. Adjunta datasets o instrumentos PDF/DOCX desde
            el asistente.
          </p>
        </EmptyState>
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
          <article
            className="project-file"
            key={file.id}
            hidden={!matches(file)}
          >
            <FileRow
              file={file}
              details={`Instrumento · ${file.file_type.toUpperCase()} · ${fileSize(file.file_size)}`}
              open={opened === file.id}
              controls={`instrumento-${file.id}`}
              disabled={!!busy}
              onToggle={() => void inspect(file)}
            >
              <button
                className="btn secondary small"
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
              <button
                className="btn ghost small"
                disabled={!!busy}
                onClick={() => void download(file)}
              >
                <Download size={16} aria-hidden="true" />
                Descargar original
              </button>
            </FileRow>
            <div
              id={`instrumento-${file.id}`}
              className="file-content"
              hidden={opened !== file.id}
            >
              {opened === file.id && (
                <DatasetCard file={file} busy={!!busy} expanded />
              )}
            </div>
          </article>
        ),
      )}
    </section>
  )
}
