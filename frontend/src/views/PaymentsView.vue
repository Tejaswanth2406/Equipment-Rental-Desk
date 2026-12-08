<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { listMembers, getMemberStatement } from '../api/members'
import { createPayment } from '../api/payments'
import { ApiError } from '../api/client'
import type { Member, MemberStatement } from '../types/member'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import AppAlert from '../components/common/AppAlert.vue'
import { rupeesToPaise, formatCurrency } from '../utils/currency'
import { formatDateTime } from '../utils/date'

const members = ref<Member[]>([])
const statement = ref<MemberStatement | null>(null)
const memberId = ref('')
const amount = ref('')
const note = ref('')
const membersLoading = ref(false)
const statementLoading = ref(false)
const statementError = ref('')
const submitting = ref(false)
const error = ref('')
const success = ref('')
let statementRequest = 0

const statementLoaded = computed(() =>
  !statementLoading.value &&
  !statementError.value &&
  statement.value?.member.id === memberId.value,
)

onMounted(async () => {
  membersLoading.value = true
  try {
    members.value = await listMembers({ limit: 100, offset: 0 })
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught.message : 'Unable to load members.'
  } finally {
    membersLoading.value = false
  }
})

watch(memberId, async (id) => {
  const request = ++statementRequest
  statement.value = null
  statementError.value = ''
  error.value = ''
  success.value = ''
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
      statementError.value = caught instanceof ApiError ? caught.message : 'Unable to load statement.'
    }
  } finally {
    if (request === statementRequest) statementLoading.value = false
  }
})

async function submitPayment() {
  if (submitting.value) return
  error.value = ''
  success.value = ''
  if (!memberId.value) {
    error.value = 'Select a member.'
    return
  }
  if (!statementLoaded.value || !statement.value) {
    error.value = 'Wait for the selected member balance to load successfully.'
    return
  }
  const amountPaise = rupeesToPaise(amount.value)
  if (amountPaise === null || amountPaise <= 0) {
    error.value = 'Enter a positive amount with no more than two decimal places.'
    return
  }
  if (amountPaise > statement.value.member.fee_balance_paise) {
    error.value = 'Payment cannot exceed the current outstanding balance.'
    return
  }

  const selectedMemberId = memberId.value
  submitting.value = true
  try {
    await createPayment(selectedMemberId, {
      amount_paise: amountPaise,
      note: note.value.trim() || undefined,
    })
  } catch (caught) {
    submitting.value = false
    error.value = caught instanceof ApiError ? caught.message : 'Unable to record payment.'
    return
  }

  success.value = 'Payment recorded successfully.'
  amount.value = ''
  note.value = ''
  statement.value = null
  statementError.value = ''
  const request = ++statementRequest
  statementLoading.value = true
  try {
    const refreshedStatement = await getMemberStatement(selectedMemberId)
    if (request === statementRequest && memberId.value === selectedMemberId) {
      statement.value = refreshedStatement
    }
  } catch (caught) {
    if (request === statementRequest && memberId.value === selectedMemberId) {
      statementError.value = caught instanceof ApiError ? caught.message : 'Unable to refresh the member balance.'
      error.value = `Payment was recorded, but the balance could not be refreshed: ${statementError.value}`
    }
  } finally {
    if (request === statementRequest) statementLoading.value = false
    submitting.value = false
  }
}
</script>

<template>
  <div class="page">
    <div class="page-heading"><div><p class="eyebrow">Accounts</p><h1>Payments</h1></div></div>
    <AppAlert v-if="error" type="error" :message="error" />
    <AppAlert v-if="success" type="success" :message="success" />
    <div class="panel">
      <form class="form" @submit.prevent="submitPayment">
        <label>Member
          <select v-model="memberId" required :disabled="membersLoading || submitting">
            <option value="">Select member</option>
            <option v-for="member in members" :key="member.id" :value="member.id">{{ member.name }}</option>
          </select>
        </label>
        <LoadingState v-if="statementLoading" label="Loading selected member balance..." />
        <AppAlert v-else-if="memberId && statementError" type="error" :message="`Unable to load member balance: ${statementError}`" />
        <div v-else-if="statementLoaded && statement" class="balance-line">
          <span>Outstanding balance</span>
          <strong>{{ formatCurrency(statement.member.fee_balance_paise) }}</strong>
        </div>
        <label>Amount (₹)<input v-model="amount" inputmode="decimal" placeholder="0.00" required /></label>
        <label>Note (optional)<input v-model="note" /></label>
        <button class="button primary" type="submit" :disabled="submitting || !statementLoaded">
          {{ submitting ? 'Recording payment...' : 'Record payment' }}
        </button>
      </form>
    </div>
    <article v-if="statementLoaded && statement" class="panel section-panel">
      <h2>Payment history</h2>
      <EmptyState v-if="!statement.payments.length" title="No payments" />
      <div v-else class="table-wrap">
        <table>
          <thead><tr><th>Amount</th><th>Paid at</th><th>Note</th></tr></thead>
          <tbody><tr v-for="payment in statement.payments" :key="payment.id">
            <td>{{ formatCurrency(payment.amount_paise) }}</td>
            <td>{{ formatDateTime(payment.paid_at) }}</td>
            <td>{{ payment.note ?? '-' }}</td>
          </tr></tbody>
        </table>
      </div>
    </article>
  </div>
</template>
