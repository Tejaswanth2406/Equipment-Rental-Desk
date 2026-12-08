<script setup lang="ts">
defineProps<{ type?: 'error' | 'success' | 'info'; message: string }>()
</script>

<template>
  <div v-if="message" class="alert" :class="`alert-${type ?? 'info'}`" role="alert">
    {{ message }}
  </div>
</template>
