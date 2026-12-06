<script setup lang="ts">
import { NDropdown } from 'naive-ui'
import type { ArticleModel } from '@/models'
defineProps<{ articles: ArticleModel[]; accessLabel: (article: ArticleModel) => string; formatDate: (date: string) => string }>()
const emit = defineEmits<{ edit: [article: ArticleModel]; remove: [article: ArticleModel] }>()
const actions = [{ label: '删除文章…', key: 'remove' }]
</script>

<template>
  <div class="document-list">
    <div class="document-row document-head" aria-hidden="true"><span>文章标题</span><span>分类</span><span>访问范围</span><span>最近修改</span><span>操作</span></div>
    <article v-for="article in articles" :key="article.path" class="document-row">
      <button class="document-title" @click="emit('edit', article)">{{ article.title || '无标题文档' }}<span>{{ article.path }}</span></button>
      <span class="document-meta">{{ article.categoryName || '未分类' }}</span>
      <span class="document-access">{{ accessLabel(article) }}</span>
      <time class="document-meta">{{ formatDate(article.lastWriteTime) }}</time>
      <div class="document-actions">
        <button class="document-edit" @click="emit('edit', article)">编辑</button>
        <NDropdown :options="actions" trigger="click" @select="emit('remove', article)"><button class="document-more" :aria-label="`更多操作：${article.title || '无标题文档'}`">•••</button></NDropdown>
      </div>
    </article>
  </div>
</template>

<style scoped>
.document-row { display: grid; grid-template-columns: minmax(12rem, 2fr) minmax(6rem, 1fr) minmax(6rem, 1fr) 7rem 6.5rem; align-items: center; gap: 1.25rem; padding: 1rem 1.25rem; border-bottom: 1px solid var(--admin-border); }
.document-row:last-child { border-bottom: 0; }
.document-row:hover { background: var(--admin-raised); }
.document-head { color: var(--admin-secondary); font-size: .75rem; padding-block: .75rem; }
.document-title { text-align: left; font-weight: 600; font-size: 1.0625rem; line-height: 1.47; color: var(--admin-text); overflow-wrap: anywhere; }
.document-title span { display: block; color: var(--admin-secondary); font-size: .75rem; font-weight: 400; margin-top: .25rem; }
.document-meta { color: var(--admin-secondary); font-size: .8125rem; overflow-wrap: anywhere; }
.document-access { font-size: .75rem; background: var(--admin-raised); border: 1px solid var(--admin-border); padding: .2rem .5rem; border-radius: .375rem; justify-self: start; overflow-wrap: anywhere; }
.document-actions { display: flex; align-items: center; gap: .25rem; }
.document-edit, .document-more { color: var(--admin-accent); min-height: 2.25rem; padding: .375rem .5rem; border-radius: .5rem; }
.document-more { color: var(--admin-secondary); }
.document-actions button:hover { background: var(--admin-selection); }
@media (max-width: 900px) { .document-row { grid-template-columns: minmax(0, 1fr) auto; gap: .625rem; } .document-head { display: none; } .document-title { grid-column: 1; } .document-actions { grid-column: 2; grid-row: 1 / span 3; } .document-meta, .document-access { grid-column: 1; } }
@media (pointer: coarse) { .document-actions button { min-height: 2.75rem; min-width: 2.75rem; } }
</style>
