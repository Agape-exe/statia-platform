import { getSupabase } from './supabase'

export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

const apiUrl = () =>
  (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '')

const failureMessage =
  'No se pudo completar la solicitud. Comprueba los datos e inténtalo de nuevo.'

async function sessionToken(refresh = false) {
  const auth = getSupabase().auth
  const { data, error } = refresh
    ? await auth.refreshSession()
    : await auth.getSession()
  if (error || !data.session) {
    if (refresh) await auth.signOut({ scope: 'local' })
    throw new ApiError('Tu sesión venció. Vuelve a iniciar sesión.', 401)
  }
  return data.session.access_token
}

function sendWithProgress<T>(
  path: string,
  body: FormData,
  token: string,
  onProgress: (fraction: number) => void,
): Promise<{ status: number; body: T | { detail?: unknown } | null }> {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest()
    request.open('POST', `${apiUrl()}${path}`)
    request.setRequestHeader('Authorization', `Bearer ${token}`)
    // Archivos grandes por conexiones lentas: el servidor también responde «procesando» sin esperar al perfil.
    request.timeout = 15 * 60 * 1000
    request.upload.onprogress = (event) => {
      if (event.lengthComputable && event.total)
        onProgress(Math.min(1, event.loaded / event.total))
    }
    request.onload = () => {
      let parsed: T | { detail?: unknown } | null = null
      try {
        parsed = request.responseText ? JSON.parse(request.responseText) : null
      } catch {
        parsed = null
      }
      resolve({ status: request.status, body: parsed })
    }
    request.onerror = () =>
      reject(
        new ApiError(
          'La conexión con la API se interrumpió durante la subida. Comprueba la conexión y vuelve a intentarlo.',
          0,
        ),
      )
    request.ontimeout = () =>
      reject(
        new ApiError(
          'La subida superó el tiempo de espera del navegador. Comprueba tu conexión o divide el archivo.',
          0,
        ),
      )
    request.send(body)
  })
}

/** Subida multipart con progreso real de bytes enviados (fetch no lo expone). */
export async function uploadWithProgress<T>(
  path: string,
  body: FormData,
  onProgress: (fraction: number) => void,
): Promise<T> {
  let token = await sessionToken()
  for (let attempt = 0; attempt < 2; attempt++) {
    const response = await sendWithProgress<T>(path, body, token, onProgress)
    if (response.status === 401 && attempt === 0) {
      token = await sessionToken(true)
      onProgress(0)
      continue
    }
    if (response.status < 200 || response.status >= 300) {
      const detail = (response.body as { detail?: unknown } | null)?.detail
      throw new ApiError(
        typeof detail === 'string' ? detail : failureMessage,
        response.status,
      )
    }
    return response.body as T
  }
  throw new ApiError('Tu sesión venció. Vuelve a iniciar sesión.', 401)
}

export async function api<T>(
  path: string,
  init: RequestInit = {},
  blob = false,
): Promise<T> {
  const auth = getSupabase().auth
  const { data, error } = await auth.getSession()
  if (error || !data.session)
    throw new ApiError('Tu sesión venció. Vuelve a iniciar sesión.', 401)
  let token = data.session.access_token
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), 165000)
  try {
    for (let attempt = 0; attempt < 2; attempt++) {
      const response = await fetch(`${apiUrl()}${path}`, {
        ...init,
        signal: controller.signal,
        headers: {
          ...(init.body && !(init.body instanceof FormData)
            ? { 'Content-Type': 'application/json' }
            : {}),
          ...init.headers,
          Authorization: `Bearer ${token}`,
        },
      })
      if (response.status === 401 && attempt === 0) {
        const refreshed = await auth.refreshSession()
        if (refreshed.error || !refreshed.data.session) {
          await auth.signOut({ scope: 'local' })
          throw new ApiError('Tu sesión venció. Vuelve a iniciar sesión.', 401)
        }
        token = refreshed.data.session.access_token
        continue
      }
      if (!response.ok) {
        const body = (await response.json().catch(() => null)) as {
          detail?: unknown
        } | null
        throw new ApiError(
          typeof body?.detail === 'string' ? body.detail : failureMessage,
          response.status,
        )
      }
      return (
        response.status === 204
          ? undefined
          : blob
            ? await response.blob()
            : await response.json()
      ) as T
    }
    throw new ApiError('Tu sesión venció. Vuelve a iniciar sesión.', 401)
  } catch (error) {
    if (error instanceof ApiError) throw error
    throw new ApiError(
      controller.signal.aborted
        ? 'El navegador agotó el tiempo de espera. Consulta el estado guardado antes de reintentar.'
        : 'La conexión con la API se interrumpió o la respuesta no llegó completa. Comprueba la conexión y recupera la solicitud.',
      0,
    )
  } finally {
    clearTimeout(timer)
  }
}
