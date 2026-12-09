<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { createMember, listMembers } from '../api/members'
import { ApiError } from '../api/client'
import type { Member, MemberCreate } from '../types/member'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import AppAlert from '../components/common/AppAlert.vue'
import AppModal from '../components/common/AppModal.vue'
import { formatCurrency } from '../utils/currency'
import { formatStatus } from '../utils/status'
import { formatDate } from '../utils/date'

const members = ref<Member[]>([])
const loading = ref(false)
const offset = ref(0)
const limit = 20
const modalOpen = ref(false)
const error = ref('')
const modalError = ref('')
const success = ref('')
const saving = ref(false)
let loadRequestId = 0
const form = reactive<MemberCreate>({ name: '', phone: '' })
const currentPage = computed(() => Math.floor(offset.value / limit) + 1)

async function load() {
  const requestId = ++loadRequestId
  loading.value = true
  error.value = ''
  try {
    const result = await listMembers({
      limit,
      offset: offset.value,
    })

    if (requestId === loadRequestId) {
      members.value = result
    }
  } catch (caught) {
    if (requestId === loadRequestId) {
      error.value =
        caught instanceof ApiError
          ? caught.message
          : 'Unable to load members.'
    }
  } finally {
    if (requestId === loadRequestId) {
      loading.value = false
    }
  }
}
onMounted(load)

function openCreate() {
  modalError.value = ''
  modalOpen.value = true
}

function closeModal() {
  if (!saving.value) {
    modalOpen.value = false
    modalError.value = ''
  }
}

async function save() {
  if (saving.value) return

  error.value = ''
  modalError.value = ''
  success.value = ''
  if (
    !form.name.trim() ||
    !/^\+?[1-9][0-9]{6,14}$/.test(form.phone.trim())
  ) {
    modalError.value = 'Enter a name and a valid 7–15 digit phone number.'
    return
  }

  saving.value = true

  try {
    await createMember({
      name: form.name.trim(),
      phone: form.phone.trim(),
    })

    success.value = 'Member created successfully.'
    modalOpen.value = false
    form.name = ''
    form.phone = ''

    await load()
  } catch (caught) {
    modalError.value =
      caught instanceof ApiError
        ? caught.message
        : 'Unable to create member.'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="page">
    <div class="page-heading">
      <div><p class="eyebrow">Community</p><h1>Members</h1></div>
      <div class="row-actions">
        <button class="button primary" type="button" @click="openCreate">Add member</button>
        <button class="button" type="button" :disabled="loading" @click="load">
          {{ loading ? 'Refreshing...' : 'Refresh' }}
        </button>
      </div>
    </div>
    <div v-if="error" class="alert-row">
      <AppAlert type="error" :message="error" />
      <button class="button small" type="button" :disabled="loading" @click="load">Retry</button>
    </div>
    <AppAlert v-if="success" type="success" :message="success" />
    <LoadingState v-if="loading" />
    <EmptyState v-else-if="!members.length" title="No members found" description="Add a member to start lending equipment." />
    <div v-else class="table-wrap">
      <table>
        <thead><tr><th>Name</th><th>Phone</th><th>Status</th><th>Outstanding fees</th><th>Wallet</th><th>Joined</th><th></th></tr></thead>
        <tbody>
          <tr v-for="member in members" :key="member.id">
            <td><RouterLink :to="`/members/${member.id}`"><strong>{{ member.name }}</strong></RouterLink></td>
            <td>{{ member.phone }}</td>
            <td><span class="status" :class="member.status.toLowerCase()">{{ formatStatus(member.status) }}</span></td>
            <td>{{ formatCurrency(member.fee_balance_paise) }}</td>
            <td>{{ formatCurrency(member.wallet_balance_paise) }}</td>
            <td>{{ formatDate(member.joined_at) }}</td>
            <td><RouterLink class="button small" :to="`/members/${member.id}`">View</RouterLink></td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="pagination">
      <span class="pagination-info">
        Page {{ currentPage }} · Showing {{ members.length }} {{ members.length === 1 ? 'member' : 'members' }}
      </span>
      <div class="row-actions">
        <button class="button" type="button" :disabled="offset === 0" @click="offset-=limit; load()">Previous</button>
        <button class="button" type="button" :disabled="members.length < limit" @click="offset+=limit; load()">Next</button>
      </div>
    </div>
    <AppModal :open="modalOpen" title="Add member" @close="closeModal">
      <form class="form" @submit.prevent="save">
        <AppAlert v-if="modalError" type="error" :message="modalError" />
        <label>Name<input v-model="form.name" required maxlength="120" /></label>
        <label>Phone<input v-model="form.phone" required placeholder="+919876543210" /></label>
        <div class="modal-actions">
          <button class="button" type="button" :disabled="saving" @click="closeModal">Cancel</button>
          <button class="button primary" type="submit" :disabled="saving">{{ saving ? 'Creating...' : 'Create member' }}</button>
        </div>
      </form>
    </AppModal>
  </div>
</template>
