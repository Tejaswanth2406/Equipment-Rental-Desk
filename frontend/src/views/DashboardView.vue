<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { listItems } from '../api/items'
import { listMembers } from '../api/members'
import { listOverdueLoans } from '../api/loans'
import LoadingState from '../components/common/LoadingState.vue'
import AppAlert from '../components/common/AppAlert.vue'
import type { Item } from '../types/item'
import type { Member } from '../types/member'
import type { Loan } from '../types/loan'
import { ApiError } from '../api/client'

const items = ref<Item[]>([])
const members = ref<Member[]>([])
const overdue = ref<Loan[]>([])
const loading = ref(true)
const error = ref('')

onMounted(async () => {
  try {
    ;[items.value, members.value, overdue.value] = await Promise.all([
      listItems({ limit: 100, offset: 0 }),
      listMembers({ limit: 100, offset: 0 }),
      listOverdueLoans(),
    ])
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught.message : 'Unable to load dashboard data.'
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div class="page">
    <div class="page-heading">
      <div><p class="eyebrow">Overview</p><h1>Dashboard</h1></div>
    </div>
    <LoadingState v-if="loading" />
    <AppAlert v-else-if="error" type="error" :message="error" />
    <template v-else>
      <div class="stats-grid">
        <article class="stat-card"><span>Equipment (first 100)</span><strong>{{ items.length }}</strong></article>
        <article class="stat-card"><span>Available</span><strong>{{ items.filter(i => i.status === 'AVAILABLE').length }}</strong></article>
        <article class="stat-card"><span>Reserved</span><strong>{{ items.filter(i => i.status === 'RESERVED').length }}</strong></article>
        <article class="stat-card"><span>Checked out</span><strong>{{ items.filter(i => i.status === 'CHECKED_OUT').length }}</strong></article>
        <article class="stat-card"><span>Active members (first 100)</span><strong>{{ members.filter(m => m.status === 'ACTIVE').length }}</strong></article>
        <article class="stat-card"><span>Overdue loans</span><strong>{{ overdue.length }}</strong></article>
      </div>
      <p class="data-note">Counts are based on the available API pages. Dashboard aggregate totals are not provided by the backend.</p>
    </template>
  </div>
</template>
