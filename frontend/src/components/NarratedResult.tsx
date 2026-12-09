import { useEffect, useState } from 'react'
import { ChartNoAxesCombined } from 'lucide-react'
import { analysisService } from '../services/analysis'
import {
  runStatus,
  type AnalysisArtifact,
  type AnalysisRun,
  type ExecutionPreparation,
  type ResultNarration,
} from '../types/analysis'
import { providerName } from '../lib/assistant-provider'
import { shownMarkers } from '../lib/narration'
import { Alert, Loading, RetryButton } from './ui'
import { NarrationMarkdown } from './ChatMarkdown'
import { ComponentStates } from './ComponentStates'
import { PendingComponentsReview } from './PendingComponentsReview'
import {
  AssumptionList,
  PrivateChart,
  SampleList,
  StatisticalTable,
  Traceability,
} from './ResultParts'

/**
 * Resultado explicado en prosa con sus tablas y gráficos intercalados. Las cifras y figuras
 * proceden del resultado guardado; el proveedor solo redactó el texto. El detalle técnico, las
 * descargas y la trazabilidad quedan en un bloque plegado al final.
 */
export function NarratedResult({
  projectId,
  runId,
  narration,
  initialRun,
  visible,
  preparation,
  busy = false,
  onPrepare,
  onAnswer,
  onLoaded,
}: {
  projectId: string
  runId: string
  narration: ResultNarration
  initialRun?: AnalysisRun
  visible: (text: string) => string
  preparation?: ExecutionPreparation | null
  busy?: boolean
  onPrepare?: (proposalId: string) => void
  onAnswer?: (
    proposalId: string,
    questionId: string,
    answer: string,
    label: string,
  ) => void
  onLoaded?: (run: AnalysisRun) => void
}) {
  const [run, setRun] = useState<AnalysisRun | null>(initialRun || null)
  const [loading, setLoading] = useState(!initialRun)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [pendingOpen, setPendingOpen] = useState(false)
  const [downloading, setDownloading] = useState(false)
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
  const result = run?.result
  const providers = [...new Set(narration.parts.map((p) => p.provider))]
  const shown = shownMarkers(narration.parts.map((p) => p.text))

  function renderMarker(key: string) {
    const marker = narration.markers[key]
    const component = marker && result?.components[marker.component]
    if (!run || !marker || !component)
      return (
        <p className="muted narration-missing">
          Este recurso no está disponible en el resultado guardado.
        </p>
      )
    if (marker.kind === 'table') {
      const table = component.tables[marker.index ?? -1]
      return table ? (
        <StatisticalTable table={table} />
      ) : (
        <p className="muted narration-missing">
          Esta tabla no está disponible en el resultado guardado.
        </p>
      )
    }
    const artifact = run.artifacts.find((a) => a.name === marker.name)
    return artifact ? (
      <PrivateChart
        projectId={projectId}
        runId={runId}
        artifact={artifact}
        title={marker.caption}
        alt={marker.alt}
      />
    ) : (
      <p className="muted narration-missing">
        Gráfico no disponible. Consulta los recursos individuales o vuelve a
        cargar el resultado.
      </p>
    )
  }

  return (
    <article
      className="chat-message assistant narrated-result"
      aria-label={`Explicación de resultados: ${run?.title || 'resultado guardado'}`}
    >
      <strong className="message-author">
        <span className="brand-icon">
          <ChartNoAxesCombined size={14} aria-hidden="true" />
        </span>
        Statia
      </strong>
      <small
        className="message-provenance"
        title={narration.parts.map((p) => p.model).join(', ')}
      >
        Explicación de {providers.map(providerName).join(' y ')} · cifras,
        tablas y gráficos calculados por Python
      </small>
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
        <p role="status" className="sr-only">
          {run.status === 'partial'
            ? 'Análisis ejecutado parcialmente'
            : 'Análisis completado'}
        </p>
      )}
      {narration.parts.map((part) => (
        <NarrationMarkdown
          key={part.index}
          text={visible(part.text)}
          renderMarker={renderMarker}
        />
      ))}
      {run?.status === 'partial' && (
        <div className="chat-actions">
          <button
            className="btn secondary"
            aria-expanded={pendingOpen}
            onClick={() => setPendingOpen((value) => !value)}
          >
            Revisar componentes pendientes
          </button>
        </div>
      )}
      {run && pendingOpen && (
        <PendingComponentsReview
          run={run}
          preparation={preparation}
          busy={busy}
          onPrepare={onPrepare}
          onAnswer={onAnswer}
        />
      )}
      {run && result && (
        <details className="narration-details">
          <summary>Detalle técnico y descargas</summary>
          <div className="chat-actions">
            <button
              className="btn secondary"
              disabled={downloading}
              onClick={() => void download()}
            >
              {downloading ? 'Descargando…' : 'Descargar ZIP'}
            </button>
          </div>
          <p className="muted">
            {run.title} · {runStatus[run.status]} ·{' '}
            {new Date(run.created_at).toLocaleString('es-PE')}. La vista
            estructurada completa está en Resultados.
          </p>
          <ComponentStates
            components={result.component_states || []}
            projectId={projectId}
          />
          {result.components.map((component, index) => {
            const others = component.tables.filter(
              (_, tableIndex) =>
                !Object.entries(narration.markers).some(
                  ([key, marker]) =>
                    shown.has(key) &&
                    marker.kind === 'table' &&
                    marker.component === index &&
                    marker.index === tableIndex,
                ),
            )
            return (
              <section key={index} className="analysis-component">
                <h4>
                  {component.title} · {runStatus[component.status]}
                </h4>
                {component.error && <p>{component.error}</p>}
                <h5>Muestra y exclusiones</h5>
                <SampleList component={component} run={run} />
                <h5>Supuestos y advertencias del motor</h5>
                <AssumptionList component={component} />
                {!!others.length && (
                  <>
                    <h5>Otras tablas del resultado</h5>
                    {others.map((table, i) => (
                      <StatisticalTable key={i} table={table} />
                    ))}
                  </>
                )}
              </section>
            )
          })}
          <h4>Recursos individuales y trazabilidad</h4>
          <Traceability
            run={run}
            downloading={downloading}
            onDownload={(artifact) => void download(artifact)}
          />
        </details>
      )}
    </article>
  )
}
