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
import { formatDateTime } from '../utils/date'

const loans = ref<Loan[]>([])
const itemsById = ref<Record<string, Item>>({})
const membersById = ref<Record<string, Member>>({})
const loading = ref(true)
const error = ref('')
const resolutionWarning = ref('')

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

onMounted(async () => {
  try {
    loans.value = await listOverdueLoans()
    const itemIds = [...new Set(loans.value.map((loan) => loan.item_id))]
    const memberIds = [...new Set(loans.value.map((loan) => loan.member_id))]
    const [itemFailures, memberFailures] = await Promise.all([
      resolveNames(itemIds, getItem, itemsById.value),
      resolveNames(memberIds, getMember, membersById.value),
    ])
    const failedLookups = itemFailures + memberFailures
    if (failedLookups > 0) {
      resolutionWarning.value = 'Some member or equipment names could not be resolved; IDs are shown instead.'
    }
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught.message : 'Unable to load overdue loans.'
  } finally {
    loading.value = false
  }
})

function itemName(id: string) { return itemsById.value[id]?.name ?? id }
function memberName(id: string) { return membersById.value[id]?.name ?? id }
</script>

<template>
  <div class="page">
    <div class="page-heading"><div><p class="eyebrow">Attention required</p><h1>Overdue loans</h1></div></div>
    <AppAlert v-if="error" type="error" :message="error" />
    <AppAlert v-if="resolutionWarning" type="info" :message="resolutionWarning" />
    <LoadingState v-if="loading" />
    <EmptyState v-else-if="!error && !loans.length" title="No overdue loans" description="There are no overdue loans returned by the API." />
    <div v-else-if="loans.length" class="table-wrap">
      <table>
        <thead><tr><th>Member</th><th>Item</th><th>Due date</th><th>Status</th></tr></thead>
        <tbody>
          <tr v-for="loan in loans" :key="loan.id">
            <td>{{ memberName(loan.member_id) }}</td>
            <td>{{ itemName(loan.item_id) }}</td>
            <td>{{ loan.due_at ? formatDateTime(loan.due_at) : '-' }}</td>
            <td><span class="status overdue">Overdue</span></td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>
