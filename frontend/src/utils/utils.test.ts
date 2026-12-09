import { describe, expect, it } from 'vitest'
import { formatCurrency, paiseToRupees, rupeesToPaise } from './currency'
import { formatDateTime, formatOverdueDuration } from './date'
import { formatEligibilityReason, formatStatus } from './status'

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
    expect(formatEligibilityReason('outstanding balance exceeds 10000 paise')).toContain('₹100.00')
  })

  it('formats overdue durations clearly from due timestamps', () => {
    const baseMs = Date.parse('2025-01-10T10:00:00Z')
    expect(formatOverdueDuration('2025-01-08T10:00:00Z', baseMs)).toBe('2 days overdue')
    expect(formatOverdueDuration('2025-01-10T07:00:00Z', baseMs)).toBe('3 hours overdue')
    expect(formatOverdueDuration('2025-01-10T09:45:00Z', baseMs)).toBe('Under 1 hour')
  })
})
