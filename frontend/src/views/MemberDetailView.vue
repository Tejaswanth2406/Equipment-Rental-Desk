<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { getMemberStatement, suspendMember, reactivateMember, updateMember } from '../api/members'
import { ApiError } from '../api/client'
import type { MemberStatement } from '../types/member'
import LoadingState from '../components/common/LoadingState.vue'
import AppAlert from '../components/common/AppAlert.vue'
import AppModal from '../components/common/AppModal.vue'
import EmptyState from '../components/common/EmptyState.vue'
import { formatCurrency } from '../utils/currency'
import { formatEligibilityReason, formatStatus } from '../utils/status'
import { formatDate, formatDateTime } from '../utils/date'

const route = useRoute()
const statement = ref<MemberStatement | null>(null)
const loading = ref(true)
const profileBusy = ref(false)
const statusBusy = ref(false)
const error = ref('')
const modalError = ref('')
const success = ref('')
const editOpen = ref(false)
const editName = ref('')
const editPhone = ref('')
const activeLoans = computed(() => statement.value?.loans.filter(({ loan }) => loan.status === 'RESERVED' || loan.status === 'CHECKED_OUT') ?? [])
let statementRequest = 0

async function load() {
  const request = ++statementRequest
  const memberId = String(route.params.id)
  loading.value = true
  error.value = ''
  statement.value = null
  try {
    const result = await getMemberStatement(memberId)
    if (request === statementRequest) statement.value = result
  } catch (caught) {
    if (request === statementRequest) error.value = caught instanceof ApiError ? caught.message : 'Unable to load member statement.'
  } finally {
    if (request === statementRequest) loading.value = false
  }
}
onMounted(load)
watch(() => route.params.id, load)

function openEdit() {
  if (!statement.value) return
  modalError.value = ''
  editName.value = statement.value.member.name
  editPhone.value = statement.value.member.phone
  editOpen.value = true
}

function closeEdit() {
  if (!profileBusy.value) {
    editOpen.value = false
    modalError.value = ''
  }
}

async function saveEdit() {
  if (!statement.value || profileBusy.value || statusBusy.value) return
  error.value = ''
  modalError.value = ''
  success.value = ''
  if (!editName.value.trim() || !/^\+?[1-9][0-9]{6,14}$/.test(editPhone.value.trim())) {
    modalError.value = 'Enter a name and a valid phone number.'
    return
  }
  const memberId = statement.value.member.id
  profileBusy.value = true
  try {
    await updateMember(memberId, { name: editName.value.trim(), phone: editPhone.value.trim() })
    success.value = 'Member profile updated.'
    editOpen.value = false
    if (String(route.params.id) === memberId) await load()
  } catch (caught) {
    if (String(route.params.id) === memberId) {
      modalError.value = caught instanceof ApiError ? caught.message : 'Unable to update member.'
    }
  } finally {
    profileBusy.value = false
  }
}
async function toggleStatus() {
  if (!statement.value || statusBusy.value || profileBusy.value) return
  error.value = ''
  success.value = ''
  const memberId = statement.value.member.id
  const suspending = statement.value.member.status === 'ACTIVE'
  if (suspending && !window.confirm(`Suspend ${statement.value.member.name}?`)) return
  statusBusy.value = true
  try {
    if (suspending) await suspendMember(memberId)
    else await reactivateMember(memberId)
    success.value = 'Member status updated.'
    if (String(route.params.id) === memberId) await load()
  } catch (caught) {
    if (String(route.params.id) === memberId) {
      error.value = caught instanceof ApiError ? caught.message : 'Unable to update member status.'
    }
  } finally {
    statusBusy.value = false
  }
}
</script>

<template>
  <div class="page">
    <LoadingState v-if="loading" label="Loading member details..." />
    <template v-else>
      <div v-if="error && !statement" class="panel error-recovery-panel">
        <div class="page-heading">
          <div><p class="eyebrow">Member details</p><h1>Member</h1></div>
          <RouterLink class="button" to="/members">Back to members</RouterLink>
        </div>
        <AppAlert type="error" :message="error" />
        <button class="button primary" type="button" @click="load">Retry</button>
      </div>
      <AppAlert v-else-if="error" type="error" :message="error" />
      <AppAlert v-if="success" type="success" :message="success" />
      <template v-if="statement">
        <div class="page-heading">
          <div><p class="eyebrow">Member details</p><h1>{{ statement.member.name }}</h1></div>
          <div class="row-actions">
            <RouterLink class="button" to="/members">Back to members</RouterLink>
            <button class="button" type="button" :disabled="profileBusy || statusBusy" @click="load">Refresh</button>
            <button class="button" type="button" :disabled="profileBusy || statusBusy" @click="openEdit">Edit</button>
            <button class="button" type="button" :disabled="profileBusy || statusBusy" @click="toggleStatus">
              {{ statusBusy ? 'Updating...' : statement.member.status === 'ACTIVE' ? 'Suspend' : 'Reactivate' }}
            </button>
          </div>
        </div>
        <div class="detail-grid">
          <article class="panel">
            <h2>Profile</h2>
            <dl>
              <dt>Phone</dt><dd>{{ statement.member.phone }}</dd>
              <dt>Status</dt><dd><span class="status" :class="statement.member.status.toLowerCase()">{{ formatStatus(statement.member.status) }}</span></dd>
              <dt>Joined</dt><dd>{{ formatDate(statement.member.joined_at) }}</dd>
              <dt>Outstanding balance</dt>
              <dd class="row-actions">
                <span>{{ formatCurrency(statement.member.fee_balance_paise) }}</span>
                <RouterLink v-if="statement.member.fee_balance_paise > 0" class="button small" to="/payments">Record payment</RouterLink>
              </dd>
              <dt>Wallet balance</dt>
              <dd class="row-actions">
                <span>{{ formatCurrency(statement.member.wallet_balance_paise) }}</span>
                <RouterLink class="button small" to="/payments">Add funds</RouterLink>
              </dd>
            </dl>
          </article>
          <article class="panel">
            <h2>Rental eligibility</h2>
            <p v-if="!statement.eligibility_reasons.length" class="success-text">No eligibility restrictions returned.</p>
            <div v-else class="eligibility-block">
              <p class="eligibility-heading">Why this member cannot borrow:</p>
              <ul class="eligibility-list">
                <li v-for="reason in statement.eligibility_reasons" :key="reason">{{ formatEligibilityReason(reason) }}</li>
              </ul>
            </div>
          </article>
        </div>
        <article class="panel section-panel">
          <h2>Active loans</h2>
          <EmptyState v-if="!activeLoans.length" title="No active loans" />
          <div v-else class="table-wrap">
            <table>
              <thead><tr><th>Item</th><th>Status</th><th>Reserved</th><th>Due</th><th>Overdue</th></tr></thead>
              <tbody>
                <tr v-for="entry in activeLoans" :key="entry.loan.id">
                  <td><RouterLink :to="`/equipment/${entry.item.id}`"><strong>{{ entry.item.name }}</strong></RouterLink></td>
                  <td><span class="status" :class="entry.loan.status.toLowerCase()">{{ formatStatus(entry.loan.status) }}</span></td>
                  <td>{{ formatDateTime(entry.loan.reserved_at) }}</td>
                  <td>{{ entry.loan.due_at ? formatDateTime(entry.loan.due_at) : '-' }}</td>
                  <td><span v-if="entry.overdue" class="status overdue">Yes</span><span v-else>No</span></td>
                </tr>
              </tbody>
            </table>
          </div>
        </article>
        <article class="panel section-panel">
          <h2>Rental history</h2>
          <EmptyState v-if="!statement.loans.length" title="No rental history" />
          <div v-else class="table-wrap">
            <table>
              <thead><tr><th>Item</th><th>Status</th><th>Reserved</th><th>Returned</th><th>Fee charged</th></tr></thead>
              <tbody>
                <tr v-for="entry in statement.loans" :key="entry.loan.id">
                  <td><RouterLink :to="`/equipment/${entry.item.id}`">{{ entry.item.name }}</RouterLink></td>
                  <td><span class="status" :class="entry.loan.status.toLowerCase()">{{ formatStatus(entry.loan.status) }}</span></td>
                  <td>{{ formatDateTime(entry.loan.reserved_at) }}</td>
                  <td>{{ entry.loan.returned_at ? formatDateTime(entry.loan.returned_at) : '-' }}</td>
                  <td>{{ formatCurrency(entry.loan.fee_charged_paise) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </article>
        <article class="panel section-panel">
          <h2>Wallet transaction history</h2>
          <EmptyState v-if="!statement.payments.length" title="No transactions" />
          <div v-else class="table-wrap">
            <table>
              <thead><tr><th>Type</th><th>Amount</th><th>Date</th><th>Note</th></tr></thead>
              <tbody>
                <tr v-for="payment in statement.payments" :key="payment.id">
                  <td>{{ payment.transaction_type === 'WALLET_TOP_UP' ? 'Wallet top-up' : 'Fee payment' }}</td>
                  <td>{{ formatCurrency(payment.amount_paise) }}</td>
                  <td>{{ formatDateTime(payment.paid_at) }}</td>
                  <td>{{ payment.note ?? '-' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </article>
      </template>
    </template>
    <AppModal :open="editOpen" title="Edit member" @close="closeEdit">
      <form class="form" @submit.prevent="saveEdit">
        <AppAlert v-if="modalError" type="error" :message="modalError" />
        <label>Name<input v-model="editName" required :disabled="profileBusy" /></label>
        <label>Phone<input v-model="editPhone" required :disabled="profileBusy" /></label>
        <div class="modal-actions">
          <button class="button" type="button" :disabled="profileBusy" @click="closeEdit">Cancel</button>
          <button class="button primary" type="submit" :disabled="profileBusy">{{ profileBusy ? 'Saving...' : 'Save' }}</button>
        </div>
      </form>
    </AppModal>
  </div>
</template>
