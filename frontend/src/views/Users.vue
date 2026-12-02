<template>
  <section class="users-page">
    <div class="page-heading">
      <div><p>权限与成员</p><h1>员工账号</h1></div>
      <span class="role-badge">管理员</span>
    </div>

    <div class="user-layout">
      <el-card class="create-card">
        <template #header><div><strong>创建普通员工账号</strong><small>新账号可查看库存、提交入库和领用申请</small></div></template>
        <el-form :model="form" label-position="top" @submit.prevent="createUser">
          <el-form-item label="登录用户名"><el-input v-model="form.username" placeholder="至少3个字符" autocomplete="off" /></el-form-item>
          <el-form-item label="员工姓名"><el-input v-model="form.display_name" placeholder="用于页面显示" /></el-form-item>
          <el-form-item label="初始密码"><el-input v-model="form.password" type="password" show-password placeholder="至少8个字符" autocomplete="new-password" /></el-form-item>
          <p class="permission-note">普通员工可查看库存、提交入库/领用/退料报损单，但不能创建账号、修改商品档案或审核单据。</p>
          <el-button type="primary" :loading="saving" style="width:100%" @click="createUser">创建员工账号</el-button>
        </el-form>
      </el-card>

      <el-card class="list-card">
        <template #header><div class="list-heading"><strong>账号列表</strong><el-button text :loading="loading" @click="loadUsers">刷新</el-button></div></template>
        <el-table :data="users" v-loading="loading" empty-text="暂无账号">
          <el-table-column prop="display_name" label="员工" min-width="120" />
          <el-table-column prop="username" label="登录名" min-width="130" />
          <el-table-column prop="role_name" label="角色" min-width="110" />
          <el-table-column label="状态" width="90">
            <template #default="{ row }"><span class="active-pill">{{ row.is_active ? '正常' : '已停用' }}</span></template>
          </el-table-column>
        </el-table>
      </el-card>
    </div>
  </section>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import client from '../api/client'

const users = ref([])
const loading = ref(false)
const saving = ref(false)
const form = reactive({ username: '', display_name: '', password: '' })

async function loadUsers() {
  loading.value = true
  try {
    users.value = (await client.get('/users')).data
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '加载账号失败')
  } finally {
    loading.value = false
  }
}

async function createUser() {
  if (form.username.trim().length < 3 || !form.display_name.trim() || form.password.length < 8) {
    ElMessage.warning('请填写用户名、员工姓名，并设置至少8位密码')
    return
  }
  saving.value = true
  try {
    await client.post('/users', {
      username: form.username.trim(),
      display_name: form.display_name.trim(),
      password: form.password,
    })
    form.username = ''
    form.display_name = ''
    form.password = ''
    ElMessage.success('普通员工账号已创建')
    await loadUsers()
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '创建账号失败')
  } finally {
    saving.value = false
  }
}

onMounted(loadUsers)
</script>

<style scoped>
.users-page{max-width:1180px;margin:0 auto}.page-heading{display:flex;align-items:center;justify-content:space-between;margin:3px 4px 20px}.page-heading p{margin:0 0 4px;color:var(--ios-muted);font-size:14px}.page-heading h1{margin:0;font-size:30px;letter-spacing:-.8px}.role-badge{padding:8px 12px;border-radius:999px;color:#285ec5;background:#eaf1ff;font-size:13px;font-weight:650}
.user-layout{display:grid;grid-template-columns:minmax(280px,380px) 1fr;gap:16px;align-items:start}.create-card,.list-card{padding:4px}.create-card :deep(.el-card__header) small{display:block;margin-top:5px;color:var(--ios-muted);font-size:12px;font-weight:400}.permission-note{margin:0 0 14px;padding:12px;border-radius:12px;color:#666;font-size:12px;line-height:1.6;background:#f6f6f8}.list-heading{display:flex;align-items:center;justify-content:space-between}.active-pill{display:inline-block;padding:4px 9px;border-radius:999px;color:#25834a;background:#e9f8ef;font-size:12px;font-weight:650}
@media(max-width:760px){.user-layout{grid-template-columns:1fr;gap:12px}.page-heading h1{font-size:27px}}
</style>
