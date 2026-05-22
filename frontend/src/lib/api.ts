import axios, { AxiosError, AxiosInstance } from 'axios'
import { API_BASE_URL } from './env'

/**
 * Typed axios client with:
 * - 30 s timeout
 * - bearer token injection from localStorage
 * - 401 → /login redirect
 * - request-id propagation (sets `X-Request-Id` for traceability)
 * - lightweight error normalization
 */

function makeRequestId() {
  // Simple short id — used purely for tracing log lines back to a request.
  return Math.random().toString(36).slice(2, 10) + Date.now().toString(36)
}

export const client: AxiosInstance = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30_000,
})

client.interceptors.request.use((config) => {
  const token = localStorage.getItem('dm_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  // Attach an idempotent request id for cross-system tracing.
  if (!config.headers['X-Request-Id']) {
    config.headers['X-Request-Id'] = makeRequestId()
  }
  return config
})

client.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('dm_token')
      // Only force-redirect when not already on the login page.
      if (!window.location.pathname.startsWith('/login')) {
        window.location.href = '/login'
      }
    }
    return Promise.reject(error)
  },
)

/**
 * Pull a user-friendly error message out of an axios error or generic error.
 */
export function getErrorMessage(err: unknown, fallback = 'Something went wrong'): string {
  if (err instanceof AxiosError) {
    const detail = (err.response?.data as { detail?: string } | undefined)?.detail
    if (typeof detail === 'string') return detail
    return err.message || fallback
  }
  if (err instanceof Error) return err.message
  return fallback
}

export default client
