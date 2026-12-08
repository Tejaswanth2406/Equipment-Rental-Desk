import type { Item } from './item'

export type LoanStatus = 'RESERVED' | 'CHECKED_OUT' | 'RETURNED' | 'CANCELLED' | 'EXPIRED'

export interface Loan {
  id: string
  member_id: string
  item_id: string
  status: LoanStatus
  reserved_at: string
  checked_out_at: string | null
  due_at: string | null
  returned_at: string | null
  fee_charged_paise: number
}

export interface LoanStatement {
  loan: Loan
  item: Item
  overdue: boolean
}
