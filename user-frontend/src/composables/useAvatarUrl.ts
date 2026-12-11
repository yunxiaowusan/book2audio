import { getCurrentScope, onScopeDispose, ref, watch, type Ref } from 'vue'
import request from '@/api/request'

/** 头像来源：返回后端保存的头像地址（可为 null/undefined） */
export type AvatarSource = () => string | null | undefined

/**
 * 取回头像二进制
 *
 * - /api/... 走请求实例：自动带鉴权头，且失败时静默（不弹全局提示）
 * - 其它地址（绝对外链、Django 静态资源）用原生 fetch，
 *   避免把 Authorization 头带到第三方域名
 */
async function fetchAvatarBlob(url: string): Promise<Blob> {
  if (url.startsWith('/api/')) {
    // 请求实例的 baseURL 已是 /api，这里去掉前缀避免拼成 /api/api/...
    return await request.get<Blob>(url.slice(4), { responseType: 'blob', silent: true })
  }

  const res = await fetch(url, { credentials: 'same-origin' })
  if (!res.ok) {
    throw new Error(`头像加载失败：HTTP ${res.status}`)
  }
  return await res.blob()
}

/**
 * 把头像地址转成可直接用于 <img>/<el-avatar :src> 的 objectURL
 *
 * - 地址为空、404、401 或网络失败时返回空字符串，由调用方回退到首字母
 * - source 变化时先释放旧的 objectURL，再重新拉取
 * - 快速切换时丢弃过期响应，组件卸载时释放 objectURL
 *
 * @param source 返回头像地址的函数（一般传 () => userStore.userInfo?.avatar）
 */
export function useAvatarUrl(source: AvatarSource): Ref<string> {
  /** 可直接绑定到 :src 的 objectURL；空字符串表示无可用头像 */
  const avatarUrl = ref('')
  /** 当前持有的 objectURL */
  let objectUrl = ''
  /** 请求序号，用于丢弃过期响应 */
  let requestSeq = 0

  /** 释放当前 objectURL */
  function revoke() {
    if (objectUrl) {
      URL.revokeObjectURL(objectUrl)
      objectUrl = ''
    }
  }

  /** 拉取头像并写入 objectURL；失败时静默回退为空字符串 */
  async function load(url: string, seq: number) {
    try {
      const blob = await fetchAvatarBlob(url)
      // 过期响应直接丢弃，不生成 objectURL
      if (seq !== requestSeq) return
      const created = URL.createObjectURL(blob)
      revoke()
      objectUrl = created
      avatarUrl.value = created
    } catch {
      // 401/404/网络错误均不抛错、不提示，回退到首字母
      if (seq !== requestSeq) return
      avatarUrl.value = ''
    }
  }

  watch(
    () => source() ?? null,
    (url) => {
      revoke()
      avatarUrl.value = ''
      const seq = ++requestSeq
      if (!url) return
      void load(url, seq)
    },
    { immediate: true }
  )

  if (getCurrentScope()) {
    onScopeDispose(() => {
      // 递增序号使在途请求失效，并释放 objectURL
      requestSeq += 1
      revoke()
      avatarUrl.value = ''
    })
  }

  return avatarUrl
}
