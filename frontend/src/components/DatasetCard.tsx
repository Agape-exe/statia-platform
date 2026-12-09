import type { ProjectFile } from '../types/chat'
import { instrumentReading } from '../lib/instrument'
import { dataSheets, workbookSummary } from '../lib/workbook'
import { statisticalTypeLabel } from '../lib/chat-text'
import { ingestionLabel, ingestionOf, isReady } from '../lib/ingestion'
import { Notice } from './ui'

const physical: Record<string, string> = {
  empty: 'Vacía',
  numeric: 'Numérico',
  text: 'Texto',
  boolean: 'Booleano',
  mixed: 'Mixto: números y texto',
}
const source: Record<string, string> = {
  csv_text: 'Texto CSV',
  native_numeric: 'Valores numéricos nativos',
  native_text: 'Texto nativo',
  native_mixed: 'Valores nativos mixtos',
  native_temporal: 'Fecha nativa',
  native_boolean: 'Booleano nativo',
  empty: 'Vacía',
}
const size = (file: ProjectFile) => `${(file.file_size / 1024).toFixed(1)} KB`

export function DatasetCard({
  file,
  busy,
  onDownload,
  expanded,
  instrumentAuthorized,
  compact,
}: {
  file: ProjectFile
  busy: boolean
  expanded?: boolean
  instrumentAuthorized?: boolean
  /** Sin valor cuando la descarga ya está a la vista fuera de la tarjeta. */
  onDownload?: () => void
  /** Tarjeta del chat: solo nombre, tipo, tamaño y descarga; el detalle vive en Datos. */
  compact?: boolean
}) {
  const { profile } = file.metadata
  const ingestion = ingestionOf(file)
  if (compact)
    return (
      <div className="dataset-card">
        <p>
          <strong>{file.original_name}</strong>{' '}
          <span className="muted">
            {file.file_type.toUpperCase()} · {size(file)}
          </span>
        </p>
        <button
          className="btn secondary small"
          disabled={busy}
          onClick={onDownload}
        >
          Descargar original
        </button>
      </div>
    )
  return (
    <details className="dataset-details" open={expanded || undefined}>
      <summary>
        {file.original_name}{' '}
        <span className="muted">
          {file.file_role === 'instrument'
            ? `Instrumento ${file.file_type.toUpperCase()}`
            : ingestion && !isReady(file)
              ? ingestionLabel(ingestion)
              : file.file_type === 'xlsx' && dataSheets(file).length > 1
                ? workbookSummary(file)
                : profile
                  ? `${profile.row_count} filas · ${profile.column_count} columnas`
                  : file.metadata.needs_sheet_selection &&
                      file.file_type === 'xlsx'
                    ? 'Sin hojas de datos legibles'
                    : 'Perfil no disponible'}
        </span>
        {file.file_role === 'instrument' && (
          <span className="file-status">
            {instrumentReading(file)}
            {instrumentAuthorized !== undefined &&
              ` · ${instrumentAuthorized ? 'Lectura autorizada' : 'Contenido no compartido'}`}
          </span>
        )}
      </summary>
      <div className="dataset-body">
        {ingestion?.warning && <p className="muted">{ingestion.warning}</p>}
        {onDownload && (
          <button
            className="btn secondary small"
            disabled={busy}
            onClick={onDownload}
          >
            Descargar original
          </button>
        )}
        <p className="muted">
          {size(file)}
          {file.file_type === 'xlsx' && file.metadata.sheets.length
            ? ` · ${workbookSummary(file)}`
            : file.metadata.pages
              ? ` · ${file.metadata.pages} ${file.metadata.pages === 1 ? 'página' : 'páginas'}`
              : ` · ${file.file_type.toUpperCase()}`}
        </p>
        {file.file_type === 'xlsx' && file.metadata.sheet_profiles && (
          <div
            className="table-scroll"
            tabIndex={0}
            role="region"
            aria-label="Tabla desplazable"
          >
            <table className="apa-table">
              <caption>
                Hojas del libro (el asistente puede usarlas todas)
              </caption>
              <thead>
                <tr>
                  <th>Hoja</th>
                  <th>Registros</th>
                  <th>Columnas</th>
                  <th>Ausentes</th>
                  <th>Advertencias</th>
                </tr>
              </thead>
              <tbody>
                {file.metadata.sheet_profiles.map((entry) => (
                  <tr key={entry.sheet}>
                    <th scope="row">{entry.sheet}</th>
                    <td>{entry.profile?.row_count ?? 'No disponible'}</td>
                    <td>{entry.profile?.column_count ?? '—'}</td>
                    <td>{entry.profile?.missing_count ?? '—'}</td>
                    <td>
                      {entry.warnings.join(' ') ||
                        (entry.status === 'available'
                          ? 'Tipos tentativos'
                          : 'No examinable')}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {file.file_role === 'instrument' && (
          <Notice role="note" tone="info">
            Lectura:{' '}
            {file.metadata.extraction_status === 'extracted'
              ? 'texto recuperado; no garantiza reproducir el diseño visual'
              : file.metadata.extraction_status === 'partial'
                ? 'extracción parcial'
                : file.metadata.extraction_status === 'no_text'
                  ? 'sin texto accesible; OCR no disponible'
                  : 'extracto histórico parcial; se revisará el original al autorizar una consulta'}
            . Archivo asociado no significa documento leído por el proveedor.
          </Notice>
        )}
        {file.file_role === 'instrument' && file.metadata.text_excerpt && (
          <details>
            <summary>
              Vista previa del texto recuperado (hasta 16 000 caracteres)
            </summary>
            <p className="instrument-excerpt">{file.metadata.text_excerpt}</p>
            <p className="muted">
              El asistente envía este texto a OpenAI para interpretar tus datos.
            </p>
          </details>
        )}
        {profile && (
          <>
            {profile.profile_version !== 2 && (
              <Notice role="note" tone="info">
                Este perfil se creó antes de la corrección de tipos y ausencias.
                Para usar el perfil actualizado, vuelve a cargar el original.
              </Notice>
            )}
            <p>
              {profile.missing_count} celdas ausentes · {profile.duplicate_rows}{' '}
              posibles filas duplicadas. El original permanece intacto.
            </p>
            {!!profile.ambiguous_missing_count && (
              <p>
                {profile.ambiguous_missing_count} posibles ausencias ambiguas se
                conservan como cadenas hasta confirmar su significado.
              </p>
            )}
            <p className="muted">
              Ausentes incluye vacíos y marcadores interpretados con evidencia.
              Un origen de texto CSV puede representar medidas numéricas; no
              implica conversión manual. El significado semántico sigue
              pendiente de confirmar.
            </p>
            {profile.columns.some(
              (c) =>
                c.physical_type === 'numeric' &&
                c.statistical_type === 'categorical_or_ordinal' &&
                !c.possible_identifier,
            ) && (
              <Notice role="note" tone="info">
                Para una medida numérica ambigua, confirma su significado en el
                chat escribiendo: «Confirmo que `nombre_columna` es cuantitativa
                discreta» o «continua». Se conserva el perfil original.
              </Notice>
            )}
            <div
              className="table-scroll"
              tabIndex={0}
              role="region"
              aria-label="Tabla desplazable"
            >
              <table className="apa-table">
                <caption>Perfil de columnas de {file.original_name}</caption>
                <thead>
                  <tr>
                    <th>Columna</th>
                    <th>Representación de origen</th>
                    <th>Tipo inferido</th>
                    <th>Tipo estadístico tentativo</th>
                    <th>Ausentes</th>
                    <th>Distintos</th>
                    <th>Mín. / Máx.</th>
                  </tr>
                </thead>
                <tbody>
                  {profile.columns.map((column) => (
                    <tr key={column.name}>
                      <th scope="row">{column.name}</th>
                      <td>
                        {source[column.source_representation || ''] ||
                          'No informada en este perfil'}
                      </td>
                      <td>
                        {physical[
                          column.inferred_type || column.physical_type
                        ] || column.physical_type}
                      </td>
                      <td>{statisticalTypeLabel(column.statistical_type)}</td>
                      <td>
                        {column.missing}
                        {!!column.ambiguous_missing &&
                          Object.keys(column.ambiguous_missing).length > 0 &&
                          ` (+${Object.values(column.ambiguous_missing).reduce((total, count) => total + count, 0)} por confirmar)`}
                      </td>
                      <td>{column.unique}</td>
                      <td>
                        {column.min === undefined
                          ? '—'
                          : `${column.min} / ${column.max}`}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
        {file.metadata.warnings?.map((warning) => (
          <p className="muted" key={warning}>
            {warning}
          </p>
        ))}
      </div>
    </details>
  )
}
