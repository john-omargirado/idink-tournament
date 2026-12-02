import { apiRequest, clearSessionToken, setSessionToken } from './client'

export interface AuthStatus {
  setup_complete: boolean
}

interface LoginResponse {
  session_token: string
  expires_at: string
}

interface SetupResponse {
  recovery_code: string
}

export function getAuthStatus(): Promise<AuthStatus> {
  return apiRequest('/api/auth/status', { includeSession: false })
}

export function setupPin(pin: string): Promise<SetupResponse> {
  return apiRequest('/api/auth/setup', {
    method: 'POST',
    body: JSON.stringify({ pin }),
    contentType: 'application/json',
    includeSession: false,
  })
}

export async function login(pin: string): Promise<void> {
  const response = await apiRequest<LoginResponse>('/api/auth/login', {
    method: 'POST',
    body: JSON.stringify({ pin }),
    contentType: 'application/json',
    includeSession: false,
  })
  setSessionToken(response.session_token)
}

export function logout(): Promise<void> {
  return apiRequest<void>('/api/auth/logout', { method: 'POST' }).finally(clearSessionToken)
}

export function recoverPin(recoveryCode: string, pin: string): Promise<void> {
  return apiRequest<void>('/api/auth/recover', {
    method: 'POST',
    body: JSON.stringify({ recovery_code: recoveryCode, pin }),
    contentType: 'application/json',
    includeSession: false,
  })
}
