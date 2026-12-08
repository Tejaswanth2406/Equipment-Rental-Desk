import type { ApiErrorPayload } from '../types/api'

export class ApiError extends Error {
  status: number
  code: string
  details?: Record<string, unknown> | unknown[] | null

  constructor(status: number, payload?: ApiErrorPayload) {
    super(payload?.message ?? 'The request could not be completed.')
    this.name = 'ApiError'
    this.status = status
    this.code = payload?.code ?? 'request_failed'
    this.details = payload?.details
  }
}

const DEFAULT_BASE_URL = 'http://127.0.0.1:8000/api/v1'
const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') || DEFAULT_BASE_URL

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  timeoutMs = 15000,
): Promise<T> {
  const controller = new AbortController()
  const timeout = window.setTimeout(() => controller.abort(), timeoutMs)
  const headers = new Headers(options.headers)
  if (options.body) headers.set('Content-Type', 'application/json')

  try {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers,
      signal: controller.signal,
    })

    let body: unknown = null
    const text = await response.text()
    if (text) {
      try {
        body = JSON.parse(text)
      } catch {
        throw new ApiError(response.status, {
          code: 'invalid_response',
          message: 'The server returned an invalid response.',
        })
      }
    }

    if (!response.ok) {
      const envelope = body as { error?: ApiErrorPayload } | null
      throw new ApiError(response.status, envelope?.error)
    }
    return body as T
  } catch (error) {
    if (error instanceof ApiError) throw error
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw new ApiError(0, { code: 'timeout', message: 'The request timed out.' })
    }
    throw new ApiError(0, {
      code: 'network_error',
      message: 'Unable to reach the API. Check your connection and try again.',
    })
  } finally {
    window.clearTimeout(timeout)
  }
}
