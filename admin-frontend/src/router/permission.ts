import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { getMenuTree } from '@/api/system'

/**
 * 前端路由权限
 *
 * 后端 CustomPermission 依据「角色 → 菜单 → 接口」做接口级校验，前端拿不到
 * 接口级权限，只能做菜单级过滤：
 * - 超级管理员：全部放行
 * - 能拿到 menu_ids：用 /api/system/menu_tree/ 解析出可见的 web_path 白名单
 * - 拿不到角色/菜单信息：全部放行（退化为「全部可见，但后端会 403」）并给出提示
 */

/** 免检路径（登录落地页等，始终可见） */
const ALWAYS_ALLOWED = new Set(['dashboard'])

/** 已解析的可见路由白名单；null 表示「未知 / 不限制」 */
export const allowedPaths = ref<Set<string> | null>(null)

/** 是否已完成过一次权限解析 */
let permissionResolved = false

/** 当前用户是否为超级管理员 */
export const isSuperuser = ref(false)

/** 降级提示只弹一次 */
let hintShown = false

/** 管理员信息缓存键（store 写入，路由守卫读取） */
export const ADMIN_INFO_KEY = 'admin_user_info'

/** 已知的前端业务路由（用于校验后端菜单路径是否能映射到前端路由） */
const KNOWN_ROUTE_PATHS = [
  'dashboard', 'system/user', 'system/role', 'system/menu', 'system/log',
  'business/novel', 'business/voice', 'business/order', 'business/verification',
  'finance/statistics', 'finance/recharge', 'finance/consumption',
  'monitor/system', 'monitor/service'
]

/** 归一化路径：去掉首尾斜杠并转小写 */
export function normalizePath(path: string): string {
  return (path || '').trim().replace(/^\/+|\/+$/g, '').toLowerCase()
}

/** 设置超级管理员标记 */
export function setSuperuser(value: boolean) {
  isSuperuser.value = value
}

/** 重置权限状态（登出时调用） */
export function resetPermission() {
  allowedPaths.value = null
  isSuperuser.value = false
  permissionResolved = false
  hintShown = false
}

/** 是否已解析过权限 */
export function isPermissionResolved(): boolean {
  return permissionResolved
}

/** 判断路由是否可访问 */
export function isRouteAllowed(path: string): boolean {
  if (allowedPaths.value === null) return true
  const normalized = normalizePath(path)
  if (ALWAYS_ALLOWED.has(normalized)) return true
  return allowedPaths.value.has(normalized)
}

/** 读取缓存的管理员信息 */
export function readCachedAdminInfo(): any {
  try {
    const raw = localStorage.getItem(ADMIN_INFO_KEY)
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

/** 清除缓存的管理员信息 */
export function clearCachedAdminInfo() {
  try {
    localStorage.removeItem(ADMIN_INFO_KEY)
  } catch {
    // 忽略存储异常
  }
}

/** 从菜单树中收集指定菜单 ID 对应的路由路径 */
function collectPaths(nodes: any, ids: Set<string>, out: Set<string>) {
  if (!Array.isArray(nodes)) return
  nodes.forEach((node: any) => {
    if (!node) return
    if (ids.has(String(node.id)) && node.web_path) {
      out.add(normalizePath(node.web_path))
    }
    collectPaths(node.children, ids, out)
  })
}

/** 降级提示：权限信息拿不到时告知用户后端仍会拦截越权请求 */
function showDegradeHint() {
  if (hintShown) return
  hintShown = true
  ElMessage.warning('未获取到菜单权限配置，当前显示全部菜单；越权接口将由后端返回 403')
}

/**
 * 解析当前用户可见的路由
 *
 * @param menuIds 登录响应中的 menu_ids；缺省时从本地缓存读取
 * @returns 可见路径白名单；null 表示无法判定，应全部放行
 */
export async function resolveAllowedPaths(menuIds?: string[]): Promise<Set<string> | null> {
  permissionResolved = true

  const cached = readCachedAdminInfo()
  const superFlag = isSuperuser.value || !!(cached && cached.is_superuser)
  if (superFlag) {
    setSuperuser(true)
    allowedPaths.value = null
    return null
  }

  const ids: string[] = Array.isArray(menuIds)
    ? menuIds.map((id: any) => String(id))
    : (((cached && cached.menu_ids) || []) as any[]).map((id: any) => String(id))
  if (!ids.length) {
    allowedPaths.value = null
    showDegradeHint()
    return null
  }

  try {
    const res = await getMenuTree() as any
    const data = res?.data || res
    const tree = Array.isArray(data) ? data : (data?.items || data?.data || [])
    if (!Array.isArray(tree) || tree.length === 0) {
      allowedPaths.value = null
      showDegradeHint()
      return null
    }
    const idSet = new Set(ids)
    const paths = new Set<string>()
    collectPaths(tree, idSet, paths)
    // 后端菜单路径与前端路由完全对不上时不能把用户锁死，退化为全部放行
    const matched = [...paths].some((p) => KNOWN_ROUTE_PATHS.includes(p))
    if (!matched) {
      allowedPaths.value = null
      showDegradeHint()
      return null
    }
    allowedPaths.value = paths
    return paths
  } catch {
    allowedPaths.value = null
    showDegradeHint()
    return null
  }
}
