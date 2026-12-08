export interface ApiErrorPayload {
  code: string
  message: string
  details?: Record<string, unknown> | unknown[] | null
}

export interface ApiErrorResponse {
  error: ApiErrorPayload
}
