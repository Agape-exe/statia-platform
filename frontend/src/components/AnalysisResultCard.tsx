import { useEffect, useState } from 'react'
import { Download, X } from 'lucide-react'
import { analysisService } from '../services/analysis'
import {
  runStatus,
  type AnalysisArtifact,
  type AnalysisRun,
  type ExecutionPreparation,
} from '../types/analysis'
import { Alert, Loading, RetryButton } from './ui'
import { ComponentStates } from './ComponentStates'
import { PendingComponentsReview } from './PendingComponentsReview'
import {
  AssumptionList,
  PrivateChart,
  RunStatus,
  SampleList,
  StatisticalTable,
  Traceability,
} from './ResultParts'

export function AnalysisResultCard({
  projectId,
  runId,
  initialRun,
  onClose,
  onPrepare,
  onAnswer,
  preparation,
  busy = false,
  onLoaded,
}: {
  projectId: string
  runId: string
  initialRun?: AnalysisRun
  /** Detalle de Resultados: añade la descarga ZIP y el cierre. */
  onClose?: () => void
  onPrepare?: (proposalId: string) => void
  onAnswer?: (
    proposalId: string,
    questionId: string,
    answer: string,
    label: string,
  ) => void
  preparation?: ExecutionPreparation | null
  busy?: boolean
  onLoaded?: (run: AnalysisRun) => void
}) {
  const [run, setRun] = useState<AnalysisRun | null>(initialRun || null)
  const [loading, setLoading] = useState(!initialRun)
  const [pendingOpen, setPendingOpen] = useState(false)
  const [error, setError] = useState('')
  const [downloading, setDownloading] = useState(false)
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    let active = true
    if (!initialRun || attempt) {
      analysisService
        .get(projectId, runId)
        .then((value) => {
          if (active) {
            setRun(value)
            setError('')
          }
        })
        .catch((caught) => {
          if (active)
            setError(
              caught instanceof Error
                ? caught.message
                : 'No se pudo consultar el resultado.',
            )
        })
        .finally(() => {
          if (active) setLoading(false)
        })
    }
    return () => {
      active = false
    }
  }, [projectId, runId, initialRun, attempt])
  useEffect(() => {
    if (!loading && run) onLoaded?.(run)
  }, [loading, run, onLoaded])

  async function download(artifact?: AnalysisArtifact) {
    if (downloading) return
    setDownloading(true)
    setError('')
    try {
      if (artifact)
        await analysisService.downloadArtifact(projectId, runId, artifact)
      else await analysisService.downloadZip(projectId, runId)
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : 'No se pudo descargar el recurso.',
      )
    } finally {
      setDownloading(false)
    }
  }

  if (loading) return <Loading />
  return (
    <article
      className="analysis-card"
      aria-label={`Resultado: ${run?.title || 'No disponible'}`}
    >
      <div className="analysis-card-heading">
        {run && (
          <div>
            <h3>{run.title}</h3>
            <RunStatus status={run.status} />
          </div>
        )}
        {onClose && (
          <div className="file-actions">
            {!!run?.result && (
              <button
                className="btn secondary small"
                disabled={downloading}
                onClick={() => void download()}
              >
                <Download size={16} aria-hidden="true" />
                {downloading ? 'Descargando…' : 'Descargar ZIP'}
              </button>
            )}
            <button className="btn ghost small" onClick={onClose}>
              <X size={16} aria-hidden="true" />
              Cerrar detalle
            </button>
          </div>
        )}
      </div>
      {error && (
        <Alert
          action={
            <RetryButton onClick={() => setAttempt((n) => n + 1)}>
              Volver a consultar
            </RetryButton>
          }
        >
          {error}
        </Alert>
      )}
      {run && (
        <>
          <p role="status" className="sr-only">
            {run.status === 'partial'
              ? 'Análisis ejecutado parcialmente'
              : run.status === 'completed'
                ? 'Análisis completado'
                : runStatus[run.status]}
          </p>
          {!pendingOpen && (
            <ComponentStates
              components={run.result?.component_states || []}
              projectId={projectId}
            />
          )}
          <p className="muted">
            {new Date(run.created_at).toLocaleString('es-PE')} ·{' '}
            {run.artifact_count}{' '}
            {run.artifact_count === 1 ? 'recurso' : 'recursos'}
          </p>
          {run.result && run.result.components.length > 1 && (
            <p>{run.result.components.map((c) => c.title).join(' · ')}</p>
          )}
          {run.error && <Alert>{run.error}</Alert>}
          {run.result && <p>{run.result.summary}</p>}
          {run.status === 'running' && (
            <p role="status">
              Esta ejecución está en curso. Puedes consultar su estado; si se
              interrumpe, se informará el fallo al vencer su concesión.
            </p>
          )}
          <div className="chat-actions">
            {run.status === 'partial' && (
              <button
                className="btn secondary"
                aria-expanded={pendingOpen}
                onClick={() => setPendingOpen((value) => !value)}
              >
                Revisar componentes pendientes
              </button>
            )}
            {run.status === 'running' && (
              <button
                className="btn secondary"
                onClick={() => setAttempt((n) => n + 1)}
              >
                Consultar estado
              </button>
            )}
          </div>
          {pendingOpen && (
            <PendingComponentsReview
              run={run}
              preparation={preparation}
              busy={busy}
              onPrepare={onPrepare}
              onAnswer={onAnswer}
            />
          )}
          {run.result && (
            <div className="analysis-detail">
              {run.result.components.map((component, index) => (
                <section key={index} className="analysis-component">
                  <h4>
                    {component.title} · {runStatus[component.status]}
                  </h4>
                  {!!Object.keys(component.scope).length && (
                    <p>
                      Ámbito:{' '}
                      {Object.entries(component.scope)
                        .map(([k, v]) => `${k}: ${v}`)
                        .join(' · ')}
                    </p>
                  )}
                  {component.error && <Alert>{component.error}</Alert>}
                  <p>{component.interpretation}</p>
                  <details>
                    <summary>Muestra y exclusiones</summary>
                    <SampleList component={component} run={run} />
                  </details>
                  {component.tables.map((item, i) => (
                    <StatisticalTable key={i} table={item} />
                  ))}
                  <details
                    open={
                      component.warnings.length > 0 ||
                      component.assumptions.some((assumption) =>
                        ['pending', 'violated'].includes(assumption.status),
                      )
                    }
                  >
                    <summary>Supuestos y advertencias</summary>
                    <AssumptionList component={component} />
                  </details>
                  <div className="statistical-charts">
                    {component.charts.map((name, chartIndex) => {
                      const artifact = run.artifacts.find(
                        (a) => a.name === name,
                      )
                      return artifact ? (
                        <PrivateChart
                          key={artifact.id}
                          projectId={projectId}
                          runId={runId}
                          artifact={artifact}
                          title={`${component.title} · Gráfico ${chartIndex + 1}`}
                        />
                      ) : (
                        <p key={name}>
                          Gráfico no disponible. Consulta los recursos
                          individuales o vuelve a cargar el resultado.
                        </p>
                      )
                    })}
                  </div>
                </section>
              ))}
              <details>
                <summary>Recursos individuales y trazabilidad</summary>
                <Traceability
                  run={run}
                  downloading={downloading}
                  onDownload={(artifact) => void download(artifact)}
                />
              </details>
            </div>
          )}
        </>
      )}
    </article>
  )
}
