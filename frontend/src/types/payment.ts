export interface Payment {
  id: string
  member_id: string
  amount_paise: number
  paid_at: string
  note: string | null
}

export interface PaymentCreate {
  amount_paise: number
  note?: string | null
}
