<template>
  <section class="products-page">
    <div class="page-heading">
      <div><p>基础档案</p><h1>商品管理</h1></div>
      <el-button v-if="isAdmin" type="primary" @click="openCreate">新增商品</el-button>
    </div>

    <el-card class="table-card">
      <div class="toolbar">
        <el-input v-model="keyword" clearable placeholder="搜索名称、编号或品牌" class="search-input">
          <template #prefix><span>⌕</span></template>
        </el-input>
        <el-button @click="load" :loading="loading">刷新</el-button>
      </div>
      <el-table :data="filteredRows" v-loading="loading" empty-text="暂无商品" stripe>
        <el-table-column prop="product_code" label="编号" min-width="110" />
        <el-table-column prop="name" label="商品名称" min-width="140" />
        <el-table-column label="品牌" min-width="110">
          <template #default="{ row }">{{ row.brand || '—' }}</template>
        </el-table-column>
        <el-table-column label="规格" min-width="110">
          <template #default="{ row }">{{ row.specification || '—' }}</template>
        </el-table-column>
        <el-table-column label="单位换算" min-width="130">
          <template #default="{ row }">1{{ row.purchase_unit }} = {{ row.conversion_rate }}{{ row.base_unit }}</template>
        </el-table-column>
        <el-table-column label="最低库存" min-width="100" align="right">
          <template #default="{ row }">{{ row.min_stock }} {{ row.base_unit }}</template>
        </el-table-column>
        <el-table-column label="存放位置" min-width="120">
          <template #default="{ row }">{{ row.storage_location || '—' }}</template>
        </el-table-column>
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <span class="status-pill" :class="row.is_active ? 'is-on' : 'is-off'">{{ row.is_active ? '启用' : '停用' }}</span>
          </template>
        </el-table-column>
        <el-table-column v-if="isAdmin" label="操作" width="150" fixed="right">
          <template #default="{ row }">
            <el-button text type="primary" @click="openEdit(row)">编辑</el-button>
            <el-button text :type="row.is_active ? 'danger' : 'success'" @click="toggleActive(row)">
              {{ row.is_active ? '停用' : '启用' }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="dialogVisible" :title="editingId ? '编辑商品' : '新增商品'" width="min(680px, 94vw)">
      <el-form :model="form" label-position="top">
        <div class="form-grid">
          <el-form-item label="商品编号"><el-input v-model="form.product_code" placeholder="例如 T001" /></el-form-item>
          <el-form-item label="商品名称"><el-input v-model="form.name" placeholder="例如 生抽" /></el-form-item>
          <el-form-item label="品牌"><el-input v-model="form.brand" placeholder="可为空" /></el-form-item>
          <el-form-item label="规格"><el-input v-model="form.specification" placeholder="例如 1.9L/瓶" /></el-form-item>
          <el-form-item label="基本单位"><el-input v-model="form.base_unit" placeholder="瓶 / 袋 / kg" /></el-form-item>
          <el-form-item label="采购单位"><el-input v-model="form.purchase_unit" placeholder="箱 / 袋" /></el-form-item>
          <el-form-item label="换算率">
            <el-input-number v-model="form.conversion_rate" :min="0.000001" :precision="6" style="width:100%" />
            <small>1 个采购单位折合多少基本单位</small>
          </el-form-item>
          <el-form-item label="最低库存"><el-input-number v-model="form.min_stock" :min="0" :precision="3" style="width:100%" /></el-form-item>
          <el-form-item label="存放位置"><el-input v-model="form.storage_location" placeholder="例如 调料架A区" /></el-form-item>
          <el-form-item label="保质期（天）"><el-input-number v-model="form.shelf_life_days" :min="0" style="width:100%" /></el-form-item>
        </div>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </section>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import client from '../api/client'

const isAdmin = JSON.parse(localStorage.getItem('inventory_user') || '{}').is_admin === true
const rows = ref([])
const keyword = ref('')
const loading = ref(false)
const saving = ref(false)
const dialogVisible = ref(false)
const editingId = ref(null)
const form = reactive(emptyForm())

function emptyForm() {
  return {
    product_code: '', name: '', brand: '', specification: '', base_unit: '', purchase_unit: '',
    conversion_rate: 1, min_stock: 0, max_stock: 0, storage_location: '', shelf_life_days: null,
  }
}
const filteredRows = computed(() => {
  const search = keyword.value.trim().toLocaleLowerCase()
  if (!search) return rows.value
  return rows.value.filter(row => [row.product_code, row.name, row.brand, row.specification]
    .some(value => String(value || '').toLocaleLowerCase().includes(search)))
})

async function load() {
  loading.value = true
  try {
    rows.value = (await client.get('/products', { params: { include_inactive: isAdmin } })).data
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '加载商品失败')
  } finally {
    loading.value = false
  }
}
function openCreate() {
  editingId.value = null
  Object.assign(form, emptyForm())
  dialogVisible.value = true
}
function openEdit(row) {
  editingId.value = row.id
  Object.assign(form, emptyForm(), {
    product_code: row.product_code, name: row.name, brand: row.brand || '', specification: row.specification || '',
    base_unit: row.base_unit, purchase_unit: row.purchase_unit, conversion_rate: Number(row.conversion_rate),
    min_stock: Number(row.min_stock), max_stock: Number(row.max_stock), storage_location: row.storage_location || '',
    shelf_life_days: row.shelf_life_days,
  })
  dialogVisible.value = true
}
async function save() {
  if (!form.product_code.trim() || !form.name.trim() || !form.base_unit.trim() || !form.purchase_unit.trim()) {
    ElMessage.warning('请填写商品编号、名称、基本单位和采购单位')
    return
  }
  saving.value = true
  try {
    const payload = { ...form, product_code: form.product_code.trim(), name: form.name.trim() }
    if (editingId.value) {
      await client.put(`/products/${editingId.value}`, payload)
      ElMessage.success('商品已更新')
    } else {
      await client.post('/products', payload)
      ElMessage.success('商品已创建')
    }
    dialogVisible.value = false
    await load()
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '保存商品失败')
  } finally {
    saving.value = false
  }
}
async function toggleActive(row) {
  try {
    await client.post(`/products/${row.id}/set-active`, null, { params: { is_active: !row.is_active } })
    ElMessage.success(row.is_active ? '商品已停用' : '商品已启用')
    await load()
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '操作失败')
  }
}
onMounted(load)
</script>

<style scoped>
.products-page { max-width: 1180px; margin: 0 auto; }
.page-heading { display: flex; align-items: center; justify-content: space-between; margin: 3px 4px 20px; }
.page-heading p { margin: 0 0 4px; color: var(--ios-muted); font-size: 14px; }
.page-heading h1 { margin: 0; font-size: 30px; letter-spacing: -.8px; }
.table-card { padding: 4px; }
.toolbar { display: flex; gap: 10px; margin-bottom: 14px; }
.search-input { max-width: 320px; }
.form-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0 16px; }
.form-grid small { display: block; margin-top: 4px; color: var(--ios-muted); font-size: 11px; }
.status-pill { display: inline-block; padding: 4px 9px; border-radius: 999px; font-size: 12px; font-weight: 650; }
.is-on { color: #25834a; background: #e9f8ef; }
.is-off { color: #888; background: #f0f0f2; }
@media (max-width: 640px) { .page-heading h1 { font-size: 27px; } .form-grid { grid-template-columns: 1fr; } .search-input { max-width: none; } }
</style>
