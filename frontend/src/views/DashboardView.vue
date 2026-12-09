<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { listItems } from '../api/items'
import { listMembers } from '../api/members'
import { listOverdueLoans } from '../api/loans'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import AppAlert from '../components/common/AppAlert.vue'
import { formatCurrency } from '../utils/currency'
import type { Item } from '../types/item'
import type { Member } from '../types/member'
import type { Loan } from '../types/loan'
import { ApiError } from '../api/client'

const items = ref<Item[]>([])
const members = ref<Member[]>([])
const overdue = ref<Loan[]>([])
const loading = ref(true)
const error = ref('')
let loadRequest = 0

const totalEquipment = computed(() => items.value.length)
const availableCount = computed(() => items.value.filter((item) => item.status === 'AVAILABLE').length)
const reservedCount = computed(() => items.value.filter((item) => item.status === 'RESERVED').length)
const checkedOutCount = computed(() => items.value.filter((item) => item.status === 'CHECKED_OUT').length)
const maintenanceCount = computed(() => items.value.filter((item) => item.status === 'UNDER_MAINTENANCE').length)
const activeRentalCount = computed(() => reservedCount.value + checkedOutCount.value)
const activeMemberCount = computed(() => members.value.filter((member) => member.status === 'ACTIVE').length)
const suspendedMemberCount = computed(() => members.value.filter((member) => member.status === 'SUSPENDED').length)
const outstandingBalance = computed(() =>
  formatCurrency(members.value.reduce((total, member) => total + member.fee_balance_paise, 0)),
)

async function loadDashboard() {
  const request = ++loadRequest
  loading.value = true
  error.value = ''
  try {
    const [loadedItems, loadedMembers, loadedOverdue] = await Promise.all([
      listItems({ limit: 100, offset: 0 }),
      listMembers({ limit: 100, offset: 0 }),
      listOverdueLoans(),
    ])
    if (request !== loadRequest) return
    items.value = loadedItems
    members.value = loadedMembers
    overdue.value = loadedOverdue
  } catch (caught) {
    if (request === loadRequest) {
      error.value = caught instanceof ApiError ? caught.message : 'Unable to load dashboard data.'
    }
  } finally {
    if (request === loadRequest) loading.value = false
  }
}

onMounted(loadDashboard)
</script>

<template>
  <div class="page dashboard-page">
    <header class="dashboard-intro">
      <div>
        <p class="eyebrow">Operations overview</p>
        <h1>Welcome to the desk.</h1>
        <p class="dashboard-lede">A clear view of equipment, members and lending activity.</p>
      </div>
      <div class="row-actions dashboard-header-actions">
        <button class="button" type="button" :disabled="loading" @click="loadDashboard">
          {{ loading ? 'Refreshing...' : 'Refresh' }}
        </button>
        <RouterLink class="button primary dashboard-primary-action" to="/rentals">Open rental desk</RouterLink>
      </div>
    </header>

    <LoadingState v-if="loading" label="Loading your operations snapshot..." />
    <div v-else-if="error" class="panel error-recovery-panel">
      <AppAlert type="error" :message="error" />
      <button class="button primary" type="button" @click="loadDashboard">Retry</button>
    </div>
    <template v-else>
      <section class="dashboard-section" aria-labelledby="snapshot-heading">
        <div class="section-heading">
          <div>
            <p class="eyebrow">Current snapshot</p>
            <h2 id="snapshot-heading">At a glance</h2>
          </div>
          <span class="section-meta">Live API data</span>
        </div>

        <EmptyState
          v-if="!items.length"
          class="dashboard-empty-banner"
          title="No equipment in inventory"
          description="Add equipment from the Equipment page to begin lending."
        />

        <div class="stats-grid">
          <RouterLink class="stat-card stat-card-available" to="/equipment">
            <span class="stat-label">Available equipment</span>
            <strong>{{ availableCount }}</strong>
            <span class="stat-footnote">Of {{ totalEquipment }} loaded equipment records</span>
          </RouterLink>
          <RouterLink class="stat-card" to="/rentals">
            <span class="stat-label">Active rentals</span>
            <strong>{{ activeRentalCount }}</strong>
            <span class="stat-footnote">{{ reservedCount }} reserved, {{ checkedOutCount }} checked out</span>
          </RouterLink>
          <RouterLink class="stat-card stat-card-attention" to="/overdue">
            <span class="stat-label">Overdue loans</span>
            <strong>{{ overdue.length }}</strong>
            <span class="stat-footnote">Returned by the overdue endpoint</span>
          </RouterLink>
          <RouterLink class="stat-card stat-card-balance" to="/payments">
            <span class="stat-label">Outstanding balance</span>
            <strong>{{ outstandingBalance }}</strong>
            <span class="stat-footnote">
              Across {{ members.length }} loaded {{ members.length === 1 ? 'member record' : 'member records' }}
            </span>
          </RouterLink>
        </div>

        <div class="breakdown-strip" aria-label="Inventory and member breakdown">
          <div class="breakdown-item">
            <span>Total equipment</span>
            <strong>{{ totalEquipment }}</strong>
          </div>
          <div class="breakdown-item">
            <span>Reserved</span>
            <strong>{{ reservedCount }}</strong>
          </div>
          <div class="breakdown-item">
            <span>Checked out</span>
            <strong>{{ checkedOutCount }}</strong>
          </div>
          <div class="breakdown-item">
            <span>Under maintenance</span>
            <strong>{{ maintenanceCount }}</strong>
          </div>
          <div class="breakdown-item">
            <span>Active members</span>
            <strong>{{ activeMemberCount }}</strong>
          </div>
          <div class="breakdown-item">
            <span>Suspended members</span>
            <strong>{{ suspendedMemberCount }}</strong>
          </div>
        </div>

        <p class="data-note">
          Equipment and member figures reflect up to 100 records returned by the API (first page). Overdue loans
          reflect all records returned by the overdue endpoint.
        </p>
      </section>

      <section class="dashboard-section shortcuts-section" aria-labelledby="shortcuts-heading">
        <div class="section-heading">
          <div>
            <p class="eyebrow">Go to</p>
            <h2 id="shortcuts-heading">Desk workflows</h2>
          </div>
        </div>
        <div class="shortcut-grid">
          <RouterLink class="shortcut-card" to="/equipment">
            <span class="shortcut-index">01 / INVENTORY</span>
            <strong>Equipment</strong>
            <span>Search, update and maintain the lending inventory.</span>
            <span class="shortcut-arrow" aria-hidden="true">→</span>
          </RouterLink>
          <RouterLink class="shortcut-card" to="/members">
            <span class="shortcut-index">02 / DIRECTORY</span>
            <strong>Members</strong>
            <span>Review member profiles, balances and eligibility.</span>
            <span class="shortcut-arrow" aria-hidden="true">→</span>
          </RouterLink>
          <RouterLink class="shortcut-card" to="/rentals">
            <span class="shortcut-index">03 / LENDING</span>
            <strong>Rentals</strong>
            <span>Manage reservations, checkouts, returns and cancellations.</span>
            <span class="shortcut-arrow" aria-hidden="true">→</span>
          </RouterLink>
          <RouterLink class="shortcut-card" to="/overdue">
            <span class="shortcut-index">04 / FOLLOW-UP</span>
            <strong>Overdue queue</strong>
            <span>See loans that need a return follow-up.</span>
            <span class="shortcut-arrow" aria-hidden="true">→</span>
          </RouterLink>
        </div>
      </section>
    </template>
  </div>
</template>
