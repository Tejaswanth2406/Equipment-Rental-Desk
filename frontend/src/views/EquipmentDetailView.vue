<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { getItem, reserveItem, checkoutItem, placeMaintenance, releaseMaintenance } from '../api/items'
import { listMembers } from '../api/members'
import { ApiError } from '../api/client'
import type { Item } from '../types/item'
import type { Member } from '../types/member'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import AppAlert from '../components/common/AppAlert.vue'
import { formatCurrency } from '../utils/currency'
import { formatStatus } from '../utils/status'

const route = useRoute()
const item = ref<Item | null>(null)
const members = ref<Member[]>([])
const selectedMemberId = ref('')
const loading = ref(true)
const busy = ref(false)
const error = ref('')
const success = ref('')
const notFound = ref(false)
const needsMember = computed(() => item.value?.status === 'AVAILABLE' || item.value?.status === 'RESERVED')
const statusExplanation = computed(() => {
  if (!item.value) return ''
  if (item.value.status === 'UNDER_MAINTENANCE') {
    return 'This item is under maintenance and cannot be reserved or checked out until staff releases maintenance.'
  }
  if (item.value.status === 'CHECKED_OUT') {
    return 'This item is currently checked out. Staff can place it under maintenance or process its return from Rentals.'
  }
  return ''
})
let itemRequest = 0

async function refreshAll(id: string) {
  const request = ++itemRequest
  selectedMemberId.value = ''
  members.value = []
  await loadItem(id, request)
  if (request === itemRequest && needsMember.value) {
    try {
      members.value = await listMembers({ limit: 100, offset: 0 })
    } catch (caught) {
      if (request === itemRequest) {
        error.value = caught instanceof ApiError ? caught.message : 'Unable to load members for the rental action.'
      }
    }
  }
}

watch(() => route.params.id, (id) => {
  void refreshAll(String(id))
}, { immediate: true })

async function loadItem(id: string, request = ++itemRequest) {
  loading.value = true
  error.value = ''
  notFound.value = false
  item.value = null
  try {
    const result = await getItem(id)
    if (request === itemRequest) item.value = result
  } catch (caught) {
    if (request !== itemRequest) return
    item.value = null
    if (caught instanceof ApiError && caught.status === 404) {
      notFound.value = true
    } else {
      error.value = caught instanceof ApiError ? caught.message : 'Unable to load equipment details.'
    }
  } finally {
    if (request === itemRequest) loading.value = false
  }
}

async function runMemberAction(action: 'reserve' | 'checkout') {
  if (!item.value || busy.value) return
  error.value = ''
  success.value = ''
  if (!selectedMemberId.value) {
    error.value = 'Select a member to continue.'
    return
  }
  busy.value = true
  try {
    if (action === 'reserve') await reserveItem(item.value.id, selectedMemberId.value)
    else await checkoutItem(item.value.id, selectedMemberId.value)
    success.value = action === 'reserve' ? 'Reservation created successfully.' : 'Equipment checked out successfully.'
    await refreshAll(String(route.params.id))
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught.message : 'The rental operation failed.'
  } finally {
    busy.value = false
  }
}

async function changeMaintenance(release: boolean) {
  if (!item.value || busy.value) return
  error.value = ''
  success.value = ''
  const prompt = release
    ? `Release "${item.value.name}" from maintenance?`
    : `Place "${item.value.name}" under maintenance?${item.value.status === 'RESERVED' ? ' The active reservation will be canceled.' : ''}`
  if (!window.confirm(prompt)) return
  busy.value = true
  try {
    if (release) await releaseMaintenance(item.value.id)
    else await placeMaintenance(item.value.id)
    success.value = release ? 'Maintenance released successfully.' : 'Equipment placed under maintenance.'
    await refreshAll(String(route.params.id))
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught.message : 'Unable to update maintenance state.'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="page">
    <div class="page-heading">
      <div><p class="eyebrow">Inventory details</p><h1>{{ item?.name ?? 'Equipment' }}</h1></div>
      <div class="row-actions">
        <button class="button" type="button" :disabled="loading || busy" @click="refreshAll(String(route.params.id))">
          {{ loading ? 'Refreshing...' : 'Refresh' }}
        </button>
        <RouterLink class="button" to="/equipment">Back to equipment</RouterLink>
      </div>
    </div>
    <LoadingState v-if="loading" label="Loading equipment details..." />
    <EmptyState v-else-if="notFound" title="Equipment not found" description="This item may have been removed or the ID is invalid." />
    <template v-else-if="item">
      <AppAlert v-if="error" type="error" :message="error" />
      <AppAlert v-if="success" type="success" :message="success" />
      <article class="panel">
        <h2>Equipment information</h2>
        <dl>
          <dt>Name</dt><dd>{{ item.name }}</dd>
          <dt>Category</dt><dd>{{ item.category }}</dd>
          <dt>Condition</dt><dd>{{ item.condition_note || '-' }}</dd>
          <dt>Replacement value</dt><dd>{{ formatCurrency(item.replacement_value_paise) }}</dd>
          <dt>Status</dt><dd><span class="status" :class="item.status.toLowerCase()">{{ formatStatus(item.status) }}</span></dd>
        </dl>
      </article>
      <article class="panel section-panel">
        <h2>Available actions</h2>
        <p v-if="statusExplanation" class="data-note">{{ statusExplanation }}</p>
        <div v-if="needsMember" class="form action-form">
          <label>Member
            <select v-model="selectedMemberId" :disabled="busy">
              <option value="">Select member</option>
              <option v-for="member in members" :key="member.id" :value="member.id">{{ member.name }} ({{ formatStatus(member.status) }})</option>
            </select>
          </label>
          <p v-if="item.status === 'RESERVED'" class="data-note">The API verifies that the selected member owns the active reservation.</p>
          <p class="data-note">Member list reflects the first 100 member records returned by the API.</p>
        </div>
        <div class="row-actions">
          <button v-if="item.status === 'AVAILABLE'" class="button primary" type="button" :disabled="busy" @click="runMemberAction('reserve')">Reserve</button>
          <button v-if="item.status === 'RESERVED'" class="button primary" type="button" :disabled="busy" @click="runMemberAction('checkout')">Checkout</button>
          <button v-if="item.status === 'AVAILABLE' || item.status === 'RESERVED' || item.status === 'CHECKED_OUT'" class="button" type="button" :disabled="busy" @click="changeMaintenance(false)">Place under maintenance</button>
          <button v-if="item.status === 'UNDER_MAINTENANCE'" class="button" type="button" :disabled="busy" @click="changeMaintenance(true)">Release maintenance</button>
          <RouterLink v-if="item.status === 'CHECKED_OUT' || item.status === 'RESERVED'" class="button" to="/rentals">View rental actions</RouterLink>
        </div>
      </article>
    </template>
    <div v-else-if="error" class="panel error-recovery-panel">
      <AppAlert type="error" :message="error" />
      <button class="button primary" type="button" @click="refreshAll(String(route.params.id))">Retry</button>
    </div>
  </div>
</template>
