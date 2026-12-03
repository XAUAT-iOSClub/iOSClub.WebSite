<script setup lang="ts">
import Icon from '@/components/Icon.vue'
defineProps<{ tools: { name: string; url: string; icon?: string }[] }>()
const imageUrl = (tool: { url: string; icon?: string }) => {
  if (tool.icon) return tool.icon
  try { return new URL('/favicon.ico', tool.url).href } catch { return '' }
}
</script>
<template>
  <div class="tool-grid">
    <a v-for="tool in tools" :key="tool.url + tool.name" :href="tool.url" target="_blank" rel="noopener noreferrer" class="tool-launch">
      <span class="tool-icon"><Icon v-if="tool.icon && !tool.icon.startsWith('http')" :icon="tool.icon.startsWith('icon-') ? 'app-window-mac' : tool.icon" :size="25" /><img v-else :src="imageUrl(tool)" alt="" /></span>
      <span>{{ tool.name }}</span>
    </a>
  </div>
</template>
<style scoped>
.tool-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(7rem, 1fr)); gap: .5rem; padding: .75rem; }
.tool-launch { display: flex; flex-direction: column; align-items: center; gap: .75rem; border-radius: .75rem; padding: 1rem .5rem; color: var(--admin-text); text-align: center; font-size: .8125rem; overflow-wrap: anywhere; }
.tool-launch:hover { background: var(--admin-raised); }
.tool-icon { display: grid; place-items: center; width: 3rem; height: 3rem; border-radius: .875rem; color: var(--admin-accent); background: var(--admin-raised); }
.tool-icon img { width: 1.75rem; height: 1.75rem; object-fit: contain; }
</style>
