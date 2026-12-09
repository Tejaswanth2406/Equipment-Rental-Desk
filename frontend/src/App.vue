<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, RouterView, useRoute } from 'vue-router'

const route = useRoute()
const mobileNavigationOpen = ref(false)

const navigationGroups = [
  {
    label: 'Workspace',
    links: [{ to: '/', label: 'Overview', index: '01' }],
  },
  {
    label: 'Directory',
    links: [
      { to: '/equipment', label: 'Equipment', index: '02' },
      { to: '/members', label: 'Members', index: '03' },
    ],
  },
  {
    label: 'Operations',
    links: [
      { to: '/rentals', label: 'Rentals', index: '04' },
      { to: '/payments', label: 'Payments', index: '05' },
      { to: '/overdue', label: 'Overdue', index: '06' },
    ],
  },
]

const pageLabel = computed(() => {
  const labels: Record<string, string> = {
    dashboard: 'Overview',
    equipment: 'Equipment',
    'equipment-detail': 'Equipment details',
    members: 'Members',
    'member-detail': 'Member details',
    rentals: 'Rentals',
    payments: 'Payments',
    overdue: 'Overdue',
    'not-found': 'Page not found',
  }
  return labels[String(route.name)] ?? 'Workspace'
})

function isActive(to: string) {
  return to === '/'
    ? route.path === '/'
    : route.path === to || route.path.startsWith(`${to}/`)
}

watch(() => route.fullPath, () => {
  mobileNavigationOpen.value = false
})
</script>

<template>
  <div class="app-shell">
    <aside class="sidebar" :class="{ 'sidebar-open': mobileNavigationOpen }">
      <RouterLink class="brand" to="/" aria-label="Equipment Rental Desk home">
        <span class="brand-mark" aria-hidden="true"><span></span><span></span></span>
        <span class="brand-copy">
          <strong>Equipment</strong>
          <small>RENTAL DESK</small>
        </span>
      </RouterLink>

      <nav id="primary-navigation" class="primary-navigation" aria-label="Primary navigation">
        <div v-for="group in navigationGroups" :key="group.label" class="nav-group">
          <p class="nav-heading">{{ group.label }}</p>
          <RouterLink
            v-for="link in group.links"
            :key="link.to"
            class="nav-link"
            :to="link.to"
            :class="{ active: isActive(link.to) }"
            :aria-current="isActive(link.to) ? 'page' : undefined"
            @click="mobileNavigationOpen = false"
          >
            <span class="nav-index" aria-hidden="true">{{ link.index }}</span>
            <span>{{ link.label }}</span>
          </RouterLink>
        </div>
      </nav>

      <div class="sidebar-footer">
        <span class="sidebar-footer-mark" aria-hidden="true"></span>
        <span>
          <strong>Community equipment</strong>
          <small>Staff workspace</small>
        </span>
      </div>
    </aside>

    <button
      v-if="mobileNavigationOpen"
      class="sidebar-backdrop"
      type="button"
      aria-label="Close navigation"
      @click="mobileNavigationOpen = false"
    ></button>

    <div class="main-area">
      <header class="topbar">
        <button
          class="mobile-menu-toggle"
          type="button"
          aria-controls="primary-navigation"
          :aria-expanded="mobileNavigationOpen"
          :aria-label="mobileNavigationOpen ? 'Close navigation' : 'Open navigation'"
          @click="mobileNavigationOpen = !mobileNavigationOpen"
        >
          <span></span><span></span><span></span>
        </button>
        <nav class="breadcrumb" aria-label="Breadcrumb">
          <span>Equipment desk</span>
          <span class="breadcrumb-separator" aria-hidden="true">/</span>
          <strong>{{ pageLabel }}</strong>
        </nav>
        <div class="workspace-indicator">
          <span class="workspace-indicator-dot" aria-hidden="true"></span>
          <span>Desk operations</span>
        </div>
      </header>

      <main class="page-content">
        <RouterView />
      </main>
    </div>
  </div>
</template>
