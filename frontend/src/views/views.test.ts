import { describe, expect, it, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import EquipmentView from './EquipmentView.vue'
import MemberDetailView from './MemberDetailView.vue'
import PaymentsView from './PaymentsView.vue'
import RentalsView from './RentalsView.vue'

vi.mock('../api/items', () => ({
  listItems: vi.fn().mockResolvedValue([]),
  createItem: vi.fn(),
  updateItem: vi.fn(),
  reserveItem: vi.fn(),
  checkoutItem: vi.fn(),
  placeMaintenance: vi.fn(),
  releaseMaintenance: vi.fn(),
}))
vi.mock('../api/members', () => ({
  listMembers: vi.fn().mockResolvedValue([
    { id: 'm1', name: 'Asha', phone: '+919876543210', joined_at: '2025-01-01T10:00:00Z', status: 'ACTIVE', fee_balance_paise: 500 },
  ]),
  getMemberStatement: vi.fn().mockResolvedValue({
    member: { id: 'm1', name: 'Asha', phone: '+919876543210', joined_at: '2025-01-01T10:00:00Z', status: 'ACTIVE', fee_balance_paise: 500 },
    loans: [],
    payments: [],
    eligibility_reasons: [],
  }),
}))
vi.mock('vue-router', async (importOriginal) => {
  const actual = await importOriginal<typeof import('vue-router')>()
  return { ...actual, useRoute: () => ({ params: { id: 'm1' } }) }
})
vi.mock('../api/payments', () => ({
  createPayment: vi.fn().mockResolvedValue({ id: 'p1', member_id: 'm1', amount_paise: 500, paid_at: '2025-01-01T10:00:00Z', note: null }),
}))
vi.mock('../api/loans', () => ({
  listOverdueLoans: vi.fn().mockResolvedValue([]),
  returnLoan: vi.fn(),
  cancelLoan: vi.fn(),
}))

beforeEach(() => vi.clearAllMocks())

describe('important frontend views', () => {
  it('renders the supported rental action controls', async () => {
    const wrapper = mount(RentalsView)
    await flushPromises()
    expect(wrapper.text()).toContain('Reserve equipment')
  })

  it('renders the equipment empty state', async () => {
    const wrapper = mount(EquipmentView, {
      global: {
        stubs: {
          RouterLink: {
            props: ['to'],
            template: '<a :href="to"><slot /></a>',
          },
        },
      },
    })
    await flushPromises()
    expect(wrapper.text()).toContain('No equipment found')
  })

  it('renders a member statement and eligibility state', async () => {
    const wrapper = mount(MemberDetailView)
    await flushPromises()
    expect(wrapper.text()).toContain('Asha')
    expect(wrapper.text()).toContain('No eligibility restrictions returned.')
    expect(wrapper.text()).toContain('No active loans')
    expect(wrapper.text()).toContain('No rental history')
    expect(wrapper.text()).toContain('No payments')
  })

  it('renders payment validation for an invalid amount', async () => {
    const wrapper = mount(PaymentsView)
    await flushPromises()
    await wrapper.find('select').setValue('m1')
    const amount = wrapper.find('input[inputmode="decimal"]')
    await amount.setValue('-1')
    await wrapper.find('form').trigger('submit')
    expect(wrapper.text()).toContain('positive amount')
  })
})
