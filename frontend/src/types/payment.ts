export interface Payment {
  id: string
  member_id: string
  amount_paise: number
  transaction_type: 'FEE_PAYMENT' | 'WALLET_TOP_UP'
  paid_at: string
  note: string | null
}

export interface PaymentCreate {
  amount_paise: number
  note?: string | null
}
