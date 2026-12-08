import { useId, type ReactNode } from 'react'

/**
 * Tabla académica (estilo APA). La primera columna nombra la fila y las columnas con números se
 * alinean a la derecha. Si no cabe, se desplaza dentro de su propia caja.
 */
export function DataTable<Value>({
  title,
  columns,
  rows,
  format,
  right = [],
}: {
  title: string
  columns: string[]
  rows: Value[][]
  format: (value: Value, row: Value[], column: string) => ReactNode
  /** Columnas de texto que también van a la derecha, como «9 celdas». */
  right?: string[]
}) {
  const caption = useId()
  const numeric = columns.map(
    (column, i) =>
      i > 0 &&
      (right.includes(column) ||
        rows.some((row) => typeof row[i] === 'number')),
  )
  return (
    <div
      className="table-scroll"
      tabIndex={0}
      role="region"
      aria-labelledby={caption}
    >
      <table className="apa-table">
        <caption id={caption}>{title}</caption>
        <thead>
          <tr>
            {columns.map((column, i) => (
              <th
                scope="col"
                key={column}
                className={numeric[i] ? 'numeric' : undefined}
              >
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={index}>
              {row.map((value, i) =>
                i === 0 ? (
                  <th scope="row" key={i}>
                    {format(value, row, columns[i])}
                  </th>
                ) : (
                  <td key={i} className={numeric[i] ? 'numeric' : undefined}>
                    {format(value, row, columns[i])}
                  </td>
                ),
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
