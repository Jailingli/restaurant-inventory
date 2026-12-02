<template>
  <section class="inventory-page">
    <div class="page-heading">
      <div><p>库存查询</p><h1>库存总表</h1></div>
      <el-button @click="load" :loading="loading">刷新</el-button>
    </div>

    <div class="summary-row">
      <div class="summary-card"><span>商品总数</span><strong>{{ filteredRows.length }}</strong></div>
      <div class="summary-card"><span>有库存商品</span><strong>{{ inStockCount }}</strong></div>
      <div class="summary-card warning"><span>低于最低库存</span><strong>{{ lowStockCount }}</strong></div>
    </div>

    <el-card class="table-card">
      <div class="table-toolbar">
        <el-input v-model="keyword" clearable placeholder="搜索商品名称、编号或存放位置" class="search-input">
          <template #prefix><span>⌕</span></template>
        </el-input>
        <el-select v-model="stockFilter" class="stock-select">
          <el-option label="全部库存状态" value="all" />
          <el-option label="低库存" value="low" />
          <el-option label="库存充足" value="ok" />
        </el-select>
        <el-checkbox v-if="isAdmin" v-model="showInactive" @change="load">显示已停用</el-checkbox>
        <el-button @click="exportCsv">导出表格</el-button>
      </div>
      <el-table :data="filteredRows" stripe v-loading="loading" empty-text="暂无库存商品">
        <el-table-column prop="product_code" label="商品编号" min-width="120" />
        <el-table-column prop="name" label="商品名称" min-width="150" />
        <el-table-column label="品牌" min-width="110">
          <template #default="{ row }">{{ row.brand || '—' }}</template>
        </el-table-column>
        <el-table-column prop="specification" label="规格" min-width="110">
          <template #default="{ row }">{{ row.specification || '—' }}</template>
        </el-table-column>
        <el-table-column label="当前库存" min-width="130" align="right">
          <template #default="{ row }"><strong>{{ formatQty(row.quantity) }}</strong> <span class="unit">{{ row.base_unit }}</span></template>
        </el-table-column>
        <el-table-column label="最低库存" min-width="120" align="right">
          <template #default="{ row }">{{ formatQty(row.min_stock) }} <span class="unit">{{ row.base_unit }}</span></template>
        </el-table-column>
        <el-table-column label="库存状态" min-width="110">
          <template #default="{ row }">
            <span v-if="!row.is_active" class="status-pill is-off">已停用</span>
            <span v-else class="status-pill" :class="Number(row.quantity) <= 0 || Number(row.quantity) < Number(row.min_stock) ? 'is-low' : 'is-ok'">
              {{ Number(row.quantity) <= 0 || Number(row.quantity) < Number(row.min_stock) ? '需要补货' : '充足' }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="storage_location" label="存放位置" min-width="130">
          <template #default="{ row }">{{ row.storage_location || '—' }}</template>
        </el-table-column>
      </el-table>
      <p class="table-footnote">库存数量按商品基本单位统计。临期批次会在首页提醒，领用时自动优先分配临期批次。</p>
    </el-card>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import client from '../api/client'

const isAdmin = JSON.parse(localStorage.getItem('inventory_user') || '{}').is_admin === true
const rows = ref([])
const loading = ref(false)
const keyword = ref('')
const stockFilter = ref('all')
const showInactive = ref(false)
const filteredRows = computed(() => {
  const search = keyword.value.trim().toLocaleLowerCase()
  return rows.value.filter((row) => {
    const matchesText = !search || [row.product_code, row.name, row.brand, row.storage_location, row.specification]
      .some(value => String(value || '').toLocaleLowerCase().includes(search))
    const low = Number(row.quantity) <= 0 || Number(row.quantity) < Number(row.min_stock)
    return matchesText && (stockFilter.value === 'all' || (stockFilter.value === 'low' ? low : !low))
  })
})
const inStockCount = computed(() => filteredRows.value.filter(row => Number(row.quantity) > 0).length)
const lowStockCount = computed(() => filteredRows.value.filter(row => Number(row.quantity) <= 0 || Number(row.quantity) < Number(row.min_stock)).length)

async function load() {
  loading.value = true
  try {
    rows.value = (await client.get('/inventory', { params: { include_inactive: showInactive.value } })).data
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '加载库存失败')
  } finally {
    loading.value = false
  }
}

function formatQty(value) {
  return Number(value || 0).toLocaleString(undefined, { maximumFractionDigits: 3 })
}

function exportCsv() {
  const columns = [
    ['商品编号', 'product_code'], ['商品名称', 'name'], ['品牌', 'brand'], ['规格', 'specification'],
    ['当前库存', 'quantity'], ['单位', 'base_unit'], ['最低库存', 'min_stock'], ['存放位置', 'storage_location'],
  ]
  const csv = [
    columns.map(([label]) => label),
    ...filteredRows.value.map(row => columns.map(([, key]) => row[key] ?? '')),
  ].map(line => line.map(value => `"${String(value).replaceAll('"', '""')}"`).join(',')).join('\r\n')
  const url = URL.createObjectURL(new Blob(['\ufeff', csv], { type: 'text/csv;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = `库存总表_${new Date().toISOString().slice(0, 10)}.csv`
  link.click()
  URL.revokeObjectURL(url)
}

onMounted(load)
</script>

<style scoped>
.inventory-page { max-width:1180px; margin:0 auto; }
.page-heading { display:flex; align-items:center; justify-content:space-between; margin:3px 4px 20px; }
.page-heading p { margin:0 0 4px; color:var(--ios-muted); font-size:14px; } .page-heading h1 { margin:0; font-size:30px; letter-spacing:-.8px; }
.summary-row { display:grid; grid-template-columns:repeat(3,1fr); gap:12px; margin-bottom:16px; }
.summary-card { display:flex; flex-direction:column; gap:8px; padding:16px 18px; border-radius:18px; background:var(--ios-card); box-shadow:0 8px 28px rgba(43,48,59,.05); }
.summary-card span { color:var(--ios-muted); font-size:13px; } .summary-card strong { font-size:24px; letter-spacing:-.5px; } .summary-card.warning strong { color:#c47a00; }
.table-card { padding:4px; } .table-toolbar { display:flex; gap:10px; margin-bottom:14px; } .search-input { max-width:360px; } .stock-select { width:160px; }
.unit { color:var(--ios-muted); font-size:12px; } .status-pill { display:inline-block; padding:5px 9px; border-radius:999px; font-size:12px; font-weight:650; } .is-low { color:#b96b00; background:#fff3dc; } .is-ok { color:#25834a; background:#e9f8ef; } .is-off { color:#888; background:#f0f0f2; }
.table-footnote { margin:14px 0 2px; color:var(--ios-muted); font-size:12px; }
@media(max-width:700px) { .summary-row{grid-template-columns:repeat(2,1fr);gap:8px;} .summary-card{padding:13px;border-radius:15px;} .summary-card strong{font-size:21px;} .table-toolbar{flex-wrap:wrap;} .search-input{max-width:none;width:100%;} .stock-select{flex:1;} .page-heading h1{font-size:27px;} }
</style>
