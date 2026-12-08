import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { reactive } from 'vue'
import { useRoute } from 'vue-router'
import { ApiError } from '../api/client'
import {
  cancelLoan,
  listOverdueLoans,
  returnLoan,
} from '../api/loans'
import {
  checkoutItem,
  createItem,
  getItem,
  listItems,
  placeMaintenance,
  reserveItem,
  updateItem,
} from '../api/items'
import {
  getMember,
  getMemberStatement,
  listMembers,
  reactivateMember,
  suspendMember,
  updateMember,
} from '../api/members'
import { createPayment } from '../api/payments'
import RentalsView from './RentalsView.vue'
import PaymentsView from './PaymentsView.vue'
import EquipmentView from './EquipmentView.vue'
import EquipmentDetailView from './EquipmentDetailView.vue'
import MemberDetailView from './MemberDetailView.vue'
import OverdueView from './OverdueView.vue'

vi.mock('vue-router', () => ({ useRoute: vi.fn() }))
vi.mock('../api/items', () => ({
  listItems: vi.fn(),
  getItem: vi.fn(),
  createItem: vi.fn(),
  updateItem: vi.fn(),
  reserveItem: vi.fn(),
  checkoutItem: vi.fn(),
  placeMaintenance: vi.fn(),
  releaseMaintenance: vi.fn(),
}))
vi.mock('../api/members', () => ({
  listMembers: vi.fn(),
  getMember: vi.fn(),
  getMemberStatement: vi.fn(),
  updateMember: vi.fn(),
  suspendMember: vi.fn(),
  reactivateMember: vi.fn(),
}))
vi.mock('../api/loans', () => ({
  listOverdueLoans: vi.fn(),
  returnLoan: vi.fn(),
  cancelLoan: vi.fn(),
}))
vi.mock('../api/payments', () => ({ createPayment: vi.fn() }))

const route = reactive({ params: { id: 'item-1' } })
const routerLinkStub = {
  props: ['to'],
  template: '<a :href="to"><slot /></a>',
}
const item = (id = 'item-1', status: 'AVAILABLE' | 'RESERVED' | 'CHECKED_OUT' | 'UNDER_MAINTENANCE' = 'AVAILABLE') => ({
  id,
  name: `Equipment ${id}`,
  category: 'Tools',
  replacement_value_paise: 1234,
  condition_note: 'Good condition',
  status,
})
const member = (id = 'member-1', status: 'ACTIVE' | 'SUSPENDED' = 'ACTIVE') => ({
  id,
  name: `Member ${id}`,
  phone: '+919876543210',
  joined_at: '2025-01-01T10:00:00Z',
  status,
  fee_balance_paise: 500,
})
const loan = (id: string, status: 'RESERVED' | 'CHECKED_OUT', itemId = 'item-1') => ({
  loan: {
    id,
    member_id: 'member-1',
    item_id: itemId,
    status,
    reserved_at: '2025-01-01T10:00:00Z',
    checked_out_at: status === 'CHECKED_OUT' ? '2025-01-01T10:00:00Z' : null,
    due_at: status === 'CHECKED_OUT' ? '2025-01-08T10:00:00Z' : null,
    returned_at: null,
    fee_charged_paise: 0,
  },
  item: item(itemId),
  overdue: false,
})
const statement = (memberId = 'member-1', balance = 500, status: 'ACTIVE' | 'SUSPENDED' = 'ACTIVE') => ({
  member: { ...member(memberId, status), fee_balance_paise: balance },
  loans: [],
  payments: [],
  eligibility_reasons: [],
})

function mountView(component: Parameters<typeof mount>[0]) {
  return mount(component, {
    global: { stubs: { RouterLink: routerLinkStub } },
  })
}

function deferred<T>() {
  let resolve!: (value: T) => void
  let reject!: (reason?: unknown) => void
  const promise = new Promise<T>((res, rej) => {
    resolve = res
    reject = rej
  })
  return { promise, resolve, reject }
}

beforeEach(() => {
  vi.clearAllMocks()
  vi.mocked(useRoute).mockReturnValue(route as never)
  route.params.id = 'item-1'
  vi.mocked(listItems).mockResolvedValue([])
  vi.mocked(getItem).mockResolvedValue(item())
  vi.mocked(listMembers).mockResolvedValue([member()])
  vi.mocked(getMember).mockResolvedValue(member())
  vi.mocked(getMemberStatement).mockResolvedValue(statement())
  vi.mocked(createItem).mockResolvedValue(item())
  vi.mocked(updateItem).mockResolvedValue(item())
  vi.mocked(reserveItem).mockResolvedValue(loan('created-loan', 'RESERVED').loan)
  vi.mocked(checkoutItem).mockResolvedValue(loan('created-loan', 'CHECKED_OUT').loan)
  vi.mocked(placeMaintenance).mockResolvedValue(item('item-1', 'UNDER_MAINTENANCE'))
  vi.mocked(returnLoan).mockResolvedValue(loan('returned-loan', 'CHECKED_OUT').loan)
  vi.mocked(cancelLoan).mockResolvedValue(loan('cancelled-loan', 'RESERVED').loan)
  vi.mocked(createPayment).mockResolvedValue({
    id: 'payment-1',
    member_id: 'member-1',
    amount_paise: 100,
    paid_at: '2025-01-01T10:00:00Z',
    note: null,
  })
  vi.mocked(listOverdueLoans).mockResolvedValue([])
  vi.spyOn(window, 'confirm').mockReturnValue(true)
})

afterEach(() => {
  vi.useRealTimers()
  vi.restoreAllMocks()
})

describe('rental workflows', () => {
  it('returns the exact selected loan when multiple checked-out loans exist', async () => {
    vi.mocked(getMemberStatement).mockResolvedValue({
      ...statement(),
      loans: [
        loan('checked-1', 'CHECKED_OUT'),
        loan('checked-2', 'CHECKED_OUT', 'item-2'),
        loan('reserved-1', 'RESERVED', 'item-3'),
      ],
    })
    const wrapper = mountView(RentalsView)
    await flushPromises()
    await wrapper.findAll('select')[1].setValue('member-1')
    await flushPromises()

    const returnButtons = wrapper.findAll('button').filter((button) => button.text() === 'Return')
    expect(returnButtons).toHaveLength(2)
    await returnButtons[1].trigger('click')
    await flushPromises()

    expect(returnLoan).toHaveBeenCalledExactlyOnceWith('checked-2')
    expect(listItems).toHaveBeenCalledTimes(2)
    expect(wrapper.text()).toContain('Active rentals for Member member-1')
  })

  it('cancels the exact selected reservation among multiple active loans', async () => {
    vi.mocked(getMemberStatement).mockResolvedValue({
      ...statement(),
      loans: [
        loan('checked-1', 'CHECKED_OUT'),
        loan('reserved-1', 'RESERVED', 'item-2'),
        loan('reserved-2', 'RESERVED', 'item-3'),
      ],
    })
    const wrapper = mountView(RentalsView)
    await flushPromises()
    await wrapper.findAll('select')[1].setValue('member-1')
    await flushPromises()

    const cancelButtons = wrapper.findAll('button').filter((button) => button.text() === 'Cancel')
    await cancelButtons[1].trigger('click')
    await flushPromises()

    expect(cancelLoan).toHaveBeenCalledExactlyOnceWith('reserved-2', 'member-1')
    expect(wrapper.text()).not.toContain('Return loan')
    expect(wrapper.text()).not.toContain('Cancel reservation')
  })

  it('keeps the selected member and reports API failures for a row action', async () => {
    vi.mocked(getMemberStatement).mockResolvedValue({
      ...statement(),
      loans: [loan('checked-1', 'CHECKED_OUT')],
    })
    vi.mocked(returnLoan).mockRejectedValue(new ApiError(409, {
      code: 'loan_not_returnable',
      message: 'Loan cannot be returned.',
    }))
    const wrapper = mountView(RentalsView)
    await flushPromises()
    await wrapper.findAll('select')[1].setValue('member-1')
    await flushPromises()
    await wrapper.findAll('button').find((button) => button.text() === 'Return')?.trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('Loan cannot be returned.')
    expect((wrapper.findAll('select')[1].element as HTMLSelectElement).value).toBe('member-1')
  })
})

describe('payment workflow', () => {
  async function selectMember(wrapper: ReturnType<typeof mountView>, id = 'member-1') {
    await wrapper.find('select').setValue(id)
    await flushPromises()
  }

  it('submits converted paise and refreshes the statement after success', async () => {
    const wrapper = mountView(PaymentsView)
    await flushPromises()
    await selectMember(wrapper)
    await wrapper.find('input[inputmode="decimal"]').setValue('3.25')
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(createPayment).toHaveBeenCalledExactlyOnceWith('member-1', {
      amount_paise: 325,
      note: undefined,
    })
    expect(getMemberStatement).toHaveBeenCalledTimes(2)
    expect(wrapper.text()).toContain('Payment recorded successfully.')
  })

  it('rejects invalid and excessive amounts without calling the API', async () => {
    const wrapper = mountView(PaymentsView)
    await flushPromises()
    await selectMember(wrapper)
    const amount = wrapper.find('input[inputmode="decimal"]')
    await amount.setValue('1.001')
    await wrapper.find('form').trigger('submit')
    expect(wrapper.text()).toContain('positive amount')
    await amount.setValue('5.01')
    await wrapper.find('form').trigger('submit')
    expect(wrapper.text()).toContain('exceed the current outstanding balance')
    expect(createPayment).not.toHaveBeenCalled()
  })

  it('distinguishes a loaded zero balance from a failed statement request', async () => {
    vi.mocked(getMemberStatement).mockResolvedValue(statement('member-1', 0))
    const wrapper = mountView(PaymentsView)
    await flushPromises()
    await selectMember(wrapper)
    expect(wrapper.text()).toContain('₹0.00')
    await wrapper.find('input[inputmode="decimal"]').setValue('0.01')
    await wrapper.find('form').trigger('submit')
    expect(wrapper.text()).toContain('exceed the current outstanding balance')
    expect(createPayment).not.toHaveBeenCalled()

    vi.mocked(getMemberStatement).mockRejectedValue(new ApiError(404, {
      code: 'member_not_found',
      message: 'Member not found.',
    }))
    const failed = mountView(PaymentsView)
    await flushPromises()
    await selectMember(failed)
    expect(failed.text()).toContain('Unable to load member balance: Member not found.')
    expect((failed.find('button[type="submit"]').element as HTMLButtonElement).disabled).toBe(true)
  })

  it('does not let an older member statement overwrite a rapid later selection', async () => {
    vi.mocked(listMembers).mockResolvedValue([member('member-1'), member('member-2')])
    const first = deferred<ReturnType<typeof statement>>()
    const second = deferred<ReturnType<typeof statement>>()
    vi.mocked(getMemberStatement).mockImplementation((id) =>
      id === 'member-1' ? first.promise : second.promise,
    )
    const wrapper = mountView(PaymentsView)
    await flushPromises()
    await wrapper.find('select').setValue('member-1')
    await wrapper.find('select').setValue('member-2')
    second.resolve(statement('member-2', 2000))
    await flushPromises()
    first.resolve(statement('member-1', 500))
    await flushPromises()

    expect(wrapper.text()).toContain('₹20.00')
    expect(wrapper.text()).not.toContain('₹5.00')
    expect(createPayment).not.toHaveBeenCalled()
  })

  it('keeps payment submission disabled while the selected balance is loading', async () => {
    const pending = deferred<ReturnType<typeof statement>>()
    vi.mocked(getMemberStatement).mockReturnValue(pending.promise)
    const wrapper = mountView(PaymentsView)
    await flushPromises()
    await wrapper.find('select').setValue('member-1')
    await flushPromises()
    expect(wrapper.text()).toContain('Loading selected member balance')
    expect((wrapper.find('button[type="submit"]').element as HTMLButtonElement).disabled).toBe(true)
    pending.resolve(statement())
    await flushPromises()
  })
})

describe('equipment workflow', () => {
  it('converts rupees to integer paise on create and rejects invalid values', async () => {
    const wrapper = mountView(EquipmentView)
    await flushPromises()
    await wrapper.find('button').trigger('click')
    const fields = wrapper.findAll('.modal input')
    await fields[0].setValue('Drill')
    await fields[1].setValue('Tools')
    await fields[2].setValue('12.34')
    await wrapper.find('.modal form').trigger('submit')
    await flushPromises()

    expect(createItem).toHaveBeenCalledExactlyOnceWith({
      name: 'Drill',
      category: 'Tools',
      replacement_value_paise: 1234,
      condition_note: null,
    })

    vi.mocked(createItem).mockClear()
    await wrapper.find('button').trigger('click')
    const invalidFields = wrapper.findAll('.modal input')
    await invalidFields[0].setValue('Drill')
    await invalidFields[1].setValue('Tools')
    for (const invalidAmount of ['0', '-1', '1.001', 'not-a-number']) {
      await invalidFields[2].setValue(invalidAmount)
      await wrapper.find('.modal form').trigger('submit')
      expect(wrapper.text()).toContain('positive replacement value')
    }
    expect(createItem).not.toHaveBeenCalled()
  })

  it('shows existing paise value in rupees while editing', async () => {
    vi.mocked(listItems).mockResolvedValue([item()])
    const wrapper = mountView(EquipmentView)
    await flushPromises()
    await wrapper.findAll('button').find((button) => button.text() === 'Edit')?.trigger('click')
    expect((wrapper.find('.modal input[inputmode="decimal"]').element as HTMLInputElement).value).toBe('12.34')
    await wrapper.find('.modal form').trigger('submit')
    await flushPromises()
    expect(updateItem).toHaveBeenCalledWith('item-1', expect.objectContaining({
      replacement_value_paise: 1234,
    }))
  })

  it('prevents duplicate create submissions while the request is pending', async () => {
    const pending = deferred<ReturnType<typeof item>>()
    vi.mocked(createItem).mockReturnValue(pending.promise)
    const wrapper = mountView(EquipmentView)
    await flushPromises()
    await wrapper.findAll('button').find((button) => button.text() === 'Add equipment')?.trigger('click')
    const fields = wrapper.findAll('.modal input')
    await fields[0].setValue('Drill')
    await fields[1].setValue('Tools')
    await fields[2].setValue('12.34')
    await wrapper.find('.modal form').trigger('submit')
    await wrapper.find('.modal form').trigger('submit')

    expect(createItem).toHaveBeenCalledTimes(1)
    pending.resolve(item())
    await flushPromises()
  })

  it('does not show a member selector for maintenance and blocks duplicate operations', async () => {
    vi.mocked(listItems).mockResolvedValue([item()])
    const operation = deferred<ReturnType<typeof item>>()
    vi.mocked(placeMaintenance).mockReturnValue(operation.promise)
    const wrapper = mountView(EquipmentView)
    await flushPromises()
    await wrapper.findAll('button').find((button) => button.text() === 'Maintenance')?.trigger('click')
    expect(wrapper.find('.modal label').exists()).toBe(false)
    await wrapper.find('.modal button.primary').trigger('click')
    await wrapper.find('.modal button.primary').trigger('click')
    expect(placeMaintenance).toHaveBeenCalledExactlyOnceWith('item-1')
    operation.resolve(item('item-1', 'UNDER_MAINTENANCE'))
    await flushPromises()
  })

  it('debounces search and uses only the latest query', async () => {
    vi.useFakeTimers()
    const wrapper = mountView(EquipmentView)
    await flushPromises()
    const callCount = vi.mocked(listItems).mock.calls.length
    const search = wrapper.find('input[type="search"]')
    await search.setValue('dr')
    await search.setValue('drill')
    await vi.advanceTimersByTimeAsync(299)
    expect(listItems).toHaveBeenCalledTimes(callCount)
    await vi.advanceTimersByTimeAsync(1)
    await flushPromises()
    expect(listItems).toHaveBeenCalledTimes(callCount + 1)
    expect(vi.mocked(listItems).mock.calls.at(-1)?.[0]).toMatchObject({ search: 'drill', offset: 0 })
  })

  it('does not allow a stale equipment search response to replace a newer result', async () => {
    vi.useFakeTimers()
    const stale = deferred<ReturnType<typeof item>[]>()
    const latest = deferred<ReturnType<typeof item>[]>()
    vi.mocked(listItems)
      .mockReturnValueOnce(stale.promise)
      .mockReturnValueOnce(latest.promise)
    const wrapper = mountView(EquipmentView)
    await flushPromises()
    await wrapper.find('input[type="search"]').setValue('new')
    await vi.advanceTimersByTimeAsync(300)
    latest.resolve([item('new-result')])
    await flushPromises()
    stale.resolve([item('stale-result')])
    await flushPromises()

    expect(wrapper.text()).toContain('Equipment new-result')
    expect(wrapper.text()).not.toContain('Equipment stale-result')
  })

  it('retains backend errors on equipment loads', async () => {
    vi.mocked(listItems).mockRejectedValue(new ApiError(500, {
      code: 'server_error',
      message: 'Equipment unavailable.',
    }))
    const wrapper = mountView(EquipmentView)
    await flushPromises()
    expect(wrapper.text()).toContain('Equipment unavailable.')
  })
})

describe('equipment detail view', () => {
  it('shows loading and then item detail values', async () => {
    const pending = deferred<ReturnType<typeof item>>()
    vi.mocked(getItem).mockReturnValue(pending.promise)
    const wrapper = mountView(EquipmentDetailView)
    expect(wrapper.text()).toContain('Loading equipment details')
    pending.resolve(item())
    await flushPromises()

    expect(wrapper.text()).toContain('Equipment item-1')
    expect(wrapper.text()).toContain('Tools')
    expect(wrapper.text()).toContain('Good condition')
    expect(wrapper.text()).toContain('₹12.34')
    expect(wrapper.text()).toContain('Available')
  })

  it('shows a not-found state for a missing item', async () => {
    vi.mocked(getItem).mockRejectedValue(new ApiError(404, {
      code: 'item_not_found',
      message: 'Item not found.',
    }))
    const wrapper = mountView(EquipmentDetailView)
    await flushPromises()
    expect(wrapper.text()).toContain('Equipment not found')
  })

  it('only offers actions matching a reserved item status', async () => {
    vi.mocked(getItem).mockResolvedValue(item('item-1', 'RESERVED'))
    const wrapper = mountView(EquipmentDetailView)
    await flushPromises()
    expect(wrapper.findAll('button').some((button) => button.text() === 'Checkout')).toBe(true)
    expect(wrapper.findAll('button').some((button) => button.text() === 'Reserve')).toBe(false)
    expect(wrapper.findAll('button').some((button) => button.text() === 'Place under maintenance')).toBe(true)
  })

  it('shows a useful API failure for equipment detail retrieval', async () => {
    vi.mocked(getItem).mockRejectedValue(new ApiError(503, {
      code: 'service_unavailable',
      message: 'Equipment service is unavailable.',
    }))
    const wrapper = mountView(EquipmentDetailView)
    await flushPromises()
    expect(wrapper.text()).toContain('Equipment service is unavailable.')
  })
})

describe('member detail view', () => {
  it('requires confirmation to suspend and supports reactivation', async () => {
    route.params.id = 'member-1'
    let status: 'ACTIVE' | 'SUSPENDED' = 'ACTIVE'
    vi.mocked(getMemberStatement).mockImplementation(async () => statement('member-1', 500, status))
    vi.mocked(suspendMember).mockImplementation(async () => {
      status = 'SUSPENDED'
      return member('member-1', status)
    })
    vi.mocked(reactivateMember).mockImplementation(async () => {
      status = 'ACTIVE'
      return member('member-1', status)
    })
    const wrapper = mountView(MemberDetailView)
    await flushPromises()
    vi.mocked(window.confirm).mockReturnValueOnce(false)
    await wrapper.findAll('button').find((button) => button.text() === 'Suspend')?.trigger('click')
    expect(suspendMember).not.toHaveBeenCalled()

    vi.mocked(window.confirm).mockReturnValueOnce(true)
    await wrapper.findAll('button').find((button) => button.text() === 'Suspend')?.trigger('click')
    await flushPromises()
    expect(suspendMember).toHaveBeenCalledExactlyOnceWith('member-1')
    expect(wrapper.findAll('button').some((button) => button.text() === 'Reactivate')).toBe(true)

    await wrapper.findAll('button').find((button) => button.text() === 'Reactivate')?.trigger('click')
    await flushPromises()
    expect(reactivateMember).toHaveBeenCalledExactlyOnceWith('member-1')
    expect(wrapper.findAll('button').some((button) => button.text() === 'Suspend')).toBe(true)
  })

  it('prevents a stale route statement from replacing the newer member', async () => {
    const first = deferred<ReturnType<typeof statement>>()
    const second = deferred<ReturnType<typeof statement>>()
    vi.mocked(getMemberStatement).mockImplementation((id) =>
      id === 'member-1' ? first.promise : second.promise,
    )
    route.params.id = 'member-1'
    const wrapper = mountView(MemberDetailView)
    await flushPromises()
    route.params.id = 'member-2'
    await flushPromises()
    second.resolve(statement('member-2'))
    await flushPromises()
    first.resolve(statement('member-1'))
    await flushPromises()

    expect(wrapper.text()).toContain('Member member-2')
    expect(wrapper.text()).not.toContain('Member member-1')
  })

  it('disables profile editing while an update is running and shows update failures', async () => {
    route.params.id = 'member-1'
    const pending = deferred<ReturnType<typeof member>>()
    vi.mocked(updateMember).mockReturnValue(pending.promise)
    const wrapper = mountView(MemberDetailView)
    await flushPromises()
    await wrapper.findAll('button').find((button) => button.text() === 'Edit')?.trigger('click')
    await wrapper.find('.modal input').setValue('Updated member')
    await wrapper.find('.modal form').trigger('submit')
    expect((wrapper.find('.modal button[type="submit"]').element as HTMLButtonElement).disabled).toBe(true)
    await wrapper.find('.modal form').trigger('submit')
    expect(updateMember).toHaveBeenCalledTimes(1)
    pending.reject(new ApiError(409, { code: 'profile_conflict', message: 'Profile update failed.' }))
    await flushPromises()

    expect(wrapper.text()).toContain('Profile update failed.')
    expect(wrapper.find('.modal').exists()).toBe(true)
    expect((wrapper.find('.modal button[type="submit"]').element as HTMLButtonElement).disabled).toBe(false)
  })
})

describe('overdue resolution', () => {
  it('resolves overdue member and item names by ID rather than loading only the first list page', async () => {
    vi.mocked(listOverdueLoans).mockResolvedValue([{
      id: 'loan-1',
      member_id: 'member-1',
      item_id: 'item-1',
      status: 'CHECKED_OUT',
      reserved_at: '2025-01-01T10:00:00Z',
      checked_out_at: '2025-01-01T10:00:00Z',
      due_at: '2025-01-08T10:00:00Z',
      returned_at: null,
      fee_charged_paise: 0,
    }])
    const wrapper = mountView(OverdueView)
    await flushPromises()
    expect(getMember).toHaveBeenCalledWith('member-1')
    expect(getItem).toHaveBeenCalledWith('item-1')
    expect(wrapper.text()).toContain('Member member-1')
    expect(wrapper.text()).toContain('Equipment item-1')
  })
})
