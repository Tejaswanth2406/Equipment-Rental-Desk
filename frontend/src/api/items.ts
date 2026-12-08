import { apiRequest } from './client'
import type { Item, ItemCreate, ItemUpdate } from '../types/item'

export interface ItemListParams {
  search?: string
  category?: string
  available_only?: boolean
  limit?: number
  offset?: number
}

export function listItems(params: ItemListParams = {}) {
  const query = new URLSearchParams()
  if (params.search) query.set('search', params.search)
  if (params.category) query.set('category', params.category)
  if (params.available_only) query.set('available_only', 'true')
  query.set('limit', String(params.limit ?? 100))
  query.set('offset', String(params.offset ?? 0))
  return apiRequest<Item[]>(`/items?${query}`)
}
export const getItem = (id: string) => apiRequest<Item>(`/items/${id}`)
export const createItem = (payload: ItemCreate) =>
  apiRequest<Item>('/items', { method: 'POST', body: JSON.stringify(payload) })
export const updateItem = (id: string, payload: ItemUpdate) =>
  apiRequest<Item>(`/items/${id}`, { method: 'PATCH', body: JSON.stringify(payload) })
export const reserveItem = (id: string, memberId: string) =>
  apiRequest<import('../types/loan').Loan>(`/items/${id}/reserve`, {
    method: 'POST', body: JSON.stringify({ member_id: memberId }),
  })
export const checkoutItem = (id: string, memberId: string) =>
  apiRequest<import('../types/loan').Loan>(`/items/${id}/checkout`, {
    method: 'POST', body: JSON.stringify({ member_id: memberId }),
  })
export const placeMaintenance = (id: string) =>
  apiRequest<Item>(`/items/${id}/maintenance`, { method: 'POST' })
export const releaseMaintenance = (id: string) =>
  apiRequest<Item>(`/items/${id}/maintenance`, { method: 'DELETE' })
