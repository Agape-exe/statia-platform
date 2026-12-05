import { useState } from 'react'
import type {
  ProjectFile,
  WorkbookCorrection,
  WorkbookStructure,
} from '../types/chat'
import {
  confidenceLabel,
  dataSheets,
  decisionFor,
  plainSummary,
  readingNotes,
  relationText,
  roleLabel,
  sheetEntries,
} from '../lib/workbook'

function HeaderRowControl({
  file,
  busy,
  onApply,
}: {
  file: ProjectFile
  busy: boolean
  onApply: (sheet: string, row: number | null) => void
}) {
  const sheets = sheetEntries(file).filter(
    (entry) => !entry.warnings.includes('La hoja está vacía.'),
  )
  const [sheet, setSheet] = useState(sheets[0]?.sheet ?? '')
  const entry = sheets.find((item) => item.sheet === sheet)
  const current = entry?.layout?.header_row ?? 1
  // null: muestra la fila vigente de la hoja elegida; '' es un campo vacío (no válido).
  const [value, setValue] = useState<string | null>(null)
  const row = value === null ? current : Number(value)
  const valid = value !== '' && Number.isInteger(row) && row >= 1 && row <= 100
  const override = Boolean(file.metadata.header_overrides?.[sheet])
  if (!sheets.length) return null
  return (
    <fieldset className="header-row-control">
      <legend>Corregir la fila de encabezado</legend>
      <label>
        Hoja
        <select
          value={sheet}
          disabled={busy}
          onChange={(event) => {
            setSheet(event.target.value)
            setValue(null)
          }}
        >
          {sheets.map((item) => (
            <option key={item.sheet}>{item.sheet}</option>
          ))}
        </select>
      </label>
      <label>
        Fila de encabezado
        <input
          type="number"
          min={1}
          max={100}
          value={value ?? String(current)}
          disabled={busy}
          onChange={(event) => setValue(event.target.value)}
        />
      </label>
      <button
        className="btn secondary"
        type="button"
        disabled={busy || !valid || row === current}
        onClick={() => onApply(sheet, row)}
      >
        Leer desde esta fila
      </button>
      {override && (
        <button
          className="btn secondary"
          type="button"
          disabled={busy}
          onClick={() => onApply(sheet, null)}
        >
          Usar la detección automática
        </button>
      )}
    </fieldset>
  )
}

function JoinForm({
  file,
  busy,
  onCorrect,
}: {
  file: ProjectFile
  busy: boolean
  onCorrect: (correction: WorkbookCorrection) => void
}) {
  const sheets = dataSheets(file)
  const [left, setLeft] = useState(sheets[0]?.sheet ?? '')
  const [right, setRight] = useState(sheets[1]?.sheet ?? '')
  const [leftKey, setLeftKey] = useState('')
  const [rightKey, setRightKey] = useState('')
  const columns = (sheet: string) =>
    sheets
      .find((entry) => entry.sheet === sheet)
      ?.profile?.columns.map((column) => column.name) ?? []
  if (sheets.length < 2) return null
  const ready = left && right && left !== right && leftKey && rightKey
  return (
    <fieldset className="workbook-join">
      <legend>Indicar una relación</legend>
      <label>
        Primera hoja
        <select
          value={left}
          disabled={busy}
          onChange={(event) => {
            setLeft(event.target.value)
            setLeftKey('')
          }}
        >
          {sheets.map((entry) => (
            <option key={entry.sheet}>{entry.sheet}</option>
          ))}
        </select>
      </label>
      <label>
        Columna clave en la primera hoja
        <select
          value={leftKey}
          disabled={busy}
          onChange={(event) => setLeftKey(event.target.value)}
        >
          <option value="">Elige una columna</option>
          {columns(left).map((name) => (
            <option key={name}>{name}</option>
          ))}
        </select>
      </label>
      <label>
        Segunda hoja
        <select
          value={right}
          disabled={busy}
          onChange={(event) => {
            setRight(event.target.value)
            setRightKey('')
          }}
        >
          {sheets.map((entry) => (
            <option key={entry.sheet}>{entry.sheet}</option>
          ))}
        </select>
      </label>
      <label>
        Columna clave en la segunda hoja
        <select
          value={rightKey}
          disabled={busy}
          onChange={(event) => setRightKey(event.target.value)}
        >
          <option value="">Elige una columna</option>
          {columns(right).map((name) => (
            <option key={name}>{name}</option>
          ))}
        </select>
      </label>
      <button
        className="btn secondary"
        type="button"
        disabled={busy || !ready}
        onClick={() =>
          onCorrect({
            sheets: [left, right],
            decision: 'join',
            keys: [{ left: leftKey, right: rightKey }],
          })
        }
      >
        Unir por esta columna
      </button>
      <p className="muted">
        Python comprobará la coincidencia y la cardinalidad; nada se combina
        hasta que aceptes un plan.
      </p>
    </fieldset>
  )
}

export function WorkbookStructurePanel({
  file,
  structure,
  corrections,
  busy,
  onCorrect,
  onHeaderRow,
}: {
  file: ProjectFile
  structure?: WorkbookStructure
  corrections: WorkbookCorrection[]
  busy: boolean
  onCorrect: (correction: WorkbookCorrection) => void
  onHeaderRow: (sheet: string, row: number | null) => void
}) {
  const entries = sheetEntries(file)
  const multiple = dataSheets(file).length > 1
  return (
    <details className="workbook-structure" open>
      <summary>Estructura del libro · {file.original_name}</summary>
      {!entries.length ? (
        <p className="muted">
          Este libro no tiene hojas examinadas todavía. Vuelve a abrir la
          conversación para actualizarlo.
        </p>
      ) : (
        <div className="table-scroll">
          <table>
            <caption>Hojas y papel de cada una</caption>
            <thead>
              <tr>
                <th>Hoja</th>
                <th>Papel</th>
                <th>Motivo</th>
                <th>Lectura</th>
              </tr>
            </thead>
            <tbody>
              {entries.map((entry) => {
                const notes = readingNotes(entry.layout)
                return (
                  <tr key={entry.sheet}>
                    <th scope="row">{entry.sheet}</th>
                    <td>
                      {entry.role
                        ? roleLabel[entry.role]
                        : entry.status === 'available'
                          ? 'Datos'
                          : 'No legible'}
                    </td>
                    <td>
                      {entry.role_reason || entry.warnings.join(' ') || '—'}
                    </td>
                    <td>
                      {notes.length
                        ? notes.join(' ')
                        : 'Encabezado en la fila 1.'}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
      <HeaderRowControl file={file} busy={busy} onApply={onHeaderRow} />
      {multiple && !structure && (
        <p className="muted" role="status">
          Python calculará las relaciones entre hojas con la próxima respuesta
          del asistente.
        </p>
      )}
      {structure?.status === 'pending' && (
        <p className="muted" role="status">
          Calculando la estructura del libro… El motor estaba ocupado; se
          reintentará en el próximo mensaje.
        </p>
      )}
      {structure?.status === 'failed' && (
        <p className="notice" role="alert">
          No se pudo calcular la relación entre hojas:{' '}
          {structure.reason ||
            'se superaron los límites del cálculo. Las hojas se tratarán por separado.'}
        </p>
      )}
      {structure?.status === 'available' && (
        <>
          {structure.summary && <p>{plainSummary(structure.summary)}</p>}
          {!structure.relations?.length && multiple && (
            <p className="muted">
              Sin relaciones detectadas: las hojas se analizan por separado.
            </p>
          )}
          {!!structure.relations?.length && (
            <ul className="workbook-relations">
              {structure.relations.map((relation) => {
                const decision = decisionFor(corrections, [
                  relation.left,
                  relation.right,
                ])
                return (
                  <li key={relation.id}>
                    <span>{relationText(relation)}</span>{' '}
                    <span className="badge">
                      {relation.declared_by_user
                        ? confidenceLabel.usuario
                        : confidenceLabel[relation.confidence]}
                    </span>
                    {decision?.decision === 'independent' && (
                      <span className="muted">
                        {' '}
                        · Indicaste que no se relacionan
                      </span>
                    )}
                    <div className="chat-actions">
                      {decision?.decision !== 'independent' && (
                        <button
                          className="btn secondary"
                          type="button"
                          disabled={busy}
                          onClick={() =>
                            onCorrect({
                              sheets: [relation.left, relation.right],
                              decision: 'independent',
                            })
                          }
                        >
                          Estas hojas no se relacionan
                        </button>
                      )}
                      {decision && (
                        <button
                          className="btn secondary"
                          type="button"
                          disabled={busy}
                          onClick={() =>
                            onCorrect({
                              sheets: [relation.left, relation.right],
                              decision: 'reset',
                            })
                          }
                        >
                          Restablecer lo detectado
                        </button>
                      )}
                    </div>
                  </li>
                )
              })}
            </ul>
          )}
          {!!structure.sheets_omitted?.length && (
            <p className="muted">
              Por límite no se evaluaron: {structure.sheets_omitted.join(', ')}.
            </p>
          )}
        </>
      )}
      {multiple && <JoinForm file={file} busy={busy} onCorrect={onCorrect} />}
      <p className="muted">
        Las hojas auxiliares se usan como contexto y no se analizan. Al
        asistente solo se comparten nombres, tipos, conteos y porcentajes; nunca
        filas ni el texto de las hojas auxiliares.
      </p>
    </details>
  )
}
