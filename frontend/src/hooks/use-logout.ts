import { useState } from 'react'
import { errorMessage } from '../lib/errors'
import { getSupabase } from '../lib/supabase'

export function useLogout() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  async function logout() {
    setBusy(true)
    setError(null)
    try {
      const { error } = await getSupabase().auth.signOut()
      if (error) throw error
    } catch (error) {
      setError(errorMessage(error))
    } finally {
      setBusy(false)
    }
  }
  return { busy, error, logout }
}
