export type ItemStatus = 'AVAILABLE' | 'RESERVED' | 'CHECKED_OUT' | 'UNDER_MAINTENANCE'

export interface Item {
  id: string
  name: string
  category: string
  replacement_value_paise: number
  condition_note: string | null
  status: ItemStatus
}

export interface ItemCreate {
  name: string
  category: string
  replacement_value_paise: number
  condition_note?: string | null
}

export type ItemUpdate = Partial<Omit<ItemCreate, 'replacement_value_paise'> & {
  replacement_value_paise?: number
}>
