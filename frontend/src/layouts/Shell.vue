<template>
  <div class="ios-shell">
    <header class="ios-header">
      <router-link class="ios-brand" to="/dashboard">
        <span class="brand-mark">食</span>
        <span>厨房库存</span>
      </router-link>

      <nav class="top-tabs" aria-label="主导航">
        <router-link to="/dashboard" :class="{ active: $route.path === '/dashboard' }">首页</router-link>
        <router-link to="/inventory" :class="{ active: $route.path === '/inventory' }">库存</router-link>
        <router-link to="/inbound" :class="{ active: $route.path === '/inbound' }">入库</router-link>
        <router-link to="/outbound" :class="{ active: $route.path === '/outbound' }">领用</router-link>
        <router-link to="/products" :class="{ active: $route.path === '/products' }">商品</router-link>
      </nav>

      <div class="header-actions">
        <el-dropdown trigger="click" @command="handleMoreCommand">
          <button
            class="more-button"
            type="button"
            title="更多功能"
            :class="{ active: ['/orders', '/batches', '/adjustments', '/users'].includes($route.path) }"
          >
            ···
          </button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="orders">单据中心</el-dropdown-item>
              <el-dropdown-item command="batches">批次库存</el-dropdown-item>
              <el-dropdown-item command="adjustments">退料与报损</el-dropdown-item>
              <el-dropdown-item v-if="currentUser?.is_admin" command="users" divided>员工账号</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>

        <el-dropdown trigger="click" @command="handleProfileCommand">
          <button class="profile-button" type="button" :title="currentUser?.display_name || '账号菜单'">
            <span class="profile-avatar">{{ currentUser?.display_name?.slice(0, 1) || '我' }}</span>
          </button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="logout">退出登录</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>
    </header>

    <main class="ios-content">
      <router-view />
    </main>

    <nav class="bottom-tabs" aria-label="主导航">
      <router-link to="/dashboard" :class="{ active: $route.path === '/dashboard' }">
        <span class="tab-icon">⌂</span><span>首页</span>
      </router-link>
      <router-link to="/inventory" :class="{ active: $route.path === '/inventory' }">
        <span class="tab-icon">▦</span><span>库存</span>
      </router-link>
      <router-link to="/inbound" class="tab-action" :class="{ active: $route.path === '/inbound' }">
        <span class="tab-action-plus">＋</span><span>入库</span>
      </router-link>
      <router-link to="/outbound" :class="{ active: $route.path === '/outbound' }">
        <span class="tab-icon">↗</span><span>领用</span>
      </router-link>
      <button
        type="button"
        class="more-tab"
        :class="{ active: ['/orders', '/batches', '/adjustments', '/products', '/users'].includes($route.path) }"
        @click="moreVisible = !moreVisible"
      >
        <span class="tab-icon">☰</span><span>更多</span>
      </button>
    </nav>

    <div v-if="moreVisible" class="more-sheet" @click="moreVisible = false">
      <div class="more-sheet-panel" @click.stop>
        <div class="more-sheet-title">更多功能</div>
        <router-link to="/products" @click="moreVisible = false"><span>◫</span>商品管理</router-link>
        <router-link to="/orders" @click="moreVisible = false"><span>≡</span>单据中心</router-link>
        <router-link to="/batches" @click="moreVisible = false"><span>▤</span>批次库存</router-link>
        <router-link to="/adjustments" @click="moreVisible = false"><span>↺</span>退料与报损</router-link>
        <router-link v-if="currentUser?.is_admin" to="/users" @click="moreVisible = false"><span>♙</span>员工账号</router-link>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
const router = useRouter()
const currentUser = ref(JSON.parse(localStorage.getItem('inventory_user') || 'null'))
const moreVisible = ref(false)
function handleMoreCommand(command) {
  router.push(`/${command}`)
}
function handleProfileCommand(command) {
  if (command === 'logout') logout()
}
function logout() {
  localStorage.removeItem('inventory_token')
  localStorage.removeItem('inventory_user')
  router.push('/login')
}
</script>

<style>
:root {
  --ios-bg: #f2f3f7;
  --ios-card: rgba(255, 255, 255, 0.92);
  --ios-text: #1c1c1e;
  --ios-muted: #85858b;
  --ios-blue: #3478f6;
  --ios-green: #34c759;
  --ios-orange: #ff9f0a;
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", "PingFang SC", "Helvetica Neue", sans-serif;
}

html, body, #app { margin: 0; min-height: 100%; background: var(--ios-bg); color: var(--ios-text); }
* { box-sizing: border-box; }

.ios-shell { min-height: 100vh; }
.ios-header {
  position: sticky;
  top: 0;
  z-index: 20;
  height: 72px;
  display: grid;
  grid-template-columns: 180px 1fr 180px;
  align-items: center;
  padding: 0 32px;
  background: rgba(248, 249, 251, 0.82);
  border-bottom: 1px solid rgba(60, 60, 67, 0.08);
  backdrop-filter: blur(18px);
  -webkit-backdrop-filter: blur(18px);
}
.ios-brand { display: inline-flex; align-items: center; gap: 10px; color: var(--ios-text); text-decoration: none; font-size: 17px; font-weight: 700; letter-spacing: -0.2px; }
.brand-mark { width: 38px; height: 38px; display: grid; place-items: center; border-radius: 12px; color: #fff; background: linear-gradient(145deg, #ffb54a, #ff7a45); box-shadow: 0 5px 14px rgba(255, 122, 69, 0.22); }
.top-tabs { justify-self: center; display: flex; gap: 4px; padding: 4px; border-radius: 14px; background: rgba(118, 118, 128, 0.08); }
.top-tabs a { min-width: 68px; height: 38px; display: grid; place-items: center; border-radius: 10px; color: #6e6e73; text-decoration: none; font-size: 14px; font-weight: 600; transition: 180ms ease; }
.top-tabs a.active { color: var(--ios-text); background: #fff; box-shadow: 0 2px 8px rgba(60, 60, 67, 0.10); }
.header-actions { justify-self: end; display: flex; align-items: center; gap: 8px; }
.more-button { width: 40px; height: 40px; border: 0; border-radius: 12px; color: #6e6e73; background: transparent; font-size: 21px; font-weight: 700; letter-spacing: 1px; cursor: pointer; }
.more-button:hover, .more-button.active { color: var(--ios-text); background: rgba(118, 118, 128, 0.1); }
.profile-button { width: 40px; height: 40px; border: 0; border-radius: 50%; background: transparent; cursor: pointer; }
.profile-avatar { width: 38px; height: 38px; display: grid; place-items: center; border-radius: 50%; color: #fff; background: #9e9ea7; font-size: 14px; }
.ios-content { max-width: 1180px; margin: 0 auto; padding: 28px 32px 64px; }
.bottom-tabs { display: none; }

.el-card { border: 0 !important; border-radius: 20px !important; background: var(--ios-card) !important; box-shadow: 0 8px 28px rgba(43, 48, 59, 0.06) !important; }
.el-card__header { border-bottom: 1px solid rgba(60, 60, 67, 0.07) !important; color: var(--ios-text) !important; font-weight: 700; }
.el-input__wrapper, .el-textarea__inner, .el-input-number { border-radius: 12px !important; box-shadow: none !important; background: #f6f6f8 !important; }
.el-button { border-radius: 12px !important; font-weight: 650; }
.el-button--primary { background: var(--ios-blue) !important; border-color: var(--ios-blue) !important; }
.el-table { --el-table-bg-color: transparent; --el-table-tr-bg-color: transparent; --el-table-header-bg-color: #f7f7f9; --el-table-row-hover-bg-color: #f5f5f7; }
.el-table th.el-table__cell { color: #77777d; font-weight: 600; }

@media (max-width: 700px) {
  .ios-header { height: 58px; grid-template-columns: 1fr auto; padding: 0 16px; }
  .ios-brand { font-size: 16px; }
  .brand-mark { width: 34px; height: 34px; border-radius: 11px; }
  .top-tabs { display: none; }
  .ios-content { padding: 18px 12px 104px; }
  .bottom-tabs { 
    position: fixed;
    left: 12px;
    right: 12px;
    bottom: max(10px, env(safe-area-inset-bottom));
    z-index: 30;
    height: 72px;
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    align-items: center;
    padding: 7px 8px 5px;
    border: 1px solid rgba(60, 60, 67, 0.08);
    border-radius: 24px;
    background: rgba(255, 255, 255, 0.88);
    box-shadow: 0 10px 35px rgba(40, 44, 52, 0.16);
    backdrop-filter: blur(22px);
    -webkit-backdrop-filter: blur(22px);
  }
  .bottom-tabs a, .more-tab { height: 58px; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 3px; color: #949499; text-decoration: none; font-size: 11px; font-weight: 600; }
  .bottom-tabs a.active, .more-tab.active { color: var(--ios-blue); }
  .more-tab { border: 0; background: transparent; cursor: pointer; font-family: inherit; }
  .tab-icon { height: 26px; display: grid; place-items: center; font-size: 21px; line-height: 1; }
  .tab-action-plus { width: 42px; height: 42px; display: grid; place-items: center; border-radius: 14px; margin-top: -19px; color: #fff; background: var(--ios-blue); box-shadow: 0 6px 16px rgba(52, 120, 246, 0.28); font-size: 28px; line-height: 1; }
  .tab-action span:last-child { margin-top: 2px; }
  .more-sheet { position: fixed; inset: 0; z-index: 40; display: flex; align-items: flex-end; background: rgba(28, 28, 30, 0.28); }
  .more-sheet-panel { width: calc(100% - 24px); margin: 0 12px max(96px, calc(env(safe-area-inset-bottom) + 86px)); padding: 12px; border-radius: 20px; background: #fff; box-shadow: 0 18px 45px rgba(30, 32, 40, 0.2); }
  .more-sheet-title { padding: 6px 10px 10px; color: var(--ios-muted); font-size: 12px; }
  .more-sheet-panel a { display: flex; align-items: center; gap: 12px; padding: 13px 10px; border-radius: 12px; color: var(--ios-text); text-decoration: none; font-size: 15px; }
  .more-sheet-panel a:active { background: #f2f3f7; }
  .more-sheet-panel a span { width: 22px; color: var(--ios-blue); font-size: 17px; text-align: center; }
  .el-card { border-radius: 18px !important; }
}
</style>
