<script setup lang="ts">
import AdminSurface from '@/components/admin/AdminSurface.vue'
import type { FinanceFundSummary } from '@/models'
defineProps<{ summary: FinanceFundSummary; compact?: boolean }>()
const money = (value: number) => `¥${value.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
</script>
<template>
  <AdminSurface class="fund-overview" :class="{ 'is-compact': compact }">
    <div class="fund-balance"><span>{{ summary.academicYear }} 学年 · 剩余经费</span><strong :class="summary.warningLevel">{{ money(summary.remainingAmount) }}</strong><small>已使用 {{ summary.usagePercent.toFixed(2) }}% · 人民币</small></div>
    <dl><div><dt>年度经费</dt><dd>{{ money(summary.budgetAmount) }}</dd></div><div><dt>已用金额</dt><dd>{{ money(summary.usedAmount) }}</dd><small>{{ summary.reimbursedCount }} 份已报销材料</small></div><div><dt>在途金额</dt><dd>{{ money(summary.inTransitAmount) }}</dd><small>{{ summary.pendingCount }} 份待报销材料，不参与扣减</small></div></dl>
  </AdminSurface>
</template>
<style scoped>
.fund-overview { padding: 1.5rem; }
.fund-balance { display: flex; flex-direction: column; gap: .5rem; margin-bottom: 1.5rem; }
.fund-balance > span, dt { font-size: .8125rem; color: var(--admin-secondary); }
.fund-balance strong { font-size: clamp(1.75rem, 4vw, 2.75rem); line-height: 1.2; font-weight: 600; letter-spacing: -.03em; overflow-wrap: anywhere; }
.fund-balance .danger { color: #c62828; }
.fund-balance .warning { color: #946000; }
small { font-size: .75rem; color: var(--admin-secondary); }
dl { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); border-top: 1px solid var(--admin-border); padding-top: 1rem; gap: 1.5rem; }
dd { font-size: 1.125rem; font-weight: 600; margin-top: .375rem; overflow-wrap: anywhere; }
dl small { display: block; margin-top: .375rem; }
.is-compact { display: grid; grid-template-columns: 1fr 3fr; gap: 1.5rem; }
.is-compact .fund-balance { margin: 0; }
.is-compact strong { font-size: 1.5rem; }
.is-compact dl { border: 0; padding: 0; }
:global(.dark) .fund-balance .danger { color: #ff8a80; }
:global(.dark) .fund-balance .warning { color: #ffd180; }
@media(max-width: 800px) { .is-compact { display: block; } .is-compact dl { border-top: 1px solid var(--admin-border); margin-top: 1rem; padding-top: 1rem; } }
@media(max-width: 550px) { dl { grid-template-columns: 1fr; gap: 1rem; } }
</style>
