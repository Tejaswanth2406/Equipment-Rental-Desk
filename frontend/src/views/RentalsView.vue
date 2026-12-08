<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { listItems, reserveItem, checkoutItem } from '../api/items'
import { listMembers, getMemberStatement } from '../api/members'
import { returnLoan, cancelLoan } from '../api/loans'
import { ApiError } from '../api/client'
import type { Item } from '../types/item'
import type { Member, MemberStatement } from '../types/member'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import AppAlert from '../components/common/AppAlert.vue'
import { formatStatus } from '../utils/status'
import { formatDateTime } from '../utils/date'

const items = ref<Item[]>([])
const members = ref<Member[]>([])
const memberId = ref('')
const itemId = ref('')
const action = ref<'reserve' | 'checkout'>('reserve')
const statement = ref<MemberStatement | null>(null)
const loading = ref(false)
const statementLoading = ref(false)
const busy = ref(false)
const error = ref('')
const success = ref('')
let statementRequest = 0

onMounted(async () => {
  loading.value = true
  error.value = ''
  try {
    ;[items.value, members.value] = await Promise.all([
      listItems({ limit: 100, offset: 0 }),
      listMembers({ limit: 100, offset: 0 }),
    ])
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught.message : 'Unable to load rental data.'
  } finally {
    loading.value = false
  }
})

watch(memberId, async (id) => {
  const request = ++statementRequest
  statement.value = null
  error.value = ''
  if (!id) {
    statementLoading.value = false
    return
  }
  statementLoading.value = true
  try {
    const result = await getMemberStatement(id)
    if (request === statementRequest) statement.value = result
  } catch (caught) {
    if (request === statementRequest) {
      error.value = caught instanceof ApiError ? caught.message : 'Unable to load member rentals.'
    }
  } finally {
    if (request === statementRequest) statementLoading.value = false
  }
})

async function performItemAction() {
  if (busy.value) return
  error.value = ''
  success.value = ''
  if (!memberId.value || !itemId.value) {
    error.value = 'Select both a member and an item.'
    return
  }
  const selectedMemberId = memberId.value
  busy.value = true
  try {
    const loan = action.value === 'reserve'
      ? await reserveItem(itemId.value, selectedMemberId)
      : await checkoutItem(itemId.value, selectedMemberId)
    success.value = `${formatStatus(loan.status)} action completed successfully.`
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught.message : 'The rental operation failed.'
    busy.value = false
    return
  }
  try {
    await refreshData(selectedMemberId)
  } catch (caught) {
    error.value = `The action succeeded, but the rental data could not be refreshed: ${caught instanceof ApiError ? caught.message : 'Please reload the page.'}`
  } finally {
    busy.value = false
  }
}

async function returnLoanById(loanId: string) {
  if (busy.value || !window.confirm('Return this loan?')) return
  await runLoanAction(loanId, () => returnLoan(loanId), 'Loan returned successfully.')
}

async function cancelLoanById(loanId: string) {
  if (busy.value || !memberId.value || !window.confirm('Cancel this reservation?')) return
  const selectedMemberId = memberId.value
  await runLoanAction(
    loanId,
    () => cancelLoan(loanId, selectedMemberId),
    'Reservation cancelled successfully.',
  )
}

async function runLoanAction(loanId: string, operation: () => Promise<unknown>, message: string) {
  if (!loanId || busy.value) return
  error.value = ''
  success.value = ''
  const selectedMemberId = memberId.value
  busy.value = true
  try {
    await operation()
    success.value = message
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught.message : 'The rental operation failed.'
    busy.value = false
    return
  }
  try {
    await refreshData(selectedMemberId)
  } catch (caught) {
    error.value = `The action succeeded, but the rental data could not be refreshed: ${caught instanceof ApiError ? caught.message : 'Please reload the page.'}`
  } finally {
    busy.value = false
  }
}

async function refreshData(selectedMemberId: string) {
  const refreshed = await Promise.all([
    getMemberStatement(selectedMemberId),
    listItems({ limit: 100, offset: 0 }),
  ])
  if (memberId.value === selectedMemberId) statement.value = refreshed[0]
  items.value = refreshed[1]
}
</script>

<template>
  <div class="page">
    <div class="page-heading"><div><p class="eyebrow">Operations</p><h1>Rentals</h1></div></div>
    <AppAlert v-if="error" type="error" :message="error" />
    <AppAlert v-if="success" type="success" :message="success" />
    <LoadingState v-if="loading" />
    <div v-else class="panel">
      <div class="form-grid">
        <label>Action
          <select v-model="action" :disabled="busy">
            <option value="reserve">Reserve equipment</option>
            <option value="checkout">Checkout equipment</option>
          </select>
        </label>
        <label>Member
          <select v-model="memberId" :disabled="busy">
            <option value="">Select member</option>
            <option v-for="member in members" :key="member.id" :value="member.id">{{ member.name }}</option>
          </select>
        </label>
        <label>Equipment
          <select v-model="itemId" :disabled="busy">
            <option value="">Select equipment</option>
            <option v-for="item in items" :key="item.id" :value="item.id">{{ item.name }} - {{ formatStatus(item.status) }}</option>
          </select>
        </label>
      </div>
      <button class="button primary" type="button" :disabled="busy" @click="performItemAction">
        {{ busy ? 'Processing...' : 'Perform action' }}
      </button>
    </div>
    <LoadingState v-if="statementLoading" label="Loading member rentals..." />
    <article v-else-if="statement" class="panel section-panel">
      <h2>Active rentals for {{ statement.member.name }}</h2>
      <EmptyState v-if="!statement.loans.some(({ loan }) => loan.status === 'RESERVED' || loan.status === 'CHECKED_OUT')" title="No active rentals" />
      <div v-else class="table-wrap">
        <table>
          <thead><tr><th>Item</th><th>Status</th><th>Reserved / due</th><th>Actions</th></tr></thead>
          <tbody>
            <tr v-for="entry in statement.loans.filter(({ loan }) => loan.status === 'RESERVED' || loan.status === 'CHECKED_OUT')" :key="entry.loan.id">
              <td>{{ entry.item.name }}</td>
              <td>{{ formatStatus(entry.loan.status) }}</td>
              <td>{{ entry.loan.due_at ? formatDateTime(entry.loan.due_at) : formatDateTime(entry.loan.reserved_at) }}</td>
              <td>
                <button v-if="entry.loan.status === 'CHECKED_OUT'" class="button small" type="button" :disabled="busy" @click="returnLoanById(entry.loan.id)">
                  {{ busy ? 'Processing...' : 'Return' }}
                </button>
                <button v-else class="button small" type="button" :disabled="busy" @click="cancelLoanById(entry.loan.id)">
                  {{ busy ? 'Processing...' : 'Cancel' }}
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </article>
  </div>
</template>
