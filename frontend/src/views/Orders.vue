<template>
  <section class="orders-page">
    <div class="page-heading">
      <div><p>单据流转</p><h1>单据中心</h1></div>
      <el-button @click="load" :loading="loading">刷新</el-button>
    </div>

    <div class="toolbar">
      <el-radio-group v-model="orderType" @change="onTypeChange">
        <el-radio-button value="inbound">入库单</el-radio-button>
        <el-radio-button value="outbound">领用单</el-radio-button>
      </el-radio-group>
      <el-select v-model="statusFilter" class="status-select" @change="load">
        <el-option label="全部状态" value="" />
        <el-option label="待审核" value="draft" />
        <el-option label="已通过" :value="orderType === 'inbound' ? 'received' : 'outbound'" />
        <el-option label="已驳回" value="rejected" />
      </el-select>
    </div>

    <el-card class="table-card">
      <el-table :data="rows" v-loading="loading" empty-text="暂无单据">
        <el-table-column prop="order_no" label="单号" min-width="180" />
        <el-table-column :prop="orderType === 'inbound' ? 'order_date' : 'outbound_date'" label="日期" width="115" />
        <el-table-column :label="orderType === 'inbound' ? '入库来源' : '领用部门'" min-width="130">
          <template #default="{ row }">{{ orderType === 'inbound' ? '内部入库' : row.department }}</template>
        </el-table-column>
        <el-table-column :prop="orderType === 'inbound' ? 'created_by_name' : 'applicant_name'" label="提交人" min-width="100" />
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <span class="status-pill" :class="statusClass(row.status)">{{ statusLabel(row.status) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button text type="primary" @click="showDetail(row)">详情</el-button>
            <template v-if="isAdmin && row.status === 'draft'">
              <el-button text type="success" :loading="actingId === row.id" @click="approve(row)">通过</el-button>
              <el-button text type="danger" :loading="actingId === row.id" @click="rejectOrder(row)">驳回</el-button>
            </template>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="detailVisible" :title="`${detailTitle()} · ${current?.order_no || ''}`" width="min(720px, 94vw)">
      <template v-if="current">
        <p class="detail-meta">
          {{ orderType === 'inbound' ? '来源：内部入库' : `领用部门：${current.department}` }}
          · 提交人：{{ orderType === 'inbound' ? current.created_by_name : current.applicant_name }}
          · 状态：{{ statusLabel(current.status) }}
        </p>
        <p v-if="current.remark" class="detail-remark">备注：{{ current.remark }}</p>
        <el-table :data="current.items || []" empty-text="无明细" size="small">
          <el-table-column prop="product_name" label="商品" min-width="130" />
          <el-table-column prop="product_code" label="编号" min-width="100" />
          <el-table-column label="品牌" min-width="100">
            <template #default="{ row }">{{ row.brand || '—' }}</template>
          </el-table-column>
          <template v-if="orderType === 'inbound'">
            <el-table-column label="采购数量" min-width="100">
              <template #default="{ row }">{{ row.purchase_qty }} {{ row.purchase_unit }}</template>
            </el-table-column>
            <el-table-column label="入库数量" min-width="100">
              <template #default="{ row }">{{ row.base_qty }} {{ row.base_unit }}</template>
            </el-table-column>
            <el-table-column prop="batch_no" label="批次" min-width="110" />
            <el-table-column prop="production_date" label="生产日期" width="110" />
            <el-table-column prop="expiry_date" label="到期日" width="110" />
          </template>
          <template v-else>
            <el-table-column label="申请数量" min-width="100">
              <template #default="{ row }">{{ row.requested_qty }} {{ row.base_unit }}</template>
            </el-table-column>
            <el-table-column prop="base_qty" label="实发数量" min-width="100" />
          </template>
        </el-table>
      </template>
      <template #footer>
        <div class="dialog-footer">
          <template v-if="isAdmin && current?.status === 'draft'">
            <el-button type="success" :loading="actingId === current.id" @click="approve(current)">通过</el-button>
            <el-button type="danger" :loading="actingId === current.id" @click="rejectOrder(current)">驳回</el-button>
          </template>
          <el-button @click="detailVisible = false">关闭</el-button>
        </div>
      </template>
    </el-dialog>
  </section>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import client from '../api/client'

const isAdmin = JSON.parse(localStorage.getItem('inventory_user') || '{}').is_admin === true
const orderType = ref('inbound')
const statusFilter = ref('')
const rows = ref([])
const loading = ref(false)
const actingId = ref(null)
const detailVisible = ref(false)
const current = ref(null)
const detailTitle = () => (orderType.value === 'inbound' ? '入库单' : '领用单')

const statusLabels = { draft: '待审核', received: '已入库', outbound: '已领用', rejected: '已驳回' }
function statusLabel(status) { return statusLabels[status] || status }
function statusClass(status) {
  if (status === 'draft') return 'is-pending'
  if (status === 'rejected') return 'is-rejected'
  return 'is-done'
}
async function load() {
  loading.value = true
  try {
    const params = statusFilter.value ? { status: statusFilter.value } : {}
    rows.value = (await client.get(`/${orderType.value}`, { params })).data
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '加载单据失败')
  } finally {
    loading.value = false
  }
}
function onTypeChange() {
  statusFilter.value = ''
  load()
}
function showDetail(row) {
  current.value = row
  detailVisible.value = true
}
async function approve(row) {
  actingId.value = row.id
  try {
    await client.post(`/${orderType.value}/${row.id}/approve`)
    ElMessage.success('单据已审核，库存已更新')
    detailVisible.value = false
    await load()
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '审核失败')
  } finally {
    actingId.value = null
  }
}
async function rejectOrder(row) {
  try {
    const { value } = await ElMessageBox.prompt('请填写驳回原因', '驳回单据', {
      confirmButtonText: '确认驳回',
      cancelButtonText: '取消',
      inputValidator: (text) => (text && text.trim() ? true : '请填写驳回原因'),
    })
    actingId.value = row.id
    await client.post(`/${orderType.value}/${row.id}/reject`, { reason: value.trim() })
    ElMessage.success('单据已驳回')
    detailVisible.value = false
    await load()
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') {
      ElMessage.error(error.response?.data?.detail || '驳回失败')
    }
  } finally {
    actingId.value = null
  }
}
onMounted(load)
</script>

<style scoped>
.orders-page { max-width: 1180px; margin: 0 auto; }
.page-heading { display: flex; align-items: center; justify-content: space-between; margin: 3px 4px 20px; }
.page-heading p { margin: 0 0 4px; color: var(--ios-muted); font-size: 14px; }
.page-heading h1 { margin: 0; font-size: 30px; letter-spacing: -.8px; }
.toolbar { display: flex; gap: 10px; align-items: center; margin-bottom: 14px; }
.status-select { width: 140px; }
.table-card { padding: 4px; }
.status-pill { display: inline-block; padding: 5px 9px; border-radius: 999px; font-size: 12px; font-weight: 650; }
.is-pending { color: #b96b00; background: #fff3dc; }
.is-done { color: #25834a; background: #e9f8ef; }
.is-rejected { color: #c43b3b; background: #fff0ef; }
.detail-meta, .detail-remark { margin: 0 0 10px; color: var(--ios-muted); font-size: 13px; line-height: 1.6; }
.dialog-footer { display: flex; justify-content: flex-end; gap: 8px; }
@media (max-width: 640px) { .page-heading h1 { font-size: 27px; } .toolbar { flex-wrap: wrap; } .status-select { width: 100%; } }
</style>
