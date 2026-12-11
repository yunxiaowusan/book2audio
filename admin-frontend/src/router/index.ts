import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { ElMessage } from 'element-plus'
import { isPermissionResolved, isRouteAllowed, resolveAllowedPaths } from './permission'

/** 公共路由（无需鉴权） */
export const constantRoutes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/Login.vue'),
    meta: { title: '登录', hidden: true }
  },
  {
    path: '/404',
    component: () => import('@/views/404.vue'),
    meta: { title: '404', hidden: true }
  }
]

/**
 * 菜单元信息
 */
export interface AdminMenuMeta {
  title: string
  icon: string
  affix?: boolean
  hidden?: boolean
}

/**
 * 菜单项（供 Sidebar 渲染菜单树）
 */
export interface AdminMenuItem {
  path: string
  meta: AdminMenuMeta
  children: AdminMenuItem[]
}

/**
 * 菜单分组结构（供 Sidebar 渲染菜单树）
 * 注意：这不是路由定义，仅用于菜单展示
 */
export const menuGroups: AdminMenuItem[] = [
  {
    path: '/dashboard',
    meta: { title: '仪表盘', icon: 'Odometer', affix: true },
    children: []
  },
  {
    path: '/system',
    meta: { title: '系统管理', icon: 'Setting' },
    children: [
      { path: '/system/user', meta: { title: '用户管理', icon: 'User' }, children: [] },
      { path: '/system/role', meta: { title: '角色管理', icon: 'UserFilled' }, children: [] },
      { path: '/system/menu', meta: { title: '菜单管理', icon: 'Menu' }, children: [] },
      { path: '/system/log', meta: { title: '操作日志', icon: 'Document' }, children: [] },
    ]
  },
  {
    path: '/business',
    meta: { title: '业务管理', icon: 'Briefcase' },
    children: [
      { path: '/business/novel', meta: { title: '小说管理', icon: 'Reading' }, children: [] },
      { path: '/business/voice', meta: { title: '音色管理', icon: 'Microphone' }, children: [] },
      { path: '/business/order', meta: { title: '订单管理', icon: 'ShoppingCart' }, children: [] },
      { path: '/business/verification', meta: { title: '实名认证', icon: 'Stamp' }, children: [] },
    ]
  },
  {
    path: '/finance',
    meta: { title: '财务管理', icon: 'Money' },
    children: [
      { path: '/finance/statistics', meta: { title: '收入统计', icon: 'TrendCharts' }, children: [] },
      { path: '/finance/recharge', meta: { title: '充值记录', icon: 'CreditCard' }, children: [] },
      { path: '/finance/consumption', meta: { title: '消费记录', icon: 'Wallet' }, children: [] },
    ]
  },
  {
    path: '/monitor',
    meta: { title: '系统监控', icon: 'Monitor' },
    children: [
      { path: '/monitor/system', meta: { title: '系统信息', icon: 'Cpu' }, children: [] },
      { path: '/monitor/service', meta: { title: '服务状态', icon: 'Connection' }, children: [] },
    ]
  },
]

/** 所有业务路由（单一 Layout 父级，避免切换时重建） */
export const asyncRoutes: RouteRecordRaw[] = [
  {
    path: '/',
    component: () => import('@/components/Layout.vue'),
    redirect: '/dashboard',
    children: [
      {
        path: 'dashboard',
        name: 'Dashboard',
        component: () => import('@/views/Dashboard.vue'),
        meta: { title: '仪表盘', icon: 'Odometer', affix: true }
      },
      {
        path: 'system/user',
        name: 'SystemUser',
        component: () => import('@/views/system/User.vue'),
        meta: { title: '用户管理', icon: 'User' }
      },
      {
        path: 'system/role',
        name: 'SystemRole',
        component: () => import('@/views/system/Role.vue'),
        meta: { title: '角色管理', icon: 'UserFilled' }
      },
      {
        path: 'system/menu',
        name: 'SystemMenu',
        component: () => import('@/views/system/Menu.vue'),
        meta: { title: '菜单管理', icon: 'Menu' }
      },
      {
        path: 'system/log',
        name: 'SystemLog',
        component: () => import('@/views/system/Log.vue'),
        meta: { title: '操作日志', icon: 'Document' }
      },
      {
        path: 'business/novel',
        name: 'BusinessNovel',
        component: () => import('@/views/business/Novel.vue'),
        meta: { title: '小说管理', icon: 'Reading' }
      },
      {
        path: 'business/voice',
        name: 'BusinessVoice',
        component: () => import('@/views/business/Voice.vue'),
        meta: { title: '音色管理', icon: 'Microphone' }
      },
      {
        path: 'business/order',
        name: 'BusinessOrder',
        component: () => import('@/views/business/Order.vue'),
        meta: { title: '订单管理', icon: 'ShoppingCart' }
      },
      {
        path: 'business/verification',
        name: 'BusinessVerification',
        component: () => import('@/views/business/Verification.vue'),
        meta: { title: '实名认证', icon: 'Stamp' }
      },
      {
        path: 'finance/statistics',
        name: 'FinanceStatistics',
        component: () => import('@/views/finance/Statistics.vue'),
        meta: { title: '收入统计', icon: 'TrendCharts' }
      },
      {
        path: 'finance/recharge',
        name: 'FinanceRecharge',
        component: () => import('@/views/finance/Recharge.vue'),
        meta: { title: '充值记录', icon: 'CreditCard' }
      },
      {
        path: 'finance/consumption',
        name: 'FinanceConsumption',
        component: () => import('@/views/finance/Consumption.vue'),
        meta: { title: '消费记录', icon: 'Wallet' }
      },
      {
        path: 'monitor/system',
        name: 'MonitorSystem',
        component: () => import('@/views/monitor/System.vue'),
        meta: { title: '系统信息', icon: 'Cpu' }
      },
      {
        path: 'monitor/service',
        name: 'MonitorService',
        component: () => import('@/views/monitor/Service.vue'),
        meta: { title: '服务状态', icon: 'Connection' }
      },
    ]
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes: [
    ...constantRoutes,
    ...asyncRoutes,
    // 通配符路由必须在最末尾，否则会拦截所有业务路由
    { path: '/:pathMatch(.*)*', redirect: '/404', meta: { title: '404', hidden: true } }
  ]
})

/**
 * 路由守卫
 *
 * 1. 未登录跳转登录页
 * 2. 已登录时按角色权限过滤路由：拿不到权限信息时退化为「全部可见，但后端会 403」
 */
router.beforeEach(async (to, _from, next) => {
  const token = localStorage.getItem('admin_token')

  if (to.path === '/login') {
    if (token) {
      next('/')
    } else {
      next()
    }
    return
  }

  if (!token) {
    next('/login')
    return
  }

  // 首次进入时解析一次路由权限（解析失败/拿不到信息时全部放行）
  if (!isPermissionResolved()) {
    await resolveAllowedPaths()
  }

  if (to.path !== '/' && to.path !== '/404' && !isRouteAllowed(to.path)) {
    ElMessage.warning('没有访问该页面的权限')
    next('/404')
    return
  }

  next()
})

export default router
