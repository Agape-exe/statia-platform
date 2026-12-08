import { Fragment, useEffect, useState } from 'react'
import { Download } from 'lucide-react'
import { chatService } from '../services/chat'
import type { ChatAnalysis, Message, ChatTable } from '../types/chat'
import {
  csvText,
  fileName,
  formatCell,
  saveBlob,
  shortTable,
  splitResults,
} from '../lib/chat-analysis'
import { ChatMarkdown } from './ChatMarkdown'
import { Alert } from './ui'

const ROWS = 15
/** Resultados visibles en las respuestas guardadas sin marcadores; el resto se despliega. */
const VISIBLE = 3

export function ResultTable({ table }: { table: ChatTable }) {
  const [all, setAll] = useState(false)
  const short = shortTable(table)
  const rows = all ? short.filas : short.filas.slice(0, ROWS)
  return (
    <div className="chat-result">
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
              {short.columnas.map((column) => (
                <th scope="col" key={column}>
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, index) => (
              <tr key={index}>
                {row.map((value, position) => (
                  <td key={position}>
                    {formatCell(
                      value,
                      row[0] === 'p' ? 'p' : short.columnas[position],
                    )}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {rows.length < short.filas.length && (
        <button
          type="button"
          className="text-button result-download"
          onClick={() => setAll(true)}
        >
          Ver las {short.filas.length} filas
        </button>
      )}
      <button
        type="button"
        className="text-button result-download"
        aria-label={`Descargar CSV de ${table.titulo}`}
        onClick={() =>
          saveBlob(
            new Blob([csvText(table)], { type: 'text/csv;charset=utf-8' }),
            fileName(table.titulo, 'csv'),
          )
        }
      >
        <Download size={12} aria-hidden="true" /> CSV
      </button>
    </div>
  )
}

export function ResultChart({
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
    // El gráfico guardado no cambia: se carga una sola vez por mensaje.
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
          className="text-button result-download"
          aria-label={`Descargar PNG de ${title}`}
          onClick={() => saveBlob(image.blob, fileName(title, 'png'))}
        >
          <Download size={12} aria-hidden="true" /> PNG
        </button>
      )}
    </figure>
  )
}

const numbered = (title: string, values?: string[]) =>
  values?.length
    ? `${title}\n\n${values.map((value, i) => `${i + 1}. ${value}`).join('\n')}`
    : ''

/** Respuesta de Statia: texto con las tablas y los gráficos guardados en su lugar. */
export function ChatAnswer({
  projectId,
  conversationId,
  message,
  text,
}: {
  projectId: string
  conversationId: string
  message: Message
  text: string
}) {
  const analyses = message.analyses ?? []
  const chart = (analysis: ChatAnalysis, position: number) => (
    <ResultChart
      title={analysis.manifest.graficos[position - 1].titulo}
      load={() =>
        chatService.chart(projectId, conversationId, analysis.id, position)
      }
    />
  )
  if (message.metadata.inline_results)
    return splitResults(text).map((part, index) => {
      if (part.kind === 'text')
        return <ChatMarkdown key={index}>{part.value}</ChatMarkdown>
      const analysis = analyses[part.analysis - 1]
      if (part.kind === 'tabla') {
        const table = analysis?.manifest.tablas[part.position - 1]
        return table && <ResultTable key={index} table={table} />
      }
      return (
        analysis?.manifest.graficos[part.position - 1] && (
          <Fragment key={index}>{chart(analysis, part.position)}</Fragment>
        )
      )
    })
  // Respuestas anteriores: los resultados y las listas se guardaban aparte del texto.
  const results = analyses.flatMap((analysis) => [
    ...analysis.manifest.tablas.map((table, i) => (
      <ResultTable key={`${analysis.id}-t${i}`} table={table} />
    )),
    ...analysis.manifest.graficos.map((_, i) => (
      <Fragment key={`${analysis.id}-g${i}`}>{chart(analysis, i + 1)}</Fragment>
    )),
  ])
  const closing = [
    numbered('Esto no se pudo hacer:', message.metadata.failures),
    numbered('También te recomiendo:', message.metadata.recommendations),
  ].filter(Boolean)
  return (
    <>
      <ChatMarkdown>{text}</ChatMarkdown>
      {results.slice(0, VISIBLE)}
      {results.length > VISIBLE && (
        <details className="chat-more-results">
          <summary>Ver más tablas y gráficos</summary>
          {results.slice(VISIBLE)}
        </details>
      )}
      {closing.map((value) => (
        <ChatMarkdown key={value}>{value}</ChatMarkdown>
      ))}
    </>
  )
}
