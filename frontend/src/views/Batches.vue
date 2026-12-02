<template>
  <section class="batches-page">
    <div class="page-heading">
      <div><p>批次追踪</p><h1>批次库存</h1></div>
      <el-button @click="load" :loading="loading">刷新</el-button>
    </div>

    <div class="summary-row">
      <div class="summary-card"><span>在库批次</span><strong>{{ allRows.length }}</strong></div>
      <div class="summary-card warning"><span>30天内临期</span><strong>{{ expiringCount }}</strong></div>
      <div class="summary-card danger"><span>已过期</span><strong>{{ expiredCount }}</strong></div>
    </div>

    <el-card class="table-card">
      <div class="toolbar">
        <el-input v-model="keyword" clearable placeholder="搜索商品、品牌或批次号" class="search-input">
          <template #prefix><span>⌕</span></template>
        </el-input>
        <el-select v-model="statusFilter" class="status-select">
          <el-option label="全部状态" value="" />
          <el-option label="正常" value="ok" />
          <el-option label="临期" value="expiring" />
          <el-option label="已过期" value="expired" />
        </el-select>
        <el-button @click="exportCsv">导出表格</el-button>
      </div>
      <el-table :data="filteredRows" v-loading="loading" empty-text="暂无在库批次" stripe>
        <el-table-column prop="product_name" label="商品" min-width="140" />
        <el-table-column label="品牌" min-width="110">
          <template #default="{ row }">{{ row.brand || '—' }}</template>
        </el-table-column>
        <el-table-column label="规格" min-width="110">
          <template #default="{ row }">{{ row.specification || '—' }}</template>
        </el-table-column>
        <el-table-column prop="batch_no" label="批次号" min-width="140" />
        <el-table-column label="剩余数量" min-width="120" align="right">
          <template #default="{ row }"><strong>{{ formatQty(row.remaining_qty) }}</strong> {{ row.base_unit }}</template>
        </el-table-column>
        <el-table-column prop="production_date" label="生产日期" width="115" />
        <el-table-column label="到期日期" width="115">
          <template #default="{ row }">
            <span :class="{ 'expiry-urgent': row.status === 'expired' || row.status === 'expiring' }">
              {{ row.expiry_date || '—' }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <span class="status-pill" :class="statusClass(row.status)">{{ statusLabel(row.status) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="存放位置" min-width="120">
          <template #default="{ row }">{{ row.storage_location || '—' }}</template>
        </el-table-column>
      </el-table>
      <p class="table-footnote">按到期日期从近到远排列。领用时系统自动优先扣减临期合格批次，已过期批次不可领用。</p>
    </el-card>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import client from '../api/client'

const allRows = ref([])
const keyword = ref('')
const statusFilter = ref('')
const loading = ref(false)
const expiringCount = computed(() => allRows.value.filter(row => row.status === 'expiring').length)
const expiredCount = computed(() => allRows.value.filter(row => row.status === 'expired').length)
const filteredRows = computed(() => {
  const search = keyword.value.trim().toLocaleLowerCase()
  return allRows.value.filter(row => {
    const matchesStatus = !statusFilter.value || row.status === statusFilter.value
    const matchesText = !search || [row.product_name, row.product_code, row.brand, row.batch_no]
      .some(value => String(value || '').toLocaleLowerCase().includes(search))
    return matchesStatus && matchesText
  })
})

function formatQty(value) {
  return Number(value || 0).toLocaleString(undefined, { maximumFractionDigits: 3 })
}
function statusLabel(status) {
  return { ok: '正常', expiring: '临期', expired: '已过期' }[status] || status
}
function statusClass(status) {
  if (status === 'expired') return 'is-expired'
  if (status === 'expiring') return 'is-expiring'
  return 'is-ok'
}
async function load() {
  loading.value = true
  try {
    allRows.value = (await client.get('/batches')).data
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '加载批次失败')
  } finally {
    loading.value = false
  }
}
function exportCsv() {
  const columns = [
    ['商品编号', 'product_code'], ['商品名称', 'product_name'], ['品牌', 'brand'], ['规格', 'specification'],
    ['批次号', 'batch_no'], ['剩余数量', 'remaining_qty'], ['基本单位', 'base_unit'],
    ['生产日期', 'production_date'], ['到期日期', 'expiry_date'], ['存放位置', 'storage_location'],
  ]
  const csv = [columns.map(([label]) => label), ...filteredRows.value.map(row => columns.map(([, key]) => row[key] ?? ''))]
    .map(line => line.map(value => `"${String(value).replaceAll('"', '""')}"`).join(',')).join('\r\n')
  const url = URL.createObjectURL(new Blob(['\ufeff', csv], { type: 'text/csv;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = `批次库存_${new Date().toISOString().slice(0, 10)}.csv`
  link.click()
  URL.revokeObjectURL(url)
}
onMounted(load)
</script>

<style scoped>
.batches-page { max-width: 1180px; margin: 0 auto; }
.page-heading { display: flex; align-items: center; justify-content: space-between; margin: 3px 4px 20px; }
.page-heading p { margin: 0 0 4px; color: var(--ios-muted); font-size: 14px; }
.page-heading h1 { margin: 0; font-size: 30px; letter-spacing: -.8px; }
.summary-row { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-bottom: 16px; }
.summary-card { display: flex; flex-direction: column; gap: 8px; padding: 16px 18px; border-radius: 18px; background: var(--ios-card); box-shadow: 0 8px 28px rgba(43,48,59,.05); }
.summary-card span { color: var(--ios-muted); font-size: 13px; } .summary-card strong { font-size: 24px; }
.summary-card.warning strong { color: #c47a00; } .summary-card.danger strong { color: #c43b3b; }
.table-card { padding: 4px; }
.toolbar { display: flex; gap: 10px; margin-bottom: 14px; } .search-input { max-width: 320px; } .status-select { width: 140px; }
.status-pill { display: inline-block; padding: 5px 9px; border-radius: 999px; font-size: 12px; font-weight: 650; }
.is-ok { color: #25834a; background: #e9f8ef; } .is-expiring { color: #b96b00; background: #fff3dc; } .is-expired { color: #c43b3b; background: #fff0ef; }
.expiry-urgent { color: #c43b3b; font-weight: 650; }
.table-footnote { margin: 14px 0 2px; color: var(--ios-muted); font-size: 12px; }
@media (max-width: 700px) { .summary-row { grid-template-columns: repeat(3, 1fr); gap: 8px; } .summary-card { padding: 12px; } .summary-card strong { font-size: 20px; } .toolbar { flex-wrap: wrap; } .search-input, .status-select { max-width: none; width: 100%; } .page-heading h1 { font-size: 27px; } }
</style>
