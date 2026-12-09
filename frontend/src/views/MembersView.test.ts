import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { ApiError } from '../api/client'
import { createMember, listMembers } from '../api/members'
import type { Member } from '../types/member'
import MembersView from './MembersView.vue'

vi.mock('../api/members', () => ({
  createMember: vi.fn(),
  listMembers: vi.fn(),
}))

const memberRecord = (id: string, name = `Member ${id}`): Member => ({
  id,
  name,
  phone: '+919876543210',
  joined_at: '2025-01-01T10:00:00Z',
  status: 'ACTIVE',
  fee_balance_paise: 0,
  wallet_balance_paise: 0,
})

const routerLinkStub = {
  props: ['to'],
  template: '<a :href="to"><slot /></a>',
}

function mountMembersView() {
  return mount(MembersView, {
    global: { stubs: { RouterLink: routerLinkStub } },
  })
}

function deferred<T>() {
  let resolve!: (value: T) => void
  const promise = new Promise<T>((res) => { resolve = res })
  return { promise, resolve }
}

beforeEach(() => {
  vi.resetAllMocks()
  vi.mocked(listMembers).mockResolvedValue([])
  vi.mocked(createMember).mockResolvedValue(memberRecord('created'))
})

describe('member list and creation', () => {
  it('prevents duplicate creation and distinguishes a refresh failure from creation failure', async () => {
    const creation = deferred<Member>()
    vi.mocked(createMember).mockReturnValue(creation.promise)
    vi.mocked(listMembers)
      .mockResolvedValueOnce([])
      .mockRejectedValueOnce(new ApiError(503, {
        code: 'members_unavailable',
        message: 'Member list refresh failed.',
      }))

    const wrapper = mountMembersView()
    await flushPromises()
    await wrapper.find('button.primary').trigger('click')
    const inputs = wrapper.findAll('.modal input')
    await inputs[0].setValue('Asha Rao')
    await inputs[1].setValue('+919876543210')

    await wrapper.find('.modal form').trigger('submit')
    await wrapper.find('.modal form').trigger('submit')
    expect(createMember).toHaveBeenCalledTimes(1)
    expect((wrapper.find('.modal button[type="submit"]').element as HTMLButtonElement).disabled).toBe(true)
    expect(wrapper.text()).toContain('Creating...')

    creation.resolve(memberRecord('created', 'Asha Rao'))
    await flushPromises()

    expect(wrapper.text()).toContain('Member created successfully.')
    expect(wrapper.text()).toContain('Member list refresh failed.')
    expect(wrapper.text()).not.toContain('Unable to create member.')
    expect(wrapper.find('.modal').exists()).toBe(false)
  })

  it('ignores a stale page response after a newer pagination request', async () => {
    const initialPage = Array.from({ length: 20 }, (_, index) => memberRecord(`initial-${index}`))
    const stalePage = deferred<Member[]>()
    const latestPage = deferred<Member[]>()
    vi.mocked(listMembers)
      .mockResolvedValueOnce(initialPage)
      .mockReturnValueOnce(stalePage.promise)
      .mockReturnValueOnce(latestPage.promise)

    const wrapper = mountMembersView()
    await flushPromises()
    const pagination = wrapper.findAll('.pagination button')
    await pagination[1].trigger('click')
    await pagination[0].trigger('click')

    latestPage.resolve([memberRecord('fresh', 'Fresh page member')])
    await flushPromises()
    stalePage.resolve([memberRecord('stale', 'Stale page member')])
    await flushPromises()

    expect(wrapper.text()).toContain('Fresh page member')
    expect(wrapper.text()).not.toContain('Stale page member')
  })
})
