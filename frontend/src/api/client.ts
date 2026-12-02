export interface ApiErrorPayload {
  error?: {
    code?: string
    message?: string
    details?: Record<string, unknown>
  }
}

export class ApiError extends Error {
  readonly code: string
  readonly details: Record<string, unknown>
  readonly status: number | undefined

  constructor(
    message: string,
    code = 'request_failed',
    details: Record<string, unknown> = {},
    status?: number,
  ) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.details = details
    this.status = status
  }
}

const SESSION_KEY = 'organizer_session_token'

export function getSessionToken(): string | null {
  return sessionStorage.getItem(SESSION_KEY)
}

export function setSessionToken(token: string): void {
  sessionStorage.setItem(SESSION_KEY, token)
}

export function clearSessionToken(): void {
  sessionStorage.removeItem(SESSION_KEY)
}

interface RequestOptions {
  method?: string
  body?: string
  contentType?: string
  includeSession?: boolean
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const headers = new Headers()
  if (options.contentType) headers.set('Content-Type', options.contentType)
  if (options.includeSession !== false) {
    const token = getSessionToken()
    if (token) headers.set('Authorization', `Bearer ${token}`)
  }

  const response = await fetch(path, {
    method: options.method ?? 'GET',
    headers,
    body: options.body,
  })
  if (!response.ok) {
    let payload: ApiErrorPayload = {}
    try {
      payload = (await response.json()) as ApiErrorPayload
    } catch {
      payload = {}
    }
    if (response.status === 401 && options.includeSession !== false) {
      clearSessionToken()
      window.dispatchEvent(new Event('auth-expired'))
    }
    throw new ApiError(
      payload.error?.message ?? `Request failed with status ${response.status}.`,
      payload.error?.code ?? 'request_failed',
      payload.error?.details ?? {},
      response.status,
    )
  }
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

export async function apiDownload(path: string): Promise<Blob> {
  const token = getSessionToken()
  const headers = new Headers()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  const response = await fetch(path, { headers })
  if (!response.ok) {
    throw new ApiError(`Download failed with status ${response.status}.`, 'request_failed', {}, response.status)
  }
  return response.blob()
}
