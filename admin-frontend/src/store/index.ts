import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { loginApi, getAdminInfoApi } from '@/api/auth'
import router from '@/router'
import {
  ADMIN_INFO_KEY,
  allowedPaths,
  isSuperuser,
  readCachedAdminInfo,
  resetPermission,
  resolveAllowedPaths,
  setSuperuser,
} from '@/router/permission'

/** 管理员角色（后端主键是 32 位 uuid 字符串） */
export interface AdminRole {
  id: string
  name: string
  key: string
}

/**
 * 管理员信息
 *
 * 后端两套字段名并存，前端统一归一化：
 * - 登录响应 data.user：id/username/name/avatar/is_superuser/roles/menu_ids
 * - GET /api/system/user/user_info/：id/username/name/email/mobile/avatar/
 *   role_ids/role_names/is_active/is_superuser/last_login/create_datetime
 */
export interface AdminInfo {
  /** 管理员 id 为 32 位 uuid 字符串 */
  id: string
  username: string
  name: string
  avatar: string
  email?: string
  mobile?: string
  is_active?: boolean
  is_superuser: boolean
  /** 归一化后的角色列表 */
  roles: AdminRole[]
  /** 归一化后的菜单权限 ID 列表（Menu.id 是 32 位 uuid 字符串） */
  menu_ids: string[]
  /** 后端原始 role_ids（user_info 返回） */
  role_ids?: string[]
  /** 后端原始 role_names（user_info 返回） */
  role_names?: string[]
  last_login?: string
  create_datetime?: string
}

/**
 * 归一化管理员信息，兼容登录响应与 user_info 接口两套字段名
 */
function normalizeAdminInfo(raw: any, fallback?: AdminInfo | null): AdminInfo | null {
  if (!raw) return fallback ?? null

  let roles: AdminRole[] = []
  if (Array.isArray(raw.roles)) {
    roles = raw.roles.map((r: any) => ({
      id: String(r?.id ?? ''),
      name: String(r?.name ?? ''),
      key: String(r?.key ?? ''),
    }))
  } else if (Array.isArray(raw.role_ids)) {
    const names: string[] = Array.isArray(raw.role_names) ? raw.role_names : []
    roles = raw.role_ids.map((id: any, i: number) => ({
      id: String(id),
      name: names[i] ?? '',
      key: '',
    }))
  } else if (Array.isArray(raw.role_names)) {
    roles = raw.role_names.map((name: string, i: number) => ({ id: String(i + 1), name, key: '' }))
  }

  // user_info 只返回 role_ids/role_names，登录响应才有 roles（含 key）
  // 这里按 id 把 fallback 的 key 合并回来，避免丢失角色标识
  if (fallback?.roles?.length) {
    const fallbackById = new Map(fallback.roles.map((r) => [String(r.id), r]))
    roles = roles.map((r) => {
      const hit = fallbackById.get(String(r.id))
      return hit && hit.key ? { ...r, key: hit.key } : r
    })
  }

  const menuIds = Array.isArray(raw.menu_ids)
    ? raw.menu_ids.map((id: any) => String(id))
    : (fallback?.menu_ids ?? [])

  return {
    id: String(raw.id ?? fallback?.id ?? ''),
    username: raw.username ?? fallback?.username ?? '',
    name: raw.name ?? fallback?.name ?? '',
    avatar: raw.avatar ?? fallback?.avatar ?? '',
    email: raw.email ?? fallback?.email,
    mobile: raw.mobile ?? fallback?.mobile,
    is_active: raw.is_active ?? fallback?.is_active,
    is_superuser: raw.is_superuser ?? fallback?.is_superuser ?? false,
    roles: roles.length ? roles : (fallback?.roles ?? []),
    menu_ids: menuIds,
    role_ids: raw.role_ids ?? fallback?.role_ids,
    role_names: raw.role_names ?? fallback?.role_names,
    last_login: raw.last_login ?? fallback?.last_login,
    create_datetime: raw.create_datetime ?? fallback?.create_datetime,
  }
}

/** 用户状态 */
export const useUserStore = defineStore('user', () => {
  const token = ref<string>(localStorage.getItem('admin_token') || '')
  // 刷新页面后先用本地缓存渲染，避免顶部用户信息闪烁
  const adminInfo = ref<AdminInfo | null>(
    normalizeAdminInfo(readCachedAdminInfo())
  )
  setSuperuser(!!adminInfo.value?.is_superuser)

  const isLoggedIn = computed(() => !!token.value)

  /** 登录 */
  async function login(username: string, password: string, remember: boolean = false) {
    const res = await loginApi({ username, password }) as any
    // 检查业务状态码（拦截器已处理通用错误，此处防御性检查）
    if (res.code !== undefined && res.code !== 2000 && res.code !== 200 && res.code !== 0) {
      throw new Error(res.msg || '登录失败')
    }
    if (!res.data?.access) {
      throw new Error('登录响应异常：缺少 token')
    }
    // 更新 token
    token.value = res.data.access
    localStorage.setItem('admin_token', res.data.access)
    // 记住账号（只记用户名，不存明文密码）
    if (remember) {
      localStorage.setItem('admin_remember_user', username)
    } else {
      localStorage.removeItem('admin_remember_user')
    }
    // 以登录响应的 user 为准（user_info 也返回 roles/menu_ids，此处先落登录态）
    const loginInfo = normalizeAdminInfo(res.data?.user)
    if (loginInfo) {
      adminInfo.value = loginInfo
      localStorage.setItem(ADMIN_INFO_KEY, JSON.stringify(loginInfo))
      setSuperuser(!!loginInfo.is_superuser)
    }
    // 补充 email/mobile 等详情（失败不影响登录）
    try {
      await fetchAdminInfo()
    } catch {
      // 获取信息失败不影响登录
    }
    // 解析路由可见范围（拿不到菜单权限时退化为全部可见）
    await resolveAllowedPaths(adminInfo.value?.menu_ids)
    return res
  }

  /** 获取管理员信息 */
  async function fetchAdminInfo() {
    const res = await getAdminInfoApi()
    const info = normalizeAdminInfo(res?.data, adminInfo.value)
    if (info) {
      adminInfo.value = info
      localStorage.setItem(ADMIN_INFO_KEY, JSON.stringify(info))
      setSuperuser(!!info.is_superuser)
    }
    return res
  }

  /** 登出（后端无 logout 接口，纯前端清理） */
  async function logout() {
    token.value = ''
    adminInfo.value = null
    localStorage.removeItem('admin_token')
    localStorage.removeItem(ADMIN_INFO_KEY)
    resetPermission()
    router.push('/login')
  }

  return { token, adminInfo, isLoggedIn, login, fetchAdminInfo, logout }
})

/**
 * 权限状态
 *
 * 路由可见范围由 src/router/permission.ts 统一维护（路由守卫与 Sidebar 共用），
 * 这里只做一层薄封装，方便组件内直接读取。
 */
export const usePermissionStore = defineStore('permission', () => {
  /** 可见路由路径白名单；null 表示「未知 / 不限制」 */
  const paths = computed(() => allowedPaths.value)

  /** 是否为超级管理员 */
  const superuser = computed(() => isSuperuser.value)

  /** 路由是否可访问 */
  function canAccess(path: string): boolean {
    if (allowedPaths.value === null) return true
    const normalized = path.trim().replace(/^\/+|\/+$/g, '').toLowerCase()
    if (normalized === 'dashboard') return true
    return allowedPaths.value.has(normalized)
  }

  /** 重新解析可见路由 */
  function refresh(menuIds?: string[]) {
    return resolveAllowedPaths(menuIds)
  }

  return { paths, superuser, canAccess, refresh }
})
