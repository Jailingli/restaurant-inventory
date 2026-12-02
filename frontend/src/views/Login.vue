<template>
  <div class="login-wrap">
    <section class="login-card">
      <div class="login-logo">食</div>
      <h1>厨房库存</h1>
      <p>副食品、干货及调味料管理</p>
      <el-form :model="form" @submit.prevent="login" class="login-form">
        <el-form-item><el-input v-model="form.username" placeholder="用户名" size="large" /></el-form-item>
        <el-form-item><el-input v-model="form.password" type="password" placeholder="密码" size="large" show-password /></el-form-item>
        <el-button type="primary" size="large" style="width:100%" :loading="loading" @click="login">登录</el-button>
      </el-form>
    </section>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import client from '../api/client'
const router = useRouter()
const loading = ref(false)
const form = reactive({ username: '', password: '' })
async function login() {
  loading.value = true
  try {
    const { data } = await client.post('/auth/login', form)
    localStorage.setItem('inventory_token', data.access_token)
    const { data: user } = await client.get('/auth/me')
    localStorage.setItem('inventory_user', JSON.stringify(user))
    router.push('/dashboard')
  } catch (error) {
    localStorage.removeItem('inventory_token')
    localStorage.removeItem('inventory_user')
    ElMessage.error(error.response?.data?.detail || '登录失败')
  } finally {
    loading.value = false
  }
}
</script>

<style>
.login-wrap { min-height: 100vh; display: grid; place-items: center; padding: 24px; background: linear-gradient(145deg, #f7f8fb 0%, #eff2f7 100%); }
.login-card { width: min(390px, 100%); padding: 36px 30px 30px; border: 1px solid rgba(255,255,255,.8); border-radius: 28px; background: rgba(255,255,255,.88); box-shadow: 0 18px 50px rgba(54,58,68,.10); backdrop-filter: blur(20px); text-align: center; }
.login-logo { width: 68px; height: 68px; display: grid; place-items: center; margin: 0 auto 14px; border-radius: 21px; color: #fff; background: linear-gradient(145deg, #ffb54a, #ff7a45); box-shadow: 0 10px 24px rgba(255,122,69,.22); font-size: 30px; font-weight: 700; }
.login-card h1 { margin: 0; font-size: 28px; letter-spacing: -0.8px; } .login-card p { margin: 7px 0 26px; color: #85858b; font-size: 14px; } .login-form { text-align: left; }
.login-form .el-form-item { margin-bottom: 12px; } .login-form .el-input__wrapper { height: 50px; border-radius: 14px !important; } .login-form .el-button { height: 50px; margin-top: 6px; border-radius: 14px !important; font-size: 16px; }
@media (max-width: 700px) { .login-card { padding: 32px 20px 24px; } }
</style>
