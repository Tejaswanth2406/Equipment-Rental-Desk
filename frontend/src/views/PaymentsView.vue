<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { listMembers, getMemberStatement } from '../api/members'
import { addWalletFunds, createPayment } from '../api/payments'
import { ApiError } from '../api/client'
import type { Member, MemberStatement } from '../types/member'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import AppAlert from '../components/common/AppAlert.vue'
import { rupeesToPaise, paiseToRupees, formatCurrency } from '../utils/currency'
import { formatDateTime } from '../utils/date'
import { formatStatus } from '../utils/status'

const members = ref<Member[]>([])
const statement = ref<MemberStatement | null>(null)
const memberId = ref('')
const transactionType = ref<'top_up' | 'fee_payment'>('top_up')
const amount = ref('')
const note = ref('')
const membersLoading = ref(false)
const membersError = ref('')
const statementLoading = ref(false)
const statementError = ref('')
const submitting = ref(false)
const error = ref('')
const success = ref('')
let statementRequest = 0
let membersRequest = 0

const statementLoaded = computed(() =>
  !statementLoading.value &&
  !statementError.value &&
  statement.value?.member.id === memberId.value,
)

async function loadMembersList() {
  const request = ++membersRequest
  membersLoading.value = true
  membersError.value = ''
  try {
    const result = await listMembers({ limit: 100, offset: 0 })
    if (request === membersRequest) members.value = result
  } catch (caught) {
    if (request === membersRequest) {
      membersError.value = caught instanceof ApiError ? caught.message : 'Unable to load members.'
    }
  } finally {
    if (request === membersRequest) membersLoading.value = false
  }
}

async function loadStatement(id: string) {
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
}

onMounted(loadMembersList)
watch(memberId, (id) => { void loadStatement(id) })

function fillFullBalance() {
  if (!statement.value) return
  const payableAmount = Math.min(
    statement.value.member.fee_balance_paise,
    statement.value.member.wallet_balance_paise,
  )
  if (payableAmount <= 0) return
  const fullAmount = paiseToRupees(payableAmount)
  if (fullAmount !== null) amount.value = fullAmount
}

async function submitTransaction() {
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
  if (
    transactionType.value === 'fee_payment' &&
    amountPaise > statement.value.member.fee_balance_paise
  ) {
    error.value = 'Payment cannot exceed the current outstanding balance.'
    return
  }
  if (
    transactionType.value === 'fee_payment' &&
    amountPaise > statement.value.member.wallet_balance_paise
  ) {
    error.value = 'Wallet balance is insufficient. Add funds before paying fees.'
    return
  }

  const selectedMemberId = memberId.value
  submitting.value = true
  try {
    const payload = {
      amount_paise: amountPaise,
      note: note.value.trim() || undefined,
    }
    if (transactionType.value === 'top_up') {
      await addWalletFunds(selectedMemberId, payload)
    } else {
      await createPayment(selectedMemberId, payload)
    }
  } catch (caught) {
    submitting.value = false
    error.value = caught instanceof ApiError
      ? caught.message
      : transactionType.value === 'top_up'
        ? 'Unable to add wallet funds.'
        : 'Unable to record payment.'
    return
  }

  success.value = transactionType.value === 'top_up'
    ? 'Wallet funds added successfully.'
    : 'Fee payment recorded successfully.'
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
      members.value = members.value.map((entry) =>
        entry.id === refreshedStatement.member.id ? refreshedStatement.member : entry,
      )
    }
  } catch (caught) {
    if (request === statementRequest && memberId.value === selectedMemberId) {
      statementError.value = caught instanceof ApiError ? caught.message : 'Unable to refresh the member balance.'
      error.value = `The transaction was recorded, but the balance could not be refreshed: ${statementError.value}`
    }
  } finally {
    if (request === statementRequest) statementLoading.value = false
    submitting.value = false
  }
}
</script>

<template>
  <div class="page">
    <div class="page-heading">
      <div><p class="eyebrow">Accounts</p><h1>Wallet &amp; payments</h1></div>
      <button class="button" type="button" :disabled="membersLoading || submitting" @click="loadMembersList">
        {{ membersLoading ? 'Refreshing...' : 'Refresh' }}
      </button>
    </div>
    <div v-if="membersError" class="alert-row">
      <AppAlert type="error" :message="membersError" />
      <button class="button small" type="button" :disabled="membersLoading" @click="loadMembersList">Retry</button>
    </div>
    <AppAlert v-if="error" type="error" :message="error" />
    <AppAlert v-if="success" type="success" :message="success" />
    <div class="panel">
      <form class="form" @submit.prevent="submitTransaction">
        <label>Member
          <select v-model="memberId" required :disabled="membersLoading || submitting">
            <option value="">Select member</option>
            <option v-for="member in members" :key="member.id" :value="member.id">
              {{ member.name }} ({{ formatStatus(member.status) }})
            </option>
          </select>
        </label>
        <label>Transaction
          <select v-model="transactionType" :disabled="submitting">
            <option value="top_up">Add funds to wallet</option>
            <option value="fee_payment">Pay outstanding fees from wallet</option>
          </select>
        </label>
        <LoadingState v-if="statementLoading" label="Loading selected member balance..." />
        <div v-else-if="memberId && statementError" class="alert-row">
          <AppAlert type="error" :message="`Unable to load member balance: ${statementError}`" />
          <button class="button small" type="button" @click="loadStatement(memberId)">Retry</button>
        </div>
        <div v-else-if="statementLoaded && statement">
          <div class="balance-line">
            <div>
              <span>Outstanding fees</span>
              <div class="row-actions balance-meta">
                <span class="status" :class="statement.member.status.toLowerCase()">{{ formatStatus(statement.member.status) }}</span>
                <RouterLink class="inline-action-link" :to="`/members/${statement.member.id}`">View statement</RouterLink>
              </div>
            </div>
            <strong>{{ formatCurrency(statement.member.fee_balance_paise) }}</strong>
          </div>
          <div class="balance-line">
            <span>Wallet balance</span>
            <strong>{{ formatCurrency(statement.member.wallet_balance_paise) }}</strong>
          </div>
          <div v-if="transactionType === 'fee_payment'" class="row-actions">
            <button
              v-if="statement.member.fee_balance_paise > 0 && statement.member.wallet_balance_paise > 0"
              class="button small"
              type="button"
              :disabled="submitting"
              @click="fillFullBalance"
            >
              Fill payable amount
            </button>
          </div>
        </div>
        <p v-if="statementLoaded && statement && transactionType === 'fee_payment' && statement.member.wallet_balance_paise === 0" class="data-note">
          This wallet is empty. Add funds before recording a fee payment.
        </p>
        <p v-else-if="statementLoaded && statement && transactionType === 'fee_payment' && statement.member.fee_balance_paise === 0" class="data-note">
          This member currently has no outstanding fees to settle.
        </p>
        <label>Amount (₹)<input v-model="amount" inputmode="decimal" placeholder="0.00" required /></label>
        <label>Note (optional)<input v-model="note" /></label>
        <button class="button primary" type="submit" :disabled="submitting || !statementLoaded">
          {{ submitting ? 'Processing...' : transactionType === 'top_up' ? 'Add funds to wallet' : 'Pay fees from wallet' }}
        </button>
      </form>
      <p class="data-note">Member list reflects the first 100 member records returned by the API.</p>
    </div>
    <article v-if="statementLoaded && statement" class="panel section-panel">
      <h2>Wallet transaction history</h2>
      <EmptyState v-if="!statement.payments.length" title="No transactions" />
      <div v-else class="table-wrap">
        <table>
          <thead><tr><th>Type</th><th>Amount</th><th>Date</th><th>Note</th></tr></thead>
          <tbody><tr v-for="payment in statement.payments" :key="payment.id">
            <td>{{ payment.transaction_type === 'WALLET_TOP_UP' ? 'Wallet top-up' : 'Fee payment' }}</td>
            <td>{{ formatCurrency(payment.amount_paise) }}</td>
            <td>{{ formatDateTime(payment.paid_at) }}</td>
            <td>{{ payment.note ?? '-' }}</td>
          </tr></tbody>
        </table>
      </div>
    </article>
  </div>
</template>
