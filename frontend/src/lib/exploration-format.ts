export function formatNumber(value: number) {
  return value.toLocaleString(
    'es-PE',
    value !== 0 && Math.abs(value) < 1
      ? { maximumSignificantDigits: 3 }
      : { maximumFractionDigits: 2 },
  )
}

export function omittedColumns(count: number) {
  return count === 1
    ? 'Se omitió 1 columna vacía sin título.'
    : `Se omitieron ${formatNumber(count)} columnas vacías sin título.`
}

export function formatPercent(part: number, total: number) {
  if (!total) return '0 %'
  const value = (part / total) * 100
  if (part && value < 0.1) return '<0.1 %'
  return `${value.toLocaleString('es-PE', { maximumFractionDigits: 1 })} %`
}
