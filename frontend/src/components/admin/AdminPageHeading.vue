<script setup lang="ts">
defineProps<{ title: string; description?: string }>()
</script>
<template>
  <div class="admin-page-heading">
    <div class="min-w-0"><h2>{{ title }}</h2><p v-if="description">{{ description }}</p></div>
    <div v-if="$slots.default" class="admin-actions"><slot /></div>
  </div>
</template>
<style scoped>
.admin-page-heading { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 1rem; margin-bottom: 1.5rem; }
h2 { color: var(--admin-text); font-family: "SF Pro Display", system-ui, -apple-system, sans-serif; font-size: 2.5rem; font-weight: 600; line-height: 1.2; letter-spacing: -.035em; }
p { color: var(--admin-secondary); font-size: 1.0625rem; line-height: 1.47; margin-top: .375rem; }
@media (max-width: 640px) { h2 { font-size: 2.125rem; } }
@media (max-width: 419px) { h2 { font-size: 1.75rem; } }
</style>
