import { useEffect, useState } from 'react'

const QUERY = '(max-width: 900px)'

/** Pantalla angosta: el menú lateral pasa a ser un desplegable. Coincide con index.css. */
export function useCompact() {
  const [compact, setCompact] = useState(() => window.matchMedia(QUERY).matches)
  useEffect(() => {
    const query = window.matchMedia(QUERY)
    const change = () => setCompact(query.matches)
    query.addEventListener('change', change)
    return () => query.removeEventListener('change', change)
  }, [])
  return compact
}
