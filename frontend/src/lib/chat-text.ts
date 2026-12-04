import type { ProjectFile } from '../types/chat'

export function statisticalTypeLabel(type: string): string {
  return (
    (
      {
        identifier: 'Identificador probable',
        temporal: 'Temporal probable',
        categorical_or_ordinal: 'Categórica u ordinal',
        quantitative: 'Cuantitativa probable',
        categorical: 'Categórica probable',
        mixed: 'Mixta; requiere aclaración',
        unknown: 'Sin datos para inferir',
      } as Record<string, string>
    )[type] || type
  )
}

export function visibleChatText(
  text: string,
  files: ProjectFile[],
  runIds: string[] = [],
  technical = false,
): string {
  // Solo presentación de texto legado; no modificar el mensaje persistido.
  if (!technical) {
    text = text.replace(
      /https?:\/\/[^\s)`]+\/storage\/v1\/object\/[^\s)`]+/gi,
      'recurso privado',
    )
    text = text.replace(
      /\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}(?:\/[^\s)`]+)+/gi,
      'archivo privado',
    )
  }
  text = text.replace(
    /(?:ejecutad[oa] bajo el\s+)?run_id\s*[:=]?\s*archivo del proyecto/gi,
    '',
  )
  for (const file of files) text = text.split(file.id).join(file.original_name)
  if (!technical) {
    text = text.replace(
      /\brun_id`?\s*[:=]?\s*`?[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}`?/gi,
      'ejecución guardada',
    )
    text = text.replace(
      /\b\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?\b/g,
      'fecha de la ejecución',
    )
  }
  return text.replace(
    /\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b/gi,
    (id) => (technical && runIds.includes(id) ? id : 'archivo del proyecto'),
  )
}

function plainWords(text: string): string[] {
  return (
    text
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .toLowerCase()
      .match(/[\p{L}\p{N}_]+/gu) ?? []
  )
}

/** Preguntas que no repiten la prosa: el mismo texto no se muestra dos veces. */
export function distinctQuestions(
  content: string,
  questions: string[],
): string[] {
  const prose = ` ${plainWords(content).join(' ')} `
  const asked = content.match(/[^.!?¿\n]*\?/g) ?? []
  return questions.filter((question) => {
    const words = plainWords(question)
    if (!words.length || prose.includes(` ${words.join(' ')} `)) return false
    const own = new Set(words)
    return !asked.some((sentence) => {
      const other = new Set(plainWords(sentence))
      const shared = [...own].filter((word) => other.has(word)).length
      const union = new Set([...own, ...other]).size
      return union > 0 && shared / union >= 0.7
    })
  })
}

/**
 * Los avisos operativos solo acompañan propuestas (alternativas parciales o únicas).
 * Las respuestas conversacionales históricas pueden traer descargos genéricos del
 * proveedor; ya no se generan y no se muestran como bloque de advertencias.
 */
export function proposalWarnings(
  messageType: string,
  warnings: string[] | undefined,
): string[] {
  return messageType === 'proposal' ? (warnings ?? []) : []
}
