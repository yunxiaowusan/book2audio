<template>
  <header class="app-header">
    <div class="header-content">
      <div class="logo" @click="$router.push('/')">
        <el-icon :size="24"><Microphone /></el-icon>
        <span>小说朗读</span>
      </div>

      <nav class="nav-menu">
        <el-menu mode="horizontal" :default-active="activeMenu" :ellipsis="false" router>
          <el-menu-item index="/dashboard">用户中心</el-menu-item>
          <el-menu-item index="/novels">我的小说</el-menu-item>
          <el-menu-item index="/upload">上传小说</el-menu-item>
          <el-menu-item index="/voices">音色管理</el-menu-item>
        </el-menu>
      </nav>

      <div class="user-actions">
        <!-- 模型状态 -->
        <ModelStatus />

        <!-- 暗色模式切换 -->
        <el-tooltip :content="themeStore.isDark ? '切换亮色模式' : '切换暗色模式'" placement="bottom">
          <el-icon class="theme-toggle" @click="themeStore.toggleTheme()">
            <Moon v-if="!themeStore.isDark" />
            <Sunny v-else />
          </el-icon>
        </el-tooltip>

        <!-- 未登录时只显示登录入口 -->
        <el-button v-if="!userStore.isLoggedIn" type="primary" size="small" @click="router.push('/login')">
          登录
        </el-button>

        <el-dropdown v-else trigger="click">
          <div class="user-info">
            <el-avatar :size="32" :src="avatarUrl">
              {{ displayName.charAt(0) }}
            </el-avatar>
            <span class="username">{{ displayName }}</span>
            <el-icon><ArrowDown /></el-icon>
          </div>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item @click="$router.push('/profile')">
                <el-icon><User /></el-icon>
                个人设置
              </el-dropdown-item>
              <el-dropdown-item @click="$router.push('/recharge')">
                <el-icon><Wallet /></el-icon>
                充值中心
              </el-dropdown-item>
              <el-dropdown-item @click="$router.push('/orders')">
                <el-icon><Document /></el-icon>
                订单记录
              </el-dropdown-item>
              <el-dropdown-item divided @click="handleLogout">
                <el-icon><SwitchButton /></el-icon>
                退出登录
              </el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>
    </div>
  </header>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useUserStore, useThemeStore } from '@/store'
import { useAvatarUrl } from '@/composables/useAvatarUrl'
import ModelStatus from './ModelStatus.vue'

const router = useRouter()
const route = useRoute()
const userStore = useUserStore()
const themeStore = useThemeStore()

/** 头像地址（需鉴权加载，失败时为空字符串，回退到首字母） */
const avatarUrl = useAvatarUrl(() => userStore.userInfo?.avatar)

/** 用户显示名：优先昵称，其次用户名 */
const displayName = computed(() => {
  const info = userStore.userInfo
  if (!info) return '未登录'
  return info.nickname || info.username || '用户'
})

const activeMenu = computed(() => {
  const path = route.path
  if (path.startsWith('/novels')) return '/novels'
  if (path.startsWith('/dashboard')) return '/dashboard'
  if (path.startsWith('/upload')) return '/upload'
  if (path.startsWith('/voices')) return '/voices'
  return path
})

/** 退出登录 */
function handleLogout() {
  userStore.logout()
  router.push('/login')
}
</script>

<style lang="scss" scoped>
.app-header {
  position: sticky;
  top: 0;
  z-index: 100;
  background: var(--bg-card);
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.08);
  transition: background-color 0.3s;
}

.header-content {
  display: flex;
  align-items: center;
  max-width: 1400px;
  margin: 0 auto;
  padding: 0 24px;
  height: 60px;
}

.logo {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--primary-color);
  font-size: 18px;
  font-weight: 600;
  cursor: pointer;
  margin-right: 32px;
}

.nav-menu {
  flex: 1;

  :deep(.el-menu) {
    border-bottom: none;
    background-color: transparent;
  }

  :deep(.el-menu-item) {
    height: 60px;
    line-height: 60px;
  }
}

.user-actions {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 16px;
}

.theme-toggle {
  font-size: 20px;
  cursor: pointer;
  padding: 4px;
  border-radius: 4px;
  color: var(--text-regular);
  transition: color 0.2s, background-color 0.2s;

  &:hover {
    color: var(--primary-color);
    background-color: var(--el-color-primary-light-9);
  }
}

.user-info {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  padding: 4px 8px;
  border-radius: 8px;
  transition: background 0.2s;

  &:hover {
    background: var(--el-fill-color-light);
  }

  .username {
    font-size: 14px;
    color: var(--text-primary);
  }
}
</style>
