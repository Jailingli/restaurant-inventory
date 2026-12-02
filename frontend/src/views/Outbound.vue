<template>
  <section class="outbound-page">
    <div class="page-heading">
      <div>
        <p>库存减少</p>
        <h1>厨房领用</h1>
      </div>
      <span class="step-badge">先到期先出</span>
    </div>

    <el-card class="form-card">
      <el-form :model="form" label-position="top">
        <div class="form-grid">
          <el-form-item label="领用部门">
            <el-input v-model="form.department" placeholder="例如 厨房" />
          </el-form-item>
          <el-form-item label="领用日期">
            <el-date-picker v-model="form.outbound_date" type="date" value-format="YYYY-MM-DD" style="width:100%" />
          </el-form-item>
        </div>

        <div class="form-grid">
          <el-form-item label="领用商品">
            <el-select v-model="line.product_id" placeholder="搜索商品" filterable style="width:100%">
              <el-option
                v-for="product in products"
                :key="product.id"
                :value="product.id"
                :label="`${product.name}（${product.product_code}）· 库存 ${formatQty(product.quantity)} ${product.base_unit}`"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="领用数量（基本单位）">
            <el-input-number v-model="line.qty" :min="0.000001" :precision="3" style="width:100%" />
          </el-form-item>
        </div>

        <el-alert
          v-if="line.product_id && eligibleQty <= 0"
          title="该商品没有可领用的合格批次，已过期批次不能领用。请先登记入库。"
          type="warning"
          :closable="false"
          show-icon
          class="stock-alert"
        />
        <el-alert
          v-else
          :title="selectedProduct ? `当前可领用 ${formatQty(eligibleQty)} ${selectedProduct.base_unit}，系统自动优先分配最早到期批次` : '选择商品后显示可领用数量'"
          type="info"
          :closable="false"
          show-icon
          class="stock-alert"
        />

        <div class="submit-row">
          <p v-if="selectedProduct">库存合计 {{ formatQty(selectedProduct.quantity) }} {{ selectedProduct.base_unit }}</p>
          <p v-else>请先选择商品</p>
          <el-button type="success" :loading="loading" @click="submit">
            {{ isAdmin ? '确认并审核出库' : '提交领用待审核' }}
          </el-button>
        </div>
      </el-form>
    </el-card>
  </section>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import client from '../api/client'

const loading = ref(false)
const isAdmin = JSON.parse(localStorage.getItem('inventory_user') || '{}').is_admin === true
const products = ref([])
const batches = ref([])
const form = reactive({ department: '厨房', outbound_date: new Date().toISOString().slice(0, 10), remark: '' })
const line = reactive({ product_id: null, qty: 1 })

const selectedProduct = computed(() => products.value.find(product => product.id === line.product_id) || null)
const eligibleQty = computed(() => batches.value
  .filter(batch => batch.product_id === line.product_id && batch.status !== 'expired')
  .reduce((sum, batch) => sum + Number(batch.remaining_qty || 0), 0))

function formatQty(value) {
  return Number(value || 0).toLocaleString(undefined, { maximumFractionDigits: 3 })
}

onMounted(async () => {
  try {
    const [inventory, batchRows] = await Promise.all([
      client.get('/inventory'),
      client.get('/batches'),
    ])
    products.value = inventory.data
    batches.value = batchRows.data
    line.product_id = products.value.find(product => Number(product.quantity) > 0)?.id || null
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '加载库存商品失败')
  }
})

async function submit() {
  if (!line.product_id) {
    ElMessage.warning('请选择领用商品')
    return
  }
  if (Number(line.qty) > eligibleQty.value) {
    ElMessage.warning(`可领用数量只有 ${formatQty(eligibleQty.value)}，请减少领用数量`)
    return
  }
  loading.value = true
  try {
    const created = await client.post('/outbound', { ...form, items: [{ ...line }] })
    if (isAdmin) {
      await client.post(`/outbound/${created.data.id}/approve`)
      ElMessage.success('领用审核成功，库存已更新')
    } else {
      ElMessage.success(`领用单 ${created.data.order_no} 已提交，等待管理员审核`)
    }
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '领用失败')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.outbound-page { max-width: 860px; margin: 0 auto; }
.page-heading { display: flex; align-items: center; justify-content: space-between; margin: 3px 4px 20px; }
.page-heading p { margin: 0 0 4px; color: var(--ios-muted); font-size: 14px; }
.page-heading h1 { margin: 0; font-size: 30px; letter-spacing: -.8px; }
.step-badge { padding: 8px 12px; border-radius: 999px; color: #24834b; background: #e9f8ef; font-size: 13px; font-weight: 650; }
.form-card { padding: 8px; }
.form-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0 18px; }
.stock-alert { margin: 4px 0 18px; }
.submit-row { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding-top: 18px; border-top: 1px solid rgba(60, 60, 67, .08); }
.submit-row p { margin: 0; color: var(--ios-muted); }
@media (max-width: 640px) {
  .form-grid { grid-template-columns: 1fr; gap: 0; }
  .submit-row { align-items: stretch; flex-direction: column; }
  .submit-row .el-button { width: 100%; }
}
</style>
