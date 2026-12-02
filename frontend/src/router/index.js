import { createRouter, createWebHistory } from 'vue-router'
import Shell from '../layouts/Shell.vue'
import Login from '../views/Login.vue'
import Dashboard from '../views/Dashboard.vue'
import Products from '../views/Products.vue'
import Inventory from '../views/Inventory.vue'
import Inbound from '../views/Inbound.vue'
import Outbound from '../views/Outbound.vue'
import Orders from '../views/Orders.vue'
import Batches from '../views/Batches.vue'
import Adjustments from '../views/Adjustments.vue'
import Users from '../views/Users.vue'
import client from '../api/client'

const routes = [
  { path: '/login', component: Login },
  {
    path: '/',
    component: Shell,
    redirect: '/dashboard',
    children: [
      { path: 'dashboard', component: Dashboard },
      { path: 'products', component: Products },
      { path: 'inventory', component: Inventory },
      { path: 'inbound', component: Inbound },
      { path: 'outbound', component: Outbound },
      { path: 'orders', component: Orders },
      { path: 'batches', component: Batches },
      { path: 'adjustments', component: Adjustments },
      { path: 'users', component: Users, meta: { adminOnly: true } },
    ],
  },
]

const router = createRouter({ history: createWebHistory(), routes })
router.beforeEach(async (to) => {
  if (to.path === '/login') return
  const token = localStorage.getItem('inventory_token')
  if (!token) return '/login'

  let user
  try {
    user = JSON.parse(localStorage.getItem('inventory_user') || 'null')
    if (!user) {
      const { data } = await client.get('/auth/me')
      user = data
      localStorage.setItem('inventory_user', JSON.stringify(user))
    }
  } catch (error) {
    if (error.response?.status === 401) {
      localStorage.removeItem('inventory_token')
      localStorage.removeItem('inventory_user')
      return '/login'
    }
    throw error
  }
  if (to.meta.adminOnly && !user.is_admin) return '/dashboard'
})
export default router
