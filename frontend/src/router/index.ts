import { createRouter, createWebHistory } from 'vue-router'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'dashboard', component: () => import('../views/DashboardView.vue') },
    { path: '/equipment', name: 'equipment', component: () => import('../views/EquipmentView.vue') },
    { path: '/equipment/:id', name: 'equipment-detail', component: () => import('../views/EquipmentDetailView.vue') },
    { path: '/members', name: 'members', component: () => import('../views/MembersView.vue') },
    { path: '/members/:id', name: 'member-detail', component: () => import('../views/MemberDetailView.vue') },
    { path: '/rentals', name: 'rentals', component: () => import('../views/RentalsView.vue') },
    { path: '/payments', name: 'payments', component: () => import('../views/PaymentsView.vue') },
    { path: '/overdue', name: 'overdue', component: () => import('../views/OverdueView.vue') },
    { path: '/:pathMatch(.*)*', name: 'not-found', component: () => import('../views/NotFoundView.vue') },
  ],
})

export default router
