import { apiRequest } from './client'
import type { Loan } from '../types/loan'

export const listOverdueLoans = () => apiRequest<Loan[]>('/loans/overdue')
export const returnLoan = (id: string) =>
  apiRequest<Loan>(`/loans/${id}/return`, { method: 'POST' })
export const cancelLoan = (id: string, memberId: string) =>
  apiRequest<Loan>(`/loans/${id}/cancel`, {
    method: 'POST',
    body: JSON.stringify({ member_id: memberId }),
  })
