import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { useUserStore } from '@/store'

const routes: RouteRecordRaw[] = [
  {
    path: '/',
    name: 'Home',
    component: () => import('@/views/Home.vue'),
    meta: { title: '首页' },
  },
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/Login.vue'),
    meta: { title: '登录' },
  },
  {
    path: '/register',
    name: 'Register',
    component: () => import('@/views/Register.vue'),
    meta: { title: '注册' },
  },
  {
    path: '/dashboard',
    name: 'Dashboard',
    component: () => import('@/views/Dashboard.vue'),
    meta: { title: '用户中心', requiresAuth: true },
  },
  {
    path: '/novels',
    name: 'NovelList',
    component: () => import('@/views/NovelList.vue'),
    meta: { title: '我的小说', requiresAuth: true },
  },
  {
    path: '/novels/:id',
    name: 'NovelDetail',
    component: () => import('@/views/NovelDetail.vue'),
    meta: { title: '小说详情', requiresAuth: true },
  },
  {
    path: '/upload',
    name: 'Upload',
    component: () => import('@/views/Upload.vue'),
    meta: { title: '上传小说', requiresAuth: true },
  },
  {
    path: '/synthesis/:id',
    name: 'Synthesis',
    component: () => import('@/views/Synthesis.vue'),
    meta: { title: '语音合成', requiresAuth: true },
  },
  {
    path: '/player/:id/:chapter',
    name: 'Player',
    component: () => import('@/views/Player.vue'),
    meta: { title: '播放器', requiresAuth: true },
  },
  {
    path: '/recharge',
    name: 'Recharge',
    component: () => import('@/views/Recharge.vue'),
    meta: { title: '充值', requiresAuth: true },
  },
  {
    path: '/orders',
    name: 'Orders',
    component: () => import('@/views/Orders.vue'),
    meta: { title: '订单记录', requiresAuth: true },
  },
  {
    path: '/profile',
    name: 'Profile',
    component: () => import('@/views/Profile.vue'),
    meta: { title: '个人设置', requiresAuth: true },
  },
  {
    path: '/voices',
    name: 'VoiceManagement',
    component: () => import('@/views/VoiceManagement.vue'),
    meta: { title: '音色管理', requiresAuth: true },
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

// 路由守卫：检查登录状态
router.beforeEach((to, _from, next) => {
  document.title = `${to.meta.title || '小说朗读'} - 小说朗读`

  if (to.meta.requiresAuth) {
    const userStore = useUserStore()
    if (!userStore.token) {
      next({ path: '/login', query: { redirect: to.fullPath } })
      return
    }
  }

  next()
})

export default router
