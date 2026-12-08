
<script setup lang="ts">
import { RouterLink, RouterView, useRoute } from 'vue-router'

const route = useRoute()
const links = [
  { to: '/', label: 'Dashboard' },
  { to: '/equipment', label: 'Equipment' },
  { to: '/members', label: 'Members' },
  { to: '/rentals', label: 'Rentals' },
  { to: '/payments', label: 'Payments' },
  { to: '/overdue', label: 'Overdue' },
]
</script>

<template>
  <div class="app-shell">
    <aside class="sidebar">
      <RouterLink class="brand" to="/">Equipment Desk</RouterLink>
      <nav aria-label="Primary navigation">
        <RouterLink v-for="link in links" :key="link.to" :to="link.to"
          :class="{ active: link.to === '/' ? route.path === '/' : route.path.startsWith(link.to) }">
          {{ link.label }}
        </RouterLink>
      </nav>
    </aside>
    <main class="main-area">
      <header class="topbar">
        <strong>Equipment Rental Desk</strong>
        <span class="environment-label">Local workspace</span>
      </header>
      <section class="page-content">
        <RouterView />
      </section>
    </main>
  </div>
</template>
