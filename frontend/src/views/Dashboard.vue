<template>
  <section class="dashboard">
    <div class="welcome">
      <div>
        <p>今日概览</p>
        <h1>厨房库存</h1>
      </div>
      <button class="round-add" type="button" @click="$router.push('/inbound')">＋</button>
    </div>

    <div class="metric-grid">
      <article class="metric-card">
        <div class="metric-icon blue">▦</div>
        <div><p>商品种类</p><strong>{{ summary.product_count }}</strong></div>
      </article>
      <article class="metric-card">
        <div class="metric-icon orange">◷</div>
        <div><p>30天内临期批次</p><strong>{{ summary.expiring_batches.length }}</strong></div>
      </article>
      <article class="metric-card">
        <div class="metric-icon red">!</div>
        <div><p>低库存商品</p><strong>{{ summary.low_stock_products.length }}</strong></div>
      </article>
      <article class="metric-card clickable" @click="$router.push('/orders')">
        <div class="metric-icon purple">≡</div>
        <div><p>待审核单据</p><strong>{{ pendingCount }}</strong></div>
      </article>
    </div>

    <div class="attention-grid">
      <section class="attention-card">
        <div class="attention-heading">
          <div><h2>临期批次</h2><p>未来 {{ summary.expiry_window_days }} 天内到期</p></div>
          <span class="count-badge orange-badge">{{ summary.expiring_batches.length }}</span>
        </div>
        <div v-if="summary.expiring_batches.length" class="attention-list">
          <article v-for="batch in summary.expiring_batches" :key="`${batch.product_id}-${batch.batch_no}`" class="attention-row">
            <div class="row-main">
              <strong>{{ batch.product_name }}</strong>
              <small>批次 {{ batch.batch_no }} · 剩余 {{ formatQty(batch.remaining_qty) }} {{ batch.base_unit }}</small>
            </div>
            <span class="expiry-label" :class="{ urgent: batch.days_left <= 7 }">
              {{ batch.days_left === 0 ? '今天到期' : `${batch.days_left} 天后` }}
            </span>
          </article>
        </div>
        <div v-else class="empty-state">目前没有临期批次</div>

        <template v-if="summary.expired_batches.length">
          <div class="expired-heading">已过期批次 <span>{{ summary.expired_batches.length }}</span></div>
          <article v-for="batch in summary.expired_batches.slice(0, 5)" :key="`expired-${batch.product_id}-${batch.batch_no}`" class="attention-row expired-row">
            <div class="row-main">
              <strong>{{ batch.product_name }}</strong>
              <small>批次 {{ batch.batch_no }} · 剩余 {{ formatQty(batch.remaining_qty) }} {{ batch.base_unit }}</small>
            </div>
            <span class="expiry-label urgent">已过期</span>
          </article>
        </template>
      </section>

      <section class="attention-card">
        <div class="attention-heading">
          <div><h2>低库存商品</h2><p>低于最低库存或库存为零</p></div>
          <span class="count-badge red-badge">{{ summary.low_stock_products.length }}</span>
        </div>
        <div v-if="summary.low_stock_products.length" class="attention-list">
          <article v-for="product in summary.low_stock_products" :key="product.product_id" class="attention-row">
            <div class="row-main">
              <strong>{{ product.product_name }}</strong>
              <small>{{ product.product_code }} · 最低 {{ formatQty(product.min_stock) }} {{ product.base_unit }}</small>
            </div>
            <span class="stock-label">{{ formatQty(product.quantity) }} {{ product.base_unit }}</span>
          </article>
        </div>
        <div v-else class="empty-state">目前没有低库存商品</div>
        <button class="view-all" type="button" @click="$router.push('/inventory')">查看库存总表 <b>›</b></button>
      </section>
    </div>

    <h2 class="section-title">快捷操作</h2>
    <div class="quick-grid">
      <button type="button" @click="$router.push('/inbound')">
        <span class="quick-icon inbound">＋</span><span><strong>登记入库</strong><small>登记到货商品</small></span><b>›</b>
      </button>
      <button type="button" @click="$router.push('/outbound')">
        <span class="quick-icon outbound">↗</span><span><strong>厨房领用</strong><small>提交领用记录</small></span><b>›</b>
      </button>
      <button type="button" @click="$router.push('/inventory')">
        <span class="quick-icon inventory">▦</span><span><strong>库存查询</strong><small>查看实时库存</small></span><b>›</b>
      </button>
      <button type="button" @click="$router.push('/orders')">
        <span class="quick-icon orders">≡</span><span><strong>单据中心</strong><small>审核或驳回单据</small></span><b>›</b>
      </button>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, reactive } from 'vue'
import { ElMessage } from 'element-plus'
import client from '../api/client'
const summary = reactive({
  product_count: 0,
  expiry_window_days: 30,
  pending_inbound_count: 0,
  pending_outbound_count: 0,
  expiring_batches: [],
  expired_batches: [],
  low_stock_products: [],
})
const pendingCount = computed(() => Number(summary.pending_inbound_count || 0) + Number(summary.pending_outbound_count || 0))
async function loadDashboard() {
  try {
    Object.assign(summary, (await client.get('/dashboard')).data)
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '加载首页库存提醒失败')
  }
}
function formatQty(value) {
  return Number(value || 0).toLocaleString(undefined, { maximumFractionDigits: 3 })
}
onMounted(loadDashboard)
</script>

<style>
.dashboard { max-width: 1120px; margin: 0 auto; }
.welcome { display: flex; align-items: center; justify-content: space-between; margin: 4px 4px 22px; }
.welcome p { margin: 0 0 4px; color: var(--ios-muted); font-size: 14px; }
.welcome h1 { margin: 0; font-size: 34px; letter-spacing: -1.2px; }
.round-add { width: 48px; height: 48px; border: 0; border-radius: 50%; color: #fff; background: var(--ios-blue); box-shadow: 0 8px 20px rgba(52, 120, 246, 0.24); font-size: 30px; cursor: pointer; }
.metric-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; }
.metric-card { min-height: 112px; display: flex; align-items: center; gap: 14px; padding: 18px; border-radius: 20px; background: var(--ios-card); box-shadow: 0 8px 28px rgba(43, 48, 59, 0.06); }
.metric-card.clickable { cursor: pointer; }
.metric-card.clickable:hover { background: #fff; }
.metric-icon { width: 48px; height: 48px; flex: 0 0 48px; display: grid; place-items: center; border-radius: 15px; font-size: 20px; font-weight: 700; }
.metric-icon.blue { color: #3478f6; background: #edf4ff; } .metric-icon.orange { color: #c47a00; background: #fff4df; } .metric-icon.red { color: #d84a4a; background: #fff0ef; } .metric-icon.purple { color: #8e5bd0; background: #f3edff; }
.metric-card p { margin: 0 0 5px; color: var(--ios-muted); font-size: 13px; } .metric-card strong { font-size: 25px; letter-spacing: -0.5px; }
.attention-grid { display:grid; grid-template-columns:1fr 1fr; gap:14px; margin-top:16px; }
.attention-card { min-width:0; padding:18px; border-radius:20px; background:var(--ios-card); box-shadow:0 8px 28px rgba(43,48,59,.06); }
.attention-heading { display:flex; align-items:center; justify-content:space-between; margin-bottom:13px; }
.attention-heading h2 { margin:0 0 4px; font-size:17px; } .attention-heading p { margin:0; color:var(--ios-muted); font-size:12px; }
.count-badge { min-width:30px; height:30px; display:grid; place-items:center; padding:0 8px; border-radius:999px; font-size:13px; font-weight:700; }
.orange-badge { color:#b96b00; background:#fff3dc; } .red-badge { color:#c43b3b; background:#fff0ef; }
.attention-list { display:flex; flex-direction:column; }
.attention-row { min-height:62px; display:flex; align-items:center; justify-content:space-between; gap:12px; border-top:1px solid rgba(60,60,67,.07); }
.row-main { min-width:0; display:flex; flex-direction:column; gap:5px; } .row-main strong { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; font-size:14px; } .row-main small { color:var(--ios-muted); font-size:11px; }
.expiry-label,.stock-label { flex-shrink:0; color:#966000; font-size:12px; font-weight:650; } .expiry-label.urgent { color:#c43b3b; } .stock-label { color:#c47a00; }
.expired-heading { display:flex; align-items:center; gap:8px; margin:12px 0 0; padding-top:12px; border-top:1px solid rgba(60,60,67,.1); color:#bf3434; font-size:13px; font-weight:700; } .expired-heading span { display:grid; place-items:center; min-width:21px; height:21px; padding:0 5px; border-radius:99px; background:#fff0ef; }
.expired-row .row-main strong { color:#9e3b3b; }
.empty-state { padding:18px 0 10px; color:var(--ios-muted); text-align:center; font-size:13px; }
.view-all { width:100%; display:flex; align-items:center; justify-content:space-between; margin-top:8px; padding:12px 0 0; border:0; border-top:1px solid rgba(60,60,67,.07); color:var(--ios-blue); background:transparent; font:inherit; font-size:13px; cursor:pointer; }
.view-all b { font-size:22px; font-weight:400; }
.section-title { margin: 28px 4px 12px; font-size: 20px; letter-spacing: -0.4px; }
.quick-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; }
.quick-grid button { min-height: 92px; display: grid; grid-template-columns: 48px 1fr 16px; align-items: center; gap: 12px; border: 0; border-radius: 20px; background: var(--ios-card); box-shadow: 0 8px 28px rgba(43, 48, 59, 0.06); text-align: left; cursor: pointer; }
.quick-icon { width: 48px; height: 48px; display: grid; place-items: center; border-radius: 15px; font-size: 21px; } .quick-icon.inbound { color: #3478f6; background: #edf4ff; } .quick-icon.outbound { color: #30a46c; background: #edf8f2; } .quick-icon.inventory { color: #c47a00; background: #fff4df; } .quick-icon.orders { color: #8e5bd0; background: #f3edff; } .quick-icon.batches { color: #1d9e75; background: #e1f5ee; } .quick-icon.adjustments { color: #d85a30; background: #faece7; }
.quick-grid button strong, .quick-grid button small { display: block; } .quick-grid button strong { margin-bottom: 4px; color: var(--ios-text); font-size: 15px; } .quick-grid button small { color: var(--ios-muted); } .quick-grid button b { color: #b7b7bc; font-size: 26px; font-weight: 400; }
@media (max-width: 700px) {
  .welcome { margin-bottom: 16px; } .welcome h1 { font-size: 28px; } .round-add { width: 44px; height: 44px; }
  .metric-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; } .metric-card { min-height: 122px; flex-direction: column; align-items: flex-start; justify-content: space-between; gap: 8px; padding: 12px; border-radius: 16px; }
  .metric-icon { width: 38px; height: 38px; flex-basis: 38px; border-radius: 12px; } .metric-card strong { font-size: 20px; } .metric-card p { font-size: 12px; }
  .attention-grid { grid-template-columns:1fr; gap:10px; margin-top:10px; } .attention-card { padding:15px; border-radius:17px; }
  .quick-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; } .quick-grid button { min-height: 78px; border-radius: 16px; grid-template-columns: 40px 1fr; gap: 8px; padding: 10px; } .quick-icon { width: 40px; height: 40px; font-size: 18px; } .quick-grid button b { display: none; } .section-title { margin-top: 22px; }
}
</style>
