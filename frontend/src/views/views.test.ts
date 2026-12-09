import { describe, expect, it, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { listItems } from '../api/items'
import { listMembers } from '../api/members'
import { listOverdueLoans } from '../api/loans'
import DashboardView from './DashboardView.vue'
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
    { id: 'm1', name: 'Asha', phone: '+919876543210', joined_at: '2025-01-01T10:00:00Z', status: 'ACTIVE', fee_balance_paise: 500, wallet_balance_paise: 500 },
  ]),
  getMemberStatement: vi.fn().mockResolvedValue({
    member: { id: 'm1', name: 'Asha', phone: '+919876543210', joined_at: '2025-01-01T10:00:00Z', status: 'ACTIVE', fee_balance_paise: 500, wallet_balance_paise: 500 },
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
  addWalletFunds: vi.fn(),
  createPayment: vi.fn().mockResolvedValue({ id: 'p1', member_id: 'm1', amount_paise: 500, transaction_type: 'FEE_PAYMENT', paid_at: '2025-01-01T10:00:00Z', note: null }),
}))
vi.mock('../api/loans', () => ({
  listOverdueLoans: vi.fn().mockResolvedValue([]),
  returnLoan: vi.fn(),
  cancelLoan: vi.fn(),
}))

beforeEach(() => vi.clearAllMocks())

describe('important frontend views', () => {
  it('renders dashboard summaries from the loaded API records', async () => {
    vi.mocked(listItems).mockResolvedValueOnce([
      {
        id: 'item-1',
        name: 'Hand tools',
        category: 'Tools',
        replacement_value_paise: 12000,
        condition_note: null,
        status: 'AVAILABLE',
      },
      {
        id: 'item-2',
        name: 'Garden cart',
        category: 'Garden',
        replacement_value_paise: 45000,
        condition_note: null,
        status: 'CHECKED_OUT',
      },
    ])
    vi.mocked(listMembers).mockResolvedValueOnce([
      {
        id: 'm1',
        name: 'Asha',
        phone: '+919876543210',
        joined_at: '2025-01-01T10:00:00Z',
        status: 'ACTIVE',
        fee_balance_paise: 750,
        wallet_balance_paise: 0,
      },
    ])
    vi.mocked(listOverdueLoans).mockResolvedValueOnce([])

    const wrapper = mount(DashboardView, {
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

    expect(wrapper.text()).toContain('Available equipment')
    expect(wrapper.text()).toContain('Of 2 loaded equipment records')
    expect(wrapper.text()).toContain('Active rentals')
    expect(wrapper.text()).toContain('Total equipment')
    expect(wrapper.text()).toContain('Under maintenance')
    expect(wrapper.text()).toContain('Active members')
    expect(wrapper.text()).toContain('₹7.50')
    expect(wrapper.text()).toContain('Across 1 loaded member record')
    expect(wrapper.find('a[href="/rentals"]').exists()).toBe(true)
  })

  it('shows empty inventory guidance and supports retry after dashboard API failure', async () => {
    vi.mocked(listItems).mockRejectedValueOnce(new Error('Network down'))

    const wrapper = mount(DashboardView, {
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
    expect(wrapper.text()).toContain('Unable to load dashboard data.')

    vi.mocked(listItems).mockResolvedValueOnce([])
    vi.mocked(listMembers).mockResolvedValueOnce([])
    vi.mocked(listOverdueLoans).mockResolvedValueOnce([])

    const retryButton = wrapper.findAll('button').find((button) => button.text() === 'Retry')
    expect(retryButton).toBeDefined()
    await retryButton!.trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('No equipment in inventory')
    expect(wrapper.text()).toContain('Total equipment')
  })

  it('renders the supported rental action controls', async () => {
    const wrapper = mount(RentalsView, {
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
    const wrapper = mount(MemberDetailView, {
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
    expect(wrapper.text()).toContain('Asha')
    expect(wrapper.text()).toContain('No eligibility restrictions returned.')
    expect(wrapper.text()).toContain('No active loans')
    expect(wrapper.text()).toContain('No rental history')
    expect(wrapper.text()).toContain('No transactions')
  })

  it('renders payment validation for an invalid amount', async () => {
    const wrapper = mount(PaymentsView, {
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
    await wrapper.find('select').setValue('m1')
    const amount = wrapper.find('input[inputmode="decimal"]')
    await amount.setValue('-1')
    await wrapper.find('form').trigger('submit')
    expect(wrapper.text()).toContain('positive amount')
  })
})
