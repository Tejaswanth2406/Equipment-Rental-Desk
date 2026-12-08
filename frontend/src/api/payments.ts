import { apiRequest } from './client'
import type { Payment, PaymentCreate } from '../types/payment'

export const createPayment = (memberId: string, payload: PaymentCreate) =>
  apiRequest<Payment>(`/members/${memberId}/payments`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
