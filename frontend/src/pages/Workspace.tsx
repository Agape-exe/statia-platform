import { lazy, Suspense, useEffect, useState } from 'react'
import { Link, Navigate, useParams } from 'react-router-dom'
import { AppHeader } from '../layouts/AppHeader'
import { ProjectShell } from '../layouts/ProjectShell'
import { useAuth } from '../hooks/auth-context'
import { projectsService } from '../services/projects'
import { errorMessage } from '../lib/errors'
import type { Project } from '../types/project'
import { Alert, Loading, RetryButton } from '../components/ui'
const StatisticalChat = lazy(() =>
  import('../components/StatisticalChat').then((module) => ({
    default: module.StatisticalChat,
  })),
)

const AnalysisResults = lazy(() =>
  import('../components/AnalysisResults').then((module) => ({
    default: module.AnalysisResults,
  })),
)
const ChatResults = lazy(() =>
  import('../components/ChatResults').then((module) => ({
    default: module.ChatResults,
  })),
)
const Notebooks = lazy(() =>
  import('../components/Notebooks').then((module) => ({
    default: module.Notebooks,
  })),
)
const ThesisContext = lazy(() =>
  import('../components/ThesisContext').then((module) => ({
    default: module.ThesisContext,
  })),
)
const ProjectData = lazy(() =>
  import('../components/ProjectData').then((module) => ({
    default: module.ProjectData,
  })),
)
const DatasetCorrection = lazy(() =>
  import('../components/DatasetCorrection').then((module) => ({
    default: module.DatasetCorrection,
  })),
)
/** Título y descripción de cada módulo; el asistente usa el título de la conversación. */
const modules: Record<string, { title: string; text?: string }> = {
  asistente: { title: 'Asistente' },
  contexto: { title: 'Contexto' },
  datos: { title: 'Datos' },
  'corregir-dataset': {
    title: 'Corregir dataset',
    text: 'Revisa un archivo y descárgalo corregido. No se guarda en el proyecto.',
  },
  resultados: { title: 'Resultados' },
  notebooks: {
    title: 'Notebooks',
    text: 'El código Python que calculó los resultados de cada chat. Descárgalo y ejecútalo en Google Colab para comprobar que salen los mismos.',
  },
}

export function Workspace() {
  const { projectId = '', module = 'asistente' } = useParams()
  const { session } = useAuth()
  const userId = session!.user.id
  const [state, setState] = useState<{
    id: string
    project: Project | null
    error: string | null
    loading: boolean
  }>({ id: '', project: null, error: null, loading: true })
  const [retry, setRetry] = useState(0)
  const sidebar = useState(false)
  useEffect(() => {
    let active = true
    projectsService
      .get(projectId, userId)
      .then((project) => {
        if (active)
          setState({ id: projectId, project, loading: false, error: null })
      })
      .catch((error) => {
        if (active)
          setState({
            id: projectId,
            project: null,
            loading: false,
            error: errorMessage(error),
          })
      })
    return () => {
      active = false
    }
  }, [projectId, userId, retry])
  if (state.loading || state.id !== projectId) return <Loading />
  if (state.error)
    return (
      <>
        <AppHeader />
        <main className="dashboard">
          <Alert
            action={<RetryButton onClick={() => setRetry((n) => n + 1)} />}
          >
            {state.error}
          </Alert>
          <Link to="/dashboard">Volver a Mis proyectos</Link>
        </main>
      </>
    )
  const project = state.project
  if (!project)
    return (
      <>
        <AppHeader />
        <main className="dashboard">
          <h1>Proyecto no disponible</h1>
          <p className="muted">No existe o no tienes acceso a este proyecto.</p>
          <Link to="/dashboard">Volver a Mis proyectos</Link>
        </main>
      </>
    )
  const current = modules[module]
  if (!current || (module === 'contexto' && project.project_type !== 'thesis'))
    return <Navigate to={`/proyectos/${project.id}/asistente`} replace />
  if (module === 'asistente')
    return (
      <Suspense
        fallback={
          <ProjectShell project={project} sidebar={sidebar} {...current}>
            <Loading />
          </ProjectShell>
        }
      >
        <StatisticalChat key={project.id} project={project} sidebar={sidebar} />
      </Suspense>
    )
  return (
    <ProjectShell project={project} sidebar={sidebar} {...current}>
      <div className={`module-${module}`}>
        <Suspense fallback={<Loading />}>
          {module === 'contexto' ? (
            <ThesisContext key={project.id} projectId={project.id} />
          ) : module === 'datos' ? (
            <ProjectData key={project.id} projectId={project.id} />
          ) : module === 'corregir-dataset' ? (
            <DatasetCorrection key={project.id} projectId={project.id} />
          ) : module === 'notebooks' ? (
            <Notebooks key={project.id} projectId={project.id} />
          ) : (
            <>
              <ChatResults key={`chat-${project.id}`} projectId={project.id} />
              <AnalysisResults key={project.id} projectId={project.id} />
            </>
          )}
        </Suspense>
      </div>
    </ProjectShell>
  )
}
