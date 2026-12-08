import type { ChatTable } from '../types/chat'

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
