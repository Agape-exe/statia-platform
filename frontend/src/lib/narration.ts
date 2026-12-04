/** Marcadores de la narración: {{tabla:N}} y {{grafico:N}} (también «gráfico»). */
const MARKER = /\{\{\s*(tabla|gr[aá]fico)\s*:\s*(\d{1,3})\s*\}\}/gi

export type NarrationSegment =
  { kind: 'text'; value: string } | { kind: 'marker'; key: string }

export function markerKey(kind: string, number: string): string {
  return `${kind.toLowerCase().startsWith('t') ? 'tabla' : 'grafico'}:${Number(number)}`
}

/** Separa la prosa de los marcadores sin interpretar HTML: cada parte se pinta por separado. */
export function splitNarration(text: string): NarrationSegment[] {
  const segments: NarrationSegment[] = []
  let last = 0
  for (const match of text.matchAll(MARKER)) {
    const start = match.index ?? 0
    if (start > last)
      segments.push({ kind: 'text', value: text.slice(last, start) })
    segments.push({ kind: 'marker', key: markerKey(match[1], match[2]) })
    last = start + match[0].length
  }
  if (last < text.length)
    segments.push({ kind: 'text', value: text.slice(last) })
  return segments.filter((s) => s.kind === 'marker' || s.value.trim())
}

/** Claves de los marcadores que la narración ya muestra. */
export function shownMarkers(texts: string[]): Set<string> {
  return new Set(
    texts.flatMap((text) =>
      splitNarration(text).flatMap((s) => (s.kind === 'marker' ? [s.key] : [])),
    ),
  )
}
