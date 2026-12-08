import { useEffect, useState } from 'react'
import { Download } from 'lucide-react'
import { chatService } from '../services/chat'
import type { ChatAnalysis, ChatTable } from '../types/chat'
import { csvText, fileName, saveBlob } from '../lib/chat-analysis'
import { formatResult } from '../lib/analysis-format'
import { Alert } from './ui'

function ResultTable({ table }: { table: ChatTable }) {
  return (
    <>
      <div
        className="statistical-table"
        tabIndex={0}
        role="region"
        aria-label={table.titulo}
      >
        <table>
          <caption>{table.titulo}</caption>
          <thead>
            <tr>
              {table.columnas.map((column) => (
                <th scope="col" key={column}>
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {table.filas.map((row, index) => (
              <tr key={index}>
                {row.map((value, position) => (
                  <td key={position}>
                    {value === null
                      ? '—'
                      : formatResult(
                          value,
                          row[0] === 'p' ? 'p' : table.columnas[position],
                        )}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <button
        type="button"
        className="text-button"
        aria-label={`Descargar CSV de ${table.titulo}`}
        onClick={() =>
          saveBlob(
            new Blob([csvText(table)], { type: 'text/csv;charset=utf-8' }),
            fileName(table.titulo, 'csv'),
          )
        }
      >
        <Download size={14} aria-hidden="true" /> Descargar CSV
      </button>
    </>
  )
}

function ResultChart({
  title,
  load,
}: {
  title: string
  load: () => Promise<Blob>
}) {
  const [image, setImage] = useState<{ blob: Blob; url: string } | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    let url = ''
    load()
      .then((blob) => {
        if (!active) return
        url = URL.createObjectURL(blob)
        setImage({ blob, url })
      })
      .catch((caught) => {
        if (active)
          setError(
            caught instanceof Error ? caught.message : 'Gráfico no disponible.',
          )
      })
    return () => {
      active = false
      if (url) URL.revokeObjectURL(url)
    }
    // El gráfico guardado no cambia: se carga una sola vez por tarjeta.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  return (
    <figure className="statistical-chart">
      {error ? (
        <Alert>{error}</Alert>
      ) : image ? (
        <img src={image.url} alt={`Gráfico: ${title}`} />
      ) : (
        <p role="status">Cargando gráfico…</p>
      )}
      <figcaption>{title}</figcaption>
      {image && (
        <button
          type="button"
          className="text-button"
          aria-label={`Descargar PNG de ${title}`}
          onClick={() => saveBlob(image.blob, fileName(title, 'png'))}
        >
          <Download size={14} aria-hidden="true" /> Descargar PNG
        </button>
      )}
    </figure>
  )
}

/** Análisis ejecutado: tablas, gráficos, casos y método tal como se guardaron. */
export function ChatAnalysisCard({
  projectId,
  conversationId,
  analysis,
}: {
  projectId: string
  conversationId: string
  analysis: ChatAnalysis
}) {
  const { manifest } = analysis
  const sources = manifest.datos.map(
    (item) => item.archivo + (item.hoja ? ` / ${item.hoja}` : ''),
  )
  return (
    <article
      className="proposal-card chat-analysis"
      aria-label={`Análisis: ${analysis.title}`}
    >
      <span className="eyebrow">ANÁLISIS EJECUTADO</span>
      <h3>{analysis.title}</h3>
      <p>
        <strong>Casos:</strong> {manifest.n_usado} usados y{' '}
        {manifest.n_excluido} excluidos
        {!!manifest.exclusiones.length &&
          ` (${manifest.exclusiones.join('; ')})`}
        {!!manifest.filtros.length && (
          <>
            . <strong>Filtros:</strong> {manifest.filtros.join('; ')}
          </>
        )}
      </p>
      {manifest.tablas.map((table, index) => (
        <ResultTable key={index} table={table} />
      ))}
      {!!manifest.graficos.length && (
        <div className="statistical-charts">
          {manifest.graficos.map((chart, index) => (
            <ResultChart
              key={index}
              title={chart.titulo}
              load={() =>
                chatService.chart(
                  projectId,
                  conversationId,
                  analysis.id,
                  index + 1,
                )
              }
            />
          ))}
        </div>
      )}
      <details>
        <summary>Método y limitaciones</summary>
        <p>{manifest.metodo}</p>
        <p>
          <strong>Datos:</strong> {[...new Set(sources)].join('; ')}.{' '}
          <strong>Variables:</strong> {manifest.variables.join(', ')}
        </p>
        {!!manifest.limitaciones.length && (
          <ul>
            {manifest.limitaciones.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        )}
      </details>
      {analysis.code && (
        <details>
          <summary>Código de Python</summary>
          <pre tabIndex={0}>
            <code>{analysis.code}</code>
          </pre>
        </details>
      )}
    </article>
  )
}
