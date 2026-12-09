<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { listOverdueLoans } from '../api/loans'
import { getItem } from '../api/items'
import { getMember } from '../api/members'
import { ApiError } from '../api/client'
import type { Loan } from '../types/loan'
import type { Item } from '../types/item'
import type { Member } from '../types/member'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import AppAlert from '../components/common/AppAlert.vue'
import { formatDateTime, formatOverdueDuration } from '../utils/date'

const loans = ref<Loan[]>([])
const itemsById = ref<Record<string, Item>>({})
const membersById = ref<Record<string, Member>>({})
const loading = ref(true)
const error = ref('')
const resolutionWarning = ref('')
let loadRequest = 0

async function resolveNames<T>(
  ids: string[],
  loadRecord: (id: string) => Promise<T>,
  records: Record<string, T>,
): Promise<number> {
  let failures = 0
  for (let index = 0; index < ids.length; index += 10) {
    const batch = ids.slice(index, index + 10)
    const results = await Promise.allSettled(batch.map((id) => loadRecord(id)))
    results.forEach((result, resultIndex) => {
      if (result.status === 'fulfilled') records[batch[resultIndex]] = result.value
      else failures += 1
    })
  }
  return failures
}

async function loadOverdue() {
  const request = ++loadRequest
  loading.value = true
  error.value = ''
  resolutionWarning.value = ''
  itemsById.value = {}
  membersById.value = {}
  try {
    const loadedLoans = await listOverdueLoans()
    if (request !== loadRequest) return
    loans.value = loadedLoans
    const itemIds = [...new Set(loadedLoans.map((loan) => loan.item_id))]
    const memberIds = [...new Set(loadedLoans.map((loan) => loan.member_id))]
    const resolvedItems: Record<string, Item> = {}
    const resolvedMembers: Record<string, Member> = {}
    const [itemFailures, memberFailures] = await Promise.all([
      resolveNames(itemIds, getItem, resolvedItems),
      resolveNames(memberIds, getMember, resolvedMembers),
    ])
    if (request !== loadRequest) return
    itemsById.value = resolvedItems
    membersById.value = resolvedMembers
    const failedLookups = itemFailures + memberFailures
    if (failedLookups > 0) {
      resolutionWarning.value = 'Some member or equipment names could not be resolved; IDs are shown instead.'
    }
  } catch (caught) {
    if (request === loadRequest) {
      error.value = caught instanceof ApiError ? caught.message : 'Unable to load overdue loans.'
    }
  } finally {
    if (request === loadRequest) loading.value = false
  }
}

onMounted(loadOverdue)

function itemName(id: string) { return itemsById.value[id]?.name ?? id }
function memberName(id: string) { return membersById.value[id]?.name ?? id }
</script>

<template>
  <div class="page">
    <div class="page-heading">
      <div><p class="eyebrow">Attention required</p><h1>Overdue loans</h1></div>
      <button class="button" type="button" :disabled="loading" @click="loadOverdue">
        {{ loading ? 'Refreshing...' : 'Refresh' }}
      </button>
    </div>
    <div v-if="error" class="panel error-recovery-panel">
      <AppAlert type="error" :message="error" />
      <button class="button primary" type="button" :disabled="loading" @click="loadOverdue">Retry</button>
    </div>
    <AppAlert v-if="resolutionWarning" type="info" :message="resolutionWarning" />
    <LoadingState v-if="loading" />
    <EmptyState v-else-if="!error && !loans.length" title="No overdue loans" description="There are no overdue loans returned by the API." />
    <template v-else-if="loans.length">
      <div class="table-wrap">
        <table>
          <thead><tr><th>Member</th><th>Item</th><th>Checked out</th><th>Due date</th><th>Overdue duration</th><th>Status</th></tr></thead>
          <tbody>
            <tr v-for="loan in loans" :key="loan.id">
              <td><RouterLink :to="`/members/${loan.member_id}`"><strong>{{ memberName(loan.member_id) }}</strong></RouterLink></td>
              <td><RouterLink :to="`/equipment/${loan.item_id}`">{{ itemName(loan.item_id) }}</RouterLink></td>
              <td>{{ loan.checked_out_at ? formatDateTime(loan.checked_out_at) : '-' }}</td>
              <td>{{ loan.due_at ? formatDateTime(loan.due_at) : '-' }}</td>
              <td>{{ loan.due_at ? formatOverdueDuration(loan.due_at) : '-' }}</td>
              <td><span class="status overdue">Overdue</span></td>
            </tr>
          </tbody>
        </table>
      </div>
      <p class="data-note">
        Late fees (₹10 per overdue IST calendar day, capped at ₹200 and item replacement value) are calculated and
        charged by the backend when the equipment is returned on the Rentals page.
      </p>
    </template>
  </div>
</template>
