<template>
  <div class="app-wrapper" :class="{ 'sidebar-collapsed': isCollapsed }">
    <!-- 左侧菜单栏 -->
    <Sidebar :collapsed="isCollapsed" />

    <!-- 主内容区 -->
    <div class="main-container">
      <!-- 顶部导航栏 -->
      <div class="header-container">
        <div class="header-left">
          <el-icon class="collapse-btn" @click="toggleSidebar">
            <Fold v-if="!isCollapsed" />
            <Expand v-else />
          </el-icon>
          <el-breadcrumb separator="/" class="breadcrumb">
            <el-breadcrumb-item
              v-for="(item, index) in breadcrumbs"
              :key="index"
              :to="index < breadcrumbs.length - 1 ? { path: item.path } : undefined"
            >
              {{ item.title }}
            </el-breadcrumb-item>
          </el-breadcrumb>
        </div>

        <div class="header-right">
          <!-- 暗色主题切换 -->
          <el-tooltip content="切换主题" placement="bottom">
            <el-icon class="header-action" @click="toggleDark">
              <Moon v-if="!isDark" />
              <Sunny v-else />
            </el-icon>
          </el-tooltip>

          <!-- 全屏按钮 -->
          <el-tooltip :content="isFullscreen ? '退出全屏' : '全屏'" placement="bottom">
            <el-icon class="header-action" @click="toggleFullscreen">
              <FullScreen />
            </el-icon>
          </el-tooltip>

          <!-- 用户下拉菜单 -->
          <el-dropdown trigger="click" @command="handleUserCommand">
            <div class="user-dropdown">
              <div class="user-avatar">
                {{ (userStore.adminInfo?.name || 'A').charAt(0) }}
              </div>
              <span class="user-name">{{ userStore.adminInfo?.name || '管理员' }}</span>
              <el-icon><ArrowDown /></el-icon>
            </div>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="profile">
                  <el-icon><User /></el-icon>个人信息
                </el-dropdown-item>
                <el-dropdown-item command="logout" divided>
                  <el-icon><SwitchButton /></el-icon>退出登录
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </div>

      <!-- 标签页导航 -->
      <TagsView />

      <!-- 主内容区域 -->
      <div class="app-main">
        <router-view v-slot="{ Component }">
          <transition name="fade" mode="out-in">
            <keep-alive :max="10" :include="cachedViews">
              <component :is="Component" />
            </keep-alive>
          </transition>
        </router-view>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useUserStore } from '@/store'
import Sidebar from './Sidebar.vue'
import TagsView from './TagsView.vue'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

const isCollapsed = ref(false)
const isDark = ref(false)
const isFullscreen = ref(false)

/**
 * 需要 keep-alive 缓存的页面组件名
 *
 * 只缓存图表/监控类页面（它们用 onActivated/onDeactivated 管理定时器与监听）；
 * 列表页不缓存，返回时 onMounted 会重新拉取数据，避免看到过期数据。
 * 名称与各 SFC 的 defineOptions({ name }) 保持一致。
 */
const cachedViews = ['Dashboard', 'FinanceStatistics', 'MonitorSystem', 'MonitorService']

/** 面包屑导航数据 */
const breadcrumbs = computed(() => {
  const matched = route.matched.filter((item) => item.meta?.title)
  const crumbs: Array<{ title: string; path: string }> = []
  matched.forEach((item) => {
    crumbs.push({
      title: item.meta.title as string,
      path: item.redirect ? (item.redirect as string) : item.path
    })
  })
  return crumbs
})

/** 切换侧边栏折叠 */
function toggleSidebar() {
  isCollapsed.value = !isCollapsed.value
}

/** 切换暗色主题 */
function toggleDark() {
  isDark.value = !isDark.value
  document.documentElement.classList.toggle('dark', isDark.value)
  localStorage.setItem('admin_theme', isDark.value ? 'dark' : 'light')
}

/** 切换全屏 */
function toggleFullscreen() {
  if (!document.fullscreenElement) {
    document.documentElement.requestFullscreen()
    isFullscreen.value = true
  } else {
    document.exitFullscreen()
    isFullscreen.value = false
  }
}

/** 用户操作命令 */
function handleUserCommand(command: string) {
  switch (command) {
    case 'profile':
      // 跳转到系统管理-用户页面，后续可扩展为独立的个人信息页
      router.push('/system/user')
      break
    case 'logout':
      userStore.logout()
      break
  }
}

/** 初始化主题 */
onMounted(() => {
  const savedTheme = localStorage.getItem('admin_theme')
  if (savedTheme === 'dark') {
    isDark.value = true
    document.documentElement.classList.add('dark')
  }

  // 获取管理员信息
  if (userStore.token && !userStore.adminInfo) {
    userStore.fetchAdminInfo().catch(() => {
      // 获取失败时不做处理，守卫会处理401
    })
  }

  // 监听全屏状态变化（使用 DOM 事件，而非 watch 非响应式属性）
  document.addEventListener('fullscreenchange', handleFullscreenChange)
})

/** 全屏状态变化处理 */
function handleFullscreenChange() {
  isFullscreen.value = !!document.fullscreenElement
}

/** 清理 */
onUnmounted(() => {
  document.removeEventListener('fullscreenchange', handleFullscreenChange)
})
</script>
