<template>
  <section class="inbound-page">
    <div class="page-heading">
      <div>
        <p>采购登记</p>
        <h1>新增入库</h1>
      </div>
      <span class="step-badge">库存增加</span>
    </div>

    <el-card class="form-card">
      <el-form :model="form" label-position="top">
        <div class="form-grid">
          <el-form-item label="入库日期">
            <el-date-picker v-model="form.order_date" type="date" value-format="YYYY-MM-DD" style="width:100%" />
          </el-form-item>
          <el-form-item label="验收备注">
            <el-input v-model="form.remark" placeholder="选填，例如到货情况" />
          </el-form-item>
        </div>

        <div class="section-header">
          <div>
            <h2>入库商品</h2>
            <p>{{ isAdmin ? '从商品档案选取，或在本次入库时新增' : '从商品档案选取；需要新增商品请联系管理员' }}</p>
          </div>
          <el-radio-group v-model="sourceType" size="small">
            <el-radio-button value="existing">已有商品</el-radio-button>
            <el-radio-button v-if="isAdmin" value="custom">自定义商品</el-radio-button>
          </el-radio-group>
        </div>

        <template v-if="sourceType === 'existing'">
          <el-form-item label="商品">
            <el-select v-model="line.product_id" placeholder="搜索商品名称或编号" filterable style="width:100%">
              <el-option
                v-for="product in products"
                :key="product.id"
                :label="`${product.name}（${product.product_code}）· ${product.brand || '未填品牌'} · 1${product.purchase_unit}=${product.conversion_rate}${product.base_unit}`"
                :value="product.id"
              />
            </el-select>
          </el-form-item>
        </template>

        <template v-else>
          <div class="form-grid">
            <el-form-item label="商品编号"><el-input v-model="custom.product_code" placeholder="例如 T002" /></el-form-item>
            <el-form-item label="商品名称"><el-input v-model="custom.name" placeholder="例如 白砂糖" /></el-form-item>
            <el-form-item label="品牌"><el-input v-model="custom.brand" placeholder="例如 某品牌" /></el-form-item>
            <el-form-item label="规格"><el-input v-model="custom.specification" placeholder="例如 1.9L/瓶" /></el-form-item>
            <el-form-item label="库存基本单位"><el-input v-model="custom.base_unit" placeholder="瓶 / 袋 / kg" /></el-form-item>
            <el-form-item label="采购单位"><el-input v-model="custom.purchase_unit" placeholder="瓶 / 箱 / 袋" /></el-form-item>
            <el-form-item label="单位换算">
              <el-input-number v-model="custom.conversion_rate" :min="0.000001" :precision="6" style="width:100%" />
              <small>1 个采购单位折合多少基本单位</small>
            </el-form-item>
            <el-form-item label="最低库存">
              <el-input-number v-model="custom.min_stock" :min="0" :precision="3" style="width:100%" />
            </el-form-item>
          </div>
        </template>

        <div class="form-grid">
          <el-form-item label="入库数量（按采购单位）">
            <el-input-number v-model="line.purchase_qty" :min="0.000001" :precision="3" style="width:100%" />
            <small>入库后按换算率折算为 {{ selectedProductBaseUnit || '基本单位' }} 入账</small>
          </el-form-item>
          <el-form-item label="批次号（可留空自动生成）"><el-input v-model="line.batch_no" placeholder="例如 LOT20261130" /></el-form-item>
          <el-form-item label="生产日期"><el-date-picker v-model="line.production_date" type="date" value-format="YYYY-MM-DD" style="width:100%" /></el-form-item>
          <el-form-item label="到期日期"><el-date-picker v-model="line.expiry_date" type="date" value-format="YYYY-MM-DD" style="width:100%" /></el-form-item>
        </div>

        <div class="submit-row">
          <p>折算入库量 <strong>{{ convertedQty }}</strong> {{ selectedProductBaseUnit || '' }}</p>
          <el-button type="primary" :loading="loading" @click="submit">
            {{ isAdmin ? '确认并审核入库' : '提交入库待审核' }}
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
const sourceType = ref('existing')
const form = reactive({ order_date: new Date().toISOString().slice(0, 10), remark: '' })
const line = reactive({ product_id: null, purchase_qty: 1, batch_no: '', production_date: null, expiry_date: null })
const custom = reactive({
  product_code: '', name: '', brand: '', specification: '',
  base_unit: '', purchase_unit: '', conversion_rate: 1, min_stock: 0,
})
const selectedProduct = computed(() => products.value.find(product => product.id === line.product_id) || null)
const selectedProductBaseUnit = computed(() =>
  sourceType.value === 'custom' ? custom.base_unit : (selectedProduct.value?.base_unit || '')
)
const convertedQty = computed(() => {
  const rate = Number(sourceType.value === 'custom' ? custom.conversion_rate : (selectedProduct.value?.conversion_rate || 1))
  return (Number(line.purchase_qty || 0) * rate).toLocaleString(undefined, { maximumFractionDigits: 3 })
})

async function loadOptions() {
  try {
    products.value = (await client.get('/products')).data
    if (!line.product_id && products.value.length) line.product_id = products.value[0].id
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '加载商品失败')
  }
}

onMounted(loadOptions)

async function submit() {
  if (sourceType.value === 'existing' && !line.product_id) {
    ElMessage.warning('请先选择商品')
    return
  }
  if (sourceType.value === 'custom' && (!custom.product_code.trim() || !custom.name.trim() || !custom.base_unit.trim() || !custom.purchase_unit.trim())) {
    ElMessage.warning('请填写自定义商品编号、名称和单位')
    return
  }
  if (line.production_date && line.expiry_date && line.expiry_date < line.production_date) {
    ElMessage.warning('到期日期不能早于生产日期')
    return
  }
  loading.value = true
  try {
    const item = {
      ...(sourceType.value === 'existing' ? { product_id: line.product_id } : {
        custom_product: {
          ...custom,
          product_code: custom.product_code.trim(),
          name: custom.name.trim(),
          base_unit: custom.base_unit.trim(),
          purchase_unit: custom.purchase_unit.trim(),
        },
      }),
      purchase_qty: line.purchase_qty,
      batch_no: line.batch_no.trim(),
      production_date: line.production_date || null,
      expiry_date: line.expiry_date || null,
    }
    const { data: created } = await client.post('/inbound', {
      order_date: form.order_date,
      remark: form.remark.trim() || null,
      items: [item],
    })
    if (isAdmin) {
      try {
        await client.post(`/inbound/${created.id}/approve`)
        ElMessage.success(`入库单 ${created.order_no} 已审核，库存已更新`)
      } catch (approveError) {
        ElMessage.warning(`入库单 ${created.order_no} 已保存为待审核，审核失败：${approveError.response?.data?.detail || '请到单据中心重试'}`)
      }
    } else {
      ElMessage.success(`入库单 ${created.order_no} 已提交，等待管理员审核`)
    }
    line.batch_no = ''
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '提交入库失败')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.inbound-page { max-width: 860px; margin: 0 auto; }
.page-heading { display:flex; align-items:center; justify-content:space-between; margin: 3px 4px 20px; }
.page-heading p { margin:0 0 4px; color:var(--ios-muted); font-size:14px; } .page-heading h1 { margin:0; font-size:30px; letter-spacing:-.8px; }
.step-badge { padding:8px 12px; border-radius:999px; color:#24834b; background:#e9f8ef; font-size:13px; font-weight:650; }
.form-card { padding: 8px; }
.form-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:0 18px; }
.section-header { display:flex; justify-content:space-between; align-items:center; gap:12px; margin: 12px 0 16px; padding-top:16px; border-top:1px solid rgba(60,60,67,.08); }
.section-header h2 { margin:0 0 4px; font-size:17px; } .section-header p { margin:0; color:var(--ios-muted); font-size:12px; }
.section-header :deep(.el-radio-button__inner) { border-radius:10px !important; }
.form-grid small { display:block; margin-top:5px; color:var(--ios-muted); font-size:11px; }
.submit-row { display:flex; align-items:center; justify-content:space-between; gap:12px; margin-top:10px; padding-top:18px; border-top:1px solid rgba(60,60,67,.08); }
.submit-row p { margin:0; color:var(--ios-muted); } .submit-row strong { margin-left:6px; color:var(--ios-text); font-size:22px; }
@media(max-width:640px) { .form-grid{grid-template-columns:1fr;gap:0;} .section-header{align-items:flex-start;flex-direction:column;} .submit-row{align-items:stretch;flex-direction:column;} .submit-row .el-button{width:100%;} }
</style>
