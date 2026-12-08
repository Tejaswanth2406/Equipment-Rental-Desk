import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, apiRequest } from './client'

afterEach(() => vi.restoreAllMocks())

describe('API client', () => {
  it('returns a successful JSON response', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: '1' }), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    })))
    await expect(apiRequest<{ id: string }>('/items')).resolves.toEqual({ id: '1' })
  })

  it('maps backend error envelopes to ApiError', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({
      error: { code: 'item_unavailable', message: 'Item is not available.' },
    }), { status: 409 })))
    await expect(apiRequest('/items/1/reserve')).rejects.toMatchObject({
      name: 'ApiError',
      status: 409,
      code: 'item_unavailable',
    } satisfies Partial<ApiError>)
  })

  it('maps network failure to ApiError', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline')))
    await expect(apiRequest('/members')).rejects.toMatchObject({
      code: 'network_error',
      status: 0,
    })
  })
})
