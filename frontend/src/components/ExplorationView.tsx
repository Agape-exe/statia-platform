import { useState } from 'react'
import { Search } from 'lucide-react'
import {
  formatNumber,
  formatPercent,
  omittedColumns,
} from '../lib/exploration-format'
import type {
  ExploredColumn,
  ExploredTable,
  HistogramBin,
} from '../types/exploration'

const PAGE = 24

const edge = (value: number | string) =>
  typeof value === 'number' ? formatNumber(value) : value
const interval = (bin: HistogramBin) =>
  bin.from === bin.to ? edge(bin.from) : `${edge(bin.from)} a ${edge(bin.to)}`

function Facts({ items }: { items: [string, string][] }) {
  return (
    <dl className="exploration-facts">
      {items.map(([term, value]) => (
        <div key={term}>
          <dt>{term}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  )
}

function Histogram({ name, bins }: { name: string; bins: HistogramBin[] }) {
  const top = Math.max(...bins.map((bin) => bin.count))
  return (
    <figure
      className="exploration-histogram"
      role="img"
      aria-label={`Distribución de ${name}: ${bins.map((bin) => `${interval(bin)}, ${bin.count}`).join('; ')}`}
    >
      <div>
        {bins.map((bin, index) => (
          <span key={index} title={`${interval(bin)}: ${bin.count}`}>
            <i style={{ height: `${(bin.count / top) * 100}%` }} />
          </span>
        ))}
      </div>
      <figcaption>
        <span>{edge(bins[0].from)}</span>
        <span>{edge(bins[bins.length - 1].to)}</span>
      </figcaption>
    </figure>
  )
}

function Categories({ column }: { column: ExploredColumn }) {
  const items = column.categories!
  const top = Math.max(...items.map((item) => item.count))
  const rest = column.present - items.reduce((sum, item) => sum + item.count, 0)
  const others = column.distinct - items.length
  return (
    <ul
      className="exploration-categories"
      aria-label={`Valores más frecuentes de ${column.name}`}
    >
      {items.map((item, index) => (
        <li key={index}>
          <span title={item.value}>{item.value}</span>
          <span className="bar" aria-hidden="true">
            <i style={{ width: `${(item.count / top) * 100}%` }} />
          </span>
          <span>
            {formatNumber(item.count)} ·{' '}
            {formatPercent(item.count, column.present)}
          </span>
        </li>
      ))}
      {rest > 0 && others > 0 && (
        <li className="muted">
          <span>Otros {formatNumber(others)} valores</span>
          <span aria-hidden="true" />
          <span>
            {formatNumber(rest)} · {formatPercent(rest, column.present)}
          </span>
        </li>
      )}
    </ul>
  )
}

function ColumnCard({
  column,
  rows,
}: {
  column: ExploredColumn
  rows: number
}) {
  const { numeric, range } = column
  const facts: [string, string][] = [
    ['Presentes', formatNumber(column.present)],
    [
      'Nulos',
      `${formatNumber(column.missing)} (${formatPercent(column.missing, rows)})`,
    ],
    ['Distintos', formatNumber(column.distinct)],
  ]
  if (column.possible_missing)
    facts.push(['Posibles nulos', formatNumber(column.possible_missing)])
  if (column.declared_missing?.length)
    facts.push([
      'Perdidos declarados',
      column.declared_missing
        .map((item) => `${item.value}: ${formatNumber(item.count)}`)
        .join('; '),
    ])
  if (numeric)
    facts.push(
      ['Mínimo', formatNumber(numeric.min)],
      ['Máximo', formatNumber(numeric.max)],
      ['Media', formatNumber(numeric.mean)],
      ['Mediana', formatNumber(numeric.median)],
      ['Cuartil 1', formatNumber(numeric.q1)],
      ['Cuartil 3', formatNumber(numeric.q3)],
      [
        'Desv. estándar',
        numeric.std === null ? '—' : formatNumber(numeric.std),
      ],
      ['Posibles atípicos', formatNumber(numeric.outliers)],
    )
  if (range) facts.push(['Desde', range.first], ['Hasta', range.last])
  return (
    <li className="exploration-column">
      <div>
        <div className="column-name">
          <h3>{column.name}</h3>
          <span className="muted">{column.type}</span>
        </div>
        {column.label && <p className="muted small-text">{column.label}</p>}
        <Facts items={facts} />
      </div>
      {column.categories?.length ? (
        <Categories column={column} />
      ) : (
        column.histogram && (
          <Histogram name={column.name} bins={column.histogram} />
        )
      )}
    </li>
  )
}

/** Exploración general de una tabla: solo cifras calculadas por el servidor. */
export function ExplorationView({
  table,
  label,
}: {
  table: ExploredTable
  label: string
}) {
  const [search, setSearch] = useState('')
  const [type, setType] = useState('')
  const [shown, setShown] = useState(PAGE)
  const types = [...new Set(table.variables.map((column) => column.type))]
  const query = search.trim().toLocaleLowerCase('es')
  const found = table.variables.filter(
    (column) =>
      (!type || column.type === type) &&
      `${column.name} ${column.label ?? ''}`
        .toLocaleLowerCase('es')
        .includes(query),
  )
  const names = (items: string[]) =>
    items.length
      ? `${items.length}: ${items.slice(0, 8).join(', ')}${items.length > 8 ? '…' : ''}`
      : 'Ninguna'
  return (
    <section className="exploration" aria-label={`Exploración de ${label}`}>
      <Facts
        items={[
          ['Filas', formatNumber(table.rows)],
          ['Columnas', formatNumber(table.columns)],
          ['Celdas', formatNumber(table.cells)],
          [
            'Nulos',
            `${formatNumber(table.missing)} (${formatPercent(table.missing, table.cells)})`,
          ],
          ['Filas duplicadas', formatNumber(table.duplicate_rows)],
          ['Columnas constantes', names(table.constant_columns)],
          [
            'Posibles identificadores',
            table.possible_identifiers.length
              ? names(table.possible_identifiers)
              : 'Ninguno',
          ],
        ]}
      />
      {!!table.omitted_columns && (
        <p className="muted">{omittedColumns(table.omitted_columns)}</p>
      )}
      <div className="exploration-filters">
        <label className="search-field">
          <span className="sr-only">Buscar columna</span>
          <Search size={16} aria-hidden="true" />
          <input
            type="search"
            placeholder="Buscar columna"
            value={search}
            onChange={(event) => {
              setSearch(event.target.value)
              setShown(PAGE)
            }}
          />
        </label>
        <label>
          Tipo
          <select
            value={type}
            onChange={(event) => {
              setType(event.target.value)
              setShown(PAGE)
            }}
          >
            <option value="">Todos</option>
            {types.map((item) => (
              <option key={item}>{item}</option>
            ))}
          </select>
        </label>
        <span className="muted" role="status">
          {found.length} de {table.variables.length} columnas
        </span>
      </div>
      <ul className="exploration-columns">
        {found.slice(0, shown).map((column) => (
          <ColumnCard key={column.name} column={column} rows={table.rows} />
        ))}
      </ul>
      {!found.length && <p>Ninguna columna coincide.</p>}
      {found.length > shown && (
        <button
          className="btn secondary"
          onClick={() => setShown((count) => count + PAGE)}
        >
          Mostrar más columnas
        </button>
      )}
    </section>
  )
}
