<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { FinanceService } from '@/services/FinanceService'
import type { FinanceInvoice } from '@/models'
const props = defineProps<{ invoice: FinanceInvoice }>()
const objectUrl = ref('')
const failed = ref(false)
const loading = ref(false)
const retry = ref(0)
const isImage = computed(() => props.invoice.contentType?.startsWith('image/') || /\.(png|jpe?g|webp|bmp)$/i.test(props.invoice.fileName || ''))
const isPdf = computed(() => props.invoice.contentType === 'application/pdf' || /\.pdf$/i.test(props.invoice.fileName || ''))
watch(() => [props.invoice.id, props.invoice.hasFile, retry.value], async (_, __, onCleanup) => {
  let disposed = false
  let localUrl = ''
  onCleanup(() => { disposed = true; if (localUrl) URL.revokeObjectURL(localUrl) })
  objectUrl.value = ''; failed.value = false; loading.value = props.invoice.hasFile
  if (!props.invoice.hasFile) return
  try {
    localUrl = await FinanceService.invoiceObjectUrl(props.invoice.id)
    if (disposed) { URL.revokeObjectURL(localUrl); return }
    objectUrl.value = localUrl
  } catch { if (!disposed) failed.value = true }
  finally { if (!disposed) loading.value = false }
}, { immediate: true })
</script>
<template>
  <section class="invoice-original" aria-label="发票原件">
    <header><h3>发票原件</h3><a v-if="objectUrl" :href="objectUrl" target="_blank" rel="noopener noreferrer">新窗口打开 ↗</a></header>
    <p v-if="loading" role="status">正在读取原件…</p>
    <div v-else-if="failed" role="alert"><p>原件加载失败</p><button class="admin-retry" @click="retry++">重试</button></div>
    <p v-else-if="!invoice.hasFile">此发票没有归档原件。</p>
    <img v-else-if="objectUrl && isImage" :src="objectUrl" alt="待核对的发票原件" />
    <iframe v-else-if="objectUrl && isPdf" :src="objectUrl" title="发票 PDF 原件" />
    <p v-else>此格式请在新窗口打开或下载后核对。</p>
  </section>
</template>
<style scoped>
.invoice-original { background: var(--admin-raised); border-radius: .875rem; padding: 1rem; min-width: 0; }
header { display: flex; justify-content: space-between; align-items: center; gap: .75rem; flex-wrap: wrap; margin-bottom: 1rem; }
h3 { font-weight: 600; font-size: .875rem; }
a { color: var(--admin-accent); font-size: .75rem; }
p { color: var(--admin-secondary); font-size: .8125rem; padding-block: 1rem; }
img { width: 100%; height: auto; object-fit: contain; background: white; }
iframe { width: 100%; height: 34rem; border: 0; background: white; }
</style>
