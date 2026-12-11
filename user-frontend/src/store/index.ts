import { defineStore } from 'pinia'
import { ref, computed, watch } from 'vue'
import { ElMessage } from 'element-plus'
import {
  loginByPhone as loginByPhoneApi,
  loginByEmail as loginByEmailApi,
  getUserInfo,
  type TokenPair,
  type UserProfile,
} from '@/api/auth'

/** 用户信息接口（与接口层保持一致） */
type UserInfo = UserProfile

/** 兼容裸 TokenResponse 与 { code, data } 包络，取出令牌对 */
function normalizeTokenPair(res: unknown): TokenPair {
  const payload = (res && typeof res === 'object' ? res : {}) as Partial<TokenPair> & {
    data?: Partial<TokenPair>
  }
  const source = payload.access_token ? payload : (payload.data ?? payload)
  return source as TokenPair
}

/** 用户状态管理 */
export const useUserStore = defineStore('user', () => {
  const token = ref<string>(localStorage.getItem('token') || '')
  const refreshToken = ref<string>(localStorage.getItem('refresh_token') || '')
  const userInfo = ref<UserInfo | null>(null)

  const isLoggedIn = computed(() => !!token.value)
  const balance = computed(() => userInfo.value?.balance ?? 0)

  /**
   * 持久化登录凭证
   * access_token 与 refresh_token 必须成对保存，否则 401 自动刷新永远不会生效
   */
  function setTokens(tokens: TokenPair) {
    const accessToken = tokens?.access_token
    if (!accessToken) {
      ElMessage.error('登录响应缺少 access_token，请稍后重试')
      throw new Error('登录响应缺少 access_token')
    }
    token.value = accessToken
    localStorage.setItem('token', accessToken)
    if (tokens.refresh_token) {
      refreshToken.value = tokens.refresh_token
      localStorage.setItem('refresh_token', tokens.refresh_token)
    }
  }

  /** 手机号验证码登录 */
  async function loginByPhone(phone: string, code: string) {
    const res = normalizeTokenPair(await loginByPhoneApi(phone, code))
    setTokens(res)
    await fetchUserInfo()
    return res
  }

  /** 邮箱验证码登录 */
  async function loginByEmail(email: string, code: string) {
    const res = normalizeTokenPair(await loginByEmailApi(email, code))
    setTokens(res)
    await fetchUserInfo()
    return res
  }

  /** 获取用户信息 */
  async function fetchUserInfo() {
    try {
      const res = await getUserInfo()
      userInfo.value = res as UserInfo
    } catch (error: unknown) {
      // 仅在 401 时登出，网络错误保留已有状态
      const axiosError = error as { response?: { status?: number } }
      if (axiosError?.response?.status === 401) {
        logout()
      }
    }
  }

  /** 登出：access 与 refresh 必须一起清除 */
  function logout() {
    token.value = ''
    refreshToken.value = ''
    userInfo.value = null
    localStorage.removeItem('token')
    localStorage.removeItem('refresh_token')
  }

  // request.ts 在 401 刷新失败时派发该事件，同步清理内存中的登录状态
  window.addEventListener('auth:expired', logout)

  return {
    token,
    refreshToken,
    userInfo,
    isLoggedIn,
    balance,
    setTokens,
    loginByPhone,
    loginByEmail,
    fetchUserInfo,
    logout,
  }
})

/** 主题状态管理 */
export const useThemeStore = defineStore('theme', () => {
  const isDark = ref<boolean>(localStorage.getItem('theme') === 'dark')

  /** 把主题同步到 DOM 与 localStorage */
  function applyTheme(dark: boolean) {
    const html = document.documentElement
    // Element Plus 暗色模式依赖 html.dark
    html.classList.toggle('dark', dark)
    html.style.colorScheme = dark ? 'dark' : 'light'
    localStorage.setItem('theme', dark ? 'dark' : 'light')
  }

  /** 切换暗色/亮色主题 */
  function toggleTheme() {
    isDark.value = !isDark.value
  }

  /** 设置主题 */
  function setTheme(dark: boolean) {
    isDark.value = dark
  }

  // 监听主题变化，同步到 DOM 和 localStorage
  watch(isDark, applyTheme, { immediate: true })

  return { isDark, toggleTheme, setTheme, applyTheme }
})

/** 小说数据接口 */
interface Novel {
  id: string
  title: string
  author: string
  chapter_count: number
  status: string
  cover_url: string
  created_at: string
}

/** 小说状态管理 */
export const useNovelStore = defineStore('novel', () => {
  const novels = ref<Novel[]>([])
  const currentNovel = ref<Novel | null>(null)
  const loading = ref(false)

  function setNovels(list: Novel[]) {
    novels.value = list
  }

  function setCurrentNovel(novel: Novel | null) {
    currentNovel.value = novel
  }

  return { novels, currentNovel, loading, setNovels, setCurrentNovel }
})
