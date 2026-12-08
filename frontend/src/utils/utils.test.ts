import { describe, expect, it } from 'vitest'
import { formatCurrency, paiseToRupees, rupeesToPaise } from './currency'
import { formatDateTime } from './date'
import { formatStatus } from './status'

describe('shared formatters', () => {
  it('formats integer paise as rupees', () => {
    expect(formatCurrency(100)).toBe('₹1.00')
    expect(formatCurrency(5)).toBe('₹0.05')
    expect(formatCurrency(123456789)).toBe('₹12,34,567.89')
  })

  it('converts decimal rupees safely to paise', () => {
    expect(rupeesToPaise('10.50')).toBe(1050)
    expect(rupeesToPaise('-1')).toBeNull()
    expect(rupeesToPaise('1.001')).toBeNull()
    expect(rupeesToPaise('90071992547409.92')).toBeNull()
    expect(paiseToRupees(1234)).toBe('12.34')
    expect(paiseToRupees(-1)).toBeNull()
  })

  it('formats UTC timestamps in Asia/Kolkata', () => {
    expect(formatDateTime('2025-01-01T10:00:00Z')).toContain('2025')
  })

  it('formats exact backend statuses for display', () => {
    expect(formatStatus('UNDER_MAINTENANCE')).toBe('Under Maintenance')
  })
})
