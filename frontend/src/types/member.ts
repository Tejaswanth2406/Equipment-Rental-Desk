import type { Payment } from './payment'

export type MemberStatus = 'ACTIVE' | 'SUSPENDED'

export interface Member {
  id: string
  name: string
  phone: string
  joined_at: string
  status: MemberStatus
  fee_balance_paise: number
  wallet_balance_paise: number
}

export interface MemberCreate {
  name: string
  phone: string
}

export type MemberUpdate = Partial<MemberCreate>

export interface LoanStatementItem {
  loan: import('./loan').Loan
  item: import('./item').Item
  overdue: boolean
}

export interface MemberStatement {
  member: Member
  loans: LoanStatementItem[]
  payments: Payment[]
  eligibility_reasons: string[]
}
