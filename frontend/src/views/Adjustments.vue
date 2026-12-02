<template>
  <section class="adjustments-page">
    <div class="page-heading">
      <div><p>库存修正</p><h1>退料与报损</h1></div>
      <el-button type="primary" @click="openCreate">新增调整单</el-button>
    </div>

    <el-card class="table-card">
      <div class="toolbar">
        <el-select v-model="statusFilter" class="status-select" @change="load">
          <el-option label="全部状态" value="" />
          <el-option label="待审核" value="draft" />
          <el-option label="已通过" value="approved" />
          <el-option label="已驳回" value="rejected" />
        </el-select>
        <el-button @click="load" :loading="loading">刷新</el-button>
      </div>
      <el-table :data="rows" v-loading="loading" empty-text="暂无调整单" stripe>
        <el-table-column prop="adjustment_no" label="单号" min-width="170" />
        <el-table-column label="类型" width="90">
          <template #default="{ row }">
            <span class="type-pill" :class="row.adjustment_type === 'return' ? 'is-return' : 'is-scrap'">
              {{ row.adjustment_type === 'return' ? '退料' : '报损' }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="product_name" label="商品" min-width="130" />
        <el-table-column label="品牌" min-width="100">
          <template #default="{ row }">{{ row.brand || '—' }}</template>
        </el-table-column>
        <el-table-column label="数量" min-width="100" align="right">
          <template #default="{ row }"><strong>{{ row.qty }}</strong> {{ row.base_unit }}</template>
        </el-table-column>
        <el-table-column label="批次" min-width="120">
          <template #default="{ row }">{{ row.batch_no || '自动分配' }}</template>
        </el-table-column>
        <el-table-column prop="reason" label="原因" min-width="160" show-overflow-tooltip />
        <el-table-column prop="created_by_name" label="提交人" min-width="100" />
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <span class="status-pill" :class="statusClass(row.status)">{{ statusLabel(row.status) }}</span>
          </template>
        </el-table-column>
        <el-table-column v-if="isAdmin" label="操作" width="150" fixed="right">
          <template #default="{ row }">
            <template v-if="row.status === 'draft'">
              <el-button text type="success" :loading="actingId === row.id" @click="approve(row)">通过</el-button>
              <el-button text type="danger" :loading="actingId === row.id" @click="rejectOrder(row)">驳回</el-button>
            </template>
            <span v-else class="handled-by">{{ row.approved_by_name || '—' }}</span>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="formVisible" title="新增退料 / 报损单" width="min(560px, 94vw)">
      <el-form :model="form" label-position="top">
        <el-form-item label="调整类型">
          <el-radio-group v-model="form.adjustment_type">
            <el-radio-button value="return">退料（库存增加）</el-radio-button>
            <el-radio-button value="scrap">报损（库存减少）</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="商品">
          <el-select v-model="form.product_id" filterable placeholder="搜索商品" style="width:100%" @change="form.batch_id = null">
            <el-option
              v-for="product in products"
              :key="product.id"
              :value="product.id"
              :label="`${product.name}（${product.brand || '未填品牌'}）· 库存 ${product.quantity} ${product.base_unit}`"
            />
          </el-select>
        </el-form-item>
        <el-form-item :label="form.adjustment_type === 'scrap' ? '指定批次（可留空按到期日分配）' : '退回批次（可留空新建批次）'">
          <el-select v-model="form.batch_id" clearable filterable placeholder="留空则自动处理" style="width:100%">
            <el-option
              v-for="batch in productBatches"
              :key="batch.id"
              :value="batch.id"
              :label="`${batch.batch_no} · 剩 ${batch.remaining_qty} ${batch.base_unit} · 到期 ${batch.expiry_date || '无'}`"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="数量（基本单位）">
          <el-input-number v-model="form.qty" :min="0.000001" :precision="3" style="width:100%" />
        </el-form-item>
        <el-form-item label="原因">
          <el-input v-model="form.reason" type="textarea" :rows="3" placeholder="例如：领用后剩余退回 / 过期变质报损" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submit">提交待审核</el-button>
      </template>
    </el-dialog>
  </section>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import client from '../api/client'

const isAdmin = JSON.parse(localStorage.getItem('inventory_user') || '{}').is_admin === true
const rows = ref([])
const products = ref([])
const allBatches = ref([])
const statusFilter = ref('')
const loading = ref(false)
const saving = ref(false)
const actingId = ref(null)
const formVisible = ref(false)
const form = reactive(emptyForm())

function emptyForm() {
  return { adjustment_type: 'return', product_id: null, batch_id: null, qty: 1, reason: '' }
}
const productBatches = computed(() => allBatches.value.filter(batch => batch.product_id === form.product_id))
const selectedBatch = computed(() => productBatches.value.find(batch => batch.id === form.batch_id) || null)
const statusLabels = { draft: '待审核', approved: '已通过', rejected: '已驳回' }
function statusLabel(status) { return statusLabels[status] || status }
function statusClass(status) {
  if (status === 'draft') return 'is-pending'
  if (status === 'rejected') return 'is-rejected'
  return 'is-ok'
}
async function load() {
  loading.value = true
  try {
    const params = statusFilter.value ? { status: statusFilter.value } : {}
    rows.value = (await client.get('/adjustments', { params })).data
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '加载调整单失败')
  } finally {
    loading.value = false
  }
}
async function loadOptions() {
  try {
    const [inventory, batches] = await Promise.all([client.get('/inventory'), client.get('/batches')])
    products.value = inventory.data
    allBatches.value = batches.data
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '加载商品或批次失败')
  }
}
function openCreate() {
  Object.assign(form, emptyForm())
  formVisible.value = true
}
async function submit() {
  if (!form.product_id) {
    ElMessage.warning('请选择商品')
    return
  }
  if (!form.reason.trim() || form.reason.trim().length < 2) {
    ElMessage.warning('请填写调整原因')
    return
  }
  if (form.adjustment_type === 'scrap' && selectedBatch.value && Number(form.qty) > Number(selectedBatch.value.remaining_qty)) {
    ElMessage.warning(`指定批次只剩 ${selectedBatch.value.remaining_qty}，请减少报损数量或留空自动分配`)
    return
  }
  saving.value = true
  try {
    await client.post('/adjustments', { ...form, reason: form.reason.trim() })
    ElMessage.success('调整单已提交，等待管理员审核')
    formVisible.value = false
    await Promise.all([load(), loadOptions()])
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '提交失败')
  } finally {
    saving.value = false
  }
}
async function approve(row) {
  actingId.value = row.id
  try {
    await client.post(`/adjustments/${row.id}/approve`)
    ElMessage.success(row.adjustment_type === 'return' ? '退料已入库' : '报损已扣减库存')
    await Promise.all([load(), loadOptions()])
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '审核失败')
  } finally {
    actingId.value = null
  }
}
async function rejectOrder(row) {
  try {
    const { value } = await ElMessageBox.prompt('请填写驳回原因', '驳回调整单', {
      confirmButtonText: '确认驳回',
      cancelButtonText: '取消',
      inputValidator: (text) => (text && text.trim() ? true : '请填写驳回原因'),
    })
    actingId.value = row.id
    await client.post(`/adjustments/${row.id}/reject`, { reason: value.trim() })
    ElMessage.success('调整单已驳回')
    await load()
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') {
      ElMessage.error(error.response?.data?.detail || '驳回失败')
    }
  } finally {
    actingId.value = null
  }
}
onMounted(async () => { await load(); await loadOptions() })
</script>

<style scoped>
.adjustments-page { max-width: 1180px; margin: 0 auto; }
.page-heading { display: flex; align-items: center; justify-content: space-between; margin: 3px 4px 20px; }
.page-heading p { margin: 0 0 4px; color: var(--ios-muted); font-size: 14px; }
.page-heading h1 { margin: 0; font-size: 30px; letter-spacing: -.8px; }
.table-card { padding: 4px; }
.toolbar { display: flex; gap: 10px; margin-bottom: 14px; } .status-select { width: 160px; }
.type-pill, .status-pill { display: inline-block; padding: 5px 9px; border-radius: 999px; font-size: 12px; font-weight: 650; }
.is-return { color: #25834a; background: #e9f8ef; } .is-scrap { color: #c43b3b; background: #fff0ef; }
.is-pending { color: #b96b00; background: #fff3dc; } .is-ok { color: #25834a; background: #e9f8ef; } .is-rejected { color: #c43b3b; background: #fff0ef; }
.handled-by { color: var(--ios-muted); font-size: 12px; }
@media (max-width: 640px) { .page-heading h1 { font-size: 27px; } .toolbar { flex-wrap: wrap; } .status-select { width: 100%; } }
</style>
