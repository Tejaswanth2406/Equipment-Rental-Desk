import { apiRequest } from './client'
import type { Member, MemberCreate, MemberStatement, MemberUpdate } from '../types/member'

export interface MemberListParams { limit?: number; offset?: number }

export function listMembers(params: MemberListParams = {}) {
  const query = new URLSearchParams({
    limit: String(params.limit ?? 100),
    offset: String(params.offset ?? 0),
  })
  return apiRequest<Member[]>(`/members?${query}`)
}
export const getMember = (id: string) => apiRequest<Member>(`/members/${id}`)
export const createMember = (payload: MemberCreate) =>
  apiRequest<Member>('/members', { method: 'POST', body: JSON.stringify(payload) })
export const updateMember = (id: string, payload: MemberUpdate) =>
  apiRequest<Member>(`/members/${id}`, { method: 'PATCH', body: JSON.stringify(payload) })
export const suspendMember = (id: string) =>
  apiRequest<Member>(`/members/${id}/suspend`, { method: 'POST' })
export const reactivateMember = (id: string) =>
  apiRequest<Member>(`/members/${id}/reactivate`, { method: 'POST' })
export const getMemberStatement = (id: string) =>
  apiRequest<MemberStatement>(`/members/${id}/statement`)
