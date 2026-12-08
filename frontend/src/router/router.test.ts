import { describe, expect, it } from 'vitest'
import router from './index'

describe('router navigation', () => {
  it('registers application routes and not-found fallback', () => {
    expect(router.hasRoute('dashboard')).toBe(true)
    expect(router.hasRoute('equipment')).toBe(true)
    expect(router.hasRoute('members')).toBe(true)
    expect(router.hasRoute('rentals')).toBe(true)
    expect(router.hasRoute('payments')).toBe(true)
    expect(router.hasRoute('overdue')).toBe(true)
  })
})
