import { useEffect, useState } from 'react'
import { ChevronLeft, ChevronRight } from 'lucide-react'
import { chatService } from '../services/chat'
import { omittedColumns } from '../lib/exploration-format'
import type { DataPage, ProjectFile } from '../types/chat'
import { Alert, Loading, RetryButton } from './ui'

export function DatasetRows({
  projectId,
  file,
  sheet,
}: {
  projectId: string
  file: ProjectFile
  sheet?: string
}) {
  const [offset, setOffset] = useState(0)
  const [page, setPage] = useState<DataPage | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)
  useEffect(() => {
    let active = true
    const query =
      file.file_type === 'xlsx'
        ? chatService.rows(projectId, file.id, offset, sheet)
        : chatService.rows(projectId, file.id, offset)
    query
      .then((result) => {
        if (active) setPage(result)
      })
      .catch((err: unknown) => {
        if (active)
          setError(
            err instanceof Error
              ? err.message
              : 'No se pudieron consultar los registros.',
          )
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [projectId, file.id, file.file_type, offset, retry, sheet])
  function goTo(next: number) {
    setLoading(true)
    setError('')
    setOffset(next)
  }
  function reload() {
    setLoading(true)
    setError('')
    setRetry((n) => n + 1)
  }
  const unsaved = new Set(
    page?.unsaved_formulas?.map(([row, column]) => `${row}:${column}`),
  )
  return (
    <section
      className="original-rows"
      aria-label={`Datos originales de ${file.original_name}`}
    >
      <p className="muted">
        Registros originales; vacíos y ausentes se conservan. Esta vista no
        comparte registros con la IA.
      </p>
      {error && (
        <Alert
          action={
            <RetryButton onClick={reload}>Reintentar consulta</RetryButton>
          }
        >
          {error}
        </Alert>
      )}
      {loading ? (
        <Loading />
      ) : (
        !error &&
        page && (
          <>
            <p role="status">
              {file.file_type === 'xlsx' && page.sheet
                ? `Hoja: ${page.sheet}. `
                : ''}
              {page.rows.length
                ? `Filas ${page.offset + 1}–${page.offset + page.rows.length} de ${page.total_rows}`
                : `No hay registros en esta página. Total: ${page.total_rows}`}
              . {page.columns.length} columnas.
            </p>
            {!!page.omitted_columns && (
              <p className="muted">{omittedColumns(page.omitted_columns)}</p>
            )}
            {file.file_type === 'xlsx' && (
              <p className="muted">
                Las fórmulas muestran el valor guardado en el Excel, sin
                recalcularlo; las fechas se presentan en formato ISO.
              </p>
            )}
            <div
              className="table-scroll grid"
              role="region"
              aria-label="Tabla de registros originales"
              tabIndex={0}
            >
              <table className="grid-table">
                <caption className="sr-only">
                  {file.original_name} · Registros originales
                </caption>
                <thead>
                  <tr>
                    <th scope="col">Fila</th>
                    {page.columns.map((column, i) => (
                      <th scope="col" key={i}>
                        {column}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {page.rows.map((row, index) => (
                    <tr key={page.offset + index}>
                      <th scope="row">{page.offset + index + 1}</th>
                      {row.map((value, i) => (
                        <td className="original-cell" key={i}>
                          {unsaved.has(`${index}:${i}`) ? (
                            <span className="muted">
                              Fórmula sin valor guardado
                            </span>
                          ) : value === null ? (
                            <span className="muted">Ausente</span>
                          ) : value === '' ? (
                            <span className="muted">Vacío</span>
                          ) : (
                            value
                          )}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )
      )}
      <div className="pagination">
        <button
          className="btn secondary small"
          disabled={loading || offset === 0}
          onClick={() => goTo(Math.max(0, offset - 50))}
        >
          <ChevronLeft size={16} aria-hidden="true" />
          Página anterior
        </button>
        <button
          className="btn secondary small"
          disabled={loading || !!error || !page?.has_more}
          onClick={() => goTo(offset + 50)}
        >
          Página siguiente
          <ChevronRight size={16} aria-hidden="true" />
        </button>
      </div>
    </section>
  )
}
