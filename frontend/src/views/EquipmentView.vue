<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { listItems, createItem, updateItem, reserveItem, checkoutItem, placeMaintenance, releaseMaintenance } from '../api/items'
import { listMembers } from '../api/members'
import { ApiError } from '../api/client'
import type { Item, ItemCreate, ItemStatus } from '../types/item'
import type { Member } from '../types/member'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import AppAlert from '../components/common/AppAlert.vue'
import AppModal from '../components/common/AppModal.vue'
import { formatCurrency, paiseToRupees, rupeesToPaise } from '../utils/currency'
import { formatStatus } from '../utils/status'

const items = ref<Item[]>([])
const members = ref<Member[]>([])
const loading = ref(false)
const busy = ref(false)
const error = ref('')
const modalError = ref('')
const success = ref('')
const search = ref('')
const category = ref('')
const statusFilter = ref<'' | ItemStatus>('')
const offset = ref(0)
const limit = 20
const modalOpen = ref(false)
const editing = ref<Item | null>(null)
const actionItem = ref<Item | null>(null)
const actionType = ref<'reserve' | 'checkout' | 'maintenance' | null>(null)
const actionMember = ref('')
const replacementValueRupees = ref('')
const form = reactive({ name: '', category: '', condition_note: '' })
let searchTimer: ReturnType<typeof setTimeout> | undefined
let loadRequest = 0

const isClientStatusSlice = computed(
  () => statusFilter.value !== '' && statusFilter.value !== 'AVAILABLE',
)
const visibleItems = computed(() =>
  isClientStatusSlice.value
    ? items.value.filter((item) => item.status === statusFilter.value)
    : items.value,
)
const currentPage = computed(() => Math.floor(offset.value / limit) + 1)

async function load() {
  const request = ++loadRequest
  const clientSlice = isClientStatusSlice.value
  const params = {
    search: search.value,
    category: category.value,
    available_only: statusFilter.value === 'AVAILABLE',
    limit: clientSlice ? 100 : limit,
    offset: clientSlice ? 0 : offset.value,
  }
  loading.value = true
  error.value = ''
  try {
    const result = await listItems(params)
    if (request === loadRequest) items.value = result
  } catch (caught) {
    if (request === loadRequest) {
      error.value = caught instanceof ApiError ? caught.message : 'Unable to load equipment.'
    }
  } finally {
    if (request === loadRequest) loading.value = false
  }
}

function scheduleSearch() {
  loadRequest += 1
  loading.value = true
  error.value = ''
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = setTimeout(() => {
    offset.value = 0
    void load()
  }, 300)
}

function loadFiltered() {
  if (searchTimer) clearTimeout(searchTimer)
  offset.value = 0
  void load()
}

onMounted(async () => {
  void load()
  try {
    members.value = await listMembers({ limit: 100, offset: 0 })
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught.message : 'Unable to load members.'
  }
})
onBeforeUnmount(() => {
  if (searchTimer) clearTimeout(searchTimer)
})
watch(search, scheduleSearch)

function closeActionModal() {
  if (!busy.value) {
    modalOpen.value = false
    actionType.value = null
    modalError.value = ''
  }
}

function closeFormModal() {
  if (!busy.value) {
    modalOpen.value = false
    modalError.value = ''
  }
}

function openCreate() {
  editing.value = null
  actionType.value = null
  modalError.value = ''
  Object.assign(form, { name: '', category: '', condition_note: '' })
  replacementValueRupees.value = ''
  modalOpen.value = true
}

function openEdit(item: Item) {
  editing.value = item
  actionType.value = null
  modalError.value = ''
  Object.assign(form, {
    name: item.name,
    category: item.category,
    condition_note: item.condition_note ?? '',
  })
  replacementValueRupees.value = paiseToRupees(item.replacement_value_paise) ?? ''
  modalOpen.value = true
}

async function save() {
  if (busy.value) return
  error.value = ''
  modalError.value = ''
  success.value = ''
  const replacementValuePaise = rupeesToPaise(replacementValueRupees.value)
  if (!form.name.trim() || !form.category.trim() || replacementValuePaise === null || replacementValuePaise <= 0) {
    modalError.value = 'Enter a name, category, and a positive replacement value with no more than two decimal places.'
    return
  }

  const payload: ItemCreate = {
    name: form.name.trim(),
    category: form.category.trim(),
    replacement_value_paise: replacementValuePaise,
    condition_note: form.condition_note.trim() || null,
  }
  busy.value = true
  try {
    if (editing.value) {
      await updateItem(editing.value.id, payload)
      success.value = 'Equipment updated successfully.'
    } else {
      await createItem(payload)
      success.value = 'Equipment created successfully.'
    }
    modalOpen.value = false
    await load()
  } catch (caught) {
    modalError.value = caught instanceof ApiError ? caught.message : 'Unable to save equipment.'
  } finally {
    busy.value = false
  }
}

function openAction(item: Item, type: 'reserve' | 'checkout' | 'maintenance') {
  error.value = ''
  modalError.value = ''
  success.value = ''
  actionItem.value = item
  actionType.value = type
  actionMember.value = ''
  modalOpen.value = true
}

async function confirmAction() {
  if (!actionItem.value || !actionType.value || busy.value) return
  error.value = ''
  modalError.value = ''
  success.value = ''
  if (actionType.value !== 'maintenance' && !actionMember.value) {
    modalError.value = 'Select a member.'
    return
  }
  if (actionType.value === 'maintenance') {
    const reservationNotice = actionItem.value.status === 'RESERVED'
      ? ' The active reservation will be canceled.'
      : ''
    if (!window.confirm(`Place "${actionItem.value.name}" under maintenance?${reservationNotice}`)) return
  }

  busy.value = true
  try {
    if (actionType.value === 'reserve') {
      await reserveItem(actionItem.value.id, actionMember.value)
      success.value = 'Reservation created successfully.'
    } else if (actionType.value === 'checkout') {
      await checkoutItem(actionItem.value.id, actionMember.value)
      success.value = 'Equipment checked out successfully.'
    } else {
      await placeMaintenance(actionItem.value.id)
      success.value = 'Equipment placed under maintenance.'
    }
    modalOpen.value = false
    await load()
  } catch (caught) {
    modalError.value = caught instanceof ApiError ? caught.message : 'The equipment operation failed.'
  } finally {
    busy.value = false
  }
}

async function removeMaintenance(item: Item) {
  if (busy.value || !window.confirm(`Remove maintenance from "${item.name}"?`)) return
  error.value = ''
  success.value = ''
  busy.value = true
  try {
    await releaseMaintenance(item.id)
    success.value = 'Maintenance released successfully.'
    await load()
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught.message : 'Unable to release maintenance.'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="page">
    <div class="page-heading">
      <div><p class="eyebrow">Inventory</p><h1>Equipment</h1></div>
      <div class="row-actions">
        <button class="button primary" type="button" :disabled="busy" @click="openCreate">Add equipment</button>
        <button class="button" type="button" :disabled="loading || busy" @click="load">
          {{ loading ? 'Refreshing...' : 'Refresh' }}
        </button>
      </div>
    </div>
    <div v-if="error" class="alert-row">
      <AppAlert type="error" :message="error" />
      <button class="button small" type="button" :disabled="loading" @click="load">Retry</button>
    </div>
    <AppAlert v-if="success" type="success" :message="success" />
    <div class="filter-bar">
      <label>Search<input v-model="search" type="search" placeholder="Equipment name" /></label>
      <label>Category<input v-model="category" placeholder="Exact category" @change="loadFiltered" /></label>
      <label>Status
        <select v-model="statusFilter" @change="loadFiltered">
          <option value="">All statuses</option>
          <option value="AVAILABLE">Available</option>
          <option value="RESERVED">Reserved</option>
          <option value="CHECKED_OUT">Checked Out</option>
          <option value="UNDER_MAINTENANCE">Under Maintenance</option>
        </select>
      </label>
    </div>
    <p v-if="isClientStatusSlice" class="data-note">
      Filtering by {{ formatStatus(statusFilter) }} inspects the first 100 matching items returned by the API.
    </p>
    <LoadingState v-if="loading" />
    <EmptyState v-else-if="!visibleItems.length" title="No equipment found" description="Try changing the filters or add new equipment." />
    <div v-else class="table-wrap">
      <table>
        <thead><tr><th>Name</th><th>Category</th><th>Status</th><th>Replacement value</th><th>Actions</th></tr></thead>
        <tbody>
          <tr v-for="item in visibleItems" :key="item.id">
            <td><RouterLink :to="`/equipment/${item.id}`"><strong>{{ item.name }}</strong></RouterLink><small v-if="item.condition_note">{{ item.condition_note }}</small></td>
            <td>{{ item.category }}</td>
            <td><span class="status" :class="item.status.toLowerCase()">{{ formatStatus(item.status) }}</span></td>
            <td>{{ formatCurrency(item.replacement_value_paise) }}</td>
            <td class="row-actions">
              <button class="button small" type="button" :disabled="busy" @click="openEdit(item)">Edit</button>
              <button v-if="item.status === 'AVAILABLE'" class="button small" type="button" :disabled="busy" @click="openAction(item, 'reserve')">Reserve</button>
              <button v-if="item.status === 'RESERVED'" class="button small" type="button" :disabled="busy" @click="openAction(item, 'checkout')">Checkout</button>
              <button v-if="item.status !== 'UNDER_MAINTENANCE'" class="button small" type="button" :disabled="busy" @click="openAction(item, 'maintenance')">Maintenance</button>
              <button v-else class="button small" type="button" :disabled="busy" @click="removeMaintenance(item)">Release maintenance</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="pagination">
      <span class="pagination-info">
        <template v-if="isClientStatusSlice">
          Showing {{ visibleItems.length }} {{ visibleItems.length === 1 ? 'item' : 'items' }} (first 100 checked)
        </template>
        <template v-else>
          Page {{ currentPage }} · Showing {{ visibleItems.length }} {{ visibleItems.length === 1 ? 'item' : 'items' }}
        </template>
      </span>
      <div class="row-actions">
        <button class="button" type="button" :disabled="isClientStatusSlice || offset === 0 || busy" @click="offset=Math.max(0, offset-limit); load()">Previous</button>
        <button class="button" type="button" :disabled="isClientStatusSlice || items.length < limit || busy" @click="offset+=limit; load()">Next</button>
      </div>
    </div>

    <AppModal :open="modalOpen && actionType !== null" title="Equipment action" @close="closeActionModal">
      <div class="form">
        <AppAlert v-if="modalError" type="error" :message="modalError" />
        <label v-if="actionType !== 'maintenance'">Member
          <select v-model="actionMember" :disabled="busy">
            <option value="">Select member</option>
            <option v-for="member in members" :key="member.id" :value="member.id">{{ member.name }} ({{ formatStatus(member.status) }})</option>
          </select>
        </label>
        <p v-else-if="actionItem" class="data-note">
          Place "{{ actionItem.name }}" under maintenance?
          <template v-if="actionItem.status === 'RESERVED'"> Its active reservation will be canceled.</template>
        </p>
        <div class="modal-actions">
          <button class="button" type="button" :disabled="busy" @click="closeActionModal">Cancel</button>
          <button class="button primary" type="button" :disabled="busy" @click="confirmAction">{{ busy ? 'Processing...' : 'Confirm' }}</button>
        </div>
      </div>
    </AppModal>
    <AppModal :open="modalOpen && actionType === null" :title="editing ? 'Edit equipment' : 'Add equipment'" @close="closeFormModal">
      <form class="form" @submit.prevent="save">
        <AppAlert v-if="modalError" type="error" :message="modalError" />
        <label>Name<input v-model="form.name" required maxlength="150" :disabled="busy" /></label>
        <label>Category<input v-model="form.category" required maxlength="80" :disabled="busy" /></label>
        <label>Replacement value (₹)<input v-model="replacementValueRupees" type="text" inputmode="decimal" placeholder="0.00" required :disabled="busy" /></label>
        <label>Condition note<textarea v-model="form.condition_note" rows="3" :disabled="busy"></textarea></label>
        <div class="modal-actions">
          <button class="button" type="button" :disabled="busy" @click="closeFormModal">Cancel</button>
          <button class="button primary" type="submit" :disabled="busy">{{ busy ? 'Saving...' : editing ? 'Save changes' : 'Create' }}</button>
        </div>
      </form>
    </AppModal>
  </div>
</template>
