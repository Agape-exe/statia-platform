import { viewTraceText } from '../lib/workbook'
import { useEffect, useState } from 'react'
import { analysisService } from '../services/analysis'
import type {
  AnalysisArtifact,
  AnalysisRun,
  ComponentResult,
  ResultTable,
} from '../types/analysis'
import { formatResult } from '../lib/analysis-format'
import { Alert } from './ui'
import { Modal } from './Modal'
import { ResponseMeaning } from './ResponseMeaning'

/** Tabla del motor con sus cifras y formato originales; desplazamiento horizontal en móvil. */
export function StatisticalTable({ table }: { table: ResultTable }) {
  return (
    <div
      className="statistical-table"
      tabIndex={0}
      role="region"
      aria-label={table.title}
    >
      <table>
        <caption>{table.title}</caption>
        <thead>
          <tr>
            {table.columns.map((c) => (
              <th scope="col" key={c}>
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {table.rows.map((row, index) => (
            <tr key={index}>
              {table.columns.map((c) => (
                <td key={c}>
                  {formatResult(row[c], row.Medida === 'p' ? 'p' : c)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <ResponseMeaning table={table} />
    </div>
  )
}

/** Gráfico privado descargado como blob revocable; nunca una URL pública. */
export function PrivateChart({
  projectId,
  runId,
  artifact,
  title,
  alt,
}: {
  projectId: string
  runId: string
  artifact: AnalysisArtifact
  title: string
  alt?: string
}) {
  const [url, setUrl] = useState('')
  const [error, setError] = useState('')
  const [enlarged, setEnlarged] = useState(false)
  const description = alt || `Gráfico de ${title}`
  useEffect(() => {
    let active = true
    let objectUrl = ''
    analysisService
      .artifact(projectId, runId, artifact.id)
      .then((blob) => {
        if (!active) return
        objectUrl = URL.createObjectURL(blob)
        setUrl(objectUrl)
      })
      .catch((caught) => {
        if (active)
          setError(
            caught instanceof Error ? caught.message : 'Gráfico no disponible.',
          )
      })
    return () => {
      active = false
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [projectId, runId, artifact.id])
  return (
    <figure className="statistical-chart">
      {error ? (
        <Alert>{error}</Alert>
      ) : url ? (
        <img src={url} alt={description} loading="lazy" />
      ) : (
        <p role="status">Cargando gráfico privado…</p>
      )}
      <figcaption>{title}</figcaption>
      {url && (
        <button
          type="button"
          className="text-button"
          onClick={() => setEnlarged(true)}
        >
          Ampliar gráfico
        </button>
      )}
      {enlarged && (
        <Modal
          title={title}
          onClose={() => setEnlarged(false)}
          className="analysis-modal"
        >
          <p className="muted">
            Gráfico original guardado. Puedes desplazarte para consultar sus
            etiquetas; no se vuelve a calcular.
          </p>
          <div
            className="chart-original"
            tabIndex={0}
            role="region"
            aria-label="Gráfico a tamaño original"
          >
            <img src={url} alt={description} />
          </div>
        </Modal>
      )}
    </figure>
  )
}

const sampleLabels: Record<string, string> = {
  initial: 'Observaciones iniciales',
  after_filters: 'Después de filtros',
  excluded_filters: 'Excluidas por filtros/estrato',
  used: 'N utilizado',
  excluded_missing: 'Excluidas por ausencias',
  excluded_unselected_groups: 'Otros grupos',
  groups: 'N por grupo',
  sheet: 'Hoja',
  file_id: 'Archivo (referencia)',
}

export function SampleList({
  component,
  run,
}: {
  component: ComponentResult
  run: AnalysisRun
}) {
  return (
    <dl>
      {Object.entries(component.sample).map(([k, v]) => (
        <div key={k}>
          <dt>{sampleLabels[k] || k}</dt>
          <dd>
            {k === 'file_id'
              ? run.result?.files.find((file) => file.id === v)?.name ||
                'Archivo original del análisis'
              : formatResult(v)}
          </dd>
        </div>
      ))}
    </dl>
  )
}

const assumptionStatus = {
  evaluated: 'Evaluado',
  pending: 'Pendiente',
  violated: 'Incumplido',
  not_applicable: 'No aplicable',
}

export function AssumptionList({ component }: { component: ComponentResult }) {
  return (
    <ul>
      {component.assumptions.map((a, i) => (
        <li
          key={i}
          className={
            a.origin === 'user' ? 'evidence-user' : `assumption-${a.status}`
          }
        >
          <strong>
            {a.name}:{' '}
            {a.origin === 'user'
              ? 'confirmación del investigador'
              : a.origin === 'verified'
                ? 'verificación automática'
                : assumptionStatus[a.status]}
            .
          </strong>{' '}
          {a.detail}
        </li>
      ))}
      {component.warnings.map((warning, i) => (
        <li key={`w${i}`}>{warning}</li>
      ))}
    </ul>
  )
}

/** Recursos individuales, originales con su huella, dependencias y especificación. */
export function Traceability({
  run,
  downloading,
  onDownload,
}: {
  run: AnalysisRun
  downloading: boolean
  onDownload: (artifact: AnalysisArtifact) => void
}) {
  if (!run.result) return null
  return (
    <>
      <ul className="analysis-downloads">
        {run.artifacts.map((artifact) => (
          <li key={artifact.id}>
            <button disabled={downloading} onClick={() => onDownload(artifact)}>
              {artifact.name}
            </button>{' '}
            <small>({Math.ceil(artifact.size_bytes / 1024)} KB)</small>
          </li>
        ))}
      </ul>
      <p>Originales utilizados (SHA-256):</p>
      <ul>
        {run.result.files.map((file, index) => (
          <li key={`${file.id}:${index}`}>
            {file.name} / {file.sheet}
            <code className="file-hash">{file.sha256}</code>
            {file.view && <p>{viewTraceText(file.view)}</p>}
          </li>
        ))}
      </ul>
      <p>
        Dependencias:{' '}
        {Object.entries(run.result.dependencies)
          .map(([k, v]) => `${k} ${v}`)
          .join('; ')}
        .
      </p>
      <pre className="analysis-spec">
        {JSON.stringify(run.result.specification, null, 2)}
      </pre>
    </>
  )
}
