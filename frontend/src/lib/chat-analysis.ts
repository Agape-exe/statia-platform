import type { ChatTable } from '../types/chat'
import { formatResult } from './analysis-format'

function cell(value: string | number | boolean | null) {
  if (value === null) return ''
  if (typeof value !== 'string') return String(value)
  // Un texto que empieza como fórmula no debe ejecutarse al abrir el CSV en Excel.
  const safe = /^[=+\-@\t\r]/.test(value) ? `'${value}` : value
  return /[",\r\n]/.test(safe) ? `"${safe.replaceAll('"', '""')}"` : safe
}

/** CSV con todos los decimales guardados; el BOM permite abrirlo en Excel con tildes. */
export const csvText = (table: ChatTable) =>
  '﻿' +
  [table.columnas, ...table.filas]
    .map((row) => row.map(cell).join(','))
    .join('\r\n')

export const fileName = (title: string, extension: string) =>
  `${title.replace(/[^\p{L}\p{N}]+/gu, '_').slice(0, 80) || 'resultado'}.${extension}`

export function saveBlob(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = name
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

const SUMMARY = [
  'n',
  'Ausentes',
  'Media',
  'Desviación estándar',
  'Mínimo',
  'Q1',
  'Mediana',
  'Q3',
  'Máximo',
]

/** En el resumen descriptivo solo se ven las columnas esenciales; el CSV las conserva todas. */
export function shortTable(table: ChatTable): ChatTable {
  if (!SUMMARY.every((name) => table.columnas.includes(name))) return table
  const shown = table.columnas.flatMap((name, i) =>
    /^(IC |Q1$|Q3$)/.test(name) ||
    (name === 'Ausentes' && table.filas.every((row) => !row[i]))
      ? []
      : [i],
  )
  return {
    ...table,
    columnas: shown.map((i) => table.columnas[i]),
    filas: table.filas.map((row) => shown.map((i) => row[i])),
  }
}

/** Dos decimales, o cuatro si el valor es menor que 1. */
export function formatCell(
  value: ChatTable['filas'][number][number],
  column: string,
) {
  if (value === null) return '—'
  if (
    typeof value !== 'number' ||
    Number.isInteger(value) ||
    /^p($|\s)/i.test(column) ||
    Math.abs(value) < 0.0001
  )
    return formatResult(value, column)
  return value.toLocaleString('es-PE', {
    maximumFractionDigits: Math.abs(value) < 1 ? 4 : 2,
  })
}

export type ResultPart =
  | { kind: 'text'; value: string }
  | { kind: 'tabla' | 'grafico'; analysis: number; position: number }

/** Separa el texto de los marcadores {{tabla:análisis.posición}} que validó el servidor. */
export function splitResults(text: string): ResultPart[] {
  const pieces = text.split(/\{\{(tabla|grafico):(\d+)\.(\d+)\}\}/)
  const parts: ResultPart[] = []
  for (let i = 0; i < pieces.length; i += 4) {
    if (pieces[i].trim()) parts.push({ kind: 'text', value: pieces[i] })
    if (i + 1 < pieces.length)
      parts.push({
        kind: pieces[i + 1] as 'tabla' | 'grafico',
        analysis: Number(pieces[i + 2]),
        position: Number(pieces[i + 3]),
      })
  }
  return parts
}
