<script setup lang="ts">
import { computed } from 'vue'
import AdminSurface from '@/components/admin/AdminSurface.vue'
import type { FinanceMaterialDetail } from '@/models'
const props = defineProps<{ material: FinanceMaterialDetail; canConfirm: boolean }>()
defineEmits<{ confirm: [] }>()
const money = (value: number) => `¥${value.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
const conditions = computed(() => {
  const reasons: string[] = []
  if ((props.material.activityName?.trim().length ?? 0) < 2) reasons.push('填写并保存活动名称（至少 2 字）')
  if (props.material.confirmedInvoiceCount <= 0 || props.material.totalAmount <= 0) reasons.push('关联待报销发票，且合计金额大于 0')
  if (props.material.unconfirmedAmount > 0) reasons.push('逐张人工确认所有发票')
  return reasons
})
</script>

<template>
  <AdminSurface as="section" class="material-summary" aria-labelledby="material-summary-heading">
    <h3 id="material-summary-heading">金额汇总</h3>
    <dl>
      <div><dt>待报销发票合计</dt><dd>{{ money(material.totalAmount) }}</dd></div>
      <div><dt>待报销 / 全部发票</dt><dd>{{ material.confirmedInvoiceCount }} / {{ material.invoiceCount }}</dd></div>
      <div><dt>活动经费</dt><dd>{{ money(material.activityBudget) }}</dd></div>
      <div class="material-total"><dt>{{ material.status === 'reimbursed' ? '已扣减' : '预计扣减' }}</dt><dd>{{ money(material.estimatedDeduction) }}</dd></div>
    </dl>
    <p class="summary-note">扣减金额为发票合计减去活动经费，最低为 ¥0.00。</p>
    <template v-if="material.status === 'pending'">
      <div v-if="conditions.length" class="summary-conditions">
        <p>确认前还需完成</p>
        <ul><li v-for="condition in conditions" :key="condition">{{ condition }}</li></ul>
      </div>
      <p v-else class="summary-note">确认后材料将锁定，并写入经费扣减流水。</p>
      <button class="summary-confirm" :disabled="!canConfirm" @click="$emit('confirm')">确认已报销</button>
    </template>
  </AdminSurface>
</template>

<style scoped>
.material-summary { padding: 1.25rem; }
h3 { font-size: 1rem; font-weight: 600; margin-bottom: 1.25rem; }
dl > div { display: flex; justify-content: space-between; align-items: baseline; gap: 1rem; padding: .625rem 0; }
dt { color: var(--admin-secondary); font-size: .8125rem; }
dd { font-variant-numeric: tabular-nums; text-align: right; overflow-wrap: anywhere; font-weight: 600; }
.material-total { border-top: 1px solid var(--admin-border); margin-top: .625rem; padding-top: 1rem; flex-wrap: wrap; }
.material-total dd { font-size: 1.75rem; font-weight: 600; letter-spacing: -.02em; }
.summary-note { font-size: .75rem; line-height: 1.6; color: var(--admin-secondary); margin: .75rem 0; }
.summary-conditions { background: var(--admin-raised); padding: .875rem; border-radius: .75rem; font-size: .8125rem; line-height: 1.6; margin-top: 1rem; }
.summary-conditions p { font-weight: 600; }
ul { list-style: disc; padding-left: 1rem; margin-top: .375rem; }
.summary-confirm { width: 100%; background: var(--admin-primary-fill); color: white; padding: .75rem 1rem; border-radius: .625rem; font-weight: 600; margin-top: .75rem; }
.summary-confirm:disabled { background: var(--admin-raised); color: var(--admin-secondary); cursor: not-allowed; }
</style>
